from __future__ import annotations

import base64
import binascii
import fcntl
import hashlib
import json
import logging
import math
import os
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import polars as pl
from airflow.decorators import dag, task
from airflow.models.param import Param
from airflow.operators.python import get_current_context


REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPOSITORY_ROOT / "python"))

from qial_pipeline import TRANSFORMATION_VERSION  # noqa: E402
from qial_pipeline.cloud_metadata import extract_cloud_metadata  # noqa: E402
from qial_pipeline.config import (  # noqa: E402
    DEFAULT_DATA_DIR,
    DEFAULT_WEBSITE_OUTPUT_DIR,
    Settings,
    load_settings,
)
from qial_pipeline.extract import extract_tables  # noqa: E402
from qial_pipeline.inspect_imaging import inspect_imaging_subset  # noqa: E402
from qial_pipeline.schemas import TABLE_SPECS  # noqa: E402


DATA_DIR = DEFAULT_DATA_DIR.resolve()
WEBSITE_OUTPUT_DIR = DEFAULT_WEBSITE_OUTPUT_DIR.resolve()
MAX_ROWS_PER_TABLE = 100_000
MAX_PAGE_SIZE = 1_000
MAX_NIFTI_FILES = 3
MAX_NIFTI_BYTES = 100 * 1024 * 1024
MAX_NIFTI_VOXELS = 30_000_000
WEBSITE_ARTIFACTS = (
    "analysis_summary.json",
    "analysis_manifest.json",
    "graph_data.json",
    "query_workbench.json",
    "imaging_summary.json",
    "pca_results.json",
    "data_quality_report.json",
)

logger = logging.getLogger("airflow.task")


def _context() -> dict[str, Any]:
    return get_current_context()


def _run_token() -> str:
    run_id = str(_context()["run_id"])
    return hashlib.sha256(run_id.encode("utf-8")).hexdigest()[:16]


def _run_workspace() -> Path:
    return DATA_DIR / ".airflow-staging" / _run_token()


def _fresh_directory(path: Path, allowed_parent: Path) -> Path:
    resolved_parent = allowed_parent.resolve()
    resolved_path = path.resolve()
    if not resolved_path.is_relative_to(resolved_parent) or resolved_path == resolved_parent:
        raise ValueError("Airflow staging path is outside its permitted workspace.")
    if path.is_symlink() or path.is_file():
        path.unlink()
    elif path.exists():
        shutil.rmtree(path)
    path.mkdir(parents=True, exist_ok=True)
    return path


