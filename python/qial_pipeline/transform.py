import json
import math
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

import polars as pl

from . import TRANSFORMATION_VERSION
from .config import REPOSITORY_ROOT, Settings
from .schemas import EMPTY_TABLES, TABLE_SPECS
from .sql_runner import execute_analysis_queries
from .ml import run_anatomical_pca


CATEGORY_COLUMNS = ("genotype", "sex", "diet", "lifestyle")
NUMERIC_COLUMNS = {
    "MWM": ("duration", "distance", "mean_speed", "ne_time", "ne_distance", "nw_time", "nw_distance", "se_time", "se_distance", "sw_time", "sw_distance"),
    "NOR": ("distance", "time_freezing", "time_mobile", "recognition_index"),
    "FC": ("freeze_count", "time_freezing", "pct_total_time_freezing", "pct_component_time_freezing"),
    "Metadata": ("voxels", "volume_mm3"),
    "DEG": ("baseMean", "log2FoldChange", "lfcSE", "pvalue", "padj", "negLog10p"),
    "Metadata Chunks": ("mean", "std", "min", "max", "cov", "nulls"),
    "FC Component": ("start_time", "duration", "start_frame", "duration_frames"),
    "NOR Objects": ("head_entries", "head_time", "latency_to_first_entry", "time_mobile", "time_immobile", "in_zone_oriented_towards_centre", "time_freezing", "distance", "average_speed", "time_oriented_towards"),
}
MEASUREMENT_TABLES = ("MWM", "NOR", "FC", "Metadata")


def _slug(table: str) -> str:
    return table.lower().replace(" ", "_")


def _json_safe(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def _write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(_json_safe(value), ensure_ascii=False, separators=(",", ":"), allow_nan=False),
        encoding="utf-8",
    )


def _records(frame: pl.DataFrame, limit: int | None = None) -> list[dict[str, Any]]:
    bounded = frame.head(limit) if limit is not None else frame
    return [_json_safe(row) for row in bounded.to_dicts()]


def _category_expressions(column: str) -> tuple[pl.Expr, pl.Expr]:
    value = pl.col(column).cast(pl.String, strict=False).str.strip_chars()
    blank = value.is_null() | (value == "")
    invalid = value.str.starts_with("#").fill_null(False)
    clean = (
        pl.when(blank | invalid)
        .then(None)
        .otherwise(value)
        .alias(f"{column}_clean")
    )
    display = (
        pl.when(blank)
        .then(pl.lit("Not recorded"))
        .when(invalid)
        .then(pl.lit("Invalid recorded value"))
        .otherwise(value)
        .alias(f"{column}_display")
    )
    return clean, display


def _prepare_tables(raw: dict[str, pl.DataFrame]) -> dict[str, pl.DataFrame]:
    prepared = dict(raw)
    for table, columns in NUMERIC_COLUMNS.items():
        existing = [column for column in columns if column in prepared[table].columns]
        if existing:
            prepared[table] = prepared[table].with_columns(
                pl.col(column).cast(pl.Float64, strict=False).alias(column)
                for column in existing
            )
    prepared["Animal"] = prepared["Animal"].with_columns(
        expression
        for column in CATEGORY_COLUMNS
        for expression in _category_expressions(column)
    )
    return prepared


def _group_count(frame: pl.DataFrame, output_name: str) -> pl.DataFrame:
    if frame.is_empty():
        return pl.DataFrame(schema={"animal_id": pl.String, output_name: pl.UInt32})
    return (
        frame.with_columns(pl.col("animal_id").cast(pl.String, strict=False))
        .filter(pl.col("animal_id").is_not_null())
        .group_by("animal_id")
        .agg(pl.len().alias(output_name))
    )


def _join_key_types(
    left: pl.DataFrame, right: pl.DataFrame, key: str
) -> tuple[pl.DataFrame, pl.DataFrame]:
    return (
        left.with_columns(pl.col(key).cast(pl.String, strict=False)),
        right.with_columns(pl.col(key).cast(pl.String, strict=False)),
    )


