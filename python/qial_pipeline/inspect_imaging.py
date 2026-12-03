import base64
import hashlib
import json
import math
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

import httpx
import nibabel as nib
import numpy as np
import polars as pl

from . import TRANSFORMATION_VERSION
from .cloud_metadata import GCS_BUCKET, GCS_PREFIX, KNOWN_ZERO_VOLUME
from .config import Settings


MAX_DOWNLOAD_BYTES = 100 * 1024 * 1024
MAX_VOXELS = 30_000_000
CHUNK_VOXELS = 2_000_000
PREFERRED_SOURCES = ("N58361_fa", "A21090610_T1", KNOWN_ZERO_VOLUME)


def _download_original(
    client: httpx.Client,
    source: str,
    file_type: str,
    expected_size: int | None,
    expected_md5: str | None,
    destination: Path,
) -> tuple[int, str | None]:
    if not source or any(character in source for character in ("/", "\\", "\x00")):
        raise ValueError("An imaging source name is not a safe object identifier.")
    if not file_type or any(character in file_type for character in ("/", "\\", "\x00")):
        raise ValueError("An imaging file type is not a safe object suffix.")
    if expected_size is not None and expected_size > MAX_DOWNLOAD_BYTES:
        raise ValueError(
            f"{source} exceeds the {MAX_DOWNLOAD_BYTES // (1024 * 1024)} MB download limit."
        )
    object_name = f"{GCS_PREFIX}nifti/{source}.{file_type}"
    url = f"https://storage.googleapis.com/{GCS_BUCKET}/{quote(object_name, safe='/')}"
    digest = hashlib.md5(usedforsecurity=False)
    downloaded = 0
    try:
        with client.stream("GET", url) as response:
            if not response.is_success:
                raise RuntimeError(
                    f"Original imaging download failed for {source} (HTTP {response.status_code})."
                )
            with destination.open("wb") as file:
                for chunk in response.iter_bytes():
                    downloaded += len(chunk)
                    if downloaded > MAX_DOWNLOAD_BYTES:
                        raise RuntimeError(
                            f"{source} exceeded the {MAX_DOWNLOAD_BYTES // (1024 * 1024)} MB download limit."
                        )
                    digest.update(chunk)
                    file.write(chunk)
    except httpx.HTTPError as error:
        raise RuntimeError(
            f"Original imaging download failed for {source}; check network connectivity."
        ) from error
    if expected_size is not None and downloaded != expected_size:
        raise RuntimeError(
            f"Downloaded byte count for {source} did not match its GCS metadata."
        )
    if expected_md5 and base64.b64encode(digest.digest()).decode("ascii") != expected_md5:
        raise RuntimeError(f"Downloaded checksum for {source} did not match GCS metadata.")
    return downloaded, digest.hexdigest()


def _voxel_statistics(data: np.ndarray) -> dict[str, int | float | None]:
    finite_count = 0
    zero_count = 0
    minimum = math.inf
    maximum = -math.inf
    flat = data.reshape(-1)
    for offset in range(0, flat.size, CHUNK_VOXELS):
        chunk = flat[offset : offset + CHUNK_VOXELS]
        finite_mask = np.isfinite(chunk)
        finite_count += int(finite_mask.sum())
        zero_count += int(np.count_nonzero(chunk == 0))
        finite_values = chunk[finite_mask]
        if finite_values.size:
            minimum = min(minimum, float(finite_values.min()))
            maximum = max(maximum, float(finite_values.max()))
    return {
        "finite_voxel_count": finite_count,
        "non_finite_voxel_count": int(data.size - finite_count),
        "zero_voxel_count": zero_count,
        "finite_nonzero_voxel_count": int(finite_count - zero_count),
        "intensity_min": minimum if math.isfinite(minimum) else None,
        "intensity_max": maximum if math.isfinite(maximum) else None,
    }


