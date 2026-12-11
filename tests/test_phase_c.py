from copy import deepcopy
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from pypdf import PdfReader

from test_pdf_revision import drawing, make_pdf, brief
from archkit import review2d


def coordinated_brief():
    result = brief()
    result["revision"]["dependencies"]["mounting_offset"] = ["plan", "section", "enlargement"]
    return result


def contract():
    views = {}
    for name, page, box in (
            ("plan", 1, [150, 15, 350, 80]),
            ("section", 1, [150, 100, 350, 180]),
            ("enlargement", 2, [15, 30, 345, 180])):
        views[name] = {"page": page, "rect_pt": box,
                       "scale": {"denominator": "NTS", "source": "Synthetic markup only"},
                       "font": "Helvetica", "size_pt": 9}
    return {
        "schema_version": 1, "source": "Synthetic declared coordination contract",
        "views": views,
        "bindings": [
            {"id": f"{view}-offset", "view": view, "fact": "mounting_offset",
             "at": at, "template": "OFFSET: {value} {unit}"}
            for view, at in (("plan", [170, 35]), ("section", [170, 155]),
                             ("enlargement", [30, 100]))],
    }


def coordinated_proposal(project, revision="markup-01", parent="baseline-01", value=None):
    settings = contract()
    result = {
        "schema_version": 1, "revision_id": revision, "parent_id": parent,
        "source_sha256": drawing.load_json(project / "project.json")["source_sha256"],
        "delta": "Coordinate mounting offset in plan, section and enlargement",
        "targets": [
            {"id": name, "page": view["page"], "detail": f"Synthetic {name}",
             "reason": "Sourced mounting offset bound across declared dependent views",
             "allowed_rects_pt": [view["rect_pt"]], "protected_rects_pt": [],
             "operations": []}
            for name, view in settings["views"].items()],
    }
    if value is not None:
        result["updates"] = {"mounting_offset": {
            "value": value, "unit": "mm", "status": "confirmed",
            "source": "Synthetic user selects new offset"}}
    return result


class PhaseCTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.source = self.root / "source.pdf"
        make_pdf(self.source)
        self.project = self.root / "study"
        drawing.initialize(self.source, self.project, coordinated_brief(), contract())

    def tearDown(self):
        self.temporary.cleanup()

    def test_dependency_changes_rebuild_only_generated_annotations_and_portable_packet(self):
        original_hash = drawing.digest(self.source)
        drawing.revise(self.project, coordinated_proposal(self.project))
        first = self.project / "revisions" / "markup-01"
        first_packet, first_data = review2d.read_packet(first / "review-state.json")
        self.assertEqual(first_data["parent"]["snapshot"]["identity"]["id"], "baseline-01")
        self.assertEqual(first_data["checks"]["coordination"]["status"], "passed-declared-bindings")
        proposal = coordinated_proposal(self.project, "markup-02", "markup-01", 50.8)
        drawing.revise(self.project, proposal)
        second = self.project / "revisions" / "markup-02"
        packet, data = review2d.read_packet(second / "review-state.json")
        self.assertEqual(data["parent_packet_sha256"], first_packet["sha256"])
        self.assertEqual(data["parent"], first_data["candidate"])
        current_text = "".join(page.extract_text() for page in PdfReader(second / "drawing.pdf").pages)
        self.assertEqual(current_text.count("OFFSET: 50.8 mm"), 3)
        self.assertNotIn("OFFSET: 25.4 mm", current_text)
        self.assertIn("OFFSET: 25.4 mm", PdfReader(first / "drawing.pdf").pages[0].extract_text())
        self.assertEqual(original_hash, drawing.digest(self.project / "source.pdf"))
        result = drawing.verify(self.project, "markup-02", include_packet=True)
        self.assertEqual(result["status"], "verified-pending-human-apply")
        self.assertEqual(result["review_packet_sha256"],
                         review2d.hash_bytes(result["review_packet_json"].encode("utf-8")))
        self.assertIsNone(data["candidate"]["snapshot"]["brief"]["revision"]["user_approval"])
        copied = self.root / "relocated"
        shutil.copytree(self.project, copied)
        regenerated = self.root / "regenerated"
        execution = subprocess.run(
            [sys.executable, str(copied / "runtime" / "drawing_revision.py"), "verify", str(copied),
             "--revision", "markup-02", "--output", str(regenerated), "--include-packet"],
            capture_output=True, text=True)
        self.assertEqual(execution.returncode, 0, execution.stderr)
        self.assertEqual(drawing.digest(second / "review-state.json"),
                         drawing.digest(regenerated / "review-state.json"))
        self.assertNotIn(str(self.root), (second / "review.html").read_text(encoding="utf-8"))

    def test_missing_or_conflicting_fact_view_binding_blocks_publication(self):
        bad = contract()
        bad["bindings"].pop()
        with self.assertRaisesRegex(ValueError, "every declared fact/view"):
            drawing.initialize(self.source, self.root / "incomplete", coordinated_brief(), bad)
        self.assertFalse((self.root / "incomplete").exists())
        wrong = contract()
        wrong["bindings"][1]["template"] = "OFFSET: 99 mm"
        with self.assertRaisesRegex(ValueError, "must use"):
            drawing.initialize(self.source, self.root / "wrong-note", coordinated_brief(), wrong)
        wrong["bindings"][1]["template"] = "OFFSET: {value:.0f} {unit}"
        with self.assertRaisesRegex(ValueError, "without formatting"):
            drawing.initialize(self.source, self.root / "rounded-note", coordinated_brief(), wrong)

    def test_changed_fact_needs_all_view_masks_and_rejects_manual_conflict(self):
        drawing.revise(self.project, coordinated_proposal(self.project))
        missing = coordinated_proposal(self.project, "missing-view", "markup-01", 50.8)
        missing["targets"].pop()
        with self.assertRaisesRegex(ValueError, "dependent view enlargement"):
            drawing.revise(self.project, missing)
        self.assertFalse((self.project / "revisions" / "missing-view").exists())
        conflict = coordinated_proposal(self.project, "manual-conflict", "markup-01", 50.8)
        conflict["targets"][0]["operations"] = [
            {"kind": "text", "at": [170, 35], "text": "OFFSET: 99 mm", "size_pt": 9}]
        with self.assertRaisesRegex(ValueError, "overlaps a generated fact"):
            drawing.revise(self.project, conflict)

    def test_generated_style_scale_and_tampered_contract_are_rejected(self):
        drawing.revise(self.project, coordinated_proposal(self.project))
        changed = coordinated_proposal(self.project, "scale-drift", "markup-01", 50.8)
        changed["view_settings"] = deepcopy(contract()["views"])
        changed["view_settings"]["section"]["scale"]["denominator"] = 4
        with self.assertRaisesRegex(ValueError, "Font/scale/view settings changed"):
            drawing.revise(self.project, changed)
        changed = coordinated_proposal(self.project, "font-drift", "markup-01", 50.8)
        changed["targets"][1]["operations"] = [
            {"kind": "text", "at": [170, 110], "text": "WRONG STYLE", "size_pt": 8}]
        with self.assertRaisesRegex(ValueError, "declared view style"):
            drawing.revise(self.project, changed)
        project = drawing.load_json(self.project / "project.json")
        project["coordination"]["views"]["plan"]["size_pt"] = 8
        drawing.write_json(self.project / "project.json", project)
        with self.assertRaisesRegex(ValueError, "contract changed"):
            drawing.verify(self.project, "markup-01")

    def test_expanding_fact_does_not_cover_earlier_manual_markup(self):
        first = coordinated_proposal(self.project)
        first["targets"][0]["operations"] = [
            {"kind": "line", "start": [280, 35], "end": [300, 35], "width_pt": 0.6}]
        drawing.revise(self.project, first)
        second = coordinated_proposal(self.project, "expanding-label", "markup-01", 123456789012345)
        with self.assertRaisesRegex(ValueError, "overlaps a generated fact"):
            drawing.revise(self.project, second)
        self.assertFalse((self.project / "revisions" / "expanding-label").exists())

    def test_packet_image_and_checked_handoff_are_hash_bound(self):
        drawing.revise(self.project, coordinated_proposal(self.project))
        folder = self.project / "revisions" / "markup-01"
        packet = drawing.load_json(folder / "review-state.json")
        packet["payload"] += " "
        drawing.write_json(folder / "review-state.json", packet)
        with self.assertRaisesRegex(ValueError, "artifact changed"):
            drawing.verify(self.project, "markup-01", include_packet=True)
        with self.assertRaisesRegex(ValueError, "payload hash mismatch"):
            review2d.read_packet(folder / "review-state.json")


if __name__ == "__main__":
    unittest.main()
