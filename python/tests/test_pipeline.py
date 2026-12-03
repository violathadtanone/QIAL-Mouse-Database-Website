import httpx
import polars as pl
import pytest

from qial_pipeline.extract import fetch_table
from qial_pipeline.inspect_imaging import _voxel_statistics
from qial_pipeline.ml import run_anatomical_pca
from qial_pipeline.schemas import TableSpec
from qial_pipeline.transform import (
    _animal_products,
    _duplicate_rows,
    _orphan_count,
)


def test_fetch_table_pages_in_order_and_checks_limit() -> None:
    requested_ranges: list[str] = []
    records = [{"animal_id": "M1"}, {"animal_id": "M2"}]

    def handler(request: httpx.Request) -> httpx.Response:
        requested_ranges.append(request.headers["range"])
        start, end = (int(value) for value in request.headers["range"].split("-"))
        return httpx.Response(200, json=records[start : end + 1])

    spec = TableSpec("Animal", ("animal_id",), ("animal_id",))
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        result = fetch_table(client, "https://example.supabase.co", spec, 2, 1)

    assert result == records
    assert requested_ranges == ["0-0", "1-1", "2-2"]


def test_fetch_table_stops_when_server_exceeds_cap() -> None:
    records = [{"animal_id": f"M{number}"} for number in range(3)]

    def handler(request: httpx.Request) -> httpx.Response:
        start, end = (int(value) for value in request.headers["range"].split("-"))
        return httpx.Response(200, json=records[start : end + 1])

    spec = TableSpec("Animal", ("animal_id",), ("animal_id",))
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(RuntimeError, match="safety limit"):
            fetch_table(client, "https://example.supabase.co", spec, 2, 1)


def test_orphan_and_duplicate_checks_ignore_missing_relationship_keys() -> None:
    parent = pl.DataFrame({"animal_id": ["M1", "M2"]})
    child = pl.DataFrame({"animal_id": ["M1", "M3", None]})
    assert _orphan_count(child, "animal_id", parent, "animal_id") == 1

    references = pl.DataFrame(
        {"animal_id": ["M1", "M1", None], "study_id": ["S1", "S1", "S1"]}
    )
    assert _duplicate_rows(references, ("animal_id", "study_id")) == 1


def test_voxel_statistics_separate_finite_zero_and_nonzero_values() -> None:
    result = _voxel_statistics(
        pl.Series("voxels", [0.0, 2.5, float("nan"), float("inf")]).to_numpy()
    )
    assert result == {
        "finite_voxel_count": 2,
        "non_finite_voxel_count": 2,
        "zero_voxel_count": 1,
        "finite_nonzero_voxel_count": 1,
        "intensity_min": 0.0,
        "intensity_max": 2.5,
    }


def test_animal_graph_features_keep_memberships_separate_from_image_studies() -> None:
    animals = pl.DataFrame(
        {
            "animal_id": ["M1", "M2"],
            "genotype": ["APOE", "WT"],
            "sex": ["F", "M"],
            "diet": ["standard", "standard"],
            "lifestyle": ["control", "control"],
            "genotype_clean": ["APOE", "WT"],
            "genotype_display": ["APOE", "WT"],
            "sex_clean": ["F", "M"],
            "sex_display": ["F", "M"],
            "diet_clean": ["standard", "standard"],
            "diet_display": ["standard", "standard"],
            "lifestyle_clean": ["control", "control"],
            "lifestyle_display": ["control", "control"],
        }
    )
    memberships = pl.DataFrame({"animal_id": ["M1"], "study_id": ["S1"]})
    studies = pl.DataFrame(
        {"study_id": ["S1", "S2"], "study_name": ["Membership cohort", "Image cohort"]}
    )
    images = pl.DataFrame(
        {
            "image_id": ["I1"],
            "animal_id": ["M1"],
            "img_source": ["N58361_fa"],
            "image_type": ["MRI"],
            "label": ["FA"],
            "vivo_status": ["in vivo"],
            "file_type": ["nii.gz"],
            "study_id": ["S2"],
            "label_image": [None],
            "precomputed": [True],
        }
    )
    empty_observations = pl.DataFrame(
        schema={"animal_id": pl.String, "record_id": pl.String}
    )
    tables = {
        "Animal": animals,
        "AnimalStudiesJoin": memberships,
        "Studies": studies,
        "Image": images,
        "MWM": empty_observations,
        "NOR": empty_observations,
        "FC": empty_observations,
        "Metadata": empty_observations,
    }

    features, outputs = _animal_products(tables)
    animal = features.filter(pl.col("animal_id") == "M1").row(0, named=True)

    assert animal["recorded_study_memberships"] == ["Membership cohort"]
    assert animal["direct_imaging_study_ids"] == ["S2"]
    assert outputs["prototype_image_records"].height == 1


def test_pca_uses_one_animal_observation_and_reports_median_imputation() -> None:
    measurements = []
    animals = []
    for animal_number in range(25):
        animal_id = f"M{animal_number:02}"
        animals.append(
            {
                "animal_id": animal_id,
                "genotype": "APOE" if animal_number % 2 else "WT",
                "sex": "F" if animal_number % 2 else "M",
            }
        )
        for region_number, region in enumerate(("Region A", "Region B", "Region C")):
            if animal_number == 0 and region == "Region C":
                continue
            measurements.append(
                {
                    "animal_id": animal_id,
                    "type": "Ex Vivo",
                    "mouse_region": region,
                    "hemisphere": "LEFT",
                    "volume_mm3": float((animal_number + 1) * (region_number + 2)),
                }
            )

    summary, scores, _ = run_anatomical_pca(
        pl.DataFrame(measurements), pl.DataFrame(animals)
    )

    assert summary["available"] is True
    assert summary["animalCount"] == 25
    assert summary["featureCount"] == 3
    assert summary["missingFeatureValuesBeforeImputation"] == 1
    assert summary["imputedFeatureValueCount"] == 1
    assert "1 selected feature value(s) imputed" in summary["imputation"]
    assert scores.height == 25
    assert {"genotype", "sex", "pc1", "pc2"}.issubset(scores.columns)