def _animal_products(
    tables: dict[str, pl.DataFrame],
) -> tuple[pl.DataFrame, dict[str, pl.DataFrame]]:
    animals = tables["Animal"]
    animals, memberships = _join_key_types(
        animals, tables["AnimalStudiesJoin"], "animal_id"
    )
    memberships, studies = _join_key_types(
        memberships, tables["Studies"], "study_id"
    )
    membership_details = memberships.join(studies, on="study_id", how="left")
    membership_summary = (
        membership_details.filter(pl.col("animal_id").is_not_null())
        .group_by("animal_id")
        .agg(
            pl.col("study_name")
            .drop_nulls()
            .unique()
            .sort()
            .alias("recorded_study_memberships")
        )
    )

    images = tables["Image"].with_columns(
        pl.col("animal_id").cast(pl.String, strict=False),
        pl.col("image_type").cast(pl.String, strict=False).str.to_uppercase().alias("_image_type"),
        pl.col("label")
        .cast(pl.String, strict=False)
        .str.to_lowercase()
        .is_in(["labels", "segmentation"])
        .fill_null(False)
        .alias("_is_segmentation"),
        pl.col("precomputed").cast(pl.Boolean, strict=False).fill_null(False).alias("_precomputed"),
    )
    prototype_manifest = json.loads(
        (
            REPOSITORY_ROOT
            / "frontend"
            / "src"
            / "data"
            / "prototype_imaging_sources.json"
        ).read_text(encoding="utf-8")
    )
    prototype_sources = prototype_manifest["sources"]
    images = images.with_columns(
        (
            (pl.col("_image_type") == "MRI")
            & pl.col("_precomputed")
            & pl.col("img_source").is_in(prototype_sources)
        ).alias("_selected_prototype_mri")
    )
    prototype_images = (
        images.filter(pl.col("_selected_prototype_mri"))
        .sort(["img_source", "image_id"])
        .unique(subset=["img_source"], keep="first", maintain_order=True)
    )
    image_counts = (
        images.filter(pl.col("animal_id").is_not_null())
        .group_by("animal_id")
        .agg(
            pl.col("image_id").n_unique().alias("image_record_count"),
            pl.col("image_id")
            .filter(
                (pl.col("_image_type") == "MRI")
                & ~pl.col("_is_segmentation")
            )
            .n_unique()
            .alias("mri_acquisition_record_count"),
            pl.col("image_id")
            .filter(pl.col("_is_segmentation"))
            .n_unique()
            .alias("derived_segmentation_record_count"),
            pl.col("study_id").drop_nulls().n_unique().alias("direct_imaging_study_count"),
            pl.col("study_id")
            .drop_nulls()
            .unique()
            .sort()
            .alias("direct_imaging_study_ids"),
        )
    )
    prototype_counts = (
        prototype_images.filter(pl.col("animal_id").is_not_null())
        .group_by("animal_id")
        .agg(pl.len().alias("selected_prototype_mri_count"))
    )

    animal_features = animals.join(
        membership_summary, on="animal_id", how="left"
    ).join(image_counts, on="animal_id", how="left").join(
        prototype_counts, on="animal_id", how="left"
    )
    count_columns = [
        "image_record_count",
        "mri_acquisition_record_count",
        "derived_segmentation_record_count",
        "selected_prototype_mri_count",
        "direct_imaging_study_count",
    ]
    for table, output_name in (
        ("MWM", "mwm_observation_count"),
        ("NOR", "nor_observation_count"),
        ("FC", "fear_conditioning_observation_count"),
        ("Metadata", "anatomical_measurement_count"),
    ):
        animal_features = animal_features.join(
            _group_count(tables[table], output_name),
            on="animal_id",
            how="left",
        )
        count_columns.append(output_name)
    animal_features = animal_features.with_columns(
        pl.col(column).fill_null(0).cast(pl.UInt32)
        for column in count_columns
    )

    outputs = {
        "animal_cohort": animal_features,
        "animal_study_memberships": membership_details,
        "image_records": images.drop("_image_type", "_is_segmentation", "_precomputed", "_selected_prototype_mri"),
        "prototype_image_records": prototype_images.drop(
            "_image_type", "_is_segmentation", "_precomputed", "_selected_prototype_mri"
        ),
    }
    return animal_features, outputs


def _behavior_summary(
    frame: pl.DataFrame, group_columns: tuple[str, ...], metrics: tuple[str, ...]
) -> pl.DataFrame:
    if frame.is_empty():
        return pl.DataFrame()
    group_columns = tuple(column for column in group_columns if column in frame.columns)
    available_metrics = tuple(column for column in metrics if column in frame.columns)
    return (
        frame.group_by(list(group_columns), maintain_order=True)
        .agg(
            pl.len().alias("observation_count"),
            pl.col("animal_id").n_unique().alias("animal_count"),
            *[
                pl.col(metric).mean().alias(f"mean_{metric}")
                for metric in available_metrics
            ],
        )
        .sort(list(group_columns))
    )


def _anatomy_summary(frame: pl.DataFrame) -> pl.DataFrame:
    if frame.is_empty():
        return pl.DataFrame()
    groups = [
        column
        for column in ("type", "mouse_region", "abbreviation", "hemisphere")
        if column in frame.columns
    ]
    return (
        frame.group_by(groups, maintain_order=True)
        .agg(
            pl.len().alias("measurement_count"),
            pl.col("animal_id").n_unique().alias("animal_count"),
            pl.col("volume_mm3").mean().alias("mean_volume_mm3"),
            pl.col("volume_mm3").std().alias("sd_volume_mm3"),
            pl.col("volume_mm3").min().alias("min_volume_mm3"),
            pl.col("volume_mm3").max().alias("max_volume_mm3"),
        )
        .sort(["animal_count", "measurement_count"], descending=True)
    )


