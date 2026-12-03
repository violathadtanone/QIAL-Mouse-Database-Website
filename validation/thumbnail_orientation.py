"""Inspect bounded NIfTI header ranges without downloading or reorienting volumes.

Run: python -m validation.thumbnail_orientation --source N58361_fa
Reports declared voxel-axis directions only; it does not certify thumbnail planes.
"""

import argparse
import gzip
import io
import math
import struct
from .http_client import read_bytes, write_report
from .imaging_validation import resource_url


def axis_directions(matrix):
    """Return exact axis-aligned RAS directions, or None for oblique/invalid axes."""
    positive, negative = "RAS", "LPI"
    directions, used = [], set()
    for column in range(3):
        values = [matrix[row][column] for row in range(3)]
        if not all(math.isfinite(value) for value in values):
            return None
        axis = max(range(3), key=lambda index: abs(values[index]))
        magnitude = abs(values[axis])
        if (
            magnitude < 1e-8
            or axis in used
            or any(
                abs(value) > magnitude * 1e-4
                for index, value in enumerate(values)
                if index != axis
            )
        ):
            return None
        used.add(axis)
        directions.append(positive[axis] if values[axis] > 0 else negative[axis])
    return directions


def orientation_header(header):
    if len(header) < 348:
        raise ValueError("Incomplete NIfTI-1 header")
    endian = "<" if struct.unpack_from("<i", header)[0] == 348 else ">"
    if struct.unpack_from(endian + "i", header)[0] != 348:
        raise ValueError("Only NIfTI-1 headers are supported by this check")
    dims = struct.unpack_from(endian + "8h", header, 40)
    pixdim = struct.unpack_from(endian + "8f", header, 76)
    qcode, scode = struct.unpack_from(endian + "2h", header, 252)
    sform = [
        list(struct.unpack_from(endian + "4f", header, offset))
        for offset in (280, 296, 312)
    ]
    b, c, d = struct.unpack_from(endian + "3f", header, 256)
    norm = b * b + c * c + d * d
    if norm > 1:
        scale = math.sqrt(norm)
        b, c, d = b / scale, c / scale, d / scale
    a = math.sqrt(max(0, 1 - norm))
    rotation = [
        [a * a + b * b - c * c - d * d, 2 * b * c - 2 * a * d, 2 * b * d + 2 * a * c],
        [2 * b * c + 2 * a * d, a * a + c * c - b * b - d * d, 2 * c * d - 2 * a * b],
        [2 * b * d - 2 * a * c, 2 * c * d + 2 * a * b, a * a + d * d - c * c - b * b],
    ]
    spacing = [
        abs(pixdim[1]),
        abs(pixdim[2]),
        abs(pixdim[3]) * (-1 if pixdim[0] < 0 else 1),
    ]
    qform = [
        [rotation[row][column] * spacing[column] for column in range(3)]
        for row in range(3)
    ]
    qaxes = axis_directions(qform) if qcode else None
    saxes = axis_directions(sform) if scode else None
    return {
        "dimensions": dims[1 : dims[0] + 1],
        "voxel_spacing": pixdim[1:4],
        "qform_code": qcode,
        "sform_code": scode,
        "qform_axis_directions_if_axis_aligned": qaxes,
        "sform_axis_directions_if_axis_aligned": saxes,
        "qform_sform_axis_disagreement": bool(qcode and scode and qaxes != saxes),
        "sform_rows": sform if scode else None,
        "legacy_slice_indices": {
            "_l": dims[1] // 2,
            "_f": dims[2] // 2,
            "_r": dims[1] // 2,
        },
        "legacy_r_is_axis_2_center": dims[1] // 2 == dims[3] // 2,
        "legacy_r_within_bounds": dims[1] // 2 < dims[3],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source",
        action="append",
        required=True,
        help="Existing source stem, at most eight",
    )
    parser.add_argument(
        "--output", default="artifacts/validation/thumbnail-orientation.json"
    )
    args = parser.parse_args()
    if len(args.source) > 8:
        parser.error("At most eight header samples are allowed")
    samples = []
    for source in args.source:
        body, _ = read_bytes(
            resource_url(f"nifti/{source}.nii.gz"),
            headers={"Range": "bytes=0-65535"},
            max_bytes=65536,
        )
        with gzip.GzipFile(fileobj=io.BytesIO(body)) as stream:
            header = stream.read(352)
        samples.append(
            {
                "source": source,
                "compressed_range_bytes": len(body),
                **orientation_header(header),
            }
        )
    write_report(
        {
            "samples": samples,
            "scope": "Header ranges only; no voxel arrays, archive access, or data changes",
            "thumbnail_planes_certified": False,
            "reason": "Declared affines alone do not certify the generation provenance and anatomical plane of existing cloud thumbnails.",
        },
        args.output,
    )


if __name__ == "__main__":
    main()
