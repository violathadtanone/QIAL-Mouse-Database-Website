from __future__ import annotations

import json
from pathlib import Path

import polars as pl

from qial_pipeline import TRANSFORMATION_VERSION
from qial_pipeline.graph_ingest import build_import_plan


def _write_parquet(
    root: Path,
    relative: str,
    rows: list[dict],
    schema: dict[str, pl.DataType] | None = None,
) -> None:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    pl.DataFrame(rows, schema=schema).write_parquet(path)


def _fixture_data_dir(root: Path) -> None:
    animal_id = "M1"
    study_id = "S1"
    image_id = "I1"
    segmentation_id = "I2"
    _write_parquet(
        root,
        "processed/animal_cohort.parquet",
        [{
            "animal_id": animal_id,
            "genotype": "APOE44HN",
            "genotype_clean": "APOE44HN",
            "genotype_display": "APOE44HN",
            "sex": "female",
            "sex_clean": "female",
            "sex_display": "female",
            "diet": "Control",
            "diet_clean": "Control",
            "diet_display": "Control",
            "lifestyle": "Sedentary",
            "lifestyle_clean": "Sedentary",
            "lifestyle_display": "Sedentary",
            "recorded_study_memberships": ["Cohort"],
            "image_record_count": 2,
            "mri_acquisition_record_count": 1,
            "derived_segmentation_record_count": 1,
            "selected_prototype_mri_count": 1,
            "mwm_observation_count": 1,
            "nor_observation_count": 0,
            "fear_conditioning_observation_count": 0,
            "anatomical_measurement_count": 1,
        }],
    )
    _write_parquet(
        root,
        "processed/animal_study_memberships.parquet",
        [
            {"animal_id": animal_id, "study_id": study_id, "study_name": "Cohort"},
            {"animal_id": "MISSING", "study_id": study_id, "study_name": "Cohort"},
        ],
    )
    image_fields = {
        "animal_id": animal_id,
        "image_type": "MRI",
        "vivo_status": "In Vivo",
        "file_type": "nii.gz",
        "study_id": study_id,
        "precomputed": True,
    }
    _write_parquet(
        root,
        "processed/image_records.parquet",
        [
            {
                **image_fields,
                "image_id": image_id,
                "img_source": "mouse_t1",
                "label": "T1",
                "label_image": segmentation_id,
            },
            {
                **image_fields,
                "image_id": segmentation_id,
                "img_source": "mouse_labels",
                "label": "Labels",
                "label_image": None,
            },
        ],
    )
    _write_parquet(
        root,
        "processed/prototype_image_records.parquet",
        [{"image_id": image_id, "image_type": "MRI"}],
    )
    _write_parquet(
        root,
        "processed/behavior_mwm.parquet",
        [{"animal_id": animal_id, "MWM_id": "MWM1"}],
    )
    _write_parquet(
        root,
        "processed/behavior_nor.parquet",
        [],
        schema={"animal_id": pl.String, "NOR_id": pl.String},
    )
    _write_parquet(
        root,
        "processed/behavior_fc.parquet",
        [],
        schema={"animal_id": pl.String, "FC_id": pl.String},
    )
    _write_parquet(
        root,
        "processed/regional_anatomy.parquet",
        [{
            "animal_id": animal_id,
            "metadata_id": "R1",
            "type": "Ex Vivo",
            "roi": 1,
            "mouse_region": "Brain Region",
            "abbreviation": "BR",
            "hemisphere": "LEFT",
        }],
    )
    _write_parquet(
        root,
        "raw/studies.parquet",
        [{"study_id": study_id, "study_name": "Cohort"}],
    )
    _write_parquet(
        root,
        "imaging/prototype_cloud_metadata.parquet",
        [{
            "image_id": image_id,
            "img_source": "mouse_t1",
            "original_object_status": "available",
            "original_size_bytes": 100,
            "original_content_type": "application/gzip",
            "precomputed_available": True,
            "precomputed_info_status": "available",
            "normalization_status": "available",
            "volume_type": "image",
            "data_type": "float32",
            "num_channels": 1,
            "dimensions_voxels": "[2,2,2]",
            "voxel_spacing_um": "[1,1,1]",
        }],
    )
    (root / "imaging" / "metadata_manifest.json").write_text(
        json.dumps({
            "transformation_version": TRANSFORMATION_VERSION,
            "metadata_rows_checked": 1,
        }),
        encoding="utf-8",
    )
    processed_datasets = {
        "animal_cohort": 1,
        "animal_study_memberships": 2,
        "image_records": 2,
        "prototype_image_records": 1,
        "behavior_mwm": 1,
        "behavior_nor": 0,
        "behavior_fc": 0,
        "regional_anatomy": 1,
    }
    (root / "processed" / "pipeline_manifest.json").write_text(
        json.dumps({
            "transformation_version": TRANSFORMATION_VERSION,
            "source_row_counts": {"Studies": 1},
            "processed_datasets": processed_datasets,
        }),
        encoding="utf-8",
    )


def test_import_plan_preserves_ids_and_validates_relationships(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    _fixture_data_dir(data_dir)

    plan = build_import_plan(data_dir)

    assert len(plan.nodes["Animal"]) == 1
    assert len(plan.nodes["Imaging"]) == 2
    selected = next(row for row in plan.nodes["Imaging"] if row["image_id"] == "I1")
    assert selected["selected_prototype_mri"] is True
    assert selected["cloud_metadata_checked"] is True
    uninspected = next(row for row in plan.nodes["Imaging"] if row["image_id"] == "I2")
    assert uninspected["cloud_metadata_checked"] is False
    assert uninspected.get("cloud_precomputed_available") is None

    assert len(plan.relationships["MEMBER_OF"]) == 1
    assert len(plan.relationships["HAS_IMAGING"]) == 2
    assert plan.relationships["HAS_SEGMENTATION"] == [
        {
            "image_id": "I1",
            "segmentation_image_id": "I2",
            "ingestion_source": "qial-db",
            "source_snapshot_sha256": plan.source_snapshot_sha256,
            "graph_ingestion_version": "1.0.0",
        }
    ]
    assert len(plan.relationships["HAS_BEHAVIORAL_DATA"]) == 1
    assert len(plan.relationships["HAS_ANATOMICAL_DATA"]) == 1
    assert plan.exclusions["animal_memberships"] == {
        "source_rows": 2,
        "valid_relationships": 1,
        "orphan_animal": 1,
        "orphan_study": 0,
        "study_name_mismatch": 0,
        "duplicate_membership": 0,
    }