def _file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _read_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise RuntimeError(f"Could not read valid JSON from {path.name}.") from error
    if not isinstance(value, dict):
        raise RuntimeError(f"{path.name} must contain a JSON object.")
    return value


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.write_text(
        json.dumps(payload, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )


def _validate_source_snapshot(raw_dir: Path) -> dict[str, Any]:
    manifest_path = raw_dir / "extraction_manifest.json"
    manifest = _read_json(manifest_path)
    if manifest.get("transformation_version") != TRANSFORMATION_VERSION:
        raise RuntimeError("The source snapshot uses an incompatible pipeline version.")
    source_tables = manifest.get("source_tables")
    expected_names = {spec.table for spec in TABLE_SPECS}
    if not isinstance(source_tables, dict) or set(source_tables) != expected_names:
        raise RuntimeError("The extraction manifest does not match the reviewed source tables.")
    max_rows = manifest.get("maximum_rows_per_table")
    page_size = manifest.get("page_size")
    if not isinstance(max_rows, int) or not 1 <= max_rows <= MAX_ROWS_PER_TABLE:
        raise RuntimeError("The source snapshot exceeds the reviewed row limit.")
    if not isinstance(page_size, int) or not 1 <= page_size <= MAX_PAGE_SIZE:
        raise RuntimeError("The source snapshot has an invalid extraction page size.")

    row_counts: dict[str, int] = {}
    for spec in TABLE_SPECS:
        filename = f"{spec.table.lower().replace(' ', '_')}.parquet"
        parquet_path = raw_dir / filename
        if not parquet_path.is_file():
            raise FileNotFoundError(f"Source snapshot is missing {filename}.")
        if tuple(pl.read_parquet_schema(parquet_path)) != spec.columns:
            raise RuntimeError(f"{filename} columns do not match the reviewed schema.")
        row_count = int(
            pl.scan_parquet(parquet_path).select(pl.len()).collect().item()
        )
        table_info = source_tables[spec.table]
        if not isinstance(table_info, dict) or table_info.get("rows_extracted") != row_count:
            raise RuntimeError(f"{filename} row count does not match its extraction manifest.")
        if table_info.get("row_cap_reached") is True:
            raise RuntimeError(f"{spec.table} reached its extraction row cap.")
        row_counts[spec.table] = row_count

    return {
        "row_counts": row_counts,
        "manifest_sha256": _file_sha256(manifest_path),
        "image_snapshot_sha256": _file_sha256(raw_dir / "image.parquet"),
    }


def _validate_cloud_metadata(imaging_dir: Path, raw_dir: Path) -> dict[str, Any]:
    metadata_path = imaging_dir / "prototype_cloud_metadata.parquet"
    manifest_path = imaging_dir / "metadata_manifest.json"
    if not metadata_path.is_file():
        raise FileNotFoundError("Bounded GCS metadata snapshot is missing.")
    manifest = _read_json(manifest_path)
    if manifest.get("transformation_version") != TRANSFORMATION_VERSION:
        raise RuntimeError("GCS metadata uses an incompatible pipeline version.")
    frame = pl.read_parquet(metadata_path)
    required_columns = {
        "img_source",
        "original_object_status",
    }
    if not required_columns.issubset(frame.columns):
        raise RuntimeError("GCS metadata is missing required source columns.")
    if frame.height != manifest.get("metadata_rows_checked") or frame.height > 60:
        raise RuntimeError("GCS metadata row count is invalid or exceeds its bound.")
    if frame.get_column("img_source").n_unique() != frame.height:
        raise RuntimeError("GCS metadata contains duplicate image sources.")
    source_hash = manifest.get("source_image_snapshot_sha256")
    if source_hash and source_hash != _file_sha256(raw_dir / "image.parquet"):
        raise RuntimeError("GCS metadata was not generated from this image snapshot.")
    return {
        "metadata_rows": frame.height,
        "manifest_sha256": _file_sha256(manifest_path),
    }


def _validate_voxel_analysis(imaging_dir: Path, raw_dir: Path) -> dict[str, Any]:
    parquet_path = imaging_dir / "voxel_analysis.parquet"
    manifest_path = imaging_dir / "voxel_analysis_manifest.json"
    if not parquet_path.is_file():
        raise FileNotFoundError("Bounded NiBabel analysis snapshot is missing.")
    manifest = _read_json(manifest_path)
    if manifest.get("transformation_version") != TRANSFORMATION_VERSION:
        raise RuntimeError("NiBabel results use an incompatible pipeline version.")
    if (
        not isinstance(manifest.get("maximum_files"), int)
        or manifest["maximum_files"] > MAX_NIFTI_FILES
        or manifest.get("files_inspected_or_skipped", MAX_NIFTI_FILES + 1) > MAX_NIFTI_FILES
        or manifest.get("maximum_download_bytes_per_file", MAX_NIFTI_BYTES + 1) > MAX_NIFTI_BYTES
        or manifest.get("maximum_voxels_per_file", MAX_NIFTI_VOXELS + 1) > MAX_NIFTI_VOXELS
    ):
        raise RuntimeError("NiBabel results exceed the approved inspection bounds.")
    frame = pl.read_parquet(parquet_path)
    results = manifest.get("results")
    if not isinstance(results, list) or len(results) != frame.height:
        raise RuntimeError("NiBabel results do not match their inspection manifest.")
    if frame.height > MAX_NIFTI_FILES:
        raise RuntimeError("NiBabel inspection contains more than three original files.")
    if "source_image_snapshot_sha256" in manifest:
        if manifest["source_image_snapshot_sha256"] != _file_sha256(raw_dir / "image.parquet"):
            raise RuntimeError("NiBabel results do not match this image snapshot.")

    metadata = pl.read_parquet(imaging_dir / "prototype_cloud_metadata.parquet")
    metadata_by_source = {
        str(row["img_source"]): row for row in metadata.to_dicts()
    }
    for result in results:
        if not isinstance(result, dict):
            raise RuntimeError("NiBabel manifest contains an invalid result record.")
        source = str(result.get("img_source", ""))
        record = metadata_by_source.get(source)
        if record is None:
            raise RuntimeError("NiBabel results reference an unknown GCS source.")
        expected_md5 = record.get("original_md5_hash")
        observed_md5 = result.get("download_md5_hex")
        if expected_md5 and observed_md5:
            try:
                expected_hex = base64.b64decode(str(expected_md5), validate=True).hex()
            except (ValueError, binascii.Error) as error:
                raise RuntimeError("GCS metadata contains an invalid checksum.") from error
            if expected_hex != observed_md5:
                raise RuntimeError("NiBabel checksum does not match the current GCS metadata.")
        expected_size = record.get("original_size_bytes")
        actual_size = result.get("downloaded_bytes")
        if expected_size is not None and actual_size is not None:
            if int(expected_size) != int(actual_size):
                raise RuntimeError("NiBabel file size does not match the current GCS metadata.")
    return {
        "inspected_files": frame.height,
        "manifest_sha256": _file_sha256(manifest_path),
    }


def _copy_imaging_directory(source: Path, destination: Path) -> None:
    if source.is_dir():
        shutil.copytree(source, destination)
    else:
        destination.mkdir(parents=True)


def _prepare_data_workspace(
    workspace: Path,
    raw_dir: Path,
    imaging_dir: Path | None = None,
    copy_imaging: bool = False,
) -> Path:
    _fresh_directory(workspace, _run_workspace())
    (workspace / "raw").symlink_to(raw_dir.resolve(), target_is_directory=True)
    if imaging_dir is not None:
        if copy_imaging:
            _copy_imaging_directory(imaging_dir, workspace / "imaging")
        else:
            (workspace / "imaging").symlink_to(
                imaging_dir.resolve(), target_is_directory=True
            )
    return workspace


def _annotate_json(path: Path, provenance: dict[str, Any]) -> dict[str, Any]:
    payload = _read_json(path)
    payload["orchestration"] = provenance
    _write_json(path, payload)
    return payload


def _validate_processed_outputs(processed_dir: Path) -> dict[str, int]:
    manifest = _read_json(processed_dir / "pipeline_manifest.json")
    if manifest.get("transformation_version") != TRANSFORMATION_VERSION:
        raise RuntimeError("Generated Parquet outputs use an incompatible pipeline version.")
    dataset_counts = manifest.get("processed_datasets")
    if not isinstance(dataset_counts, dict) or not dataset_counts:
        raise RuntimeError("The Polars transformation did not produce dataset counts.")
    for name, expected_count in dataset_counts.items():
        path = processed_dir / f"{name}.parquet"
        if not path.is_file():
            raise FileNotFoundError(f"Generated Parquet dataset {name} is missing.")
        actual_count = int(pl.scan_parquet(path).select(pl.len()).collect().item())
        if actual_count != expected_count:
            raise RuntimeError(f"Generated Parquet dataset {name} failed row-count validation.")
    return {str(name): int(count) for name, count in dataset_counts.items()}


def _validate_website_outputs(
    website_dir: Path,
    source_row_counts: dict[str, int],
) -> dict[str, Any]:
    for filename in WEBSITE_ARTIFACTS:
        if not (website_dir / filename).is_file():
            raise FileNotFoundError(f"Generated website artifact {filename} is missing.")

    summary = _read_json(website_dir / "analysis_summary.json")
    manifest = _read_json(website_dir / "analysis_manifest.json")
    graph_data = _read_json(website_dir / "graph_data.json")
    query_catalog = _read_json(website_dir / "query_workbench.json")
    imaging = _read_json(website_dir / "imaging_summary.json")
    pca = _read_json(website_dir / "pca_results.json")
    quality_report = _read_json(website_dir / "data_quality_report.json")

    generated_at = manifest.get("generated_at")
    if not generated_at or summary.get("manifest", {}).get("generatedAt") != generated_at:
        raise RuntimeError("Website summary and analysis manifest are from different runs.")
    if manifest.get("source_row_counts") != source_row_counts:
        raise RuntimeError("Analysis provenance does not match the validated source snapshot.")
    if len(query_catalog.get("queries", [])) != 13:
        raise RuntimeError("The curated SQL workbench must contain all 13 saved queries.")
    if "not live" not in str(query_catalog.get("executionMode", "")).lower():
        raise RuntimeError("The SQL workbench execution mode is not clearly described.")
    if not isinstance(graph_data.get("rows"), list):
        raise RuntimeError("Graph Maker rows are missing from the generated website output.")
    if imaging.get("prototypeSourceCount", MAX_NIFTI_FILES + 1) > 60:
        raise RuntimeError("Website imaging metadata exceeds the approved bounded collection.")
    if len(imaging.get("voxelInspections", [])) > MAX_NIFTI_FILES:
        raise RuntimeError("Website imaging output contains more than three voxel inspections.")
    if summary.get("quality", {}).get("missing_field_count") is None:
        raise RuntimeError("The generated data-quality summary is missing.")
    if quality_report.get("generatedAt") != generated_at:
        raise RuntimeError("The data-quality report does not match the analysis manifest.")
    if pca.get("available"):
        scores = pca.get("scores")
        if not isinstance(scores, list) or len(scores) != pca.get("animalCount"):
            raise RuntimeError("PCA scores do not match the reported animal count.")
        if pca.get("featureCount", 0) < 1:
            raise RuntimeError("PCA is available without input features.")
        for score in scores:
            if not isinstance(score, dict) or not all(
                isinstance(score.get(component), (int, float))
                and math.isfinite(float(score[component]))
                for component in ("pc1", "pc2")
            ):
                raise RuntimeError("PCA contains an invalid component score.")
    return {
        "generated_at": str(generated_at),
        "query_count": len(query_catalog["queries"]),
        "pca_animals": int(pca.get("animalCount", 0)),
        "pca_features": int(pca.get("featureCount", 0)),
    }


def _remove_path(path: Path) -> None:
    if path.is_symlink() or path.is_file():
        path.unlink()
    elif path.is_dir():
        shutil.rmtree(path)


def _publish_directory_set(changes: list[tuple[Path, Path]], token: str) -> None:
    lock_path = DATA_DIR / ".airflow-publish.lock"
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with lock_path.open("a", encoding="utf-8") as lock_file:
        fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
        backups: list[tuple[Path, Path]] = []
        installed: list[Path] = []
        try:
            for staged_dir, destination in changes:
                if not staged_dir.is_dir() or staged_dir.is_symlink():
                    raise RuntimeError("A staged publication directory is missing or unsafe.")
                if not staged_dir.resolve().is_relative_to(REPOSITORY_ROOT.resolve()):
                    raise RuntimeError("A staged publication path is outside the repository.")
                if not destination.resolve().is_relative_to(REPOSITORY_ROOT.resolve()):
                    raise RuntimeError("A publication destination is outside the repository.")
                destination.parent.mkdir(parents=True, exist_ok=True)
                backup = destination.parent / f".{destination.name}.airflow-backup-{token}"
                if backup.exists() or backup.is_symlink():
                    raise RuntimeError("A prior Airflow publication backup requires inspection.")
                if destination.exists() or destination.is_symlink():
                    os.replace(destination, backup)
                    backups.append((backup, destination))
            for staged_dir, destination in changes:
                os.replace(staged_dir, destination)
                installed.append(destination)
        except OSError as publish_error:
            for destination in reversed(installed):
                _remove_path(destination)
            for backup, destination in reversed(backups):
                if backup.exists() or backup.is_symlink():
                    os.replace(backup, destination)
            raise RuntimeError(
                "Artifact publication failed; the prior output directories were restored."
            ) from publish_error
        except RuntimeError:
            for destination in reversed(installed):
                _remove_path(destination)
            for backup, destination in reversed(backups):
                if backup.exists() or backup.is_symlink():
                    os.replace(backup, destination)
            raise
        finally:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)

        for backup, _ in backups:
            try:
                _remove_path(backup)
            except OSError as error:
                logger.warning(
                    "Publication succeeded; rollback directory %s was retained: %s",
                    backup.name,
                    error,
                )


