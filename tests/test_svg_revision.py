from copy import deepcopy
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from pypdf import PdfReader

from test_pdf_revision import brief, drawing
from archkit import review2d, svg_revision as svg


def concept_source():
    return b'''<svg xmlns="http://www.w3.org/2000/svg" width="720pt" height="480pt" viewBox="0 0 720 480">
<g id="sheet" fill="#000000" stroke="none" font-family="Helvetica" font-size="12">
<text id="warning" x="20" y="25">SYNTHETIC CONCEPT / NTS / NOT FOR CONSTRUCTION</text>
<text id="elevation-title" x="50" y="55">ELEVATION</text>
<text id="section-title" x="390" y="55">SECTION</text>
<g id="elev-strip" fill="none" stroke="#456789" stroke-width="2">
<line id="elev-face" x1="80" y1="85" x2="270" y2="200"/>
<text id="elev-note" x="50" y="230" fill="#000000" stroke="none">FACE: 4 mm</text>
</g>
<g id="sec-strip" fill="none" stroke="#456789" stroke-width="2">
<line id="sec-face" x1="440" y1="85" x2="440" y2="200"/>
<text id="sec-note" x="390" y="230" fill="#000000" stroke="none">FACE: 4 mm</text>
</g>
<g id="elev-rails" fill="#ccddee" stroke="#234567" stroke-width="1">
<rect id="elev-upper" x="50" y="270" width="240" height="8"/>
<rect id="elev-lower" x="50" y="340" width="240" height="8"/>
<text id="elev-position" x="50" y="400" fill="#000000" stroke="none">POSITION: 540 mm</text>
</g>
<g id="sec-rails" fill="#ccddee" stroke="#234567" stroke-width="1">
<rect id="sec-upper" x="430" y="270" width="20" height="8"/>
<rect id="sec-lower" x="430" y="340" width="20" height="8"/>
<text id="sec-position" x="390" y="400" fill="#000000" stroke="none">POSITION: 540 mm</text>
</g>
<text id="footer" x="20" y="455">Illustrative proportions only. Foundations and connections are not designed.</text>
</g></svg>'''


def concept_brief():
    result = brief()
    result.update(name="Synthetic checked SVG concept", stage="appearance-concept",
                  intent="Exercise bounded drawing changes, not a structural detail")
    result["dimensions"] = {
        "strip_face": {"value": 4, "unit": "mm", "status": "assumed",
                       "source": "Synthetic baseline; not a site measurement"},
        "rail_position": {"value": 540, "unit": "mm", "status": "assumed",
                          "source": "Synthetic position; no engineering adequacy claim"},
    }
    result["revision"]["dependencies"] = {
        "strip_face": ["elev-strip", "sec-strip"],
        "rail_position": ["elev-rails", "sec-rails"],
    }
    result["revision"]["open_decisions"] = ["Baseline: foundations and connections are not designed"]
    result["deliverable"]["target"] = "Baseline NTS concept review only"
    return result


def concept_contract():
    targets = {}
    bindings = []
    for prefix, x0, x1 in (("elev", 40, 310), ("sec", 380, 670)):
        for kind, low, high, attrs in (("strip", 70, 240, ["stroke-width"]),
                                       ("rails", 250, 410, ["y"])):
            targets[prefix + "-" + kind] = {
                "allowed_rects_svg": [[x0, low, x1, high]],
                "protected_rects_svg": [[0, 0, 720, 45], [0, 430, 720, 480]],
                "attributes": attrs, "append": kind == "rails", "text": True,
            }
        for kind, fact, element, attribute, factor in (
                ("strip", "strip_face", prefix + "-strip", "stroke-width", 0.5),
                ("rails", "rail_position", prefix + "-upper", "y", 0.5)):
            bindings.append({"id": prefix + "-" + attribute, "view": prefix + "-" + kind,
                             "fact": fact, "unit": "mm", "element": element,
                             "attribute": attribute, "factor": factor, "offset": 0})
        for kind, fact, element, template in (
                ("strip", "strip_face", prefix + "-note", "FACE: {value} {unit}"),
                ("rails", "rail_position", prefix + "-position", "POSITION: {value} {unit}")):
            bindings.append({"id": prefix + "-" + fact, "view": prefix + "-" + kind,
                             "fact": fact, "unit": "mm", "element": element,
                             "attribute": "text", "template": template})
    return {"schema_version": 1, "source": "Synthetic declared SVG targets and NTS proportions",
            "targets": targets, "bindings": bindings}