def _categorical_chart(
    frame: pl.DataFrame, category: str, count_name: str = "animal_count"
) -> pl.DataFrame:
    if frame.is_empty():
        return pl.DataFrame(schema={category: pl.String, count_name: pl.UInt32})
    return (
        frame.group_by(category)
        .agg(pl.col("animal_id").n_unique().alias(count_name))
        .sort(count_name, descending=True)
    )


def _missing_quality(tables: dict[str, pl.DataFrame]) -> pl.DataFrame:
    records: list[dict[str, object]] = []
    for spec in TABLE_SPECS:
        frame = tables[spec.table]
        for column in spec.columns:
            series = frame.get_column(column)
            text = series.cast(pl.String, strict=False).str.strip_chars()
            missing = int(series.is_null().sum()) + int((text == "").sum() or 0)
            sentinel = text.str.starts_with("#").fill_null(False)
            invalid = int(sentinel.sum() or 0)
            unparseable_numeric = 0
            if column in NUMERIC_COLUMNS.get(spec.table, ()):
                parsed = series.cast(pl.Float64, strict=False)
                unparseable_numeric = int(
                    (
                        series.is_not_null()
                        & (text != "")
                        & parsed.is_null()
                        & ~sentinel
                    ).sum()
                    or 0
                )
                invalid += unparseable_numeric
            records.append(
                {
                    "table_name": spec.table,
                    "column_name": column,
                    "row_count": frame.height,
                    "missing_count": missing,
                    "invalid_record_count": invalid,
                    "unparseable_numeric_count": unparseable_numeric,
                    "missing_percent": (100 * missing / frame.height) if frame.height else None,
                }
            )
    return pl.DataFrame(records, infer_schema_length=None, strict=False)


def _duplicate_rows(frame: pl.DataFrame, keys: tuple[str, ...]) -> int:
    if frame.is_empty() or any(key not in frame.columns for key in keys):
        return 0
    non_null = frame.filter(
        pl.all_horizontal([pl.col(key).is_not_null() for key in keys])
    )
    duplicates = (
        non_null.group_by(list(keys))
        .agg(pl.len().alias("group_count"))
        .filter(pl.col("group_count") > 1)
        .select((pl.col("group_count") - 1).sum())
        .item()
    )
    return int(duplicates or 0)


def _orphan_count(
    child: pl.DataFrame, child_key: str, parent: pl.DataFrame, parent_key: str
) -> int:
    if child.is_empty() or parent.is_empty():
        return 0
    parent_values = (
        parent.get_column(parent_key)
        .cast(pl.String, strict=False)
        .drop_nulls()
        .unique()
        .to_list()
    )
    child_values = child.get_column(child_key).cast(pl.String, strict=False)
    return int(
        child_values.filter(
            child_values.is_not_null()
            & (child_values.str.strip_chars() != "")
            & ~child_values.is_in(parent_values)
        ).len()
    )


def _integrity_results(tables: dict[str, pl.DataFrame]) -> tuple[pl.DataFrame, pl.DataFrame]:
    relationships = (
        ("AnimalStudiesJoin.animal_id -> Animal.animal_id", "AnimalStudiesJoin", "animal_id", "Animal", "animal_id"),
        ("AnimalStudiesJoin.study_id -> Studies.study_id", "AnimalStudiesJoin", "study_id", "Studies", "study_id"),
        ("Image.animal_id -> Animal.animal_id", "Image", "animal_id", "Animal", "animal_id"),
        ("Image.study_id -> Studies.study_id (direct imaging assignment)", "Image", "study_id", "Studies", "study_id"),
        ("MWM.animal_id -> Animal.animal_id", "MWM", "animal_id", "Animal", "animal_id"),
        ("NOR.animal_id -> Animal.animal_id", "NOR", "animal_id", "Animal", "animal_id"),
        ("FC.animal_id -> Animal.animal_id", "FC", "animal_id", "Animal", "animal_id"),
        ("Metadata.animal_id -> Animal.animal_id", "Metadata", "animal_id", "Animal", "animal_id"),
        ("Metadata Chunks.metadata_id -> Metadata.metadata_id", "Metadata Chunks", "metadata_id", "Metadata", "metadata_id"),
        ("NOR Objects.NOR_id -> NOR.NOR_id", "NOR Objects", "NOR_id", "NOR", "NOR_id"),
        ("FC.component_id -> FC Component.component_id", "FC", "component_id", "FC Component", "component_id"),
    )
    orphan_rows = [
        {
            "relationship": label,
            "orphan_rows": _orphan_count(
                tables[child_table], child_key, tables[parent_table], parent_key
            ),
        }
        for label, child_table, child_key, parent_table, parent_key in relationships
    ]
    duplicate_keys = {
        "Animal": ("animal_id",),
        "AnimalStudiesJoin": ("animal_id", "study_id"),
        "Image": ("image_id",),
        "MWM": ("MWM_id",),
        "NOR": ("NOR_id",),
        "FC": ("FC_id",),
        "Metadata": ("metadata_id",),
        "Gene": ("gene",),
        "DEG": ("gene", "comparison"),
        "Metadata Chunks": ("metadata_id", "prefix"),
        "FC Component": ("component_id",),
        "NOR Objects": ("NOR_id", "object"),
    }
    duplicate_rows = [
        {
            "reference": f"{table}.({', '.join(keys)})",
            "duplicate_rows": _duplicate_rows(tables[table], keys),
        }
        for table, keys in duplicate_keys.items()
    ]
    return (
        pl.DataFrame(orphan_rows, infer_schema_length=None),
        pl.DataFrame(duplicate_rows, infer_schema_length=None),
    )


