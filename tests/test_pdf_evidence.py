from copy import deepcopy
from io import BytesIO
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from pypdf import PdfReader, PdfWriter
from pypdf.generic import RectangleObject
from reportlab.pdfgen import canvas

from test_pdf_revision import drawing, make_pdf, brief, proposal
from test_svg_revision import concept_source, concept_brief, concept_contract
from archkit import pdf_evidence, workbench as work, svg_revision


def workspace_payload(path):
    content = Path(path).read_text(encoding="utf-8")
    return json.loads(content.split('<script id="workspace-data" type="application/json">', 1)[1]
                      .split("</script>", 1)[0])


class PDFEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)

    def tearDown(self):
        self.temporary.cleanup()

    def extract(self, path, number=0):
        info = drawing.intake(path)["pages"][number]
        with drawing.pdfium.PdfDocument(str(path)) as document:
            page = document[number]
            try:
                return pdf_evidence.extract(page, info)
            finally:
                page.close()

    def test_negative_origin_locations_and_page_isolation(self):
        source = self.root / "source.pdf"
        make_pdf(source)
        first = self.extract(source)
        self.assertEqual(first["status"], "available")
        notes = {item["excerpt"]: item["anchor"] for item in first["items"]}
        self.assertEqual(set(notes), {"EXISTING WALL / KEEP", "DOOR HEAD / KEEP", "FIXTURE STUDY"})
        anchor = notes["EXISTING WALL / KEEP"]
        self.assertEqual(anchor["page"], 1)
        self.assertEqual(anchor["frame"], "crop-lower-left-pt")
        x0, y0, x1, y1 = anchor["rect_pt"]
        self.assertTrue(22 <= x0 < 24 and 199 <= y0 < 201)
        self.assertTrue(121 < x1 < 124 and 206 < y1 < 208)
        second = self.extract(source, 1)
        self.assertEqual([item["excerpt"] for item in second["items"]],
                         ["UNRELATED DETAIL / UNCHANGED"])
        self.assertEqual(second["items"][0]["anchor"]["page"], 2)

    def test_distinct_crop_clips_hidden_notes_and_preserves_inert_excerpt(self):
        data = BytesIO()
        pdf = canvas.Canvas(data, pagesize=(360, 240), invariant=1)
        pdf.setFont("Helvetica", 9)
        pdf.drawString(60, 80, "<script>alert(1)</script> 25 mm")
        pdf.drawString(5, 10, "OUTSIDE CROP")
        pdf.drawString(25, 150, "PARTLY CLIPPED")
        pdf.save()
        writer = PdfWriter()
        page = writer.add_page(PdfReader(data).pages[0])
        page.cropbox = RectangleObject((40, 30, 330, 225))
        source = self.root / "crop.pdf"
        with source.open("wb") as stream:
            writer.write(stream)
        result = self.extract(source)
        self.assertEqual(len(result["items"]), 1)
        item = result["items"][0]
        self.assertEqual(item["excerpt"], "<script>alert(1)</script> 25 mm")
        x0, y0, x1, y1 = item["anchor"]["rect_pt"]
        self.assertTrue(19 < x0 < 23 and 48 < y0 < 49)
        self.assertTrue(x0 < x1 <= 290 and y0 < y1 <= 195)
        self.assertGreaterEqual(result["omitted_boxes"], 2)
        project = self.root / "hostile-excerpt-study"
        drawing.initialize(source, project, brief())
        work.initialize(project)
        work.render(project, project / "workspace.html")
        html = (project / "workspace.html").read_text(encoding="utf-8")
        self.assertNotIn("<script>alert(1)</script>", html)
        payload = workspace_payload(project / "workspace.html")
        self.assertEqual(payload["pages"][0]["text_layer"]["items"][0]["excerpt"], item["excerpt"])
        self.assertEqual(payload["bundle"]["state"]["facts"], [])

    def test_raster_is_explicit_manual_path_and_limits_never_publish_partial_text(self):
        source = self.root / "raster.pdf"
        make_pdf(source, raster=True)
        result = self.extract(source)
        self.assertEqual(result["status"], "no-selectable-text")
        self.assertEqual(result["items"], [])
        make_pdf(source)
        for name in ("MAX_CHARACTERS", "MAX_RECTANGLES", "MAX_EXCERPT_CHARACTERS"):
            with self.subTest(limit=name), patch.object(pdf_evidence, name, 1):
                result = self.extract(source)
                self.assertEqual(result["status"], "manual-only-limit")
                self.assertEqual(result["items"], [])
                self.assertIn("limit exceeded", result["message"])

    def test_svg_does_not_mislabel_rendered_pdf_text_as_original_svg_evidence(self):
        source = self.root / "source.svg"
        source.write_bytes(concept_source())
        project = self.root / "svg-study"
        svg_revision.initialize(source, project, concept_brief(), concept_contract())
        work.initialize(project)
        work.render(project, project / "workspace.html")
        payload = workspace_payload(project / "workspace.html")
        self.assertEqual(payload["pages"][0]["text_layer"]["status"], "manual-only-svg")
        self.assertEqual(payload["pages"][0]["text_layer"]["items"], [])

    def test_render_extracts_displayed_base_without_mutating_workspace_or_drawing(self):
        source = self.root / "source.pdf"
        make_pdf(source)
        project = self.root / "study"
        drawing.initialize(source, project, brief())
        head = work.initialize(project)
        original = (project / "source.pdf").read_bytes()
        work.render(project, project / "workspace.html")
        payload = workspace_payload(project / "workspace.html")
        self.assertEqual(payload["bundle"]["state"], head["state"])
        self.assertTrue(payload["pages"][0]["text_layer"]["items"])
        self.assertEqual((project / "source.pdf").read_bytes(), original)
        candidate = proposal(project)
        drawing.revise(project, candidate)
        # A separate initialized workspace explicitly targets this generated drawing.
        relocated = self.root / "candidate-study"
        shutil.copytree(project, relocated, ignore=shutil.ignore_patterns("workspace", "workspace.html"))
        generated = work.initialize(relocated, "markup-01")
        work.render(relocated, relocated / "workspace.html")
        payload = workspace_payload(relocated / "workspace.html")
        self.assertEqual(payload["bundle"]["base"], generated["base"])
        self.assertIn('1" BEYOND RIB CREST',
                      [item["excerpt"] for item in payload["pages"][0]["text_layer"]["items"]])
        evidence = deepcopy(payload["pages"][0]["text_layer"]["items"][0])
        evidence.update(id="extracted-note", method="pdf-text",
                        source="Unverified displayed-base text layer")
        bundle = work.export_bundle(generated)
        bundle["state"]["evidence"].append(evidence)
        work.import_bundle(relocated, bundle)
        _, data, _, _ = work.project(relocated)
        state = work.read_head(relocated, data)["state"]
        self.assertEqual(state["evidence"], [evidence])
        self.assertEqual(state["facts"], [])
        drawing.verify(relocated, "markup-01")


if __name__ == "__main__":
    unittest.main()
