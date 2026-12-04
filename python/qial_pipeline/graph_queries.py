"""Bounded, parameterized Neo4j queries for QIAL-DB research discovery."""

from __future__ import annotations

from typing import Any, Sequence
from urllib.parse import quote


MAX_DISCOVERY_RESULTS = 100

_DISCOVERY_FILTERS = """
MATCH (snapshot:GraphSnapshot {source_name: 'qial-db'})
MATCH (a:Animal)
WHERE a.source_snapshot_sha256 = snapshot.source_snapshot_sha256
  AND ($animal_id IS NULL OR a.animal_id = $animal_id)
  AND ($genotype IS NULL OR a.genotype_clean = $genotype)
  AND ($genotype_categories IS NULL OR a.genotype_clean IN $genotype_categories)
  AND ($sex IS NULL OR a.sex_clean = $sex)
  AND ($diet IS NULL OR a.diet_clean = $diet)
  AND ($lifestyle IS NULL OR a.lifestyle_clean = $lifestyle)
  AND (NOT $selected_mri_only OR EXISTS {
    MATCH (a)-[:HAS_IMAGING]->(:Imaging {selected_prototype_mri: true})
  })
  AND (NOT $require_mwm OR EXISTS {
    MATCH (a)-[:HAS_BEHAVIORAL_DATA]->(:BehavioralTest {name: 'Morris water maze'})
  })
  AND (NOT $require_nor OR EXISTS {
    MATCH (a)-[:HAS_BEHAVIORAL_DATA]->(:BehavioralTest {name: 'Novel object recognition'})
  })
  AND (NOT $require_fear_conditioning OR EXISTS {
    MATCH (a)-[:HAS_BEHAVIORAL_DATA]->(:BehavioralTest {name: 'Fear conditioning'})
  })
  AND (NOT $require_behavioral_data OR EXISTS {
    MATCH (a)-[:HAS_BEHAVIORAL_DATA]->(:BehavioralTest)
  })
  AND (NOT $require_anatomical_data OR EXISTS {
    MATCH (a)-[:HAS_ANATOMICAL_DATA]->(:BrainRegion)
  })
"""

COUNT_DISCOVERY_ANIMALS = _DISCOVERY_FILTERS + """
RETURN count(DISTINCT a) AS count
"""

DISCOVER_ANIMALS = _DISCOVERY_FILTERS + """
WITH a, EXISTS {
  MATCH (a)-[:HAS_IMAGING]->(:Imaging {
    selected_prototype_mri: true,
    precomputed_recorded: true,
    cloud_metadata_checked: true,
    cloud_precomputed_available: true
  })
} AS has_usable_selected_mri
ORDER BY CASE
  WHEN $animal_id IS NULL AND NOT $selected_mri_only
       AND has_usable_selected_mri THEN 0
  ELSE 1
END, a.animal_id
LIMIT $limit
CALL (a) {
  OPTIONAL MATCH (a)-[:MEMBER_OF]->(study:Study)
  RETURN collect(study { .study_id, .study_name }) AS studies
}
CALL (a) {
  OPTIONAL MATCH (a)-[behavior:HAS_BEHAVIORAL_DATA]->(test:BehavioralTest)
  RETURN collect(test {
    .name,
    observation_count: behavior.observation_count
  }) AS behavioral_data
}
CALL (a) {
  OPTIONAL MATCH (a)-[anatomy:HAS_ANATOMICAL_DATA]->(region:BrainRegion)
  RETURN count(region) > 0 AS has_anatomical_data,
         coalesce(sum(anatomy.measurement_count), 0) AS anatomical_measurement_count
}
CALL (a) {
  WITH a
  OPTIONAL MATCH (a)-[:HAS_IMAGING]->(image:Imaging {selected_prototype_mri: true})
  OPTIONAL MATCH (image)-[:HAS_TYPE]->(subtype:ImagingType)
  OPTIONAL MATCH (image)-[:HAS_SEGMENTATION]->(segmentation:Imaging)
  RETURN collect(image {
    .image_id,
    .animal_id,
    .img_source,
    .image_type,
    .label,
    .vivo_status,
    .file_extension,
    .precomputed_recorded,
    .cloud_metadata_checked,
    .original_object_status,
    .cloud_precomputed_available,
    .label_image,
    subtype: subtype.name,
    segmentation_image_id: segmentation.image_id
  }) AS selected_mri
}
RETURN properties(a) AS animal,
       [item IN studies WHERE item IS NOT NULL] AS studies,
       [item IN behavioral_data WHERE item IS NOT NULL] AS behavioral_data,
       has_anatomical_data,
       anatomical_measurement_count,
       [item IN selected_mri WHERE item IS NOT NULL] AS selected_mri
ORDER BY animal.animal_id
"""