def _build_joined_datasets(
    tables: dict[str, pl.DataFrame],
    prepared: dict[str, pl.DataFrame],
    outputs: dict[str, pl.DataFrame],
) -> None:
    anatomy, chunks = _join_key_types(tables["Metadata"], tables["Metadata Chunks"], "metadata_id")
    outputs["anatomical_measurement_details"] = anatomy.join(
        chunks, on="metadata_id", how="left", suffix="_chunk"
    )
    fc, components = _join_key_types(tables["FC"], tables["FC Component"], "component_id")
    outputs["fear_conditioning_details"] = fc.join(
        components, on="component_id", how="left", suffix="_component"
    )
    nor, objects = _join_key_types(tables["NOR"], tables["NOR Objects"], "NOR_id")
    outputs["novel_object_details"] = nor.join(
        objects, on="NOR_id", how="left", suffix="_object"
    )
    genes, deg = _join_key_types(tables["Gene"], tables["DEG"], "gene")
    outputs["differential_expression_comparisons"] = deg.join(
        genes, on="gene", how="left", suffix="_catalogue"
    )
    outputs["behavior_mwm"] = prepared["MWM"]
    outputs["behavior_nor"] = prepared["NOR"]
    outputs["behavior_fc"] = prepared["FC"]
    outputs["regional_anatomy"] = prepared["Metadata"]
    outputs["metadata_chunk_summaries"] = prepared["Metadata Chunks"]


def _quality_summary(
    tables: dict[str, pl.DataFrame], orphan_results: pl.DataFrame, duplicate_results: pl.DataFrame
) -> dict[str, object]:
    missing = _missing_quality(tables)
    return {
        "missing_values": _records(
            missing.sort(["missing_count", "invalid_record_count"], descending=True),
            limit=250,
        ),
        "relationship_integrity": _records(orphan_results),
        "duplicate_references": _records(duplicate_results),
        "missing_field_count": int(
            missing.filter(pl.col("missing_count") > 0).height
        ),
        "invalid_field_count": int(
            missing.filter(pl.col("invalid_record_count") > 0).height
        ),
        "orphan_relationship_count": int(
            orphan_results.filter(pl.col("orphan_rows") > 0).height
        ),
        "duplicate_reference_count": int(
            duplicate_results.filter(pl.col("duplicate_rows") > 0).height
        ),
    }


def _source_row_counts(manifest_path: Path) -> dict[str, int]:
    if not manifest_path.is_file():
        raise FileNotFoundError("Run extract before transform.")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    return {
        name: int(details["rows_extracted"])
        for name, details in manifest["source_tables"].items()
    }


def _read_tables(settings: Settings) -> dict[str, pl.DataFrame]:
    raw_dir = settings.data_dir / "raw"
    tables: dict[str, pl.DataFrame] = {}
    for spec in TABLE_SPECS:
        path = raw_dir / f"{_slug(spec.table)}.parquet"
        if not path.is_file():
            raise FileNotFoundError(f"Missing extracted table {spec.table}; run extract first.")
        tables[spec.table] = pl.read_parquet(path)
    return tables


def _save_parquets(processed_dir: Path, frames: dict[str, pl.DataFrame]) -> dict[str, int]:
    processed_dir.mkdir(parents=True, exist_ok=True)
    counts: dict[str, int] = {}
    for name, frame in frames.items():
        path = processed_dir / f"{name}.parquet"
        temporary_path = path.with_suffix(".parquet.tmp")
        frame.write_parquet(temporary_path, compression="zstd")
        temporary_path.replace(path)
        counts[name] = frame.height
    return counts