def concept_proposal(project, second=False):
    kind, fact, value = ("rails", "rail_position", 560) if second else ("strip", "strip_face", 20)
    baseline = concept_brief()
    return {
        "schema_version": 1, "revision_id": "markup-02" if second else "markup-01",
        "parent_id": "markup-01" if second else "baseline-01",
        "source_sha256": drawing.load_json(project / "project.json")["source_sha256"],
        "delta": "Correct declared rail positions" if second else "Correct declared strip face width",
        "targets": [{"id": prefix + "-" + kind, "detail": prefix + " view",
                     "reason": "Synthetic sourced correction across both views", "operations": []}
                    for prefix in ("elev", "sec")],
        "updates": {fact: {"value": value, "unit": "mm", "status": "confirmed",
                           "source": "Synthetic test-client correction, not a real design decision"}},
        "brief_updates": {
            "open_decisions": ["Second: revised connections require review" if second else
                               "First: support and foundations require review"],
            "deliverable": {**baseline["deliverable"],
                            "target": "Second checked NTS concept" if second else "First checked NTS concept"},
        },
    }


class SvgRevisionTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.source = self.root / "source.svg"
        self.source.write_bytes(concept_source())
        self.project = self.root / "study"
        svg.initialize(self.source, self.project, concept_brief(), concept_contract())

    def tearDown(self):
        self.temporary.cleanup()

    def test_two_sourced_corrections_share_lineage_replay_and_current_view_bindings(self):
        svg.revise(self.project, concept_proposal(self.project))
        svg.revise(self.project, concept_proposal(self.project, True))
        first = self.project / "revisions" / "markup-01"
        second = self.project / "revisions" / "markup-02"
        packet1, data1 = review2d.read_packet(first / "review-state.json")
        _, data2 = review2d.read_packet(second / "review-state.json")
        self.assertEqual(data2["parent"], data1["candidate"])
        self.assertEqual(data2["parent_packet_sha256"], packet1["sha256"])
        self.assertEqual(data2["context"]["source_format"], "bounded-nts-svg")
        self.assertEqual(data2["context"]["source_sha256"], drawing.digest(self.source))
        self.assertEqual(concept_source(), (self.project / "source.svg").read_bytes())
        _, index, _ = svg.parse((second / "drawing.svg").read_bytes())
        self.assertEqual(index["elev-strip"].attrib["stroke-width"], "10")
        self.assertEqual(index["sec-strip"].attrib["stroke-width"], "10")
        self.assertEqual(index["elev-upper"].attrib["y"], index["sec-upper"].attrib["y"])
        self.assertEqual(index["elev-lower"].attrib["y"], "340")
        text = PdfReader(second / "drawing.pdf").pages[0].extract_text()
        self.assertEqual(text.count("FACE: 20 mm"), 2)
        self.assertEqual(text.count("POSITION: 560 mm"), 2)
        self.assertNotIn("POSITION: 540 mm", text)
        self.assertEqual(list(PdfReader(second / "drawing.pdf").pages[0].mediabox), [0, 0, 720, 480])
        report = drawing.load_json(second / "verification.json")
        self.assertEqual(report["checks"]["pages"][0]["outside_mask_changed_pixels"], 0)
        self.assertIsNone(report["snapshot"]["brief"]["revision"]["user_approval"])
        self.assertEqual(len(report["snapshot"]["brief"]["revision"]["superseded_facts"]), 2)
        handoff = svg.verify(self.project, "markup-02", include_packet=True)
        self.assertEqual(handoff["status"], "verified-pending-human-apply")

    def test_copied_runtime_regenerates_exact_svg_pdf_previews_and_packet_without_origin(self):
        svg.revise(self.project, concept_proposal(self.project))
        svg.revise(self.project, concept_proposal(self.project, True))
        relocated = self.root / "relocated"
        shutil.copytree(self.project, relocated)
        shutil.rmtree(self.project)
        regenerated = self.root / "regenerated"
        result = subprocess.run(
            [sys.executable, str(relocated / "runtime" / "drawing_revision.py"), "svg", "verify",
             str(relocated), "--revision", "markup-02", "--output", str(regenerated), "--include-packet"],
            capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        for name in ("drawing.svg", "drawing.pdf", "review-state.json", "review.html",
                     "before-1.png", "after-1.png"):
            self.assertEqual((relocated / "revisions" / "markup-02" / name).read_bytes(),
                             (regenerated / name).read_bytes(), name)
        self.assertNotIn(str(self.root), (regenerated / "review.html").read_text(encoding="utf-8"))

    def test_declared_dependencies_units_and_manual_conflicts_are_enforced(self):
        for change, message in (
                (lambda c: c.update(bindings=[b for b in c["bindings"] if b["view"] != "sec-rails"]),
                 "every declared"),
                (lambda c: c["bindings"][0].update(unit="inch"), "unit"),
                (lambda c: c["bindings"][1].update(element="footer"), "outside"),
                (lambda c: c["bindings"][2].update(template="FIXED 99 mm"), "must use")):
            contract = concept_contract()
            change(contract)
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                svg.initialize(self.source, self.root / ("bad-" + message), concept_brief(), contract)
        proposal = concept_proposal(self.project)
        proposal["targets"].pop()
        with self.assertRaisesRegex(ValueError, "does not match sourced fact"):
            svg.revise(self.project, proposal)
        self.assertFalse((self.project / "revisions" / "markup-01").exists())
        proposal = concept_proposal(self.project)
        proposal["targets"][0]["operations"] = [
            {"kind": "set", "element": "elev-strip", "attributes": {"stroke-width": "99"}}]
        with self.assertRaisesRegex(ValueError, "conflicts"):
            svg.revise(self.project, proposal)

    def test_pending_strategy_font_frame_and_outside_target_edits_are_refused(self):
        proposal = concept_proposal(self.project)
        proposal["brief_updates"]["decisions"] = {
            "support": {"status": "awaiting_choice", "blocks_modeling": True,
                        "selected_option": None, "source": "Synthetic consequential strategy unresolved"}}
        with self.assertRaisesRegex(ValueError, "Unresolved modeling"):
            svg.revise(self.project, proposal)
        for operation in (
                {"kind": "set", "element": "elev-note", "attributes": {"font-size": "30"}},
                {"kind": "set", "element": "sheet", "attributes": {"stroke-width": "30"}},
                {"kind": "text", "element": "footer", "text": "Construction approved"}):
            proposal = concept_proposal(self.project)
            proposal["targets"][0]["operations"] = [operation]
            with self.subTest(operation=operation), self.assertRaisesRegex(ValueError, "permissions"):
                svg.revise(self.project, proposal)
        self.assertFalse((self.project / "revisions" / "markup-01").exists())

    def test_outside_mask_failure_retains_failed_candidate_without_publishing(self):
        svg.revise(self.project, concept_proposal(self.project))
        first_hash = drawing.digest(self.project / "revisions" / "markup-01" / "verification.json")
        proposal = concept_proposal(self.project, True)
        proposal["targets"][0]["operations"] = [
            {"kind": "set", "element": "elev-lower", "attributes": {"y": "50"}}]
        with self.assertRaisesRegex(ValueError, "outside the declared mask"):
            svg.revise(self.project, proposal)
        failed = self.project / "revisions" / "markup-02"
        self.assertTrue((failed / "drawing.svg").exists())
        self.assertFalse((failed / "verification.json").exists())
        self.assertFalse((failed / "review-state.json").exists())
        self.assertEqual(first_hash, drawing.digest(self.project / "revisions" / "markup-01" / "verification.json"))
        with self.assertRaisesRegex(ValueError, "never overwrite"):
            svg.revise(self.project, proposal)

    def test_authorized_primitive_append_is_scoped_and_replays(self):
        svg.revise(self.project, concept_proposal(self.project))
        proposal = concept_proposal(self.project, True)
        proposal["targets"][0]["operations"] = [{
            "kind": "append",
            "svg": '<rect xmlns="http://www.w3.org/2000/svg" id="extra-rail" x="50" y="360" width="240" height="8"/>',
        }]
        svg.revise(self.project, proposal)
        svg.verify(self.project, "markup-02")
        _, index, _ = svg.parse((self.project / "revisions" / "markup-02" / "drawing.svg").read_bytes())
        self.assertIn("extra-rail", index)
        self.assertNotIn("extra-rail", svg.parse(concept_source())[1])

    def test_unsupported_svg_and_external_content_fail_explicitly(self):
        content = concept_source()
        bad_inputs = [
            b'<!DOCTYPE svg [<!ENTITY x SYSTEM "file:///private">]>' + content,
            b'<?xml-stylesheet href="https://invalid.example/style.css"?>' + content,
            content.decode().encode("utf-16"),
            content.replace(b'<g id="sheet"', b'<g transform="scale(2)" id="sheet"'),
            content.replace(b'<g id="sheet"', b'<g onclick="alert(1)" id="sheet"'),
            content.replace(b"</svg>", b'<script id="bad">alert(1)</script></svg>'),
            content.replace(b"</svg>", b'<use id="bad" href="https://invalid.example/a.svg"/></svg>'),
            content.replace(b"</svg>", b'<style id="bad">text {font-size:99px}</style></svg>'),
            content.replace(b'width="720pt"', b'width="720mm"'),
            content.replace(b'viewBox="0 0 720 480"', b'viewBox="0 0 1440 960"'),
            content.replace(b'id="footer"', b'id="warning"'),
            content.replace(b"NOT FOR CONSTRUCTION", b"CONSTRUCTION READY"),
        ]
        for index, value in enumerate(bad_inputs):
            with self.subTest(case=index), self.assertRaises(ValueError):
                svg.parse(value)

    def test_invisible_warning_and_clipped_text_are_not_published(self):
        for value, message in (
                (concept_source().replace(b'id="warning"', b'fill="none" id="warning"'), "visible in-frame"),
                (concept_source().replace(b'id="footer" x="20"', b'id="footer" x="710"'), "exceeds the sheet")):
            self.source.write_bytes(value)
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                svg.initialize(self.source, self.root / "bad-layout", concept_brief(), concept_contract())
            self.assertFalse((self.root / "bad-layout").exists())

    def test_source_baseline_contract_proposal_and_artifact_tampering_are_refused(self):
        svg.revise(self.project, concept_proposal(self.project))
        for path, alter, message in (
                (self.project / "source.svg", lambda b: b.replace(b'ELEVATION', b'CHANGED'), "source changed"),
                (self.project / "baseline.pdf", lambda b: b + b"\n", "baseline changed"),
                (self.project / "project.json", lambda b: b.replace(b'"factor":0.5', b'"factor":0.6'), "does not match"),
                (self.project / "revisions" / "markup-01" / "proposal.json", lambda b: b + b"\n", "proposal changed"),
                (self.project / "revisions" / "markup-01" / "drawing.svg", lambda b: b + b"\n", "artifact changed")):
            original = path.read_bytes()
            path.write_bytes(alter(original))
            try:
                with self.subTest(path=path.name), self.assertRaisesRegex(ValueError, message):
                    svg.verify(self.project, "markup-01")
            finally:
                path.write_bytes(original)


if __name__ == "__main__":
    unittest.main()
