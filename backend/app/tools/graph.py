from __future__ import annotations

from typing import Any

from neo4j import GraphDatabase, READ_ACCESS
from neo4j.exceptions import Neo4jError

from backend.app.schemas import AnimalCard, ImageRecord
from backend.app.tools.artifacts import _read_artifact
from backend.app.tools.relational import RelationalRepository, ResearchSourceUnavailable
from qial_pipeline.graph_ingest import load_graph_connection
from qial_pipeline.graph_queries import count_animals, discover_animals, similar_animals


_GRAPH_TIMEOUT_SECONDS = 8.0
_GRAPH_FILTERS = {
    "animal_id",
    "genotype",
    "genotype_categories",
    "sex",
    "diet",
    "lifestyle",
    "selected_mri_only",
    "require_mwm",
    "require_nor",
    "require_fear_conditioning",
    "require_behavioral_data",
    "require_anatomical_data",
}


def _snapshot_rows() -> dict[str, dict[str, Any]]:
    data = _read_artifact("graph_data")
    return {
        row["animal_id"]: row
        for row in data.get("rows", [])
        if isinstance(row, dict) and isinstance(row.get("animal_id"), str)
    }


def _image_record(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "image_id": str(row.get("image_id") or ""),
        "animal_id": row.get("animal_id"),
        "img_source": str(row.get("img_source") or "Source not recorded"),
        "thumbnail_l": row.get("thumbnail_l"),
        "thumbnail_f": row.get("thumbnail_f"),
        "thumbnail_r": row.get("thumbnail_r"),
        "image_type": str(row.get("image_type") or "Unknown"),
        "label": str(row.get("label") or "Unknown"),
        "vivo_status": str(row.get("vivo_status") or "Not recorded"),
        "file_type": str(row.get("file_type") or ""),
        "label_image": row.get("label_image"),
        "precomputed": bool(row.get("precomputed")),
        "study_id": row.get("study_id"),
    }


def _measurement_counts(
    graph_record: dict[str, Any], artifact_row: dict[str, Any] | None
) -> dict[str, int]:
    counts = {
        "mwm_observations": 0,
        "nor_observations": 0,
        "fear_conditioning_observations": 0,
        "anatomical_measurements": int(
            graph_record.get("anatomical_measurement_count") or 0
        ),
    }
    if artifact_row:
        counts.update(
            {
                "mwm_observations": int(artifact_row.get("mwm_observation_count") or 0),
                "nor_observations": int(artifact_row.get("nor_observation_count") or 0),
                "fear_conditioning_observations": int(
                    artifact_row.get("fear_conditioning_observation_count") or 0
                ),
                "anatomical_measurements": int(
                    artifact_row.get("anatomical_measurement_count") or 0
                ),
            }
        )
    else:
        names = {
            "Morris water maze": "mwm_observations",
            "Novel object recognition": "nor_observations",
            "Fear conditioning": "fear_conditioning_observations",
        }
        for item in graph_record.get("behavioral_data") or []:
            if item and item.get("name") in names:
                counts[names[item["name"]]] = int(item.get("observation_count") or 0)
    return counts


def _card(
    graph_record: dict[str, Any],
    artifact_row: dict[str, Any] | None,
    image_rows: dict[str, dict[str, Any]],
) -> AnimalCard:
    animal = graph_record.get("animal") or {}
    selected_records = [
        item
        for item in graph_record.get("selected_mri") or []
        if item and item.get("image_id")
    ]
    image_ids = list(dict.fromkeys(
        str(image_id)
        for item in selected_records
        for image_id in (item.get("image_id"), item.get("segmentation_image_id"))
        if image_id
    ))
    related = [
        ImageRecord.model_validate(_image_record(image_rows[image_id]))
        for image_id in image_ids
        if image_id in image_rows
    ]
    selected_ids = {str(item["image_id"]) for item in selected_records}
    selected_images = [image for image in related if image.image_id in selected_ids]
    usable_image_ids = {
        str(item["image_id"])
        for item in selected_records
        if item.get("precomputed_recorded") is True
        and item.get("cloud_metadata_checked") is True
        and item.get("cloud_precomputed_available") is True
    }
    if any(image.image_id in usable_image_ids and image.precomputed for image in selected_images):
        mri_status = "interactive_available"
    elif selected_records or (
        artifact_row
        and int(artifact_row.get("mri_acquisition_record_count") or 0) > 0
    ):
        mri_status = "viewer_unavailable"
    else:
        mri_status = "not_recorded"
    return AnimalCard(
        animal_id=str(animal.get("animal_id") or ""),
        genotype=animal.get("genotype_clean") or animal.get("genotype"),
        sex=animal.get("sex_clean") or animal.get("sex"),
        diet=animal.get("diet_clean") or animal.get("diet"),
        lifestyle=animal.get("lifestyle_clean") or animal.get("lifestyle"),
        studies=graph_record.get("studies") or [],
        measurement_counts=_measurement_counts(graph_record, artifact_row),
        mri_status=mri_status,
        selected_mri=selected_images,
        related_images=related,
        source_id=f"Animal/{animal.get('animal_id')}",
    )