def _analysis_payload(
    tables: dict[str, pl.DataFrame],
    prepared: dict[str, pl.DataFrame],
    animal_features: pl.DataFrame,
    orphan_results: pl.DataFrame,
    duplicate_results: pl.DataFrame,
    generated_at: str,
) -> tuple[dict[str, object], dict[str, pl.DataFrame]]:
    animal_groups = (
        tables["Animal"]
        .group_by([f"{column}_display" for column in CATEGORY_COLUMNS])
        .agg(pl.col("animal_id").n_unique().alias("animal_count"))
        .sort("animal_count", descending=True)
        .rename({f"{column}_display": column for column in CATEGORY_COLUMNS})
    )
    sex_diet = (
        tables["Animal"]
        .group_by(["sex_display", "diet_display"])
        .agg(pl.col("animal_id").n_unique().alias("animal_count"))
        .sort("animal_count", descending=True)
        .rename({"sex_display": "sex", "diet_display": "diet"})
    )
    memberships, study_table = _join_key_types(
        tables["AnimalStudiesJoin"], tables["Studies"], "study_id"
    )
    memberships, animal_table = _join_key_types(
        memberships, tables["Animal"], "animal_id"
    )
    known_animals = animal_table.select(
        pl.col("animal_id").alias("known_animal_id"),
        pl.lit(True).alias("_known_animal"),
    )
    studies = (
        memberships.join(
            known_animals,
            left_on="animal_id",
            right_on="known_animal_id",
            how="left",
        )
        .join(study_table, on="study_id", how="left")
    )
    study_summary = (
        studies.group_by(["study_id", "study_name"])
        .agg(
            pl.col("animal_id")
            .filter(pl.col("_known_animal").fill_null(False))
            .n_unique()
            .alias("animal_count"),
            pl.len().alias("membership_row_count"),
            (~pl.col("_known_animal").fill_null(False))
            .sum()
            .alias("orphan_membership_row_count"),
        )
        .sort("animal_count", descending=True)
    )
    image_types = (
        tables["Image"]
        .with_columns(
            pl.col("image_type").cast(pl.String, strict=False).str.strip_chars().alias("_type"),
            pl.col("label").cast(pl.String, strict=False).str.strip_chars().alias("_label"),
            pl.when(
                pl.col("label")
                .cast(pl.String, strict=False)
                .str.to_lowercase()
                .is_in(["labels", "segmentation"])
                .fill_null(False)
            )
            .then(pl.lit("Derived segmentation"))
            .when(pl.col("image_type").cast(pl.String).str.to_uppercase() == "MRI")
            .then(pl.lit("MRI acquisition"))
            .otherwise(pl.lit("Other image record"))
            .alias("record_role"),
            pl.col("precomputed").cast(pl.Boolean, strict=False).fill_null(False).alias("_precomputed"),
        )
        .group_by(["_type", "_label", "record_role", "_precomputed"])
        .agg(
            pl.col("image_id").n_unique().alias("image_record_count"),
            pl.col("animal_id").n_unique().alias("animal_count"),
            pl.col("study_id").drop_nulls().n_unique().alias("direct_study_count"),
        )
        .rename({"_type": "image_type", "_label": "image_label", "_precomputed": "precomputed_available"})
        .sort("image_record_count", descending=True)
    )
    coverage = (
        animal_features.group_by("genotype_display")
        .agg(
            pl.len().alias("animal_count"),
            (pl.col("image_record_count") > 0).sum().alias("animals_with_image_records"),
            (pl.col("mri_acquisition_record_count") > 0).sum().alias("animals_with_mri_acquisitions"),
            (pl.col("selected_prototype_mri_count") > 0).sum().alias("animals_with_prototype_mri"),
            pl.col("image_record_count").sum().alias("image_record_count"),
            pl.col("mri_acquisition_record_count").sum().alias("mri_acquisition_record_count"),
            pl.col("derived_segmentation_record_count").sum().alias("derived_segmentation_record_count"),
            pl.col("selected_prototype_mri_count").sum().alias("selected_prototype_mri_count"),
        )
        .rename({"genotype_display": "genotype"})
        .sort("animal_count", descending=True)
    )
    behavior = {
        "mwm_by_stage_test_trial": _behavior_summary(
            prepared["MWM"],
            ("stage", "test", "trial"),
            ("duration", "distance", "mean_speed"),
        ),
        "nor_by_stage_trial": _behavior_summary(
            prepared["NOR"],
            ("stage", "trial", "treatment"),
            ("distance", "time_freezing", "time_mobile", "recognition_index"),
        ),
        "fc_by_component_trial": _behavior_summary(
            prepared["FC"],
            ("experiment", "component_id", "trial"),
            ("freeze_count", "time_freezing", "pct_total_time_freezing", "pct_component_time_freezing"),
        ),
    }
    anatomy = _anatomy_summary(prepared["Metadata"])
    deg_summary = (
        prepared["DEG"]
        .group_by("comparison")
        .agg(
            pl.len().alias("gene_rows"),
            pl.col("gene").n_unique().alias("distinct_genes"),
            (pl.col("padj") < 0.05).sum().alias("rows_adjusted_p_below_0_05"),
            pl.col("baseMean").mean().alias("mean_base_expression"),
            pl.col("padj").min().alias("minimum_adjusted_p_value"),
        )
        .sort("comparison")
    )
    chunk_summary = (
        prepared["Metadata Chunks"]
        .group_by("prefix")
        .agg(
            pl.len().alias("summary_rows"),
            pl.col("metadata_id").n_unique().alias("metadata_records"),
            pl.col("mean").mean().alias("mean_of_recorded_means"),
            pl.col("std").mean().alias("mean_of_recorded_standard_deviations"),
            pl.col("nulls").sum().alias("reported_null_count"),
        )
        .sort("summary_rows", descending=True)
    )
    quality = _quality_summary(tables, orphan_results, duplicate_results)
    chart_frames = {
        "animal_characteristics": animal_groups,
        "sex_diet_distribution": sex_diet,
        "study_memberships": study_summary,
        "imaging_types": image_types,
        "imaging_coverage_by_genotype": coverage,
        "mwm_by_stage_test_trial": behavior["mwm_by_stage_test_trial"],
        "nor_by_stage_trial": behavior["nor_by_stage_trial"],
        "fc_by_component_trial": behavior["fc_by_component_trial"],
        "regional_anatomy": anatomy,
        "differential_expression_comparisons": deg_summary,
        "metadata_chunk_summaries": chunk_summary,
    }
    summary: dict[str, object] = {
        "schemaVersion": 1,
        "generatedAt": generated_at,
        "population": {
            "animal_records": tables["Animal"].height,
            "distinct_animals": tables["Animal"].get_column("animal_id").n_unique(),
            "image_records": tables["Image"].height,
            "distinct_imaged_animals": tables["Image"].get_column("animal_id").drop_nulls().n_unique(),
            "animals_with_mri_acquisitions": animal_features.filter(
                pl.col("mri_acquisition_record_count") > 0
            ).height,
            "derived_segmentation_records": tables["Image"]
            .filter(
                pl.col("label")
                .cast(pl.String, strict=False)
                .str.to_lowercase()
                .is_in(["labels", "segmentation"])
                .fill_null(False)
            )
            .height,
            "study_membership_rows": tables["AnimalStudiesJoin"].height,
            "study_count": tables["Studies"].get_column("study_id").n_unique(),
        },
        "denominatorNotes": [
            "Animal characteristics use distinct Animal.animal_id records.",
            "Study counts are recorded AnimalStudiesJoin memberships and are not disease diagnoses.",
            "Imaging coverage uses Image records associated through Image.animal_id.",
            "Direct Image.study_id assignment is not substituted for animal study membership.",
            "Segmentation labels remain labeled imaging records, not independent anatomical MRI acquisitions.",
            "Behavioral summaries preserve stage, test, trial, treatment or component grouping.",
            "Regional volume summaries use the recorded volume_mm3 field and distinct-animal counts.",
        ],
        "charts": {
            key: _records(frame, limit=1000)
            for key, frame in chart_frames.items()
        },
        "quality": quality,
    }
    return summary, chart_frames