STUDY_MEMBERSHIPS = """
MATCH (snapshot:GraphSnapshot {source_name: 'qial-db'})
MATCH (a:Animal {animal_id: $animal_id})
WHERE a.source_snapshot_sha256 = snapshot.source_snapshot_sha256
OPTIONAL MATCH (a)-[:MEMBER_OF]->(study:Study)
RETURN [item IN collect(study { .study_id, .study_name })
        WHERE item IS NOT NULL] AS studies
"""

IMAGING_AND_SEGMENTATIONS = """
MATCH (snapshot:GraphSnapshot {source_name: 'qial-db'})
MATCH (a:Animal {animal_id: $animal_id})
WHERE a.source_snapshot_sha256 = snapshot.source_snapshot_sha256
OPTIONAL MATCH (a)-[:HAS_IMAGING]->(image:Imaging)
OPTIONAL MATCH (image)-[:HAS_TYPE]->(subtype:ImagingType)
OPTIONAL MATCH (image)-[:HAS_SEGMENTATION]->(segmentation:Imaging)
RETURN [item IN collect(DISTINCT CASE WHEN image IS NULL THEN NULL ELSE
  image {
    .image_id,
    .animal_id,
    .img_source,
    .image_type,
    .label,
    .vivo_status,
    .file_extension,
    .precomputed_recorded,
    .selected_prototype_mri,
    .cloud_metadata_checked,
    .original_object_status,
    .cloud_precomputed_available,
    .label_image,
    subtype: subtype.name,
    segmentation_image_id: segmentation.image_id
  }
END) WHERE item IS NOT NULL] AS imaging
"""

SIMILAR_ANIMALS = """
MATCH (snapshot:GraphSnapshot {source_name: 'qial-db'})
MATCH (anchor:Animal {animal_id: $animal_id})
WHERE anchor.source_snapshot_sha256 = snapshot.source_snapshot_sha256
MATCH (candidate:Animal)
WHERE candidate.source_snapshot_sha256 = snapshot.source_snapshot_sha256
  AND candidate.animal_id <> anchor.animal_id
WITH anchor, candidate,
     CASE WHEN anchor.genotype_clean IS NOT NULL
       AND candidate.genotype_clean = anchor.genotype_clean THEN 1 ELSE 0 END
     + CASE WHEN anchor.sex_clean IS NOT NULL
       AND candidate.sex_clean = anchor.sex_clean THEN 1 ELSE 0 END
     + CASE WHEN anchor.diet_clean IS NOT NULL
       AND candidate.diet_clean = anchor.diet_clean THEN 1 ELSE 0 END
     + CASE WHEN anchor.lifestyle_clean IS NOT NULL
       AND candidate.lifestyle_clean = anchor.lifestyle_clean THEN 1 ELSE 0 END
     AS shared_characteristics
WHERE shared_characteristics > 0
RETURN properties(candidate) AS animal, shared_characteristics
ORDER BY shared_characteristics DESC, animal.animal_id
LIMIT $limit
"""


def _bounded_limit(limit: int) -> int:
    if not isinstance(limit, int) or isinstance(limit, bool):
        raise TypeError("limit must be an integer.")
    if not 1 <= limit <= MAX_DISCOVERY_RESULTS:
        raise ValueError(f"limit must be between 1 and {MAX_DISCOVERY_RESULTS}.")
    return limit


def _discovery_parameters(
    *,
    animal_id: str | None = None,
    genotype: str | None = None,
    genotype_categories: Sequence[str] | None = None,
    sex: str | None = None,
    diet: str | None = None,
    lifestyle: str | None = None,
    selected_mri_only: bool = False,
    require_mwm: bool = False,
    require_nor: bool = False,
    require_fear_conditioning: bool = False,
    require_behavioral_data: bool = False,
    require_anatomical_data: bool = False,
) -> dict[str, Any]:
    if genotype is not None and genotype_categories is not None:
        raise ValueError(
            "Choose exact genotype or explicit genotype_categories, not both."
        )
    categories = (
        list(
            dict.fromkeys(
                category.strip()
                for category in genotype_categories
                if category.strip()
            )
        )
        if genotype_categories is not None
        else None
    )
    if categories == []:
        raise ValueError("genotype_categories must contain at least one category.")
    return {
        "animal_id": animal_id,
        "genotype": genotype,
        "genotype_categories": categories,
        "sex": sex,
        "diet": diet,
        "lifestyle": lifestyle,
        "selected_mri_only": bool(selected_mri_only),
        "require_mwm": bool(require_mwm),
        "require_nor": bool(require_nor),
        "require_fear_conditioning": bool(require_fear_conditioning),
        "require_behavioral_data": bool(require_behavioral_data),
        "require_anatomical_data": bool(require_anatomical_data),
    }


