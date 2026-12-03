"""Idempotent Neo4j ingestion from validated QIAL-DB Parquet snapshots.

Nodes and relationships managed here carry a source snapshot hash. Reimports
merge by source IDs; changed snapshots retire only stale relationships marked
as QIAL-managed. Stale source nodes are retained and can be reviewed by hash,
so unrelated graph data is never removed by ingestion.
"""

from __future__ import annotations

import hashlib
import json
import logging
import math
import os
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

import polars as pl
from neo4j import GraphDatabase

from . import TRANSFORMATION_VERSION
from .config import DEFAULT_DATA_DIR, REPOSITORY_ROOT, _read_local_environment


INGESTION_VERSION = "1.0.0"
DEFAULT_BATCH_SIZE = 500
MAX_BATCH_SIZE = 5_000
REGION_FIELDS = ("type", "roi", "mouse_region", "abbreviation", "hemisphere")
BEHAVIOR_TABLES = (
    ("Morris water maze", "behavior_mwm.parquet", "mwm_observation_count"),
    ("Novel object recognition", "behavior_nor.parquet", "nor_observation_count"),
    ("Fear conditioning", "behavior_fc.parquet", "fear_conditioning_observation_count"),
)
REQUIRED_FILES = (
    "processed/animal_cohort.parquet",
    "processed/animal_study_memberships.parquet",
    "processed/image_records.parquet",
    "processed/prototype_image_records.parquet",
    "processed/behavior_mwm.parquet",
    "processed/behavior_nor.parquet",
    "processed/behavior_fc.parquet",
    "processed/regional_anatomy.parquet",
    "raw/studies.parquet",
    "imaging/prototype_cloud_metadata.parquet",
)
CLOUD_FIELDS = (
    "original_object_status",
    "original_size_bytes",
    "original_content_type",
    "precomputed_available",
    "precomputed_info_status",
    "normalization_status",
    "volume_type",
    "data_type",
    "num_channels",
    "dimensions_voxels",
    "voxel_spacing_um",
)
SEGMENTATION_LABELS = {"labels", "segmentation"}
PLACEHOLDER_CATEGORIES = {
    "invalid recorded value",
    "not recorded",
}

