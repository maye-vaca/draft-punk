import importlib.util
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from pypdf import PdfReader
from test_pdf_revision import drawing, ROOT
from archkit import review2d


spec = importlib.util.spec_from_file_location(
    "prepare_architect_smoke", ROOT / "tools" / "prepare_architect_smoke.py")
pilot = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pilot)


class ArchitectSmokeTests(unittest.TestCase):
    def test_supported_endpoint_after_correction_preserves_neighbors_and_replays(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            prepared = pilot.prepare(root / "pilot")
            project = prepared / "supported"
            source_hash = drawing.digest(prepared / "source.pdf")
            self.assertFalse((project / "revisions" / "markup-01").exists())
            drawing.revise(project, drawing.load_json(prepared / "proposal-01.json"))
            first = project / "revisions" / "markup-01"
            first_hash = drawing.digest(first / "drawing.pdf")
            first_text = "".join(page.extract_text()
                                 for page in PdfReader(first / "drawing.pdf").pages)
            self.assertEqual(first_text.count("OFFSET: 25.4 mm"), 3)
            drawing.revise(project, drawing.load_json(prepared / "proposal-02.json"))
            final = project / "revisions" / "markup-02"
            pdf = PdfReader(final / "drawing.pdf")
            text = "".join(page.extract_text() for page in pdf.pages)
            self.assertEqual(text.count("OFFSET: 50.8 mm"), 3)
            self.assertNotIn("OFFSET: 25.4 mm", text)
            for note in ("EXISTING WALL / KEEP", "DOOR HEAD / KEEP",
                         "UNRELATED DETAIL / UNCHANGED"):
                self.assertIn(note, text)
            original = PdfReader(prepared / "source.pdf")
            self.assertEqual(len(pdf.pages), len(original.pages))
            for before, after in zip(original.pages, pdf.pages):
                self.assertEqual(list(before.mediabox), list(after.mediabox))
                self.assertEqual(list(before.cropbox), list(after.cropbox))
                self.assertEqual(before.rotation, after.rotation)
            checks = drawing.load_json(final / "verification.json")["checks"]["pages"]
            self.assertTrue(all(page["outside_mask_changed_pixels"] == 0 for page in checks))
            self.assertEqual(source_hash, drawing.digest(project / "source.pdf"))
            self.assertEqual(source_hash, drawing.digest(prepared / "source.pdf"))
            self.assertEqual(first_hash, drawing.digest(first / "drawing.pdf"))
            _, packet = review2d.read_packet(final / "review-state.json")
            self.assertEqual(packet["parent"]["snapshot"]["identity"]["id"], "markup-01")
            self.assertIsNone(packet["candidate"]["snapshot"]["brief"]["revision"]["user_approval"])
            copied = root / "handoff"
            shutil.copytree(project, copied)
            result = subprocess.run(
                [sys.executable, str(copied / "runtime" / "drawing_revision.py"), "verify",
                 str(copied), "--revision", "markup-02", "--include-packet",
                 "--output", str(root / "replay")],
                capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(drawing.digest(final / "drawing.pdf"),
                             drawing.digest(root / "replay" / "drawing.pdf"))

    def test_protected_case_fails_explicitly_without_publishing_or_overwriting(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            prepared = pilot.prepare(root / "pilot")
            source = prepared / "blocked-encrypted.pdf"
            source_hash = drawing.digest(source)
            cli = prepared / "supported" / "runtime" / "drawing_revision.py"
            intake = subprocess.run([sys.executable, str(cli), "intake", str(source)],
                                    capture_output=True, text=True)
            self.assertNotEqual(intake.returncode, 0)
            self.assertIn("encrypted", intake.stderr.lower())
            self.assertEqual(intake.stdout, "")
            destination = root / "blocked-project"
            with self.assertRaisesRegex(ValueError, "[Ee]ncrypted"):
                drawing.initialize(source, destination, pilot.coordinated_brief(), pilot.contract())
            self.assertFalse(destination.exists())
            self.assertEqual(source_hash, drawing.digest(source))
            with self.assertRaises(FileExistsError):
                pilot.prepare(prepared)
            self.assertEqual(source_hash, drawing.digest(source))
            with self.assertRaisesRegex(ValueError, "outside"):
                pilot.prepare(ROOT / "pilot-must-not-be-created")


if __name__ == "__main__":
    unittest.main()
