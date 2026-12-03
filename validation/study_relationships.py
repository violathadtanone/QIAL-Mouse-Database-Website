"""Summarize source relationships without correcting or exporting research rows."""

from collections import Counter


def summarize_relationships(tables):
    animals = {row["animal_id"] for row in tables["Animal"]}
    studies = {row["study_id"]: row["study_name"] for row in tables["Studies"]}
    images = tables["Image"]
    image_ids = {row["image_id"] for row in images}
    memberships = tables["AnimalStudiesJoin"]
    filenames = Counter((row["img_source"], row["file_type"]) for row in images)
    return {
        "animals": len(animals),
        "imaging_records": len(images),
        "unique_imaged_animals": len(
            {row["animal_id"] for row in images if row["animal_id"] in animals}
        ),
        "orphan_study_memberships": sum(
            row["animal_id"] not in animals for row in memberships
        ),
        "unknown_study_memberships": sum(
            row["study_id"] not in studies for row in memberships
        ),
        "duplicate_memberships": len(memberships)
        - len({(row["animal_id"], row["study_id"]) for row in memberships}),
        "unlinked_imaging_records": sum(
            row["animal_id"] not in animals for row in images
        ),
        "missing_label_references": sum(
            bool(row.get("label_image")) and row["label_image"] not in image_ids
            for row in images
        ),
        "reused_filename_groups": sum(count > 1 for count in filenames.values()),
        "additional_filename_references": sum(
            count - 1 for count in filenames.values()
        ),
        "study_animals": {
            name: len(
                {
                    row["animal_id"]
                    for row in memberships
                    if row["study_id"] == identifier and row["animal_id"] in animals
                }
            )
            for identifier, name in studies.items()
        },
    }
