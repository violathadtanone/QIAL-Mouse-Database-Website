from __future__ import annotations

import json
from functools import lru_cache
from typing import Any

from backend.app.retrieval.schema_catalog import artifact_path


@lru_cache(maxsize=5)
def _read_artifact(name: str) -> dict[str, Any]:
    return json.loads(artifact_path(name).read_text(encoding="utf-8"))


def _normalized_filter(value: Any) -> str:
    return str(value).strip().casefold()


def count_matching_animals(filters: dict[str, Any]) -> dict[str, Any]:
    data = _read_artifact("graph_data")
    rows = data.get("rows")
    if not isinstance(rows, list):
        raise RuntimeError("The published graph analysis artifact has no animal rows.")

    field_map = {
        "genotype": "genotype_clean",
        "sex": "sex_clean",
        "diet": "diet_clean",
        "lifestyle": "lifestyle_clean",
    }
    categories = filters.get("genotype_categories")
    matching = []
    for row in rows:
        if filters.get("animal_id") and row.get("animal_id") != filters["animal_id"]:
            continue
        genotype = row.get("genotype_clean") or row.get("genotype")
        allowed_genotypes = categories or (
            [filters["genotype"]] if filters.get("genotype") else None
        )
        if allowed_genotypes and _normalized_filter(genotype) not in {
            _normalized_filter(value) for value in allowed_genotypes
        }:
            continue
        mismatch = False
        for filter_key, row_key in field_map.items():
            if filter_key == "genotype":
                continue
            wanted = filters.get(filter_key)
            if wanted and _normalized_filter(row.get(row_key) or row.get(filter_key)) != _normalized_filter(wanted):
                mismatch = True
                break
        if mismatch:
            continue
        if filters.get("selected_mri_only") and not row.get("selected_prototype_mri_count", 0):
            continue
        if filters.get("require_mwm") and not row.get("mwm_observation_count", 0):
            continue
        if filters.get("require_nor") and not row.get("nor_observation_count", 0):
            continue
        if filters.get("require_fear_conditioning") and not row.get("fear_conditioning_observation_count", 0):
            continue
        if filters.get("require_behavioral_data") and not any(
            row.get(key, 0)
            for key in ("mwm_observation_count", "nor_observation_count", "fear_conditioning_observation_count")
        ):
            continue
        if filters.get("require_anatomical_data") and not row.get("anatomical_measurement_count", 0):
            continue
        matching.append(row)

    return {
        "count": len(matching),
        "filters": filters,
        "animals": [
            {
                "animal_id": row["animal_id"],
                "genotype": row.get("genotype"),
                "sex": row.get("sex"),
                "diet": row.get("diet"),
                "lifestyle": row.get("lifestyle"),
            }
            for row in matching[:20]
        ],
        "source": "published Graph Maker artifact snapshot",
        "generated_at": data.get("generatedAt"),
        "limitations": data.get("limitations", []),
    }


def get_analysis_artifact(
    name: str, query_id: str | None = None
) -> dict[str, Any]:
    data = _read_artifact(name)
    if name == "query_workbench":
        queries = data.get("queries", [])
        if query_id:
            queries = [item for item in queries if item.get("id") == query_id]
            if not queries:
                raise ValueError(f"No saved Query Workbench result matches '{query_id}'.")
        return {
            "artifact": name,
            "generated_at": data.get("generatedAt"),
            "execution_mode": data.get("executionMode"),
            "parameter_note": data.get("parameterNote"),
            "results": [
                {
                    "id": item.get("id"),
                    "title": item.get("title"),
                    "result_row_count": item.get("resultRowCount"),
                    "result_truncated": item.get("resultTruncated"),
                    "rows": item.get("resultRows", [])[:30],
                }
                for item in queries[:8]
            ],
        }
    if name == "graph_data":
        count_result = count_matching_animals({})
        return {
            "artifact": name,
            "generated_at": data.get("generatedAt"),
            "observation_unit": data.get("observationUnit"),
            "animal_count": count_result["count"],
            "categories": data.get("categories"),
            "numeric_variables": data.get("numericVariables"),
            "limitations": data.get("limitations"),
        }
    if name == "pca_results":
        return {
            key: value
            for key, value in data.items()
            if key not in {"scores", "features"}
        } | {"top_features": data.get("features", [])[:15]}
    if name == "analysis_summary":
        return data
    if name == "pipeline_manifest":
        summary = {
            "artifact": name,
            **{
                key: data[key]
                for key in (
                    "generated_at",
                    "transformation_version",
                    "source_tables",
                    "source_row_counts",
                    "processed_datasets",
                    "metadata_chunks_sample",
                    "not_queried",
                    "limitations",
                    "orchestration",
                )
                if key in data
            },
        }
        if "tables" in data:
            summary["tables"] = data["tables"]
        orchestration = data.get("orchestration")
        if "source_snapshot_sha256" in data:
            summary["source_snapshot_sha256"] = data["source_snapshot_sha256"]
        elif isinstance(orchestration, dict) and "source_snapshot_sha256" in orchestration:
            summary["orchestration_source_snapshot_sha256"] = orchestration[
                "source_snapshot_sha256"
            ]
        else:
            summary["unavailable_information"] = ["source snapshot checksum"]
        if "tables" not in data and "source_tables" not in data:
            summary.setdefault("unavailable_information", []).append(
                "source table inventory"
            )
        return summary
    raise ValueError(f"Artifact '{name}' is not an allowed research artifact.")
