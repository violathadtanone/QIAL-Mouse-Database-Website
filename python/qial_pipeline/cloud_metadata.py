import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

import httpx
import polars as pl

from . import TRANSFORMATION_VERSION
from .config import REPOSITORY_ROOT, Settings


GCS_BUCKET = "qial-mri-data"
GCS_PREFIX = "completedfiles/azurefiles/"
GCS_API = "https://storage.googleapis.com/storage/v1"
MAX_METADATA_BYTES = 512_000
KNOWN_ZERO_VOLUME = "A21090607_T1map"


def _gcs_json(client: httpx.Client, object_name: str) -> dict[str, object] | None:
    url = f"{GCS_API}/b/{GCS_BUCKET}/o/{quote(object_name, safe='')}"
    try:
        response = client.get(
            url,
            params={"alt": "media"},
        )
    except httpx.HTTPError as error:
        raise RuntimeError("Google Cloud Storage metadata request failed.") from error
    if response.status_code == 404:
        return None
    if not response.is_success:
        raise RuntimeError(
            f"Google Cloud Storage metadata request failed (HTTP {response.status_code})."
        )
    if len(response.content) > MAX_METADATA_BYTES:
        raise RuntimeError("Cloud metadata exceeded the 512 KB safety limit.")
    try:
        value = response.json()
    except ValueError as error:
        raise RuntimeError("Google Cloud Storage returned invalid JSON metadata.") from error
    if not isinstance(value, dict):
        raise RuntimeError("Google Cloud Storage returned an unexpected metadata shape.")
    return value


def _object_metadata(client: httpx.Client, object_name: str) -> dict[str, object] | None:
    url = f"{GCS_API}/b/{GCS_BUCKET}/o/{quote(object_name, safe='')}"
    try:
        response = client.get(
            url,
            params={"fields": "name,size,contentType,md5Hash,crc32c,updated"},
        )
    except httpx.HTTPError as error:
        raise RuntimeError("Google Cloud Storage object lookup failed.") from error
    if response.status_code == 404:
        return None
    if not response.is_success:
        raise RuntimeError(
            f"Google Cloud Storage object lookup failed (HTTP {response.status_code})."
        )
    try:
        value = response.json()
    except ValueError as error:
        raise RuntimeError("Google Cloud Storage returned invalid object metadata.") from error
    if not isinstance(value, dict):
        raise RuntimeError("Google Cloud Storage returned an unexpected object metadata shape.")
    return value


def _numeric(value: object) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if number == number else None


def _inspect_record(
    client: httpx.Client,
    image: dict[str, object],
    in_prototype_collection: bool,
) -> dict[str, object]:
    source = str(image["img_source"])
    file_type = str(image.get("file_type") or "")
    row: dict[str, object] = {
        "image_id": image.get("image_id"),
        "img_source": source,
        "in_prototype_collection": in_prototype_collection,
        "original_file_type": file_type,
        "database_precomputed_flag": str(image.get("precomputed", "")).lower()
        in {"true", "1", "t"},
        "original_object_status": "not_checked",
        "original_size_bytes": None,
        "original_content_type": None,
        "original_md5_hash": None,
        "original_crc32c": None,
        "precomputed_info_status": "not_requested",
        "precomputed_available": False,
        "volume_type": None,
        "data_type": None,
        "num_channels": None,
        "dimensions_voxels": None,
        "voxel_spacing_um": None,
        "normalization_status": "not_applicable",
        "normalization_min": None,
        "normalization_max": None,
        "normalization_lower": None,
        "normalization_upper": None,
    }

    if file_type and "/" not in file_type and "\\" not in file_type:
        original = _object_metadata(
            client,
            f"{GCS_PREFIX}nifti/{source}.{file_type}",
        )
        if original is None:
            row["original_object_status"] = "missing"
        else:
            row.update(
                {
                    "original_object_status": "available",
                    "original_size_bytes": _numeric(original.get("size")),
                    "original_content_type": original.get("contentType"),
                    "original_md5_hash": original.get("md5Hash"),
                    "original_crc32c": original.get("crc32c"),
                }
            )
    else:
        row["original_object_status"] = "invalid_filename_metadata"

    if not row["database_precomputed_flag"]:
        return row

    info = _gcs_json(client, f"{GCS_PREFIX}precomputed/{source}/info")
    if info is None:
        row["precomputed_info_status"] = "missing"
        return row
    scales = info.get("scales")
    scale = scales[0] if isinstance(scales, list) and scales else None
    if not isinstance(scale, dict):
        row["precomputed_info_status"] = "invalid"
        return row

    dimensions = scale.get("size")
    resolution = scale.get("resolution")
    row.update(
        {
            "precomputed_info_status": "available",
            "precomputed_available": True,
            "volume_type": info.get("type"),
            "data_type": info.get("data_type"),
            "num_channels": info.get("num_channels"),
            "dimensions_voxels": json.dumps(dimensions) if isinstance(dimensions, list) else None,
            "voxel_spacing_um": (
                json.dumps([_numeric(value) / 1000 for value in resolution])
                if isinstance(resolution, list)
                and len(resolution) == 3
                and all(_numeric(value) is not None for value in resolution)
                else None
            ),
        }
    )
    if info.get("type") == "segmentation":
        return row

    normalization = _gcs_json(client, f"{GCS_PREFIX}precomputed/{source}/norm.json")
    if normalization is None:
        row["normalization_status"] = "missing"
        return row
    values = {
        key: _numeric(normalization.get(key))
        for key in ("min", "max", "lower", "upper")
    }
    valid = (
        all(value is not None for value in values.values())
        and values["min"] < values["max"]
        and values["lower"] < values["upper"]
        and values["min"] <= values["lower"]
        and values["upper"] <= values["max"]
    )
    row["normalization_status"] = "available" if valid else "invalid"
    if valid:
        row.update({f"normalization_{key}": value for key, value in values.items()})
    return row


