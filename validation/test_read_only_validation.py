"""Offline checks. Run: python -m unittest validation.test_read_only_validation."""

import gzip
import io
import struct
import unittest
from .backup_comparison import read_backup
from .imaging_validation import nifti_header, resource_url
from .study_relationships import summarize_relationships
from .supabase_validation import validate_configuration
from .thumbnail_orientation import axis_directions, orientation_header
from .study_membership_validation import summarize_studies, first_tiff_image_metadata


class ReadOnlyValidationTests(unittest.TestCase):
    def test_tiff_short_values_decode_with_the_declared_byte_order(self):
        header = bytearray(64)
        header[:2] = b"MM"
        struct.pack_into(">HIH", header, 2, 42, 8, 2)
        struct.pack_into(">HHII", header, 10, 256, 4, 1, 440)
        struct.pack_into(">HHIHH", header, 22, 277, 3, 1, 3, 0)
        self.assertEqual(
            first_tiff_image_metadata(header), {"width": 440, "samples_per_pixel": 3}
        )
        with self.assertRaises(ValueError):
            first_tiff_image_metadata(b"not TIFF")

    def test_membership_images_are_distinct_from_direct_study_assignments(self):
        def join(animal, study):
            return {
                "animal_id": animal,
                "study_id": study,
                "createdAt": "2025-03-28T18:50:00+00:00",
            }

        report = summarize_studies(
            {
                "Studies": [
                    {"study_id": "a", "study_name": "Alzheimers"},
                    {"study_id": "c", "study_name": "Cardiovascular"},
                ],
                "Animal": [{"animal_id": "one"}, {"animal_id": "two"}],
                "AnimalStudiesJoin": [
                    join("one", "a"),
                    join("missing", "a"),
                    join("one", "c"),
                    join("two", "c"),
                ],
                "Image": [
                    {"animal_id": "one", "study_id": "a", "image_type": "MRI"},
                    {"animal_id": "one", "study_id": "c", "image_type": "MRI"},
                    {"animal_id": "two", "study_id": "c", "image_type": "MRI"},
                ],
            }
        )
        self.assertEqual(report["Alzheimers"]["existing_animals"], 1)
        self.assertEqual(report["Alzheimers"]["absent_animal_references"], 1)
        self.assertEqual(report["Alzheimers"]["directly_assigned_images"], 1)
        self.assertEqual(report["Alzheimers"]["images_reached_through_membership"], 2)
        self.assertEqual(report["Cardiovascular"]["directly_assigned_images"], 2)
        self.assertEqual(
            report["Cardiovascular"]["images_reached_through_membership"], 3
        )

    def test_orientation_requires_verified_axes_and_detects_legacy_index_problem(self):
        self.assertEqual(
            axis_directions([[1, 0, 0], [0, 1, 0], [0, 0, 1]]), ["R", "A", "S"]
        )
        self.assertIsNone(axis_directions([[1, 0.2, 0], [0, 1, 0], [0, 0, 1]]))
        raw = bytearray(352)
        struct.pack_into("<i", raw, 0, 348)
        struct.pack_into("<8h", raw, 40, 3, 200, 180, 100, 1, 1, 1, 1)
        struct.pack_into("<8f", raw, 76, 1, 0.1, 0.1, 0.1, 1, 1, 1, 1)
        struct.pack_into("<h", raw, 252, 1)
        report = orientation_header(raw)
        self.assertEqual(
            report["qform_axis_directions_if_axis_aligned"], ["R", "A", "S"]
        )
        self.assertFalse(report["legacy_r_within_bounds"])

    def test_private_keys_are_rejected_without_echoing_them(self):
        private = "sb_secret_this_must_not_appear_in_errors"
        with self.assertRaises(ValueError) as result:
            validate_configuration(
                {
                    "VITE_SUPABASE_URL": "https://example.supabase.co",
                    "VITE_SUPABASE_PUBLISHABLE_KEY": private,
                }
            )
        self.assertNotIn(private, str(result.exception))

    def test_archives_and_traversal_are_not_supported(self):
        for path in ("archieve/info", "precomputed/../info", "nifti/../../backup.sql"):
            with self.assertRaises(ValueError):
                resource_url(path)

    def test_copy_parser_preserves_nulls_and_escaped_text(self):
        stream = io.StringIO(
            'COPY public."Studies" (study_id, study_name) FROM stdin;\nabc\tBrain\\tstudy\nxyz\t\\N\n\\.\n'
        )
        rows = read_backup(stream)["Studies"]
        self.assertEqual(rows[0]["study_name"], "Brain\tstudy")
        self.assertIsNone(rows[1]["study_name"])

    def test_relationship_summary_does_not_count_orphans_or_erase_overlap(self):
        tables = {
            "Animal": [{"animal_id": "a"}],
            "Image": [],
            "Studies": [
                {"study_id": "s1", "study_name": "one"},
                {"study_id": "s2", "study_name": "two"},
            ],
            "AnimalStudiesJoin": [
                {"animal_id": "a", "study_id": "s1"},
                {"animal_id": "a", "study_id": "s2"},
                {"animal_id": "missing", "study_id": "s1"},
            ],
        }
        report = summarize_relationships(tables)
        self.assertEqual(report["study_animals"], {"one": 1, "two": 1})
        self.assertEqual(report["orphan_study_memberships"], 1)

    def test_selected_nifti_header_and_corruption_detection(self):
        raw = bytearray(360)
        struct.pack_into("<i", raw, 0, 348)
        struct.pack_into("<8h", raw, 40, 3, 2, 2, 2, 1, 1, 1, 1)
        raw[344:348] = b"n+1\0"
        compressed = gzip.compress(raw)
        self.assertEqual(nifti_header(compressed)["dimensions"][1:4], (2, 2, 2))
        with self.assertRaises((ValueError, OSError, EOFError)):
            nifti_header(compressed[:-5])
        with self.assertRaises(ValueError):
            nifti_header(compressed, "incorrect-checksum")


if __name__ == "__main__":
    unittest.main()