NODE_KEYS = {
    "Animal": "animal_id",
    "Genotype": "name",
    "Sex": "name",
    "Diet": "name",
    "Lifestyle": "name",
    "Study": "study_id",
    "Imaging": "image_id",
    "ImagingType": "name",
    "BehavioralTest": "name",
    "BrainRegion": "region_key",
}
NODE_CONSTRAINTS = (
    ("animal_id_unique", "Animal", "animal_id"),
    ("genotype_unique", "Genotype", "name"),
    ("sex_unique", "Sex", "name"),
    ("diet_unique", "Diet", "name"),
    ("lifestyle_unique", "Lifestyle", "name"),
    ("study_id_unique", "Study", "study_id"),
    ("imaging_id_unique", "Imaging", "image_id"),
    ("imaging_type_unique", "ImagingType", "name"),
    ("behavioral_test_unique", "BehavioralTest", "name"),
    ("brain_region_unique", "BrainRegion", "region_key"),
    ("graph_snapshot_source_unique", "GraphSnapshot", "source_name"),
)
NODE_UPSERTS = {
    label: (
        f"UNWIND $rows AS row MERGE (n:{label} {{{key}: row.{key}}}) "
        "SET n += row"
    )
    for label, key in NODE_KEYS.items()
}
RELATIONSHIP_UPSERTS = {
    "HAS_GENOTYPE": (
        "UNWIND $rows AS row MATCH (a:Animal {animal_id: row.animal_id}) "
        "MATCH (b:Genotype {name: row.name}) MERGE (a)-[r:HAS_GENOTYPE]->(b) "
        "SET r += row"
    ),
    "HAS_SEX": (
        "UNWIND $rows AS row MATCH (a:Animal {animal_id: row.animal_id}) "
        "MATCH (b:Sex {name: row.name}) MERGE (a)-[r:HAS_SEX]->(b) "
        "SET r += row"
    ),
    "HAS_DIET": (
        "UNWIND $rows AS row MATCH (a:Animal {animal_id: row.animal_id}) "
        "MATCH (b:Diet {name: row.name}) MERGE (a)-[r:HAS_DIET]->(b) "
        "SET r += row"
    ),
    "HAS_LIFESTYLE": (
        "UNWIND $rows AS row MATCH (a:Animal {animal_id: row.animal_id}) "
        "MATCH (b:Lifestyle {name: row.name}) MERGE (a)-[r:HAS_LIFESTYLE]->(b) "
        "SET r += row"
    ),
    "MEMBER_OF": (
        "UNWIND $rows AS row MATCH (a:Animal {animal_id: row.animal_id}) "
        "MATCH (b:Study {study_id: row.study_id}) MERGE (a)-[r:MEMBER_OF]->(b) "
        "SET r += row"
    ),
    "HAS_IMAGING": (
        "UNWIND $rows AS row MATCH (a:Animal {animal_id: row.animal_id}) "
        "MATCH (b:Imaging {image_id: row.image_id}) MERGE (a)-[r:HAS_IMAGING]->(b) "
        "SET r += row"
    ),
    "HAS_TYPE": (
        "UNWIND $rows AS row MATCH (a:Imaging {image_id: row.image_id}) "
        "MATCH (b:ImagingType {name: row.name}) MERGE (a)-[r:HAS_TYPE]->(b) "
        "SET r += row"
    ),
    "ASSIGNED_TO": (
        "UNWIND $rows AS row MATCH (a:Imaging {image_id: row.image_id}) "
        "MATCH (b:Study {study_id: row.study_id}) MERGE (a)-[r:ASSIGNED_TO]->(b) "
        "SET r += row"
    ),
    "HAS_SEGMENTATION": (
        "UNWIND $rows AS row MATCH (a:Imaging {image_id: row.image_id}) "
        "MATCH (b:Imaging {image_id: row.segmentation_image_id}) "
        "MERGE (a)-[r:HAS_SEGMENTATION]->(b) SET r += row"
    ),
    "HAS_BEHAVIORAL_DATA": (
        "UNWIND $rows AS row MATCH (a:Animal {animal_id: row.animal_id}) "
        "MATCH (b:BehavioralTest {name: row.name}) "
        "MERGE (a)-[r:HAS_BEHAVIORAL_DATA]->(b) "
        "SET r += row"
    ),
    "HAS_ANATOMICAL_DATA": (
        "UNWIND $rows AS row MATCH (a:Animal {animal_id: row.animal_id}) "
        "MATCH (b:BrainRegion {region_key: row.region_key}) "
        "MERGE (a)-[r:HAS_ANATOMICAL_DATA]->(b) "
        "SET r += row"
    ),
}

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class GraphConnection:
    uri: str
    username: str
    password: str
    database: str


@dataclass(frozen=True)
class GraphImportPlan:
    source_snapshot_sha256: str
    pipeline_transformation_version: str
    input_hashes: dict[str, str]
    nodes: dict[str, list[dict[str, Any]]]
    relationships: dict[str, list[dict[str, Any]]]
    exclusions: dict[str, Any]


def load_graph_connection() -> GraphConnection:
    _read_local_environment(REPOSITORY_ROOT / ".env.local")
    values = {
        key: os.environ.get(key, "").strip()
        for key in ("NEO4J_URI", "NEO4J_USERNAME", "NEO4J_PASSWORD", "NEO4J_DATABASE")
    }
    if any(not value for value in values.values()):
        raise RuntimeError(
            "Neo4j configuration is incomplete; set NEO4J_URI, NEO4J_USERNAME, "
            "NEO4J_PASSWORD and NEO4J_DATABASE in the local environment."
        )
    return GraphConnection(
        uri=values["NEO4J_URI"],
        username=values["NEO4J_USERNAME"],
        password=values["NEO4J_PASSWORD"],
        database=values["NEO4J_DATABASE"],
    )


