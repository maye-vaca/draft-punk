import tempfile
import unittest
from pathlib import Path

from summarize_results import summarize
from verify_evidence import ROOT, located, verify_full_bundle, verify_inventory, verify_representative


class EvidenceTests(unittest.TestCase):
    def test_representative_replays_without_claiming_native_or_full_verification(self):
        result = verify_representative()
        self.assertFalse(result["full_bundle_verified"])
        self.assertFalse(result["native_reopened_now"])
        self.assertFalse(result["pdf_rendered_now"])
        self.assertFalse(result["inference_replayed"])

    def test_curated_inventory_rejects_missing_or_changed_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            entries = {"fixture.json": {"sha256": "0"*64}}
            with self.assertRaisesRegex(ValueError, "Missing required evidence"):
                verify_inventory(root, entries)
            (root/"fixture.json").write_text("changed", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                verify_inventory(root, entries)

    def test_inventory_path_cannot_escape_bundle(self):
        for relative in ("..\\outside", "C:\\outside", "/outside"):
            with self.subTest(relative=relative), self.assertRaises(ValueError):
                located(ROOT, relative)

    def test_full_bundle_refuses_curated_subset(self):
        with self.assertRaisesRegex(ValueError, "original 211-file extraction"):
            verify_full_bundle(ROOT)

    def test_recorded_summary_keeps_manual_and_local_provenance_separate(self):
        result = summarize()
        self.assertEqual(result["recorded_totals"],
                         dict(local_calls=8, local_screen_passes=8, manual_qualification_passes=4))
        self.assertFalse(result["raw_requests_included"])
        self.assertFalse(result["native_reopened_now"])


if __name__ == "__main__":
    unittest.main()