def _imaging_summary(settings: Settings) -> dict[str, object]:
    metadata_path = settings.data_dir / "imaging" / "prototype_cloud_metadata.parquet"
    if not metadata_path.is_file():
        return {
            "prototypeSourceCount": 0,
            "cloudMetadata": [],
            "voxelInspections": [],
            "limitations": ["Bounded GCS metadata has not been generated yet."],
        }
    metadata = pl.read_parquet(metadata_path)
    image_path = settings.data_dir / "raw" / "image.parquet"
    images = pl.read_parquet(image_path).select("image_id", "file_type")
    if "original_file_type" not in metadata.columns:
        metadata = metadata.join(images, on="image_id", how="left").rename(
            {"file_type": "original_file_type"}
        )
    public_columns = [
        "img_source",
        "in_prototype_collection",
        "original_size_bytes",
        "original_content_type",
        "original_file_type",
        "original_md5_hash",
        "original_crc32c",
        "original_object_status",
        "database_precomputed_flag",
        "precomputed_info_status",
        "precomputed_available",
        "volume_type",
        "data_type",
        "num_channels",
        "dimensions_voxels",
        "voxel_spacing_um",
        "normalization_status",
        "normalization_min",
        "normalization_max",
        "normalization_lower",
        "normalization_upper",
    ]
    cloud_rows = (
        metadata.filter(pl.col("in_prototype_collection"))
        .sort("img_source")
        .select([column for column in public_columns if column in metadata.columns])
        .to_dicts()
    )
    for row in cloud_rows:
        row["md5_checksum_available"] = bool(row.pop("original_md5_hash", None))
        row["crc32c_checksum_available"] = bool(row.pop("original_crc32c", None))
        for field in ("dimensions_voxels", "voxel_spacing_um"):
            if row.get(field):
                row[field] = json.loads(row[field])

    voxel_path = settings.data_dir / "imaging" / "voxel_analysis.parquet"
    voxel_rows = (
        pl.read_parquet(voxel_path).to_dicts()
        if voxel_path.is_file()
        else []
    )
    limitations = [
        "File size, checksums and precomputed metadata come from bounded GCS metadata; they do not provide voxel-level statistics.",
        "NIfTI header and voxel statistics describe only the small subset listed below.",
        "The 46-source collection is a curated prototype subset, not the full research imaging database.",
    ]
    return {
        "prototypeSourceCount": len(cloud_rows),
        "cloudMetadata": [_json_safe(row) for row in cloud_rows],
        "voxelInspections": [_json_safe(row) for row in voxel_rows],
        "limitations": limitations,
    }