def region_key(values: Iterable[Any]) -> str:
    canonical = json.dumps(
        [_json_value(value) for value in values],
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _json_value(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(key): _json_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_value(item) for item in value if item is not None]
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if hasattr(value, "item"):
        return _json_value(value.item())
    return value


def _neo4j_properties(row: dict[str, Any]) -> dict[str, Any]:
    properties: dict[str, Any] = {}
    for key, value in row.items():
        converted = _json_value(value)
        if converted is not None:
            properties[key] = converted
    return properties


def _read_frame(data_dir: Path, relative_path: str) -> pl.DataFrame:
    path = data_dir / relative_path
    if not path.is_file():
        raise FileNotFoundError(f"Required graph input is missing: {relative_path}.")
    return pl.read_parquet(path)


def _require_columns(frame: pl.DataFrame, path: str, columns: Iterable[str]) -> None:
    missing = set(columns) - set(frame.columns)
    if missing:
        raise RuntimeError(
            f"{path} is missing required columns: {', '.join(sorted(missing))}."
        )


def _unique_ids(frame: pl.DataFrame, column: str, source: str) -> set[str]:
    values = frame.get_column(column).cast(pl.String, strict=False)
    if values.null_count() or (values.str.strip_chars() == "").fill_null(False).any():
        raise RuntimeError(f"{source} contains a missing {column}.")
    if values.n_unique() != frame.height:
        raise RuntimeError(f"{source} contains duplicate {column} values.")
    return set(values.to_list())


def _valid_category(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text or text.startswith("#") or text.casefold() in PLACEHOLDER_CATEGORIES:
        return None
    return text


def _input_fingerprint(data_dir: Path) -> tuple[str, dict[str, str]]:
    pipeline_path = data_dir / "processed" / "pipeline_manifest.json"
    if not pipeline_path.is_file():
        raise FileNotFoundError("The processed pipeline manifest is missing.")
    try:
        manifest = json.loads(pipeline_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise RuntimeError("The processed pipeline manifest is invalid.") from error
    if manifest.get("transformation_version") != TRANSFORMATION_VERSION:
        raise RuntimeError("Processed inputs use an incompatible pipeline version.")

    input_hashes: dict[str, str] = {}
    fingerprint = hashlib.sha256()
    for relative_path in sorted(REQUIRED_FILES):
        path = data_dir / relative_path
        if not path.is_file():
            raise FileNotFoundError(f"Required graph input is missing: {relative_path}.")
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        input_hashes[relative_path] = digest
        fingerprint.update(relative_path.encode("utf-8"))
        fingerprint.update(b"\0")
        fingerprint.update(digest.encode("ascii"))
        fingerprint.update(b"\n")

    fingerprint.update(
        json.dumps(
            {
                "transformation_version": manifest["transformation_version"],
                "source_row_counts": manifest.get("source_row_counts", {}),
            },
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
    )
    extraction_manifest = data_dir / "raw" / "extraction_manifest.json"
    extraction_hash = (
        hashlib.sha256(extraction_manifest.read_bytes()).hexdigest()
        if extraction_manifest.is_file()
        else ""
    )
    fingerprint.update(b"source-extraction-manifest\0")
    fingerprint.update(extraction_hash.encode("ascii"))
    return fingerprint.hexdigest(), input_hashes


def build_import_plan(data_dir: Path = DEFAULT_DATA_DIR) -> GraphImportPlan:
    data_dir = data_dir.resolve()
    source_hash, input_hashes = _input_fingerprint(data_dir)
    manifest = json.loads(
        (data_dir / "processed" / "pipeline_manifest.json").read_text(
            encoding="utf-8"
        )
    )
    processed_counts = manifest.get("processed_datasets", {})

    def load(name: str, relative_path: str, required: Iterable[str]) -> pl.DataFrame:
        frame = _read_frame(data_dir, relative_path)
        _require_columns(frame, relative_path, required)
        expected = processed_counts.get(name)
        if expected != frame.height:
            raise RuntimeError(
                f"{relative_path} row count does not match the pipeline manifest."
            )
        return frame

    animals = load(
        "animal_cohort",
        "processed/animal_cohort.parquet",
        (
            "animal_id",
            "genotype",
            "genotype_clean",
            "genotype_display",
            "sex",
            "sex_clean",
            "sex_display",
            "diet",
            "diet_clean",
            "diet_display",
            "lifestyle",
            "lifestyle_clean",
            "lifestyle_display",
            "image_record_count",
            "mri_acquisition_record_count",
            "derived_segmentation_record_count",
            "selected_prototype_mri_count",
            "mwm_observation_count",
            "nor_observation_count",
            "fear_conditioning_observation_count",
            "anatomical_measurement_count",
        ),
    )
    memberships = load(
        "animal_study_memberships",
        "processed/animal_study_memberships.parquet",
        ("animal_id", "study_id", "study_name"),
    )
    images = load(
        "image_records",
        "processed/image_records.parquet",
        (
            "image_id",
            "animal_id",
            "img_source",
            "image_type",
            "label",
            "vivo_status",
            "file_type",
            "study_id",
            "label_image",
            "precomputed",
        ),
    )
    prototype_images = load(
        "prototype_image_records",
        "processed/prototype_image_records.parquet",
        ("image_id", "image_type"),
    )
    studies = _read_frame(data_dir, "raw/studies.parquet")
    _require_columns(studies, "raw/studies.parquet", ("study_id", "study_name"))
    mwm = load(
        "behavior_mwm",
        "processed/behavior_mwm.parquet",
        ("animal_id", "MWM_id"),
    )
    nor = load(
        "behavior_nor",
        "processed/behavior_nor.parquet",
        ("animal_id", "NOR_id"),
    )
    fear = load(
        "behavior_fc",
        "processed/behavior_fc.parquet",
        ("animal_id", "FC_id"),
    )
    anatomy = load(
        "regional_anatomy",
        "processed/regional_anatomy.parquet",
        ("animal_id", "metadata_id", *REGION_FIELDS),
    )
    cloud = _read_frame(data_dir, "imaging/prototype_cloud_metadata.parquet")
    _require_columns(
        cloud,
        "imaging/prototype_cloud_metadata.parquet",
        ("image_id", "img_source", *CLOUD_FIELDS),
    )
    cloud_manifest_path = data_dir / "imaging" / "metadata_manifest.json"
    if not cloud_manifest_path.is_file():
        raise FileNotFoundError("The bounded GCS metadata manifest is missing.")
    try:
        cloud_manifest = json.loads(cloud_manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise RuntimeError("The bounded GCS metadata manifest is invalid.") from error
    if cloud_manifest.get("transformation_version") != TRANSFORMATION_VERSION:
        raise RuntimeError("GCS metadata uses an incompatible pipeline version.")
    if cloud_manifest.get("metadata_rows_checked") != cloud.height or cloud.height > 60:
        raise RuntimeError("GCS metadata row count is invalid or exceeds its bound.")
    if studies.height != manifest.get("source_row_counts", {}).get("Studies"):
        raise RuntimeError("studies.parquet row count does not match the extraction manifest.")

    animal_ids = _unique_ids(animals, "animal_id", "animal_cohort")
    study_ids = _unique_ids(studies, "study_id", "studies")
    image_ids = _unique_ids(images, "image_id", "image_records")
    prototype_ids = _unique_ids(
        prototype_images, "image_id", "prototype_image_records"
    )
    cloud_ids = _unique_ids(cloud, "image_id", "cloud_metadata")
    _unique_ids(cloud, "img_source", "cloud_metadata")
    _unique_ids(mwm, "MWM_id", "behavior_mwm")
    _unique_ids(nor, "NOR_id", "behavior_nor")
    _unique_ids(fear, "FC_id", "behavior_fc")
    _unique_ids(anatomy, "metadata_id", "regional_anatomy")
    if not prototype_ids.issubset(image_ids):
        raise RuntimeError("Selected MRI records contain unknown image IDs.")
    if prototype_images.filter(pl.col("image_type") != "MRI").height:
        raise RuntimeError("The selected prototype includes a non-MRI record.")
    if cloud_ids - image_ids:
        raise RuntimeError("Cloud metadata references unknown imaging records.")
    graph_provenance = {
        "ingestion_source": "qial-db",
        "graph_ingestion_version": INGESTION_VERSION,
        "source_snapshot_sha256": source_hash,
        "pipeline_transformation_version": TRANSFORMATION_VERSION,
    }

    node_rows: dict[str, list[dict[str, Any]]] = {
        label: [] for label in NODE_KEYS
    }
    relationship_rows: dict[str, list[dict[str, Any]]] = {
        name: [] for name in RELATIONSHIP_UPSERTS
    }

    animal_rows: list[dict[str, Any]] = []
    category_relationships: dict[str, list[dict[str, Any]]] = {
        "genotype": [],
        "sex": [],
        "diet": [],
        "lifestyle": [],
    }
    category_nodes: dict[str, dict[str, str]] = {
        "genotype": {},
        "sex": {},
        "diet": {},
        "lifestyle": {},
    }
    for source_row in animals.to_dicts():
        animal_id = str(source_row["animal_id"]).strip()
        properties = _neo4j_properties({**source_row, **graph_provenance})
        properties["animal_id"] = animal_id
        animal_rows.append(properties)
        for category in category_relationships:
            name = _valid_category(source_row.get(f"{category}_clean"))
            if name is None:
                continue
            display = _valid_category(source_row.get(f"{category}_display")) or name
            category_nodes[category].setdefault(name, display)
            category_relationships[category].append(
                {"animal_id": animal_id, "name": name}
            )

    node_rows["Animal"] = animal_rows
    category_labels = {
        "genotype": ("Genotype", "HAS_GENOTYPE"),
        "sex": ("Sex", "HAS_SEX"),
        "diet": ("Diet", "HAS_DIET"),
        "lifestyle": ("Lifestyle", "HAS_LIFESTYLE"),
    }
    for category, (label, relationship) in category_labels.items():
        node_rows[label] = [
            {"name": name, "display_name": display, **graph_provenance}
            for name, display in sorted(category_nodes[category].items())
        ]
        relationship_rows[relationship] = category_relationships[category]
    category_exclusions = {
        category: {
            "source_animals": len(animal_rows),
            "valid_relationships": len(category_relationships[category]),
            "missing_or_invalid": len(animal_rows)
            - len(category_relationships[category]),
        }
        for category in category_relationships
    }

    study_names: dict[str, str] = {}
    for row in studies.to_dicts():
        study_id = str(row["study_id"]).strip()
        study_name = _valid_category(row["study_name"])
        if study_name is None:
            raise RuntimeError("A source study has no valid study name.")
        study_names[study_id] = study_name
        node_rows["Study"].append(
            {"study_id": study_id, "study_name": study_name, **graph_provenance}
        )

    valid_memberships: list[dict[str, str]] = []
    membership_exclusions = {
        "source_rows": memberships.height,
        "valid_relationships": 0,
        "orphan_animal": 0,
        "orphan_study": 0,
        "study_name_mismatch": 0,
        "duplicate_membership": 0,
    }
    seen_memberships: set[tuple[str, str]] = set()
    for row in memberships.to_dicts():
        animal_id = _valid_category(row.get("animal_id"))
        study_id = _valid_category(row.get("study_id"))
        if animal_id is None or animal_id not in animal_ids:
            membership_exclusions["orphan_animal"] += 1
            continue
        if study_id is None or study_id not in study_ids:
            membership_exclusions["orphan_study"] += 1
            continue
        if row.get("study_name") != study_names[study_id]:
            membership_exclusions["study_name_mismatch"] += 1
            continue
        pair = (animal_id, study_id)
        if pair in seen_memberships:
            membership_exclusions["duplicate_membership"] += 1
            continue
        seen_memberships.add(pair)
        valid_memberships.append({"animal_id": animal_id, "study_id": study_id})
    membership_exclusions["valid_relationships"] = len(valid_memberships)
    relationship_rows["MEMBER_OF"] = valid_memberships

    cloud_by_id = {str(row["image_id"]): row for row in cloud.to_dicts()}
    valid_image_animal: list[dict[str, str]] = []
    valid_imaging_types: set[str] = set()
    valid_imaging_type_relationships: list[dict[str, str]] = []
    valid_direct_studies: list[dict[str, str]] = []
    image_exclusions = {
        "source_records": images.height,
        "valid_animal_relationships": 0,
        "valid_study_relationships": 0,
        "valid_subtype_relationships": 0,
        "orphan_animal": 0,
        "orphan_study": 0,
        "invalid_subtype": 0,
        "cloud_metadata_source_mismatch": 0,
    }
    image_nodes: list[dict[str, Any]] = []
    for row in images.to_dicts():
        image_id = str(row["image_id"]).strip()
        animal_id = _valid_category(row.get("animal_id"))
        study_id = _valid_category(row.get("study_id"))
        if animal_id is None or animal_id not in animal_ids:
            image_exclusions["orphan_animal"] += 1
        else:
            valid_image_animal.append({"image_id": image_id, "animal_id": animal_id})
            image_exclusions["valid_animal_relationships"] += 1
        if study_id is not None:
            if study_id in study_ids:
                valid_direct_studies.append(
                    {"image_id": image_id, "study_id": study_id}
                )
                image_exclusions["valid_study_relationships"] += 1
            else:
                image_exclusions["orphan_study"] += 1

        subtype = _valid_category(row.get("label"))
        if subtype is None:
            image_exclusions["invalid_subtype"] += 1
        else:
            valid_imaging_types.add(subtype)
            valid_imaging_type_relationships.append(
                {"image_id": image_id, "name": subtype}
            )
            image_exclusions["valid_subtype_relationships"] += 1

        cloud_row = cloud_by_id.get(image_id)
        if cloud_row is not None and cloud_row.get("img_source") != row.get("img_source"):
            image_exclusions["cloud_metadata_source_mismatch"] += 1
            continue
        props = {
            "image_id": image_id,
            "animal_id": row.get("animal_id"),
            "img_source": row.get("img_source"),
            "filename_stem": Path(str(row.get("img_source") or "")).name or None,
            "image_type": row.get("image_type"),
            "label": row.get("label"),
            "vivo_status": row.get("vivo_status"),
            "file_extension": str(row.get("file_type") or "").lstrip(".") or None,
            "study_id": row.get("study_id"),
            "label_image": row.get("label_image"),
            "precomputed_recorded": row.get("precomputed"),
            "selected_prototype_mri": image_id in prototype_ids,
            "cloud_metadata_checked": cloud_row is not None,
            **graph_provenance,
        }
        for field in CLOUD_FIELDS:
            if field in props:
                continue
            cloud_field = "cloud_precomputed_available" if field == "precomputed_available" else field
            props[cloud_field] = (
                _json_value(cloud_row.get(field)) if cloud_row is not None else None
            )
        image_nodes.append(_neo4j_properties(props))

    if image_exclusions["cloud_metadata_source_mismatch"]:
        raise RuntimeError(
            "Cloud metadata image IDs do not match their source names."
        )
    node_rows["Imaging"] = image_nodes
    relationship_rows["HAS_IMAGING"] = valid_image_animal
    relationship_rows["HAS_TYPE"] = valid_imaging_type_relationships
    relationship_rows["ASSIGNED_TO"] = valid_direct_studies
    node_rows["ImagingType"] = [
        {"name": name, **graph_provenance}
        for name in sorted(valid_imaging_types)
    ]

    image_by_id = {str(row["image_id"]): row for row in images.to_dicts()}
    segmentation_exclusions = {
        "source_references": 0,
        "unresolved_target": 0,
        "target_not_segmentation": 0,
        "animal_mismatch": 0,
        "valid_relationships": 0,
    }
    segmentation_relationships: list[dict[str, str]] = []
    for row in images.to_dicts():
        target_id = _valid_category(row.get("label_image"))
        if target_id is None:
            continue
        segmentation_exclusions["source_references"] += 1
        target = image_by_id.get(target_id)
        if target is None:
            segmentation_exclusions["unresolved_target"] += 1
        elif str(target.get("label") or "").strip().casefold() not in SEGMENTATION_LABELS:
            segmentation_exclusions["target_not_segmentation"] += 1
        elif target.get("animal_id") != row.get("animal_id"):
            segmentation_exclusions["animal_mismatch"] += 1
        else:
            segmentation_relationships.append(
                {
                    "image_id": str(row["image_id"]),
                    "segmentation_image_id": target_id,
                }
            )
            segmentation_exclusions["valid_relationships"] += 1
    relationship_rows["HAS_SEGMENTATION"] = segmentation_relationships

    behavior_exclusions: dict[str, Any] = {}
    behavior_node_names = [name for name, _, _ in BEHAVIOR_TABLES]
    node_rows["BehavioralTest"] = [
        {"name": name, **graph_provenance} for name in behavior_node_names
    ]
    for name, filename, count_field in BEHAVIOR_TABLES:
        frame = {
            "behavior_mwm.parquet": mwm,
            "behavior_nor.parquet": nor,
            "behavior_fc.parquet": fear,
        }[filename]
        counts = Counter(
            str(row["animal_id"])
            for row in frame.select("animal_id").to_dicts()
            if _valid_category(row["animal_id"]) in animal_ids
        )
        expected_counts = {
            str(row["animal_id"]): int(row[count_field] or 0)
            for row in animals.select("animal_id", count_field).to_dicts()
        }
        if any(
            expected_counts.get(animal_id, 0) != count
            for animal_id, count in counts.items()
        ):
            raise RuntimeError(f"{filename} counts do not match animal_cohort.")
        for animal_id, expected_count in expected_counts.items():
            if counts.get(animal_id, 0) != expected_count:
                raise RuntimeError(f"{filename} counts do not match animal_cohort.")
        relationship_rows["HAS_BEHAVIORAL_DATA"].extend(
            {"animal_id": animal_id, "name": name, "observation_count": count}
            for animal_id, count in sorted(counts.items())
            if count > 0
        )
        behavior_exclusions[name] = {
            "source_rows": frame.height,
            "valid_observation_rows": sum(counts.values()),
            "orphan_animal_rows": frame.height - sum(counts.values()),
            "animals_with_observations": len(counts),
        }

    _require_columns(anatomy, "regional_anatomy.parquet", ("animal_id", *REGION_FIELDS))
    missing_region_fields = anatomy.select(
        pl.any_horizontal([pl.col(field).is_null() for field in REGION_FIELDS]).sum()
    ).item()
    if missing_region_fields:
        raise RuntimeError(
            f"regional_anatomy.parquet contains {missing_region_fields} rows "
            "without a complete BrainRegion identity."
        )
    valid_animal_mask = [
        _valid_category(value) in animal_ids
        for value in anatomy.get_column("animal_id").to_list()
    ]
    valid_anatomy = anatomy.filter(pl.Series("valid_animal", valid_animal_mask))
    anatomy_exclusions = {
        "source_rows": anatomy.height,
        "orphan_animal_rows": anatomy.height - valid_anatomy.height,
    }
    grouped_anatomy = valid_anatomy.group_by(
        ["animal_id", *REGION_FIELDS], maintain_order=True
    ).agg(pl.len().alias("measurement_count"))
    region_values: dict[str, dict[str, Any]] = {}
    anatomy_relationships: list[dict[str, Any]] = []
    for row in grouped_anatomy.to_dicts():
        identity = [row[field] for field in REGION_FIELDS]
        key = region_key(identity)
        region_values.setdefault(
            key,
            {
                "region_key": key,
                **{field: _json_value(row[field]) for field in REGION_FIELDS},
                **graph_provenance,
            },
        )
        anatomy_relationships.append(
            {
                "animal_id": str(row["animal_id"]),
                "region_key": key,
                "measurement_count": int(row["measurement_count"]),
            }
        )
    node_rows["BrainRegion"] = list(region_values.values())
    relationship_rows["HAS_ANATOMICAL_DATA"] = anatomy_relationships

    for label, rows in node_rows.items():
        if label == "GraphSnapshot":
            continue
        for row in rows:
            row.setdefault("ingestion_source", "qial-db")
    for rows in relationship_rows.values():
        for row in rows:
            row.update(
                {
                    "ingestion_source": "qial-db",
                    "source_snapshot_sha256": source_hash,
                    "graph_ingestion_version": INGESTION_VERSION,
                }
            )

    exclusions = {
        "animal_characteristics": category_exclusions,
        "animal_memberships": membership_exclusions,
        "imaging_relationships": image_exclusions,
        "segmentation_relationships": segmentation_exclusions,
        "behavioral_observations": behavior_exclusions,
        "anatomical_measurements": anatomy_exclusions,
        "cloud_metadata": {
            "source_rows": cloud.height,
            "matched_image_records": len(cloud_ids),
            "unmatched_image_records_remain_unknown": images.height - len(cloud_ids),
        },
    }
    return GraphImportPlan(
        source_snapshot_sha256=source_hash,
        pipeline_transformation_version=TRANSFORMATION_VERSION,
        input_hashes=input_hashes,
        nodes=node_rows,
        relationships=relationship_rows,
        exclusions=exclusions,
    )


def _batches(rows: list[dict[str, Any]], batch_size: int) -> Iterable[list[dict[str, Any]]]:
    for start in range(0, len(rows), batch_size):
        yield rows[start : start + batch_size]


def _upsert_batch(
    transaction: Any, query: str, rows: list[dict[str, Any]]
) -> None:
    transaction.run(query, rows=rows).consume()


def _ensure_constraints(session: Any) -> None:
    for name, label, property_name in NODE_CONSTRAINTS:
        session.run(
            f"CREATE CONSTRAINT {name} IF NOT EXISTS "
            f"FOR (n:{label}) REQUIRE n.{property_name} IS UNIQUE"
        ).consume()


def _retire_stale_managed_relationships(session: Any, source_hash: str) -> None:
    for relationship_type in RELATIONSHIP_UPSERTS:
        session.run(
            f"MATCH ()-[r:{relationship_type}]->() "
            "WHERE r.ingestion_source = 'qial-db' "
            "AND r.source_snapshot_sha256 <> $source_snapshot_sha256 "
            "DELETE r",
            source_snapshot_sha256=source_hash,
        ).consume()


def ingest_graph(
    connection: GraphConnection,
    data_dir: Path = DEFAULT_DATA_DIR,
    batch_size: int = DEFAULT_BATCH_SIZE,
) -> dict[str, Any]:
    if not 1 <= batch_size <= MAX_BATCH_SIZE:
        raise ValueError(f"batch_size must be between 1 and {MAX_BATCH_SIZE}.")
    plan = build_import_plan(data_dir)
    driver = GraphDatabase.driver(
        connection.uri,
        auth=(connection.username, connection.password),
        max_connection_pool_size=4,
        connection_timeout=30,
    )
    try:
        driver.verify_connectivity()
        with driver.session(database=connection.database) as session:
            _ensure_constraints(session)
            for label, rows in plan.nodes.items():
                query = NODE_UPSERTS.get(label)
                if query is None or not rows:
                    continue
                for batch in _batches(rows, batch_size):
                    session.execute_write(
                        _upsert_batch,
                        query,
                        batch,
                    )

            for relationship_type, rows in plan.relationships.items():
                query = RELATIONSHIP_UPSERTS[relationship_type]
                for batch in _batches(rows, batch_size):
                    session.execute_write(
                        _upsert_batch,
                        query,
                        batch,
                    )

            _retire_stale_managed_relationships(
                session, plan.source_snapshot_sha256
            )
            snapshot = {
                "source_name": "qial-db",
                "graph_ingestion_version": INGESTION_VERSION,
                "source_snapshot_sha256": plan.source_snapshot_sha256,
                "pipeline_transformation_version": plan.pipeline_transformation_version,
                "source_extraction_manifest_sha256": _extraction_manifest_hash(
                    Path(data_dir)
                ),
                "input_hashes_json": json.dumps(plan.input_hashes, sort_keys=True),
                "exclusions_json": json.dumps(plan.exclusions, sort_keys=True),
                "source_animal_count": len(plan.nodes["Animal"]),
                "source_imaging_count": len(plan.nodes["Imaging"]),
                "selected_prototype_mri_count": sum(
                    row["selected_prototype_mri"]
                    for row in plan.nodes["Imaging"]
                ),
                "ingested_at": datetime.now(timezone.utc).isoformat(),
                "ingestion_source": "qial-db",
            }
            session.run(
                "MERGE (s:GraphSnapshot {source_name: $source_name}) "
                "SET s += $properties",
                source_name="qial-db",
                properties=snapshot,
            ).consume()

            return _verify_import(session, plan)
    finally:
        driver.close()


def _extraction_manifest_hash(data_dir: Path) -> str | None:
    path = data_dir / "raw" / "extraction_manifest.json"
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None


def _verify_import(session: Any, plan: GraphImportPlan) -> dict[str, Any]:
    node_counts = session.run(
        "MATCH (n) WHERE n.source_snapshot_sha256 = $source_snapshot_sha256 "
        "RETURN labels(n) AS labels, count(n) AS count",
        source_snapshot_sha256=plan.source_snapshot_sha256,
    ).data()
    by_label: dict[str, int] = {}
    for row in node_counts:
        for label in row["labels"]:
            by_label[label] = int(row["count"])

    relationships_by_type = {
        relationship_type: int(
            session.run(
                f"MATCH ()-[r:{relationship_type}]->() "
                "WHERE r.source_snapshot_sha256 = $source_snapshot_sha256 "
                "RETURN count(r) AS count",
                source_snapshot_sha256=plan.source_snapshot_sha256,
            ).single()["count"]
        )
        for relationship_type in RELATIONSHIP_UPSERTS
    }

    expected_nodes = {
        label: len(rows) for label, rows in plan.nodes.items() if rows
    }
    expected_relationships = {
        relationship_type: len(rows)
        for relationship_type, rows in plan.relationships.items()
    }
    mismatched_nodes = {
        label: {"expected": count, "actual": by_label.get(label, 0)}
        for label, count in expected_nodes.items()
        if by_label.get(label, 0) != count
    }
    mismatched_relationships = {
        relationship_type: {
            "expected": count,
            "actual": relationships_by_type.get(relationship_type, 0),
        }
        for relationship_type, count in expected_relationships.items()
        if relationships_by_type.get(relationship_type, 0) != count
    }
    if mismatched_nodes or mismatched_relationships:
        raise RuntimeError(
            "Graph verification failed: "
            f"node mismatches={mismatched_nodes}; "
            f"relationship mismatches={mismatched_relationships}."
        )
    return {
        "ingestion_version": INGESTION_VERSION,
        "source_snapshot_sha256": plan.source_snapshot_sha256,
        "pipeline_transformation_version": plan.pipeline_transformation_version,
        "node_counts": expected_nodes,
        "relationship_counts": expected_relationships,
        "exclusions": plan.exclusions,
    }