def extract_cloud_metadata(settings: Settings) -> dict[str, object]:
    images_path = settings.data_dir / "raw" / "image.parquet"
    if not images_path.is_file():
        raise FileNotFoundError("Run the bounded table extraction before GCS metadata.")

    source_manifest_path = (
        REPOSITORY_ROOT
        / "frontend"
        / "src"
        / "data"
        / "prototype_imaging_sources.json"
    )
    source_manifest = json.loads(source_manifest_path.read_text(encoding="utf-8"))
    prototype_sources = set(source_manifest["sources"])
    images = pl.read_parquet(images_path).with_columns(
        pl.col("precomputed").cast(pl.Boolean, strict=False).alias("_precomputed")
    )
    selected = (
        images.filter(
            pl.col("img_source").is_in(prototype_sources)
            & (pl.col("image_type").cast(pl.String).str.to_uppercase() == "MRI")
            & pl.col("_precomputed").fill_null(False)
        )
        .sort(["img_source", "image_id"])
        .unique(subset=["img_source"], keep="first", maintain_order=True)
    )
    selected_rows = selected.drop("_precomputed").to_dicts()
    inspected_sources = {str(row["img_source"]) for row in selected_rows}
    problematic = (
        images.filter(pl.col("img_source") == KNOWN_ZERO_VOLUME)
        .sort("image_id")
        .head(1)
        .drop("_precomputed")
        .to_dicts()
    )
    for row in problematic:
        if str(row["img_source"]) not in inspected_sources:
            selected_rows.append(row)

    records: list[dict[str, object]] = []
    with httpx.Client(timeout=httpx.Timeout(30.0)) as client:
        for image in selected_rows:
            source = str(image["img_source"])
            records.append(
                _inspect_record(client, image, source in prototype_sources)
            )
            print(f"Checked cloud metadata: {source}")

    output_dir = settings.data_dir / "imaging"
    output_dir.mkdir(parents=True, exist_ok=True)
    frame = pl.DataFrame(records, infer_schema_length=None, strict=False)
    frame.write_parquet(output_dir / "prototype_cloud_metadata.parquet", compression="zstd")
    manifest: dict[str, object] = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "transformation_version": TRANSFORMATION_VERSION,
        "prototype_sources_in_database": len(inspected_sources),
        "metadata_rows_checked": len(records),
        "volume_voxel_spacing_unit": "micrometers; precomputed resolution metadata is stored in nanometers and divided by 1000",
        "limitations": [
            "GCS object metadata contains file size and checksums, not voxel statistics.",
            "Precomputed info provides dimensions, voxel spacing and data type only.",
            "Voxel-level inspection is performed separately on a small, bounded original-file subset.",
            "This is the curated 46-source prototype collection, not the full imaging database.",
        ],
    }
    (output_dir / "metadata_manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )
    return manifest
