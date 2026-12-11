from copy import deepcopy
from io import BytesIO
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from PIL import Image
from pypdf import PdfReader, PdfWriter, Transformation
from pypdf.generic import FloatObject, NameObject, RectangleObject
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "drawing-revision" / "scripts"))
from archkit import pdf_revision as drawing


def brief():
    return {
        "name": "Synthetic exterior fixture study", "stage": "concept",
        "intent": "Annotate the fixture offset, preserving the existing wall and door head",
        "coordinate_system": "PDF CropBox lower-left, X right/Y up; paper points",
        "dimensions": {
            "mounting_offset": {"value": 25.4, "unit": "mm", "status": "confirmed",
                                "source": "Synthetic user selects mounting face 1 inch beyond rib crest"},
        },
        "deliverable": {
            "status": "selected", "target": "Additive coordination markup, not an issued sheet",
            "outputs": ["PDF markup", "Before/after review"],
            "sequence": ["Inspect existing detail", "Annotate selected offset"],
            "source": "Synthetic user requests markup only",
        },
        "decisions": {},
        "revision": {
            "schema_version": 1, "id": "baseline-01", "parent_id": None,
            "ancestors": [], "delta": "Immutable drawing reference",
            "preserve": [], "dependencies": {"mounting_offset": ["plan", "section", "note"]},
            "superseded_facts": [], "open_decisions": [
                "Structural support, electrical connection and weather sealing require professional review"],
            "user_approval": None,
        },
    }


def make_pdf(path, *, negative=True, raster=False):
    buf = BytesIO()
    page = canvas.Canvas(buf, pagesize=(360, 240), invariant=1)
    if raster:
        image = Image.new("RGB", (240, 160), "white")
        page.drawImage(ImageReader(image), 0, 0, width=360, height=240)
    else:
        page.setFont("Helvetica", 9)
        page.drawString(22, 200, "EXISTING WALL / KEEP")
        page.rect(20, 25, 115, 150)
        page.line(20, 60, 135, 60)
        page.drawString(22, 45, "DOOR HEAD / KEEP")
        page.drawString(210, 200, "FIXTURE STUDY")
        page.rect(230, 75, 35, 55)
    page.showPage()
    page.setFont("Helvetica", 10)
    page.drawString(25, 210, "UNRELATED DETAIL / UNCHANGED")
    page.line(20, 20, 340, 20)
    page.showPage()
    page.save()
    pdf = PdfReader(buf)
    writer = PdfWriter()
    for source in pdf.pages:
        source = writer.add_page(source)
        if negative:
            source.add_transformation(Transformation().translate(-180, -120))
            source.mediabox = RectangleObject((-180, -120, 180, 120))
            source.cropbox = RectangleObject((-180, -120, 180, 120))
    writer.add_outline_item("Existing detail", 0)
    writer.add_metadata({"/Title": "Synthetic architectural test sheet"})
    with path.open("wb") as stream:
        writer.write(stream)


def proposal(project, revision="markup-01", parent="baseline-01"):
    data = drawing.load_json(project / "project.json")
    return {
        "schema_version": 1, "revision_id": revision, "parent_id": parent,
        "source_sha256": data["source_sha256"],
        "delta": "Mark selected mounting-face offset, without changing original construction",
        "preserve": ["dimensions", "deliverable"],
        "targets": [{
            "id": "fixture-note", "page": 1, "detail": "Synthetic fixture study",
            "reason": "User selected mounting-face datum; existing wall stays fixed",
            "allowed_rects_pt": [[160, 140, 340, 180]],
            "protected_rects_pt": [[15, 20, 140, 215]],
            "operations": [
                {"kind": "text", "at": [170, 160], "text": '1" BEYOND RIB CREST', "size_pt": 9},
                {"kind": "line", "start": [175, 148], "end": [290, 148], "width_pt": 0.6},
            ],
        }],
    }


class PDFRevisionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.source = self.root / "source.pdf.crdownload"
        make_pdf(self.source)
        self.project = self.root / "study"
        drawing.initialize(self.source, self.project, brief())

    def tearDown(self):
        self.temp.cleanup()

    def test_negative_origin_preservation_copy_regeneration_and_lineage(self):
        source_hash = drawing.digest(self.source)
        result = drawing.revise(self.project, proposal(self.project))
        first = self.project / "revisions" / "markup-01"
        original_first = drawing.digest(first / "drawing.pdf")
        report = drawing.load_json(first / "verification.json")
        self.assertEqual(report["checks"]["pages"][1]["changed_pixels"], 0)
        self.assertGreater(report["checks"]["pages"][0]["changed_pixels"], 0)
        self.assertTrue(all(page["outside_mask_changed_pixels"] == 0
                            for page in report["checks"]["pages"]))
        self.assertEqual(source_hash, drawing.digest(self.source))
        self.assertEqual(source_hash, drawing.digest(self.project / "source.pdf"))
        output_pdf = PdfReader(result["pdf"])
        self.assertEqual(list(output_pdf.pages[0].mediabox), [-180, -120, 180, 120])
        self.assertEqual(len(output_pdf.outline), 1)
        self.assertIn("EXISTING WALL / KEEP", output_pdf.pages[0].extract_text())
        self.assertIn("1\" BEYOND RIB CREST", output_pdf.pages[0].extract_text())
        self.assertIsNone(report["snapshot"]["brief"]["revision"]["user_approval"])
        self.assertEqual(drawing.verify(self.project, "markup-01")["status"],
                         "verified-pending-review")
        second = proposal(self.project, "markup-02", "markup-01")
        second["targets"][0]["allowed_rects_pt"] = [[160, 20, 340, 55]]
        second["targets"][0]["operations"] = [
            {"kind": "text", "at": [170, 35], "text": "SUPPORT STILL UNVERIFIED", "size_pt": 8}]
        drawing.revise(self.project, second)
        self.assertEqual(drawing.digest(first / "drawing.pdf"), original_first)
        copied = self.root / "relocated-study"
        shutil.copytree(self.project, copied)
        executed = subprocess.run(
            [sys.executable, str(copied / "runtime" / "drawing_revision.py"),
             "verify", str(copied), "--revision", "markup-02", "--output",
             str(self.root / "regenerated")],
            capture_output=True, text=True)
        self.assertEqual(executed.returncode, 0, executed.stderr)
        self.assertEqual(json.loads(executed.stdout)["status"], "verified-pending-review")

    def test_blocking_assembly_choice_stops_publication_until_sourced_selection(self):
        blocked = brief()
        blocked["decisions"] = {"support": {
            "status": "awaiting_choice", "blocks_modeling": True,
            "selected_option": None, "source": "Synthetic user has not selected a support strategy"}}
        project = self.root / "blocked"
        drawing.initialize(self.source, project, blocked)
        edit = proposal(project)
        with self.assertRaisesRegex(ValueError, "Unresolved modeling decisions"):
            drawing.revise(project, edit)
        self.assertFalse((project / "revisions" / "markup-01").exists())
        edit["brief_updates"] = {"decisions": {"support": {
            "status": "selected", "blocks_modeling": True, "selected_option": "Study only",
            "source": "Synthetic user selects a concept, not structural approval"}}}
        drawing.revise(project, edit)
        report = drawing.load_json(project / "revisions" / "markup-01" / "verification.json")
        self.assertEqual(len(report["snapshot"]["brief"]["revision"]["superseded_decisions"]), 1)
        self.assertIsNone(report["snapshot"]["brief"]["revision"]["user_approval"])

    def test_multiple_unsorted_fact_updates_survive_saved_proposal_replay(self):
        baseline = brief()
        baseline["dimensions"]["opening_count"] = {
            "value": 2, "unit": "opening", "status": "assumed", "source": "Synthetic baseline"}
        project = self.root / "two-fact-study"
        drawing.initialize(self.source, project, baseline)
        edit = proposal(project)
        edit.pop("preserve")
        edit["updates"] = {
            "opening_count": {"value": 1, "unit": "opening", "status": "confirmed",
                              "source": "Synthetic choice"},
            "mounting_offset": {"value": 38.1, "unit": "mm", "status": "confirmed",
                                "source": "Synthetic correction"}}
        drawing.revise(project, edit)
        self.assertEqual(drawing.verify(project, "markup-01")["status"], "verified-pending-review")

    def test_source_change_and_stale_parent_are_explicit_failures(self):
        edit = proposal(self.project)
        edit["source_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "different source"):
            drawing.revise(self.project, edit)
        edit = proposal(self.project)
        edit["parent_id"] = "missing-parent"
        with self.assertRaises(OSError):
            drawing.revise(self.project, edit)
        (self.project / "source.pdf").write_bytes(self.source.read_bytes() + b"\n%changed")
        with self.assertRaisesRegex(ValueError, "source PDF changed"):
            drawing.revise(self.project, proposal(self.project))

    def test_targets_and_font_extents_cannot_escape_masks_or_protected_regions(self):
        for change, message in (
            (lambda target: target.update(page=3), "Invalid target page"),
            (lambda target: target.update(allowed_rects_pt=[[0, 0, 999, 999]]), "outside"),
            (lambda target: target.update(protected_rects_pt=[[170, 150, 210, 170]]), "protected"),
            (lambda target: target["operations"][0].update(at=[330, 160]), "font extents"),
            (lambda target: target["operations"][0].update(text="bad\ntext"), "ASCII"),
            (lambda target: target["operations"][0].update(kind="white-out"), "Only additive"),
        ):
            with self.subTest(message=message):
                edit = proposal(self.project)
                change(edit["targets"][0])
                with self.assertRaisesRegex(ValueError, message):
                    drawing.revise(self.project, edit)
                self.assertFalse((self.project / "revisions" / "markup-01").exists())

    def test_cross_target_protection_and_no_visible_delta(self):
        edit = proposal(self.project)
        other = deepcopy(edit["targets"][0])
        other["id"] = "other"
        other["protected_rects_pt"] = [[200, 145, 210, 170]]
        edit["targets"].append(other)
        with self.assertRaisesRegex(ValueError, "protected"):
            drawing.revise(self.project, edit)
        drawing.revise(self.project, proposal(self.project))
        comparison = self.root / "no-change"
        comparison.mkdir()
        with self.assertRaisesRegex(ValueError, "no visible change"):
            drawing.compare(self.source, self.source, proposal(self.project)["targets"], comparison)

    def test_proposal_artifact_and_report_tampering_are_detected(self):
        drawing.revise(self.project, proposal(self.project))
        folder = self.project / "revisions" / "markup-01"
        for filename, message in (("drawing.pdf", "artifact changed"),
                                  ("proposal.json", "proposal changed")):
            path = folder / filename
            old = path.read_bytes()
            path.write_bytes(old + b"\n")
            with self.assertRaisesRegex(ValueError, message):
                drawing.verify(self.project, "markup-01")
            path.write_bytes(old)
        report_path = folder / "verification.json"
        report = drawing.load_json(report_path)
        report["checks"]["pages"][0]["changed_pixels"] = 0
        drawing.write_json(report_path, report)
        with self.assertRaisesRegex(ValueError, "measurements"):
            drawing.verify(self.project, "markup-01")

    def test_duplicate_revision_and_existing_output_never_overwrite(self):
        edit = proposal(self.project)
        drawing.revise(self.project, edit)
        old = drawing.digest(self.project / "revisions" / "markup-01" / "drawing.pdf")
        with self.assertRaisesRegex(ValueError, "already exists"):
            drawing.revise(self.project, edit)
        occupied = self.root / "occupied"
        occupied.mkdir()
        with self.assertRaisesRegex(ValueError, "already exists"):
            drawing.verify(self.project, "markup-01", occupied)
        self.assertEqual(old, drawing.digest(self.project / "revisions" / "markup-01" / "drawing.pdf"))

    def test_compare_detects_an_actual_unrelated_edit(self):
        before, after = self.source, self.root / "incorrect.pdf"
        bad = proposal(self.project)
        bad["targets"][0]["operations"] = [
            {"kind": "text", "at": [25, 100], "text": "UNREQUESTED", "size_pt": 8}]
        drawing.compose(before, [bad], after)
        output = self.root / "comparison"
        output.mkdir()
        with self.assertRaisesRegex(ValueError, "outside the declared mask"):
            drawing.compare(before, after, proposal(self.project)["targets"], output)

    def test_raster_routes_to_markup_and_unsupported_page_settings_fail(self):
        scan = self.root / "scan.pdf"
        make_pdf(scan, raster=True)
        self.assertEqual(drawing.intake(scan)["pages"][0]["content_kind"], "raster")
        for key, value in (("/Rotate", 90), ("/UserUnit", 2)):
            pdf = PdfReader(self.source)
            pdf.pages[0][NameObject(key)] = FloatObject(value)
            writer = PdfWriter()
            for page in pdf.pages:
                writer.add_page(page)
            output = self.root / ("rotated.pdf" if key == "/Rotate" else "scaled.pdf")
            with output.open("wb") as stream:
                writer.write(stream)
            with self.assertRaisesRegex(ValueError, "UserUnit=1"):
                drawing.intake(output)

    def test_dimensions_preserved_and_deliverable_required(self):
        edit = proposal(self.project)
        edit["updates"] = {"mounting_offset": {
            "value": 50.8, "unit": "mm", "status": "confirmed", "source": "Unrelated correction"}}
        with self.assertRaisesRegex(ValueError, "preserved dimension"):
            drawing.revise(self.project, edit)
        invalid = brief()
        del invalid["deliverable"]
        with self.assertRaisesRegex(ValueError, "immediate-deliverable"):
            drawing.initialize(self.source, self.root / "missing-contract", invalid)

    def test_tiled_check_catches_a_change_across_the_tile_boundary(self):
        edited = self.root / "incorrect-second-tile.pdf"
        actual = proposal(self.project)
        actual["targets"][0]["operations"] = [
            {"kind": "line", "start": [240, 150], "end": [260, 150], "width_pt": 1}]
        drawing.compose(self.source, [actual], edited)
        declared = proposal(self.project)["targets"]
        declared[0]["allowed_rects_pt"] = [[10, 10, 140, 50]]
        output = self.root / "tile-comparison"
        output.mkdir()
        with self.assertRaisesRegex(ValueError, "outside the declared mask"):
            drawing.compare(self.source, edited, declared, output)

    def test_invalid_cli_inputs_fail_explicitly_without_a_success_report(self):
        broken = self.root / "truncated.pdf"
        broken.write_bytes(b"%PDF-1.7\ntruncated")
        for arguments in (["intake", str(broken)],
                          ["revise", str(self.project), "--proposal",
                           str(self.root / "not-an-object.json")]):
            drawing.write_json(self.root / "not-an-object.json", [])
            result = subprocess.run(
                [sys.executable, str(drawing.runtime_command(self.project)), *arguments],
                capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Drawing operation failed:", result.stderr)
            self.assertNotIn("Traceback", result.stderr)
            self.assertEqual(result.stdout.strip(), "")
        self.assertEqual(list((self.project / "revisions").iterdir()), [])

    def test_full_size_44_by_34_sheet_is_checked_at_300_dpi_without_resizing(self):
        source = self.root / "large-sheet.pdf"
        sheet = canvas.Canvas(str(source), pagesize=(44 * 72, 34 * 72), invariant=1)
        sheet.drawString(25, 30, "SYNTHETIC FULL SIZE SHEET / KEEP")
        sheet.rect(20, 20, 3100, 2400)
        sheet.showPage()
        sheet.save()
        project = self.root / "large-study"
        drawing.initialize(source, project, brief())
        drawing.revise(project, proposal(project))
        report = drawing.load_json(project / "revisions" / "markup-01" / "verification.json")
        check = report["checks"]["pages"][0]
        self.assertTrue(13200 <= check["render_size_px"][0] <= 13201)
        self.assertTrue(10200 <= check["render_size_px"][1] <= 10201)
        self.assertGreater(check["tiles_checked"], 100)
        self.assertEqual(check["outside_mask_changed_pixels"], 0)
        self.assertEqual(drawing.page_boxes(source),
                         drawing.page_boxes(project / "revisions" / "markup-01" / "drawing.pdf"))


if __name__ == "__main__":
    unittest.main()