@dag(
    dag_id="qial_research_pipeline",
    description="Manually orchestrate the bounded, cache-aware QIAL research data pipeline.",
    start_date=datetime(2026, 1, 1, tzinfo=timezone.utc),
    schedule=None,
    catchup=False,
    max_active_runs=1,
    max_active_tasks=1,
    default_args={"owner": "qial-db", "retries": 0},
    params={
        "refresh_source": Param(
            False,
            type="boolean",
            description="Fetch a new bounded Supabase snapshot instead of reusing the validated local snapshot.",
        ),
        "refresh_cloud_metadata": Param(
            False,
            type="boolean",
            description="Refresh bounded metadata for the selected GCS imaging collection.",
        ),
        "refresh_nifti_inspection": Param(
            False,
            type="boolean",
            description="Inspect a bounded subset of original NIfTI files; never more than three.",
        ),
        "reuse_cached_outputs": Param(
            True,
            type="boolean",
            description="Reuse valid source, imaging-metadata, and NiBabel caches unless a refresh is requested.",
        ),
        "page_size": Param(
            500,
            type="integer",
            minimum=1,
            maximum=MAX_PAGE_SIZE,
            description="Supabase extraction page size; used only when refreshing source data.",
        ),
        "max_rows": Param(
            MAX_ROWS_PER_TABLE,
            type="integer",
            minimum=1,
            maximum=MAX_ROWS_PER_TABLE,
            description="Maximum rows per source table when refreshing source data.",
        ),
        "max_nifti_files": Param(
            MAX_NIFTI_FILES,
            type="integer",
            minimum=1,
            maximum=MAX_NIFTI_FILES,
            description="Maximum original NIfTI files for a requested fresh inspection.",
        ),
    },
    tags=["qial-db", "research-data", "manual"],
)
def qial_research_pipeline():
    @task(
        retries=2,
        retry_delay=timedelta(seconds=30),
        retry_exponential_backoff=True,
        max_retry_delay=timedelta(minutes=5),
        execution_timeout=timedelta(hours=2),
    )
    def extract_or_reuse_source_snapshot() -> dict[str, Any]:
        params = _context()["params"]
        refresh = bool(params["refresh_source"]) or not bool(params["reuse_cached_outputs"])
        if not refresh:
            raw_dir = DATA_DIR / "raw"
            logger.info("Reusing the local source snapshot; no Supabase requests will be made.")
            return {"raw_dir": str(raw_dir), "staged": False}

        stage_data = _fresh_directory(
            _run_workspace() / "source-data",
            DATA_DIR / ".airflow-staging",
        )
        settings = load_settings()
        staged_settings = Settings(
            settings.supabase_url,
            settings.publishable_key,
            stage_data,
            WEBSITE_OUTPUT_DIR,
        )
        extract_tables(
            staged_settings,
            max_rows=int(params["max_rows"]),
            page_size=int(params["page_size"]),
            resume=False,
        )
        logger.info("Extracted a bounded Supabase snapshot into a staged local directory.")
        return {"raw_dir": str(stage_data / "raw"), "staged": True}

    @task
    def validate_source_snapshot(snapshot: dict[str, Any]) -> dict[str, Any]:
        raw_dir = Path(str(snapshot["raw_dir"]))
        validation = _validate_source_snapshot(raw_dir)
        logger.info(
            "Validated %s reviewed source tables; source manifest SHA-256 %s.",
            len(validation["row_counts"]),
            validation["manifest_sha256"],
        )
        return {
            "raw_dir": str(raw_dir),
            "staged": bool(snapshot["staged"]),
            **validation,
        }

    @task(
        retries=2,
        retry_delay=timedelta(seconds=30),
        retry_exponential_backoff=True,
        max_retry_delay=timedelta(minutes=5),
        execution_timeout=timedelta(hours=1),
    )
    def retrieve_or_reuse_cloud_metadata(
        source: dict[str, Any],
    ) -> dict[str, Any]:
        params = _context()["params"]
        refresh = (
            bool(params["refresh_cloud_metadata"])
            or not bool(params["reuse_cached_outputs"])
            or bool(source["staged"])
        )
        raw_dir = Path(str(source["raw_dir"]))
        if not refresh:
            validation = _validate_cloud_metadata(DATA_DIR / "imaging", raw_dir)
            logger.info(
                "Reusing validated bounded GCS metadata (%s records); no GCS requests will be made.",
                validation["metadata_rows"],
            )
            return {
                "imaging_dir": str(DATA_DIR / "imaging"),
                "staged": False,
                "refreshed": False,
            }

        stage_data = _fresh_directory(
            _run_workspace() / "cloud-data",
            DATA_DIR / ".airflow-staging",
        )
        (stage_data / "raw").symlink_to(raw_dir.resolve(), target_is_directory=True)
        _copy_imaging_directory(DATA_DIR / "imaging", stage_data / "imaging")
        extract_cloud_metadata(Settings("", "", stage_data, WEBSITE_OUTPUT_DIR))
        cloud_manifest_path = stage_data / "imaging" / "metadata_manifest.json"
        cloud_manifest = _read_json(cloud_manifest_path)
        cloud_manifest["source_image_snapshot_sha256"] = _file_sha256(
            raw_dir / "image.parquet"
        )
        cloud_manifest["airflow_run_token"] = _run_token()
        _write_json(cloud_manifest_path, cloud_manifest)
        validation = _validate_cloud_metadata(stage_data / "imaging", raw_dir)
        logger.info(
            "Refreshed and validated bounded GCS metadata (%s records).",
            validation["metadata_rows"],
        )
        return {
            "imaging_dir": str(stage_data / "imaging"),
            "staged": True,
            "refreshed": True,
        }

    @task(
        retries=2,
        retry_delay=timedelta(seconds=30),
        retry_exponential_backoff=True,
        max_retry_delay=timedelta(minutes=5),
        execution_timeout=timedelta(hours=1),
    )
    def inspect_or_reuse_bounded_nifti(
        source: dict[str, Any],
        cloud: dict[str, Any],
    ) -> dict[str, Any]:
        params = _context()["params"]
        refresh = (
            bool(params["refresh_nifti_inspection"])
            or not bool(params["reuse_cached_outputs"])
        )
        raw_dir = Path(str(source["raw_dir"]))
        cloud_dir = Path(str(cloud["imaging_dir"]))
        if not refresh:
            validation = _validate_voxel_analysis(cloud_dir, raw_dir)
            logger.info(
                "Reusing validated bounded NiBabel results (%s files); no NIfTI downloads will be made.",
                validation["inspected_files"],
            )
            return {
                "imaging_dir": str(cloud_dir),
                "staged": bool(cloud["staged"]),
                "refreshed": False,
            }

        stage_data = _fresh_directory(
            _run_workspace() / "nifti-data",
            DATA_DIR / ".airflow-staging",
        )
        (stage_data / "raw").symlink_to(raw_dir.resolve(), target_is_directory=True)
        _copy_imaging_directory(cloud_dir, stage_data / "imaging")
        inspect_imaging_subset(
            Settings("", "", stage_data, WEBSITE_OUTPUT_DIR),
            max_files=int(params["max_nifti_files"]),
        )
        manifest_path = stage_data / "imaging" / "voxel_analysis_manifest.json"
        manifest = _read_json(manifest_path)
        manifest["source_image_snapshot_sha256"] = _file_sha256(
            raw_dir / "image.parquet"
        )
        manifest["source_cloud_metadata_manifest_sha256"] = _file_sha256(
            stage_data / "imaging" / "metadata_manifest.json"
        )
        manifest["airflow_run_token"] = _run_token()
        _write_json(manifest_path, manifest)
        validation = _validate_voxel_analysis(stage_data / "imaging", raw_dir)
        logger.info(
            "Refreshed bounded NiBabel inspection (%s files; maximum three).",
            validation["inspected_files"],
        )
        return {
            "imaging_dir": str(stage_data / "imaging"),
            "staged": True,
            "refreshed": True,
        }

    @task(execution_timeout=timedelta(hours=2))
    def run_polars_transformations(
        source: dict[str, Any],
        cloud: dict[str, Any],
        nifti: dict[str, Any],
    ) -> dict[str, Any]:
        token = _run_token()
        raw_dir = Path(str(source["raw_dir"]))
        imaging_dir = Path(str(nifti["imaging_dir"]))
        transform_data = _prepare_data_workspace(
            _run_workspace() / "transform-data",
            raw_dir,
            imaging_dir,
        )
        website_stage_root = WEBSITE_OUTPUT_DIR.parent / ".airflow-staging"
        website_stage = _fresh_directory(
            website_stage_root / token / "analysis",
            website_stage_root,
        )
        environment = os.environ.copy()
        environment["QIAL_PIPELINE_DATA_DIR"] = str(transform_data)
        environment["QIAL_ANALYSIS_OUTPUT_DIR"] = str(website_stage)
        command = [sys.executable, "-m", "qial_pipeline.cli", "transform"]
        logger.info("Running the existing qial-pipeline transform command in staged output paths.")
        subprocess.run(
            command,
            cwd=REPOSITORY_ROOT,
            env=environment,
            check=True,
        )

        provenance = {
            "orchestrator": "Apache Airflow",
            "dag_id": "qial_research_pipeline",
            "run_token": token,
            "source_snapshot_sha256": source["manifest_sha256"],
            "source_refresh": bool(source["staged"]),
            "cloud_metadata_refresh": bool(cloud["refreshed"]),
            "nifti_inspection_refresh": bool(nifti["refreshed"]),
            "cache_reuse_enabled": bool(_context()["params"]["reuse_cached_outputs"]),
            "bounded_parameters": {
                "max_rows": int(_context()["params"]["max_rows"]),
                "page_size": int(_context()["params"]["page_size"]),
                "max_nifti_files": int(_context()["params"]["max_nifti_files"]),
            },
        }
        analysis_manifest = _annotate_json(
            website_stage / "analysis_manifest.json", provenance
        )
        summary = _annotate_json(
            website_stage / "analysis_summary.json", provenance
        )
        pipeline_manifest = _annotate_json(
            transform_data / "processed" / "pipeline_manifest.json",
            provenance,
        )
        summary_manifest = summary.get("manifest")
        if not isinstance(summary_manifest, dict):
            raise RuntimeError("Generated analysis summary has no provenance manifest.")
        summary_manifest["orchestration"] = provenance
        _write_json(website_stage / "analysis_summary.json", summary)

        _write_json(
            website_stage / "data_quality_report.json",
            {
                "schemaVersion": 1,
                "generatedAt": analysis_manifest["generated_at"],
                "sourceRowCounts": analysis_manifest["source_row_counts"],
                "quality": summary["quality"],
                "limitations": analysis_manifest.get("limitations", []),
                "orchestration": provenance,
            },
        )
        logger.info(
            "Polars transformations generated %s Parquet datasets and staged website JSON artifacts.",
            len(pipeline_manifest.get("processed_datasets", {})),
        )
        return {
            "processed_dir": str(transform_data / "processed"),
            "website_dir": str(website_stage),
            "source_row_counts": source["row_counts"],
            "raw_dir": str(raw_dir),
            "raw_staged": bool(source["staged"]),
            "imaging_dir": str(imaging_dir),
            "imaging_staged": bool(nifti["staged"]),
        }

    @task
    def validate_generated_artifacts(bundle: dict[str, Any]) -> dict[str, Any]:
        processed_counts = _validate_processed_outputs(
            Path(str(bundle["processed_dir"]))
        )
        website_results = _validate_website_outputs(
            Path(str(bundle["website_dir"])),
            bundle["source_row_counts"],
        )
        logger.info(
            "Validated %s Parquet datasets, %s website artifacts, 13 saved SQL results, and PCA outputs.",
            len(processed_counts),
            len(WEBSITE_ARTIFACTS),
        )
        return {
            **bundle,
            "processed_dataset_count": len(processed_counts),
            **website_results,
        }

    @task
    def publish_validated_artifacts(bundle: dict[str, Any]) -> None:
        token = _run_token()
        changes: list[tuple[Path, Path]] = []
        if bundle["raw_staged"]:
            changes.append((Path(str(bundle["raw_dir"])), DATA_DIR / "raw"))
        if bundle["imaging_staged"]:
            changes.append((Path(str(bundle["imaging_dir"])), DATA_DIR / "imaging"))
        changes.extend(
            [
                (Path(str(bundle["processed_dir"])), DATA_DIR / "processed"),
                (Path(str(bundle["website_dir"])), WEBSITE_OUTPUT_DIR),
            ]
        )
        _publish_directory_set(changes, token)
        for staging_root in (
            _run_workspace(),
            WEBSITE_OUTPUT_DIR.parent / ".airflow-staging" / token,
        ):
            if staging_root.exists():
                try:
                    shutil.rmtree(staging_root)
                except OSError as error:
                    logger.warning(
                        "Publication succeeded; staging directory %s was retained: %s",
                        staging_root.name,
                        error,
                    )
        logger.info(
            "Published validated analysis artifacts for %s; %s Parquet datasets and %s SQL queries.",
            bundle["generated_at"],
            bundle["processed_dataset_count"],
            bundle["query_count"],
        )

    source = extract_or_reuse_source_snapshot()
    validated_source = validate_source_snapshot(source)
    cloud = retrieve_or_reuse_cloud_metadata(validated_source)
    nifti = inspect_or_reuse_bounded_nifti(validated_source, cloud)
    generated = run_polars_transformations(validated_source, cloud, nifti)
    validated = validate_generated_artifacts(generated)
    publish_validated_artifacts(validated)


qial_research_pipeline()