def discover_research_animals(
    filters: dict[str, Any],
    limit: int,
    relational: RelationalRepository | None = None,
) -> dict[str, Any]:
    unknown = set(filters) - _GRAPH_FILTERS
    if unknown:
        raise ValueError(f"Unsupported animal filters: {', '.join(sorted(unknown))}.")
    connection = load_graph_connection()
    driver = GraphDatabase.driver(
        connection.uri,
        auth=(connection.username, connection.password),
        connection_timeout=_GRAPH_TIMEOUT_SECONDS,
        max_connection_pool_size=4,
    )
    try:
        with driver.session(
            database=connection.database, default_access_mode=READ_ACCESS
        ) as session:
            with session.begin_transaction(
                timeout=_GRAPH_TIMEOUT_SECONDS
            ) as transaction:
                total_count = count_animals(transaction, **filters)
                records = discover_animals(
                    transaction,
                    **filters,
                    limit=limit,
                )
    except Neo4jError as error:
        raise ResearchSourceUnavailable(
            "The read-only Neo4j research graph request failed."
        ) from error
    finally:
        driver.close()

    warnings: list[str] = []
    try:
        snapshot_rows = _snapshot_rows()
        if total_count <= limit and total_count != len(records):
            warnings.append(
                "The Neo4j match count disagreed with the bounded result size."
            )
    except (OSError, RuntimeError, ValueError, KeyError):
        snapshot_rows = {}
        warnings.append(
            "The published animal summary was unavailable; measurement counts may be incomplete."
        )

    image_rows: dict[str, dict[str, Any]] = {}
    image_lookup_failed = False
    image_ids = {
        str(image_id)
        for record in records
        for item in record.get("selected_mri") or []
        if item
        for image_id in (item.get("image_id"), item.get("segmentation_image_id"))
        if image_id
    }
    if image_ids:
        repository = relational
        owns_repository = repository is None
        try:
            repository = repository or RelationalRepository()
            image_rows = {
                str(row["image_id"]): row
                for row in repository.image_records(sorted(image_ids))
                if row.get("image_id")
            }
        except ResearchSourceUnavailable:
            image_lookup_failed = True
            warnings.append(
                "Selected MRI records were found in Neo4j, but preview metadata could not be loaded from Supabase."
            )
        finally:
            if owns_repository and repository is not None:
                repository.close()
        if not image_lookup_failed and image_ids - image_rows.keys():
            warnings.append(
                "Some selected MRI image metadata was unavailable under the current Supabase read policy."
            )

    cards = [
        _card(
            record,
            snapshot_rows.get(str((record.get("animal") or {}).get("animal_id"))),
            image_rows,
        )
        for record in records
    ]
    return {
        "animals": [card.model_dump(mode="json") for card in cards],
        "returned_count": len(cards),
        "total_count": total_count,
        "count_source": "Neo4j read-only animal graph",
        "active_filters": filters,
        "warnings": warnings,
        "source": {
            "kind": "neo4j",
            "source_id": "QIAL-DB animal graph",
            "label": "Neo4j recorded animal, study, behavior, anatomy, and selected MRI associations",
        },
        "count_reference": None,
    }


def count_research_animals(filters: dict[str, Any]) -> dict[str, Any]:
    unknown = set(filters) - _GRAPH_FILTERS
    if unknown:
        raise ValueError(f"Unsupported animal filters: {', '.join(sorted(unknown))}.")
    connection = load_graph_connection()
    driver = GraphDatabase.driver(
        connection.uri,
        auth=(connection.username, connection.password),
        connection_timeout=_GRAPH_TIMEOUT_SECONDS,
        max_connection_pool_size=4,
    )
    try:
        with driver.session(
            database=connection.database, default_access_mode=READ_ACCESS
        ) as session:
            with session.begin_transaction(
                timeout=_GRAPH_TIMEOUT_SECONDS
            ) as transaction:
                total_count = count_animals(transaction, **filters)
    except Neo4jError as error:
        raise ResearchSourceUnavailable(
            "The read-only Neo4j research graph count failed."
        ) from error
    finally:
        driver.close()
    return {
        "count": total_count,
        "filters": filters,
        "source": "Neo4j read-only animal graph",
    }


def find_similar_research_animals(animal_id: str, limit: int = 5) -> dict[str, Any]:
    connection = load_graph_connection()
    driver = GraphDatabase.driver(
        connection.uri,
        auth=(connection.username, connection.password),
        connection_timeout=_GRAPH_TIMEOUT_SECONDS,
        max_connection_pool_size=4,
    )
    try:
        with driver.session(
            database=connection.database, default_access_mode=READ_ACCESS
        ) as session:
            with session.begin_transaction(
                timeout=_GRAPH_TIMEOUT_SECONDS
            ) as transaction:
                records = similar_animals(
                    transaction, animal_id, limit=limit
                )
    except Neo4jError as error:
        raise ResearchSourceUnavailable(
            "The read-only Neo4j similarity search failed."
        ) from error
    finally:
        driver.close()

    snapshot_rows = _snapshot_rows()
    cards = []
    for record in records:
        animal = record.get("animal") or {}
        animal_id_value = str(animal.get("animal_id") or "")
        artifact_row = snapshot_rows.get(animal_id_value)
        cards.append(
            {
                "animal_id": animal_id_value,
                "genotype": animal.get("genotype_clean") or animal.get("genotype"),
                "sex": animal.get("sex_clean") or animal.get("sex"),
                "diet": animal.get("diet_clean") or animal.get("diet"),
                "lifestyle": animal.get("lifestyle_clean") or animal.get("lifestyle"),
                "shared_characteristics": int(record.get("shared_characteristics") or 0),
                "source_id": f"Animal/{animal_id_value}",
            }
        )
        if artifact_row:
            cards[-1]["selected_mri_count"] = int(
                artifact_row.get("selected_prototype_mri_count") or 0
            )
    return {
        "animals": cards[:limit],
        "count": len(cards[:limit]),
        "source": {
            "kind": "neo4j",
            "source_id": f"Animal/{animal_id}",
            "label": "Neo4j animals sharing recorded characteristics",
        },
    }