def count_animals(
    session: Any,
    *,
    animal_id: str | None = None,
    genotype: str | None = None,
    genotype_categories: Sequence[str] | None = None,
    sex: str | None = None,
    diet: str | None = None,
    lifestyle: str | None = None,
    selected_mri_only: bool = False,
    require_mwm: bool = False,
    require_nor: bool = False,
    require_fear_conditioning: bool = False,
    require_behavioral_data: bool = False,
    require_anatomical_data: bool = False,
) -> int:
    """Count matching graph records using the exact discovery predicates."""
    parameters = _discovery_parameters(
        animal_id=animal_id,
        genotype=genotype,
        genotype_categories=genotype_categories,
        sex=sex,
        diet=diet,
        lifestyle=lifestyle,
        selected_mri_only=selected_mri_only,
        require_mwm=require_mwm,
        require_nor=require_nor,
        require_fear_conditioning=require_fear_conditioning,
        require_behavioral_data=require_behavioral_data,
        require_anatomical_data=require_anatomical_data,
    )
    record = session.run(COUNT_DISCOVERY_ANIMALS, **parameters).single()
    if record is None or not isinstance(record.get("count"), int):
        raise RuntimeError("Neo4j did not return an animal match count.")
    return record["count"]


def discover_animals(
    session: Any,
    *,
    animal_id: str | None = None,
    genotype: str | None = None,
    genotype_categories: Sequence[str] | None = None,
    sex: str | None = None,
    diet: str | None = None,
    lifestyle: str | None = None,
    selected_mri_only: bool = False,
    require_mwm: bool = False,
    require_nor: bool = False,
    require_fear_conditioning: bool = False,
    require_behavioral_data: bool = False,
    require_anatomical_data: bool = False,
    limit: int = 20,
) -> list[dict[str, Any]]:
    """Find animals with exact recorded filters; broad genotype sets are explicit."""
    parameters = _discovery_parameters(
        animal_id=animal_id,
        genotype=genotype,
        genotype_categories=genotype_categories,
        sex=sex,
        diet=diet,
        lifestyle=lifestyle,
        selected_mri_only=selected_mri_only,
        require_mwm=require_mwm,
        require_nor=require_nor,
        require_fear_conditioning=require_fear_conditioning,
        require_behavioral_data=require_behavioral_data,
        require_anatomical_data=require_anatomical_data,
    )
    parameters["limit"] = _bounded_limit(limit)
    return [dict(record) for record in session.run(DISCOVER_ANIMALS, **parameters)]


def find_animal(session: Any, animal_id: str) -> dict[str, Any] | None:
    results = discover_animals(session, animal_id=animal_id, limit=1)
    return results[0] if results else None


def animals_with_behavior_and_anatomy(
    session: Any, *, limit: int = 20
) -> list[dict[str, Any]]:
    return discover_animals(
        session,
        require_behavioral_data=True,
        require_anatomical_data=True,
        limit=limit,
    )


def animal_study_memberships(session: Any, animal_id: str) -> list[dict[str, Any]]:
    result = session.run(STUDY_MEMBERSHIPS, animal_id=animal_id).single()
    return list(result["studies"]) if result else []


def animal_imaging_relationships(
    session: Any, animal_id: str
) -> list[dict[str, Any]]:
    result = session.run(
        IMAGING_AND_SEGMENTATIONS, animal_id=animal_id
    ).single()
    return list(result["imaging"]) if result else []


def similar_animals(
    session: Any, animal_id: str, *, limit: int = 10
) -> list[dict[str, Any]]:
    return [
        dict(record)
        for record in session.run(
            SIMILAR_ANIMALS,
            animal_id=animal_id,
            limit=_bounded_limit(limit),
        )
    ]


def animal_record_route(animal_id: str) -> str:
    return f"#/animals/{quote(animal_id, safe='')}"


def imaging_record_route(image_id: str) -> str:
    return f"#/imaging/{quote(image_id, safe='')}"
