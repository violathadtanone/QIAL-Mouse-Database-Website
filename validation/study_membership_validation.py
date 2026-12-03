"""Reconcile study memberships, image assignments and manuscript cohort summaries.

Run from the repository root:
python -m validation.study_membership_validation --backup production-qial-backup.sql
Only GET requests and read-only backup reads are used. No research rows are saved.
"""

import argparse
from collections import Counter
from datetime import datetime
import re
import struct
from urllib.parse import quote, urlencode

from .backup_comparison import canonical, read_backup
from .http_client import read_bytes, read_json, write_report
from .supabase_validation import FIELDS, configuration, read_table
from .imaging_validation import inventory, resource_url


def histogram(rows, field):
    return dict(sorted(Counter(str(row.get(field)) for row in rows).items()))


def summarize_studies(tables):
    animals = {row["animal_id"]: row for row in tables["Animal"]}
    members = tables["AnimalStudiesJoin"]
    images = tables["Image"]
    result = {}
    for study in tables["Studies"]:
        identifier = study["study_id"]
        joins = [row for row in members if row["study_id"] == identifier]
        ids = {row["animal_id"] for row in joins if row["animal_id"] in animals}
        cohort = [animals[key] for key in sorted(ids)]
        assigned = [row for row in images if row["study_id"] == identifier]
        linked = [row for row in images if row["animal_id"] in ids]
        dates = Counter(str(row.get("createdAt", ""))[:10] for row in joins)
        batches = {}
        for day, count in sorted(dates.items()):
            times = sorted(
                row["createdAt"]
                for row in joins
                if str(row.get("createdAt", ""))[:10] == day
            )
            batches[day] = {"rows": count, "first": times[0], "last": times[-1]}
        result[study["study_name"]] = {
            "membership_rows": len(joins),
            "existing_animals": len(ids),
            "absent_animal_references": sum(
                row["animal_id"] not in animals for row in joins
            ),
            "membership_creation_batches": batches,
            "membership_creation_minutes": histogram(
                [{"minute": str(row.get("createdAt", ""))[:16]} for row in joins],
                "minute",
            ),
            "cohort_characteristics": {
                field: histogram(cohort, field)
                for field in ("sex", "diet", "genotype", "lifestyle", "source")
            },
            "directly_assigned_images": len(assigned),
            "directly_imaged_animals": len({row["animal_id"] for row in assigned}),
            "direct_image_types": histogram(assigned, "image_type"),
            "direct_image_labels": histogram(assigned, "label"),
            "images_reached_through_membership": len(linked),
            "membership_images_assigned_elsewhere": sum(
                row["study_id"] != identifier for row in linked
            ),
            "assigned_images_without_matching_membership": sum(
                row["animal_id"] not in ids for row in assigned
            ),
        }
    result["ct_records"] = [
        {
            key: row.get(key)
            for key in (
                "img_source",
                "animal_id",
                "study_id",
                "image_type",
                "label",
                "vivo_status",
            )
        }
        for row in images
        if row.get("image_type") == "CT"
    ]
    return result


def molecular_availability():
    """Counts and schema fields only; do not retrieve subject-level expression matrices."""
    url, headers = configuration()
    report = {}
    for table, comparison in [
        ("Gene", None),
        ("RNAseq", None),
        ("DEG", None),
        ("DEG", "APOE44_APOE33"),
        ("DEG", "HFD_Control"),
    ]:
        parameters = {"select": "*", "limit": "1"}
        if comparison:
            parameters["comparison"] = "eq." + comparison
        rows, response = read_json(
            f'{url}/rest/v1/{quote(table, safe="")}?{urlencode(parameters)}',
            headers={**headers, "Prefer": "count=exact"},
        )
        total = next(
            value for key, value in response.items() if key.lower() == "content-range"
        ).rsplit("/", 1)[1]
        report[comparison or table] = {
            "rows": int(total),
            "fields": list(rows[0]) if rows else [],
        }
    return report


