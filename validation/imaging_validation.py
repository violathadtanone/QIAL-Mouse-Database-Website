"""Inspect active GCS paths and explicit small samples. Never reads archives.

Run: python -m validation.imaging_validation --sample N58361_fa
Optional: --nifti A22011003_T1map.nii.gz (compressed limit 8 MiB).
"""

import argparse
import base64
from collections import Counter
import gzip
import hashlib
import io
import math
import re
import struct
from urllib.parse import quote, urlencode
from .http_client import ReadError, read_bytes, read_json, write_report
from .supabase_validation import FIELDS, read_table

BUCKET = "qial-mri-data"
PREFIX = "completedfiles/azurefiles/"
API = f"https://storage.googleapis.com/storage/v1/b/{BUCKET}/o"
ACTIVE_FOLDERS = {"nifti", "thumbnails", "precomputed"}


def resource_url(path):
    parts = path.split("/")
    if (
        parts[0] not in ACTIVE_FOLDERS
        or any(part in (".", "..", "") for part in parts)
        or "\\" in path
    ):
        raise ValueError("Only explicit active imaging paths are supported")
    return f"{API}/{quote(PREFIX + path, safe='')}?alt=media"


def inventory(folder):
    if folder not in ACTIVE_FOLDERS:
        raise ValueError("Archive inventory is outside the validation scope")
    items, directories, token = {}, set(), None
    for _ in range(30):
        params = {
            "prefix": PREFIX + folder + "/",
            "delimiter": "/",
            "maxResults": 1000,
            "fields": "nextPageToken,prefixes,items(name,size,md5Hash)",
        }
        if token:
            params["pageToken"] = token
        data, _ = read_json(API + "?" + urlencode(params))
        items.update({item["name"]: item for item in data.get("items", [])})
        directories.update(data.get("prefixes", []))
        token = data.get("nextPageToken")
        if not token:
            return items, directories
    raise ValueError("Inventory pagination budget exceeded; refusing partial results")


def precomputed_sample(name):
    if "/" in name or "\\" in name or name in (".", ".."):
        raise ValueError("A source name, not a path, is required")
    info, _ = read_json(resource_url(f"precomputed/{name}/info"))
    norm, _ = read_json(resource_url(f"precomputed/{name}/norm.json"))
    scale = info["scales"][-1]
    extents = [min(a, b) for a, b in zip(scale["size"], scale["chunk_sizes"][0])]
    offsets = scale.get("voxel_offset", [0, 0, 0])
    chunk_key = "_".join(
        f"{start}-{start + length}" for start, length in zip(offsets, extents)
    )
    chunk, _ = read_bytes(
        resource_url(f"precomputed/{name}/{scale['key']}/{chunk_key}"),
        max_bytes=2 * 1024 * 1024,
    )
    result = {
        "source": name,
        "type": info["type"],
        "scales": len(info["scales"]),
        "chunk_bytes": len(chunk),
        "normalization_available": all(
            field in norm for field in ("min", "max", "lower", "upper")
        ),
    }
    if scale["encoding"] == "raw":
        widths = {"float32": 4, "uint8": 1, "uint16": 2, "uint32": 4, "uint64": 8}
        result["chunk_size_matches"] = (
            len(chunk)
            == math.prod(extents) * info["num_channels"] * widths[info["data_type"]]
        )
        if not result["chunk_size_matches"]:
            raise ValueError("Sample raw chunk has an unexpected byte length")
    if info["type"] == "segmentation" and info.get("segment_properties"):
        props, _ = read_json(
            resource_url(f"precomputed/{name}/{info['segment_properties']}/info")
        )
        result["segment_property_ids"] = len(props.get("inline", {}).get("ids", []))
    return result


def nifti_header(compressed, expected_md5=None):
    with gzip.GzipFile(fileobj=io.BytesIO(compressed)) as stream:
        raw = stream.read(64 * 1024 * 1024 + 1)
    if len(raw) > 64 * 1024 * 1024:
        raise ValueError("Uncompressed NIfTI exceeds the selected sample budget")
    if len(raw) < 352:
        raise ValueError("Incomplete NIfTI header")
    endian = "<" if struct.unpack("<i", raw[:4])[0] == 348 else ">"
    if struct.unpack(endian + "i", raw[:4])[0] != 348 or raw[344:348] != b"n+1\0":
        raise ValueError("Expected a single-file NIfTI-1 volume")
    digest = base64.b64encode(hashlib.md5(compressed).digest()).decode()
    if expected_md5 and expected_md5 != digest:
        raise ValueError("Downloaded sample does not match the GCS MD5")
    return {
        "compressed_bytes": len(compressed),
        "gzip_integrity_valid": True,
        "md5_matches_gcs": digest == expected_md5 if expected_md5 else None,
        "dimensions": struct.unpack(endian + "8h", raw[40:56]),
        "voxel_dimensions": struct.unpack(endian + "8f", raw[76:108]),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--sample",
        action="append",
        default=[],
        help="Explicit precomputed source, at most five",
    )
    parser.add_argument(
        "--nifti", help="One explicit original filename; at most 8 MiB compressed"
    )
    parser.add_argument("--output", default="artifacts/validation/imaging.json")
    args = parser.parse_args()
    if len(args.sample) > 5:
        parser.error("At most five precomputed samples are permitted")
    images = read_table("Image", FIELDS["Image"])
    inventories = {folder: inventory(folder) for folder in sorted(ACTIVE_FOLDERS)}
    precomputed = inventories["precomputed"][1]
    missing = [
        row
        for row in images
        if PREFIX + "precomputed/" + row["img_source"] + "/" not in precomputed
    ]
    names = {
        path.removeprefix(PREFIX + "precomputed/").rstrip("/") for path in precomputed
    }

    def normalize(name):
        return re.sub(
            r"[^a-z0-9]",
            "",
            re.sub(r"\.(nii\.gz|nii|gz)$", "", name, flags=re.I).lower(),
        )

    normalized = {normalize(name) for name in names}
    report = {
        "image_records": len(images),
        "missing_precomputed_records": len(missing),
        "missing_distinct_sources": len({row["img_source"] for row in missing}),
        "missing_by_label": dict(Counter(row["label"] for row in missing)),
        "normalized_alternate_matches": sum(
            normalize(name) in normalized
            for name in {row["img_source"] for row in missing}
        ),
        "missing_original_records": sum(
            PREFIX + "nifti/" + row["img_source"] + "." + row["file_type"]
            not in inventories["nifti"][0]
            for row in images
        ),
        "missing_thumbnail_references": sum(
            PREFIX + "thumbnails/" + row[field] not in inventories["thumbnails"][0]
            for row in images
            for field in ("thumbnail_l", "thumbnail_f", "thumbnail_r")
            if row[field]
        ),
        "samples": [],
        "scope": "Active paths only; archive contents and source data unchanged",
    }
    failed = False
    for name in args.sample:
        try:
            report["samples"].append(precomputed_sample(name))
        except (ReadError, ValueError) as error:
            report["samples"].append({"source": name, "error": str(error)})
            failed = True
    if args.nifti:
        metadata = inventories["nifti"][0].get(PREFIX + "nifti/" + args.nifti)
        if not metadata or int(metadata["size"]) > 8 * 1024 * 1024:
            raise ValueError("Choose an existing original below the 8 MiB sample limit")
        body, _ = read_bytes(resource_url("nifti/" + args.nifti))
        report["nifti_sample"] = nifti_header(body, metadata.get("md5Hash"))
    write_report(report, args.output)
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
