from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from qial_pipeline.config import DEFAULT_DATA_DIR, REPOSITORY_ROOT
from qial_pipeline.schemas import EMPTY_TABLES, TABLE_SPECS


TABLE_PURPOSES = {
    "Animal": "One row per animal with recorded genotype, sex, diet, and lifestyle.",
    "AnimalStudiesJoin": "Recorded animal-to-study membership associations.",
    "Studies": "Study identifiers and study names.",
    "Image": "Imaging acquisition and derivative metadata, including image identifiers, type, label, and animal association.",
    "MWM": "Morris water maze behavioral observations and trial measurements.",
    "NOR": "Novel object recognition trial-level behavioral observations.",
    "NOR Objects": "Per-object measurements associated with NOR observations.",
    "FC": "Fear-conditioning experiment and component-level behavioral measurements.",
    "FC Batch": "Batch metadata for fear conditioning; this table was reported empty.",
    "FC Component": "Recorded fear-conditioning component definitions and timing.",
    "Metadata": "Regional anatomical measurements associated with animals and brain regions.",
    "Metadata Chunks": "Descriptive statistics over deterministic metadata chunks; only a bounded sample was extracted.",
    "Gene": "Gene identifiers available in the recovered dataset.",
    "DEG": "Differential gene-expression statistics by recorded group comparison, not individual animal expression.",
    "RNAseq": "RNA-sequencing records; this table was reported empty.",
}

TABLE_RELATIONSHIPS = {
    "Animal": "Referenced by AnimalStudiesJoin.animal_id, Image.animal_id, and behavioral/anatomical tables.",
    "AnimalStudiesJoin": "Joins Animal.animal_id to Studies.study_id.",
    "Studies": "Joined through AnimalStudiesJoin; Image.study_id is a separate direct imaging-study assignment.",
    "Image": "References Animal.animal_id; image_id is the source identifier used by existing imaging links.",
    "MWM": "References Animal.animal_id; repeated trials are observations, not distinct animals.",
    "NOR": "References Animal.animal_id and is joined to NOR Objects by NOR_id.",
    "NOR Objects": "References NOR.NOR_id; object measurements must not be conflated with animal counts.",
    "FC": "References Animal.animal_id and FC Component.component_id.",
    "FC Batch": "No verified records or columns are available in the extracted snapshot.",
    "FC Component": "Joined to FC.component_id.",
    "Metadata": "References Animal.animal_id; metadata_id identifies a regional measurement.",
    "Metadata Chunks": "References Metadata.metadata_id; extracted records cover only 500 deterministic metadata IDs.",
    "Gene": "Gene identifiers associate with DEG.gene.",
    "DEG": "References Gene.gene; comparisons are group-level and do not identify individual-animal expression.",
    "RNAseq": "No verified records or columns are available in the extracted snapshot.",
}


def _manifest_path() -> Path:
    local_manifest = DEFAULT_DATA_DIR / "raw" / "extraction_manifest.json"
    if local_manifest.is_file():
        return local_manifest
    return (
        REPOSITORY_ROOT
        / "frontend"
        / "public"
        / "data"
        / "analysis"
        / "analysis_manifest.json"
    )


@lru_cache(maxsize=1)
def table_catalog() -> tuple[dict[str, Any], ...]:
    path = _manifest_path()
    if not path.is_file():
        raise RuntimeError(f"Required extraction manifest is missing: {path.name}.")
    manifest = json.loads(path.read_text(encoding="utf-8"))
    table_counts = manifest.get("source_tables", {})
    not_queried = manifest.get("not_queried", {})
    entries: list[dict[str, Any]] = []
    for spec in TABLE_SPECS:
        extracted = table_counts.get(spec.table, {})
        limitation = not_queried.get(spec.table) or EMPTY_TABLES.get(spec.table)
        if spec.table == "Metadata Chunks":
            sample = manifest.get("metadata_chunks_sample", {})
            limitation = (
                f"Bounded sample: {sample.get('sampled_chunk_rows', 0)} chunk rows "
                f"from {sample.get('sampled_metadata_ids', 0)} of "
                f"{sample.get('eligible_metadata_ids', 0)} eligible metadata IDs."
            )
        entries.append(
            {
                "table": spec.table,
                "columns": list(spec.columns),
                "purpose": TABLE_PURPOSES[spec.table],
                "relationships": TABLE_RELATIONSHIPS[spec.table],
                "snapshot_rows": int(extracted.get("rows_extracted", 0)),
                "available": spec.table not in not_queried,
                "known_limitation": limitation,
            }
        )
    for table, limitation in EMPTY_TABLES.items():
        if table not in {entry["table"] for entry in entries}:
            entries.append(
                {
                    "table": table,
                    "columns": [],
                    "purpose": TABLE_PURPOSES[table],
                    "relationships": TABLE_RELATIONSHIPS[table],
                    "snapshot_rows": 0,
                    "available": table not in not_queried,
                    "known_limitation": limitation,
                }
            )
    return tuple(entries)


def table_spec_map() -> dict[str, Any]:
    return {spec.table: spec for spec in TABLE_SPECS}


def artifact_path(name: str) -> Path:
    allowed = {
        "analysis_summary": REPOSITORY_ROOT
        / "frontend"
        / "public"
        / "data"
        / "analysis"
        / "analysis_summary.json",
        "query_workbench": REPOSITORY_ROOT
        / "frontend"
        / "public"
        / "data"
        / "analysis"
        / "query_workbench.json",
        "pca_results": REPOSITORY_ROOT
        / "frontend"
        / "public"
        / "data"
        / "analysis"
        / "pca_results.json",
        "graph_data": REPOSITORY_ROOT
        / "frontend"
        / "public"
        / "data"
        / "analysis"
        / "graph_data.json",
        "pipeline_manifest": _pipeline_manifest_path(),
    }
    if name not in allowed:
        raise ValueError(f"Artifact '{name}' is not an allowed research artifact.")
    path = allowed[name]
    if not path.is_file():
        raise RuntimeError(f"Research artifact '{name}' is unavailable.")
    return path


def _pipeline_manifest_path() -> Path:
    local_manifest = DEFAULT_DATA_DIR / "processed" / "pipeline_manifest.json"
    if local_manifest.is_file():
        return local_manifest
    return (
        REPOSITORY_ROOT
        / "frontend"
        / "public"
        / "data"
        / "analysis"
        / "analysis_manifest.json"
    )