def first_tiff_image_metadata(header):
    """Decode selected first-image TIFF tags; never infer volume geometry or modality."""
    if len(header) < 8 or header[:2] not in (b"II", b"MM"):
        raise ValueError("Not a complete TIFF header")
    endian = "<" if header[:2] == b"II" else ">"
    if struct.unpack_from(endian + "H", header, 2)[0] != 42:
        raise ValueError("Only classic TIFF headers are supported")
    offset = struct.unpack_from(endian + "I", header, 4)[0]
    if offset + 2 > len(header):
        raise ValueError("First image directory is outside the bounded header")
    count = struct.unpack_from(endian + "H", header, offset)[0]
    names = {
        256: "width",
        257: "height",
        258: "bits_per_sample",
        262: "photometric_code",
        277: "samples_per_pixel",
    }
    result = {}
    for index in range(count):
        position = offset + 2 + index * 12
        if position + 12 > len(header):
            break
        tag, kind, length, value = struct.unpack_from(endian + "HHII", header, position)
        if tag not in names or kind not in (3, 4) or not 1 <= length <= 4:
            continue
        width, code = (2, "H") if kind == 3 else (4, "I")
        start = position + 8 if width * length <= 4 else value
        if start + width * length <= len(header):
            values = struct.unpack_from(endian + code * length, header, start)
            result[names[tag]] = values[0] if length == 1 else list(values)
    return result


def active_cancer_candidates():
    """Inspect active inventories and metadata, never archives or imaging chunks.

    Identifiers come from the manuscript figure and the orphan Cancer membership.
    A filename match is a recovery lead, not proof of scientific classification.
    """
    report = {}
    for folder in ("nifti", "thumbnails", "precomputed"):
        items, directories = inventory(folder)
        candidates = [
            name
            for name in [*items, *directories]
            if any(
                token in re.sub("[^a-z0-9]", "", name.lower())
                for token in ("210301", "moc2", "pcct")
            )
        ]
        report[folder] = {
            "matching_active_paths": candidates,
            "object_or_directory_count": len(items) + len(directories),
        }
        if folder == "nifti":
            report[folder]["candidate_object_metadata"] = [
                items[name] for name in candidates
            ]
    report["precomputed_metadata"] = {}
    for source in ("A21090611_SECT_diastole", "A21030106_SECT_diastole_labels"):
        info, _ = read_json(resource_url(f"precomputed/{source}/info"))
        report["precomputed_metadata"][source] = info
    properties, _ = read_json(
        resource_url("precomputed/A21030106_SECT_diastole_labels/segmentation/info"),
        max_bytes=65536,
    )
    inline = properties.get("inline", {})
    report["candidate_segment_properties"] = {
        "id_count": len(inline.get("ids", [])),
        "sample_labels": next(
            (
                prop.get("values", [])[:8]
                for prop in inline.get("properties", [])
                if prop.get("type") == "label"
            ),
            [],
        ),
        "limitation": "A label dictionary is not evidence that its structures occur in this volume or align with a source image.",
    }
    header, _ = read_bytes(
        resource_url("nifti/210301_6_Material_Decompostion.tif"),
        headers={"Range": "bytes=0-4095"},
        max_bytes=4096,
    )
    report["candidate_tiff_first_image"] = first_tiff_image_metadata(header)
    report["candidate_tiff_first_image"]["bytes_inspected"] = len(header)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backup", required=True)
    parser.add_argument(
        "--output", default="artifacts/validation/study-membership-reconciliation.json"
    )
    parser.add_argument(
        "--check-active-imaging",
        action="store_true",
        help="Include bounded active cloud inventories and two info files; no chunks or archives",
    )
    args = parser.parse_args()
    # Four small metadata collections only; bounded pagination is enforced by read_table.
    fields = {
        **FIELDS,
        "Animal": FIELDS["Animal"] + ",source",
        "AnimalStudiesJoin": FIELDS["AnimalStudiesJoin"] + ",createdAt",
    }
    live = {name: read_table(name, columns) for name, columns in fields.items()}
    with open(args.backup, encoding="utf-8") as stream:
        backup = read_backup(stream)
    comparison = {}
    for name, columns in fields.items():
        # Timestamp spellings differ between COPY and PostgREST; compare dates as instants.
        selected = [column for column in columns.split(",") if column != "precomputed"]

        def normalized(rows):
            return [
                {
                    key: (
                        datetime.fromisoformat(
                            row[key].replace("Z", "+00:00")
                        ).isoformat()
                        if key == "createdAt"
                        else row.get(key)
                    )
                    for key in selected
                }
                for row in rows
            ]

        comparison[name] = canonical(normalized(live[name]), selected) == canonical(
            normalized(backup[name]), selected
        )
    report = {
        "live_matches_backup": comparison,
        "studies": summarize_studies(live),
        "molecular_availability": molecular_availability(),
        "scope": "Recorded associations, not a biological reclassification; timestamps do not identify the writer or intent.",
    }
    if args.check_active_imaging:
        report["active_imaging_candidates"] = active_cancer_candidates()
    write_report(report, args.output)
    if not all(comparison.values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
