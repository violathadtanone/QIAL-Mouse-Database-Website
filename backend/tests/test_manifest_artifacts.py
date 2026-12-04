from __future__ import annotations

import json

from backend.app.retrieval import schema_catalog
from backend.app.tools import artifacts


def test_tracked_manifest_supplies_clean_checkout_catalog_and_artifact(
    monkeypatch, tmp_path
) -> None:
    monkeypatch.setattr(schema_catalog, "DEFAULT_DATA_DIR", tmp_path / "data")
    schema_catalog.table_catalog.cache_clear()
    artifacts._read_artifact.cache_clear()

    try:
        catalog = {item["table"]: item for item in schema_catalog.table_catalog()}
        manifest_path = schema_catalog.artifact_path("pipeline_manifest")
        manifest = artifacts.get_analysis_artifact("pipeline_manifest")
    finally:
        schema_catalog.table_catalog.cache_clear()
        artifacts._read_artifact.cache_clear()

    assert manifest_path.name == "analysis_manifest.json"
    assert catalog["Animal"]["snapshot_rows"] == 1307
    assert catalog["FC Batch"]["available"] is False
    assert catalog["Metadata Chunks"]["snapshot_rows"] == 7355
    assert manifest["source_tables"]["Animal"]["rows_extracted"] == 1307
    assert (
        manifest["orchestration_source_snapshot_sha256"]
        == "ac9eb15b93af7d690ff0ec001e619475ddb140db1ae2aeb9ede73d693e57b78e"
    )
    assert "tables" not in manifest
    assert "unavailable_information" not in manifest


def test_richer_local_manifests_take_precedence(
    monkeypatch, tmp_path
) -> None:
    local_data = tmp_path / "data"
    extraction_path = local_data / "raw" / "extraction_manifest.json"
    pipeline_path = local_data / "processed" / "pipeline_manifest.json"
    extraction_path.parent.mkdir(parents=True)
    pipeline_path.parent.mkdir(parents=True)
    extraction_path.write_text(
        json.dumps(
            {
                "source_tables": {"Animal": {"rows_extracted": 17}},
                "not_queried": {},
                "metadata_chunks_sample": {},
            }
        ),
        encoding="utf-8",
    )
    pipeline_path.write_text(
        json.dumps(
            {
                "generated_at": "local timestamp",
                "source_snapshot_sha256": "local-checksum",
                "tables": {"Animal": 17},
                "limitations": ["local manifest detail"],
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(schema_catalog, "DEFAULT_DATA_DIR", local_data)
    schema_catalog.table_catalog.cache_clear()
    artifacts._read_artifact.cache_clear()

    try:
        catalog = {item["table"]: item for item in schema_catalog.table_catalog()}
        manifest = artifacts.get_analysis_artifact("pipeline_manifest")
    finally:
        schema_catalog.table_catalog.cache_clear()
        artifacts._read_artifact.cache_clear()

    assert catalog["Animal"]["snapshot_rows"] == 17
    assert schema_catalog.artifact_path("pipeline_manifest") == pipeline_path
    assert manifest["source_snapshot_sha256"] == "local-checksum"
    assert manifest["tables"] == {"Animal": 17}