def transform_extracted(settings: Settings) -> dict[str, object]:
    raw = _read_tables(settings)
    sql_results = execute_analysis_queries(raw)
    prepared = _prepare_tables(raw)
    animal_features, outputs = _animal_products(prepared)
    pca_summary, pca_scores, pca_loadings = run_anatomical_pca(
        prepared["Metadata"], prepared["Animal"]
    )
    _build_joined_datasets(raw, prepared, outputs)
    orphan_results, duplicate_results = _integrity_results(raw)
    outputs["animal_graph_features"] = animal_features
    outputs["data_quality_fields"] = _missing_quality(raw)
    outputs["orphan_relationships"] = orphan_results
    outputs["duplicate_references"] = duplicate_results
    outputs["pca_scores"] = pca_scores
    outputs["pca_loadings"] = pca_loadings
    outputs.update(
        {f"sql_{query_name}": result for query_name, result in sql_results.items()}
    )

    generated_at = datetime.now(timezone.utc).isoformat()
    processed_counts = _save_parquets(settings.data_dir / "processed", outputs)
    raw_counts = _source_row_counts(settings.data_dir / "raw" / "extraction_manifest.json")
    summary, chart_frames = _analysis_payload(
        prepared,
        prepared,
        animal_features,
        orphan_results,
        duplicate_results,
        generated_at,
    )
    imaging_summary = _imaging_summary(settings)
    source_manifest = json.loads(
        (settings.data_dir / "raw" / "extraction_manifest.json").read_text(
            encoding="utf-8"
        )
    )
    pipeline_manifest = {
        "generated_at": generated_at,
        "transformation_version": TRANSFORMATION_VERSION,
        "source_tables": source_manifest["source_tables"],
        "source_row_counts": raw_counts,
        "processed_datasets": processed_counts,
        "metadata_chunks_sample": source_manifest["metadata_chunks_sample"],
        "page_size": source_manifest["page_size"],
        "maximum_rows_per_table": source_manifest["maximum_rows_per_table"],
        "not_queried": EMPTY_TABLES,
        "limitations": source_manifest["limitations"]
        + [
            "Categorical values beginning with # are retained in raw Parquet, marked invalid, and excluded from cleaned categorical fields.",
            "Unparseable numeric values become null only in typed analytical datasets; original raw Parquet is unchanged.",
            "One row per animal is used for Graph Maker counts; repeated behavioral trials remain in their original stage/trial datasets.",
            "The public website consumes compact, precomputed outputs and does not query Supabase from Python at visitor request time.",
            *imaging_summary["limitations"],
        ],
        "sql_query_results": {
            name: result.height for name, result in sql_results.items()
        },
        "pca_available": pca_summary["available"],
        "pca_animal_count": pca_summary.get("animalCount", 0),
        "pca_feature_count": pca_summary.get("featureCount", 0),
        "imaging_metadata_records": imaging_summary["prototypeSourceCount"],
        "nifti_voxel_analysis_records": len(imaging_summary["voxelInspections"]),
    }
    summary["manifest"] = {
        "generatedAt": generated_at,
        "transformationVersion": TRANSFORMATION_VERSION,
        "sourceRowCounts": raw_counts,
        "processedDatasetRowCounts": processed_counts,
        "limitations": pipeline_manifest["limitations"],
    }
    summary["imaging"] = imaging_summary
    summary["pca"] = pca_summary

    _write_json(settings.website_output_dir / "analysis_summary.json", summary)
    _write_json(settings.website_output_dir / "analysis_manifest.json", pipeline_manifest)
    _write_json(settings.website_output_dir / "imaging_summary.json", imaging_summary)
    _write_json(settings.website_output_dir / "pca_results.json", pca_summary)
    _write_json(
        settings.website_output_dir / "graph_data.json",
        {
            "schemaVersion": 1,
            "generatedAt": generated_at,
            "observationUnit": "one row per Animal.animal_id",
            "filters": ["genotype", "sex", "diet", "lifestyle", "recorded_study_memberships"],
            "categories": [
                {"key": "genotype_display", "label": "Genotype"},
                {"key": "sex_display", "label": "Sex"},
                {"key": "diet_display", "label": "Diet"},
                {"key": "lifestyle_display", "label": "Lifestyle"},
            ],
            "numericVariables": [
                {"key": "image_record_count", "label": "Associated image records", "unit": "records"},
                {"key": "mri_acquisition_record_count", "label": "Associated MRI acquisitions", "unit": "records"},
                {"key": "derived_segmentation_record_count", "label": "Associated derived segmentation records", "unit": "records"},
                {"key": "selected_prototype_mri_count", "label": "Selected prototype MRI records", "unit": "records"},
                {"key": "mwm_observation_count", "label": "MWM observations", "unit": "observations"},
                {"key": "nor_observation_count", "label": "NOR observations", "unit": "observations"},
                {"key": "fear_conditioning_observation_count", "label": "Fear-conditioning observations", "unit": "observations"},
                {"key": "anatomical_measurement_count", "label": "Anatomical measurements", "unit": "measurements"},
            ],
            "rows": _records(animal_features),
            "limitations": [
                "The source observation is one animal; repeated measures are represented only as observation counts.",
                "Recorded memberships are cohort metadata, not confirmed disease diagnoses.",
                "Image records and direct Image.study_id assignments are distinct from animal study memberships.",
            ],
        },
    )
    query_catalog_path = REPOSITORY_ROOT / "sql" / "analysis"
    query_sources = (
        ("animal_characteristics", "Animal characteristics", "animal_count"),
        ("study_memberships", "Recorded study memberships", "animal_count"),
        ("imaging_coverage", "Imaging coverage", "animal_count"),
        ("imaging_types", "Imaging types and availability", "image_record_count"),
        ("morris_water_maze", "Morris water maze observations", "observations_in_stage_test"),
        ("novel_object_recognition", "Novel-object recognition", "observation_count"),
        ("fear_conditioning", "Fear conditioning", "observation_count"),
        ("regional_anatomy", "Regional anatomy", "animal_count"),
        ("differential_expression", "Differential-expression comparisons", "gene_rows"),
        ("metadata_chunk_summaries", "Anatomical chunk summaries", "summary_rows"),
        ("data_quality", "Missing and invalid values", "row_count"),
        ("relationship_integrity", "Orphan relationships", "orphan_rows"),
        ("duplicate_references", "Duplicate references", "duplicate_rows"),
    )
    query_catalog = {
        "generatedAt": generated_at,
        "executionMode": "Saved SQL templates were executed by Polars SQL over the bounded public Supabase snapshot. This is not live Supabase/PostgreSQL execution.",
        "parameterNote": "Typed parameters filter the bounded precomputed SQL result rows; they are not interpolated into SQL.",
        "queries": [
            {
                "id": query_id,
                "title": title,
                "sql": (query_catalog_path / f"{query_id}.sql").read_text(encoding="utf-8"),
                "resultRowCount": sql_results[query_id].height,
                "resultTruncated": sql_results[query_id].height > 1000,
                "resultRows": _records(sql_results[query_id], limit=1000),
                "minimumCountField": minimum_count_field,
                "searchParameter": {"name": "Search text", "type": "text"},
                "minimumCountParameter": {"name": "Minimum count", "type": "number"},
            }
            for query_id, title, minimum_count_field in query_sources
        ],
    }
    _write_json(settings.website_output_dir / "query_workbench.json", query_catalog)

    generated_manifest = {
        **pipeline_manifest,
        "website_outputs": {
            "analysis_summary.json": "compact chart data and quality summary",
            "analysis_manifest.json": "source counts, version and limitations",
            "graph_data.json": "one row per animal with supported categorical filters and observation counts",
            "query_workbench.json": "saved SQL templates and bounded precomputed query results",
            "imaging_summary.json": "46-source GCS metadata and bounded NiBabel results",
            "pca_results.json": "exploratory anatomy PCA scores and limitations when data support it",
        },
    }
    _write_json(settings.data_dir / "processed" / "pipeline_manifest.json", generated_manifest)
    return generated_manifest
