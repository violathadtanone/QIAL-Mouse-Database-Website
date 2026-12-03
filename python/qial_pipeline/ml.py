import math
from typing import Any

import numpy as np
import polars as pl
from sklearn.decomposition import PCA
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits


MIN_PCA_ANIMALS = 20
MIN_PCA_FEATURES = 3
MIN_FEATURE_COVERAGE = 0.8


def _unavailable(reason: str) -> tuple[dict[str, Any], pl.DataFrame, pl.DataFrame]:
    return (
        {
            "available": False,
            "reason": reason,
            "limitations": [
                "PCA is exploratory and does not provide disease diagnosis or causal inference.",
                "No clustering or disease-prediction model is fitted.",
            ],
        },
        pl.DataFrame(schema={"animal_id": pl.String, "pc1": pl.Float64, "pc2": pl.Float64}),
        pl.DataFrame(schema={"feature": pl.String, "pc1_loading": pl.Float64, "pc2_loading": pl.Float64}),
    )


def run_anatomical_pca(
    metadata: pl.DataFrame, animals: pl.DataFrame
) -> tuple[dict[str, Any], pl.DataFrame, pl.DataFrame]:
    required = {"animal_id", "type", "mouse_region", "hemisphere", "volume_mm3"}
    if not required.issubset(metadata.columns):
        return _unavailable("Required regional anatomy fields are not available.")
    valid = metadata.filter(
        pl.col("animal_id").is_not_null()
        & pl.col("type").is_not_null()
        & pl.col("mouse_region").is_not_null()
        & pl.col("volume_mm3").is_not_null()
    ).with_columns(
        pl.col("animal_id").cast(pl.String, strict=False),
        pl.col("type").cast(pl.String, strict=False),
        pl.col("mouse_region").cast(pl.String, strict=False),
        pl.col("hemisphere").cast(pl.String, strict=False).fill_null("Not recorded"),
        pl.col("volume_mm3").cast(pl.Float64, strict=False),
    )
    if valid.is_empty():
        return _unavailable("No complete anatomical measurements are available.")

    type_coverage = (
        valid.group_by("type")
        .agg(pl.col("animal_id").n_unique().alias("animal_count"))
        .sort(["animal_count", "type"], descending=[True, False])
    )
    selected_type = type_coverage.get_column("type").item(0)
    type_data = valid.filter(pl.col("type") == selected_type).with_columns(
        pl.concat_str(
            [pl.col("mouse_region"), pl.col("hemisphere")],
            separator=" | ",
        ).alias("feature")
    )
    duplicate_rows = (
        type_data.group_by(["animal_id", "feature"])
        .len()
        .filter(pl.col("len") > 1)
        .select((pl.col("len") - 1).sum())
        .item()
    )
    long = (
        type_data.group_by(["animal_id", "feature"])
        .agg(pl.col("volume_mm3").mean())
    )
    wide = long.pivot(
        on="feature",
        index="animal_id",
        values="volume_mm3",
        aggregate_function="mean",
    )
    features = sorted(column for column in wide.columns if column != "animal_id")
    wide = wide.select(["animal_id", *features])
    cohort_size = wide.height
    coverage_floor = max(
        MIN_PCA_ANIMALS,
        math.ceil(cohort_size * MIN_FEATURE_COVERAGE),
    )
    feature_coverage = wide.select(
        [
            pl.col(feature).is_not_null().sum().alias(feature)
            for feature in features
        ]
    ).row(0, named=True)
    features = [
        feature
        for feature in features
        if int(feature_coverage[feature]) >= coverage_floor
    ]
    if cohort_size < MIN_PCA_ANIMALS:
        return _unavailable(
            f"The most represented anatomical type has only {cohort_size} animals; at least {MIN_PCA_ANIMALS} are required."
        )
    if len(features) < MIN_PCA_FEATURES:
        return _unavailable(
            f"Only {len(features)} anatomical features meet the {MIN_FEATURE_COVERAGE:.0%} coverage rule."
        )

    feature_matrix = wide.select(features).to_numpy()
    variable_mask = np.nanstd(feature_matrix, axis=0) > 0
    features = [
        feature for feature, is_variable in zip(features, variable_mask, strict=True)
        if bool(is_variable)
    ]
    feature_matrix = feature_matrix[:, variable_mask]
    if len(features) < MIN_PCA_FEATURES:
        return _unavailable("Fewer than three selected features vary across animals.")

    missing_value_count = int(np.isnan(feature_matrix).sum())
    imputed = SimpleImputer(strategy="median").fit_transform(feature_matrix)
    with threadpool_limits(limits=1):
        standardized = StandardScaler().fit_transform(imputed)
        pca = PCA(n_components=2, svd_solver="randomized", random_state=0)
        scores_array = pca.fit_transform(standardized)

    annotations = animals.select(
        "animal_id",
        *[
            column
            for column in ("genotype", "sex", "diet", "lifestyle")
            if column in animals.columns
        ],
    ).with_columns(pl.col("animal_id").cast(pl.String, strict=False))
    scores = pl.DataFrame(
        {
            "animal_id": wide.get_column("animal_id"),
            "pc1": scores_array[:, 0],
            "pc2": scores_array[:, 1],
        }
    ).join(annotations, on="animal_id", how="left")
    loadings = pl.DataFrame(
        {
            "feature": features,
            "pc1_loading": pca.components_[0],
            "pc2_loading": pca.components_[1],
        }
    )
    highest_loadings = {
        component: loadings.sort(
            pl.col(f"{component}_loading").abs(), descending=True
        )
        .head(20)
        .to_dicts()
        for component in ("pc1", "pc2")
    }
    summary = {
        "available": True,
        "method": "Principal component analysis (PCA; randomized solver with fixed seed 0)",
        "observationUnit": "One row per animal, with regional measurements keyed by brain region and hemisphere.",
        "anatomicalType": selected_type,
        "animalCount": scores.height,
        "featureCount": len(features),
        "features": features,
        "duplicateMeasurementRowsAveraged": int(duplicate_rows or 0),
        "missingFeatureValuesBeforeImputation": missing_value_count,
        "imputedFeatureValueCount": missing_value_count,
        "imputation": (
            f"Per-feature median after excluding features below 80% animal coverage; "
            f"{missing_value_count} selected feature value(s) imputed."
        ),
        "standardization": "Each retained feature was centered and scaled to unit variance.",
        "explainedVarianceRatio": [
            float(value) for value in pca.explained_variance_ratio_
        ],
        "loadings": highest_loadings,
        "scores": scores.to_dicts(),
        "limitations": [
            "This is an exploratory summary of recorded regional volumes, not a diagnosis or causal analysis.",
            "The sample is restricted to the most represented anatomical measurement type; it is not representative of the full 1,307-animal catalog.",
            f"Median imputation is limited to selected features meeting the 80% coverage rule; {missing_value_count} value(s) were imputed in this matrix.",
            "Region and hemisphere features may be correlated; component interpretation requires domain review.",
            "Genotype, sex and diet are annotations only; no supervised target was used.",
            "No K-means clustering or disease-prediction model was trained.",
        ],
    }
    return summary, scores, loadings