def _inspect_file(
    image: dict[str, object], temporary_dir: Path, client: httpx.Client
) -> dict[str, object]:
    source = str(image["img_source"])
    file_type = str(image.get("original_file_type") or image.get("file_type") or "")
    size_value = image.get("original_size_bytes")
    expected_size = int(size_value) if size_value is not None else None
    expected_md5 = image.get("original_md5_hash")
    if expected_size is not None and expected_size > MAX_DOWNLOAD_BYTES:
        return {
            "img_source": source,
            "status": "skipped_size_limit",
            "original_size_bytes": expected_size,
            "limitations": "Original file exceeds the 100 MiB inspection limit.",
        }

    path = temporary_dir / f"source-{len(list(temporary_dir.iterdir()))}.{file_type}"
    downloaded_bytes, checksum = _download_original(
        client,
        source,
        file_type,
        expected_size,
        str(expected_md5) if expected_md5 else None,
        path,
    )
    image_volume = nib.load(str(path))
    shape = tuple(int(size) for size in image_volume.shape)
    voxel_count = math.prod(shape)
    if len(shape) != 3:
        return {
            "img_source": source,
            "status": "skipped_non_3d",
            "shape_voxels": list(shape),
            "downloaded_bytes": downloaded_bytes,
            "download_md5_hex": checksum,
            "limitations": "Voxel summaries are limited to three-dimensional NIfTI volumes.",
        }
    if voxel_count > MAX_VOXELS:
        return {
            "img_source": source,
            "status": "skipped_voxel_limit",
            "shape_voxels": list(shape),
            "voxel_count": voxel_count,
            "downloaded_bytes": downloaded_bytes,
            "download_md5_hex": checksum,
            "limitations": "Volume exceeds the 30 million voxel analysis limit.",
        }

    data = np.asanyarray(image_volume.dataobj)
    stats = _voxel_statistics(data)
    spatial_units, _ = image_volume.header.get_xyzt_units()
    return {
        "img_source": source,
        "status": "inspected",
        "in_prototype_collection": bool(image.get("in_prototype_collection")),
        "nifti_shape_voxels": list(shape),
        "nifti_voxel_spacing": [
            float(value) for value in image_volume.header.get_zooms()[:3]
        ],
        "nifti_spatial_unit": spatial_units,
        "nifti_stored_dtype": str(image_volume.header.get_data_dtype()),
        "downloaded_bytes": downloaded_bytes,
        "download_md5_hex": checksum,
        **stats,
        "limitations": "Voxel counts and intensity range describe this inspected original file only.",
    }


def inspect_imaging_subset(
    settings: Settings,
    max_files: int = 3,
    maximum_size_bytes: int = MAX_DOWNLOAD_BYTES,
) -> dict[str, object]:
    if max_files < 1 or max_files > len(PREFERRED_SOURCES):
        raise ValueError("max_files must be between 1 and 3.")
    metadata_path = settings.data_dir / "imaging" / "prototype_cloud_metadata.parquet"
    if not metadata_path.is_file():
        raise FileNotFoundError("Run bounded GCS metadata extraction before NiBabel inspection.")
    metadata = pl.read_parquet(metadata_path)
    if "original_file_type" not in metadata.columns:
        image_path = settings.data_dir / "raw" / "image.parquet"
        image_types = pl.read_parquet(image_path).select("image_id", "file_type")
        metadata = metadata.join(image_types, on="image_id", how="left")
    available = metadata.filter(
        (pl.col("original_object_status") == "available")
        & (
            pl.col("in_prototype_collection")
            | (pl.col("img_source") == KNOWN_ZERO_VOLUME)
        )
    )
    candidates = available.to_dicts()
    by_source = {str(row["img_source"]): row for row in candidates}
    ordered = [by_source[source] for source in PREFERRED_SOURCES if source in by_source]
    ordered.extend(
        row for row in candidates if str(row["img_source"]) not in set(PREFERRED_SOURCES)
    )
    max_file_size = min(maximum_size_bytes, MAX_DOWNLOAD_BYTES)
    if max_file_size != MAX_DOWNLOAD_BYTES:
        oversized = [
            row
            for row in ordered
            if row.get("original_size_bytes") is not None
            and int(row["original_size_bytes"]) > max_file_size
        ]
        ordered = [row for row in ordered if row not in oversized]
    subset = ordered[:max_files]
    if not subset:
        raise RuntimeError("No accessible prototype original files are eligible for NiBabel inspection.")

    imaging_dir = settings.data_dir / "imaging"
    imaging_dir.mkdir(parents=True, exist_ok=True)
    results: list[dict[str, object]] = []
    with tempfile.TemporaryDirectory(prefix="nibabel-inspection-", dir=imaging_dir) as temporary:
        with httpx.Client(timeout=httpx.Timeout(120.0)) as client:
            for row in subset:
                result = _inspect_file(row, Path(temporary), client)
                results.append(result)
                print(f"NiBabel {result['status']}: {result['img_source']}")

    result_frame = pl.DataFrame(results, infer_schema_length=None, strict=False)
    result_frame.write_parquet(
        imaging_dir / "voxel_analysis.parquet", compression="zstd"
    )
    manifest = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "transformation_version": TRANSFORMATION_VERSION,
        "files_inspected_or_skipped": len(results),
        "maximum_files": max_files,
        "maximum_download_bytes_per_file": max_file_size,
        "maximum_voxels_per_file": MAX_VOXELS,
        "results": results,
        "limitations": [
            "Only a bounded subset of original NIfTI files is downloaded; the full 46-source set and full database are not downloaded.",
            "GCS object size and checksum are cloud metadata; dimensions and voxel statistics are obtained from the downloaded NIfTI.",
            "Voxel statistics apply only to the inspected files and do not characterize all studies or modalities.",
        ],
    }
    (imaging_dir / "voxel_analysis_manifest.json").write_text(
        json.dumps(manifest, indent=2, allow_nan=False), encoding="utf-8"
    )
    return manifest
