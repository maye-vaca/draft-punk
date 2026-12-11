from copy import deepcopy
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from test_pdf_revision import drawing, make_pdf
from test_phase_c import contract, coordinated_brief, coordinated_proposal
from test_shared_replay import four_interpretations
from test_svg_revision import concept_source, concept_brief, concept_contract, concept_proposal
from archkit import requirements, workbench as work, svg_revision


def requirement(*, kind="code", threshold=38.1):
    source = {"reference": "Synthetic requirement fixture; NOT real building code"}
    if kind == "code":
        source.update(jurisdiction="Synthetic test jurisdiction", edition="Fixture edition 1",
                      amendments="No amendments in fixture", section="TEST-1",
                      accessed="2026-12-03")
    return {"id": "minimum-offset", "kind": kind, "description": "Synthetic minimum offset",
            "mandatory": True, "source": source,
            "applicability": {"status": "applicable", "evidence": "Synthetic fixture scope"},
            "check": {"kind": "numeric", "fact": "mounting_offset", "unit": "mm",
                      "operator": ">=", "value": threshold}}


def workspace_fixture(project):
    head = work.initialize(project)
    bundle = work.export_bundle(head)
    state = bundle["state"]
    state["requirements"] = [requirement(threshold=40)]
    client = requirement(kind="client", threshold=50)
    client.update(id="client-limit", description="Synthetic client maximum projection")
    client["check"]["operator"] = "<="
    state["requirements"].append(client)
    state["scopes"] = [{"id": name, "page": view["page"],
                        "allowed_rects_pt": [view["rect_pt"]], "protected_rects_pt": []}
                       for name, view in contract()["views"].items()]
    state["evidence"] = [{"id": "client-measurement",
                          "anchor": {"page": 1, "rect_pt": [210, 75, 280, 135],
                                     "frame": "crop-lower-left-pt"},
                          "excerpt": "Synthetic client requests a 50 mm mounting offset",
                          "source": "Synthetic fixture only; no actual code or site measurement",
                          "method": "manual"}]
    state["facts"] = [{"id": "mounting_offset",
                       "fact": {"value": 50, "unit": "mm", "status": "confirmed",
                                "source": "Synthetic client measurement"},
                       "evidence": ["client-measurement"], "disposition": "confirmed"}]
    checkpoint_data = four_interpretations()
    checkpoint_data["question"] = "Which offset respects synthetic clearance and client limits?"
    checkpoint_data["fixed"] = ["Same wall datum and orientation",
                                "Synthetic minimum 40 mm; client maximum 50 mm",
                                "No actual code or professional approval"]
    for option, value in zip(checkpoint_data["options"], (30, 40, 50, 60)):
        option["title"] = f"{value} mm mounting offset"
        x = 20 + value
        option["material"].append([[x, 30], [x + 10, 30], [x + 10, 65], [x, 65]])
        option["labels"] = [{"at": [25, 85], "text": f"OFFSET {value} mm"}]
    state["studies"] = [{
        "id": "offset-options",
        "basis_sha256": work.state_basis(head["source_sha256"], head["base"], state),
        "checkpoint": checkpoint_data,
        "proposals": {letter: coordinated_proposal(project, revision="constraint-01", value=value)
                      for letter, value in zip("ABCD", (30, 40, 50, 60))}}]
    work.import_bundle(project, bundle)
    work.render(project, project / "workspace.html")


class RequirementTests(unittest.TestCase):
    def test_numeric_boundaries_uncertainty_units_and_missing_fact(self):
        brief = coordinated_brief()
        item = requirement(threshold=25.4)
        self.assertEqual(requirements.evaluate([item], brief)["results"][0]["status"], "satisfied")
        for op, expected in ((">", "violated"), ("<=", "satisfied"), ("<", "violated"),
                             ("==", "satisfied")):
            item["check"]["operator"] = op
            self.assertEqual(requirements.evaluate([item], brief)["results"][0]["status"], expected)
        for mutation in ("unit", "status", "missing"):
            uncertain = deepcopy(brief)
            if mutation == "missing":
                uncertain["dimensions"].clear()
            else:
                uncertain["dimensions"]["mounting_offset"][mutation] = (
                    "inch" if mutation == "unit" else "estimated")
            self.assertEqual(requirements.evaluate([item], uncertain)["results"][0]["status"], "unknown")

    def test_applicability_and_client_preference_do_not_override_code(self):
        code = requirement()
        client = requirement(kind="client", threshold=1)
        client["id"] = "appearance"
        client["mandatory"] = False
        result = requirements.evaluate([code, client], coordinated_brief())
        self.assertEqual(result["blockers"], ["minimum-offset"])
        code["applicability"]["status"] = "unknown"
        self.assertEqual(requirements.evaluate([code], coordinated_brief())["status"], "blocked")
        code["mandatory"] = False
        with self.assertRaisesRegex(ValueError, "preferences"):
            requirements.validate([code])

    def test_invalid_source_duplicate_nonfinite_and_manual_review_staleness(self):
        for change in ("source", "duplicate", "nonfinite"):
            item = requirement()
            items = [item]
            if change == "source":
                del item["source"]["jurisdiction"]
            elif change == "duplicate":
                items.append(deepcopy(item))
            else:
                item["check"]["value"] = float("nan")
            with self.assertRaises(ValueError):
                requirements.validate(items)
        brief = coordinated_brief()
        reviewed = requirement()
        reviewed["check"] = {"kind": "review", "result": "satisfied",
                             "evidence": "Synthetic reviewer determination, not real approval",
                             "basis_sha256": requirements.basis(brief)}
        self.assertFalse(requirements.evaluate([reviewed], brief)["blockers"])
        brief["intent"] = "Different assembly intent"
        self.assertEqual(requirements.evaluate([reviewed], brief)["results"][0]["status"], "unknown")


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.source = self.root / "source.pdf"
        make_pdf(self.source)
        self.project = self.root / "study"
        drawing.initialize(self.source, self.project, coordinated_brief(), contract())
        self.head = work.initialize(self.project)

    def tearDown(self):
        self.temporary.cleanup()

    def head_now(self):
        _, data, _, _ = work.project(self.project)
        return work.read_head(self.project, data)

    def bundle(self):
        return work.export_bundle(self.head_now())

    def issue(self, *, resolved=False):
        return {"id": "check-datum", "anchor": {
            "page": 1, "rect_pt": [10, 10, 30, 40], "frame": "crop-lower-left-pt"},
            "question": "Which datum does the client intend?", "status": "resolved" if resolved else "open",
            "blocking": True, "response": "Mounting face" if resolved else "",
            "resolution": "Synthetic client confirms datum" if resolved else "",
            "dependencies": ["mounting_offset"]}

    def test_snapshot_import_idempotence_conflict_and_relocation(self):
        bundle = self.bundle()
        bundle["state"]["issues"] = [self.issue()]
        result = work.import_bundle(self.project, bundle)
        self.assertEqual(result["sequence"], 2)
        self.assertEqual(work.import_bundle(self.project, bundle)["status"], "unchanged")
        conflict = deepcopy(bundle)
        conflict["state"]["issues"][0]["response"] = "Different response"
        conflict["state"]["issues"][0]["status"] = "answered"
        with self.assertRaisesRegex(ValueError, "Concurrent/stale"):
            work.import_bundle(self.project, conflict)
        wrong = self.bundle()
        wrong["source_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "Wrong source"):
            work.import_bundle(self.project, wrong)
        target = self.root / "relocated"
        shutil.copytree(self.project, target)
        _, data, _, _ = work.project(target)
        self.assertEqual(work.read_head(target, data), self.head_now())

    def test_atomic_failure_and_lock_do_not_publish_partial_head(self):
        bundle = self.bundle()
        bundle["state"]["issues"] = [self.issue()]
        with patch("archkit.workbench.os.rename", side_effect=OSError("Injected interruption")):
            with self.assertRaisesRegex(OSError, "Injected"):
                work.import_bundle(self.project, bundle)
        self.assertEqual(self.head_now(), self.head)
        self.assertFalse(list((self.project / "workspace").glob(".pending-*")))
        lock = self.project / "workspace" / "write.lock"
        lock.write_text("Synthetic interrupted writer", encoding="utf-8")
        try:
            with self.assertRaisesRegex(ValueError, "locked"):
                work.import_bundle(self.project, bundle)
        finally:
            lock.unlink()

    def test_completed_candidate_can_recover_after_workspace_publication_failure(self):
        proposal = coordinated_proposal(self.project, value=50.8)
        with patch("archkit.workbench.publish", side_effect=OSError("Injected head failure")):
            with self.assertRaisesRegex(OSError, "Injected"):
                work.promote(self.project, work.hashed(self.head), proposal)
        self.assertEqual(self.head_now(), self.head)
        self.assertTrue((self.project / "revisions" / "markup-01" / "verification.json").is_file())
        result = work.recover(self.project, "markup-01", work.hashed(self.head))
        self.assertEqual(result["status"], "workspace-recovered")
        self.assertEqual(self.head_now()["base"]["id"], "markup-01")
        with self.assertRaisesRegex(ValueError, "Workspace changed"):
            work.recover(self.project, "markup-01", work.hashed(self.head))

    def test_anchor_validation_resolution_and_dependency_recheck(self):
        bundle = self.bundle()
        bundle["state"]["issues"] = [self.issue(resolved=True)]
        work.import_bundle(self.project, bundle)
        bundle = self.bundle()
        bundle["state"]["evidence"] = [{"id": "datum", "anchor": self.issue()["anchor"],
                                       "excerpt": "Existing rib crest", "source": "Synthetic crop",
                                       "method": "manual"}]
        work.import_bundle(self.project, bundle)
        self.assertEqual(self.head_now()["state"]["issues"][0]["status"], "needs_recheck")
        invalid = self.bundle()
        invalid["state"]["issues"][0]["anchor"]["rect_pt"] = [-1, 0, 10, 20]
        with self.assertRaisesRegex(ValueError, "outside"):
            work.import_bundle(self.project, invalid)
        invalid = self.bundle()
        invalid["state"]["issues"][0]["status"] = "resolved"
        invalid["state"]["issues"][0]["resolution"] = ""
        with self.assertRaisesRegex(ValueError, "Resolution"):
            work.import_bundle(self.project, invalid)
        invalid = self.bundle()
        invalid["state"]["issues"] = []
        with self.assertRaisesRegex(ValueError, "Retain existing issues"):
            work.import_bundle(self.project, invalid)

    def test_required_constraints_block_edit_and_persist_to_ordinary_children(self):
        bundle = self.bundle()
        bundle["state"]["requirements"] = [requirement()]
        work.import_bundle(self.project, bundle)
        head = self.head_now()
        bad = coordinated_proposal(self.project, value=30)
        result = work.impact(self.project, head, bad)
        self.assertEqual(result["status"], "blocked")
        self.assertEqual(result["requirements"]["blockers"], ["minimum-offset"])
        with self.assertRaisesRegex(ValueError, "Promotion blocked"):
            work.promote(self.project, work.hashed(head), bad)
        self.assertFalse((self.project / "revisions" / "markup-01").exists())
        good = coordinated_proposal(self.project, value=50.8)
        self.assertEqual(work.impact(self.project, head, good)["affected_views"],
                         ["enlargement", "plan", "section"])
        result = work.promote(self.project, work.hashed(head), good)
        self.assertEqual(result["status"], "checked-pending-review")
        saved = self.project / "revisions" / "markup-01"
        self.assertEqual(drawing.digest(self.project / "source.pdf"), drawing.digest(self.source))
        report = drawing.load_json(saved / "verification.json")
        self.assertEqual(report["checks"]["requirements"]["status"], "passed-declared-requirements")
        self.assertTrue(all(p["outside_mask_changed_pixels"] == 0 for p in report["checks"]["pages"]))
        child = coordinated_proposal(self.project, "markup-02", "markup-01", value=20)
        with self.assertRaisesRegex(ValueError, "mandatory requirements"):
            drawing.revise(self.project, child)
        for dropped in ([], [{**requirement(), "mandatory": False}]):
            child["requirements"] = dropped
            with self.assertRaises(ValueError):
                drawing.revise(self.project, child)
        self.assertEqual(drawing.verify(self.project, "markup-01")["status"], "verified-pending-review")
        # Discussion changes cannot mutate frozen context or invalidate old drawing replay.
        bundle = self.bundle()
        bundle["state"]["issues"].append({**self.issue(), "blocking": False})
        work.import_bundle(self.project, bundle)
        self.assertEqual(drawing.verify(self.project, "markup-01")["status"], "verified-pending-review")

    def test_review_attestation_is_specific_to_candidate_not_only_dimensions(self):
        reviewed = requirement()
        reviewed["check"] = {"kind": "review", "result": "unknown",
                             "evidence": "Awaiting independent synthetic review", "basis_sha256": None}
        bundle = self.bundle()
        bundle["state"]["requirements"] = [reviewed]
        work.import_bundle(self.project, bundle)
        proposal = coordinated_proposal(self.project, value=50.8)
        preview = work.impact(self.project, self.head_now(), proposal)
        self.assertEqual(preview["requirements"]["results"][0]["status"], "unknown")
        bundle = self.bundle()
        bundle["state"]["requirements"][0]["check"].update(
            result="satisfied", evidence="Synthetic independent review of candidate",
            basis_sha256=preview["review_basis_sha256"])
        work.import_bundle(self.project, bundle)
        work.promote(self.project, work.hashed(self.head_now()), proposal)
        child = coordinated_proposal(self.project, "markup-02", "markup-01")
        child["targets"] = child["targets"][:1]
        child["targets"][0]["operations"] = [
            {"kind": "line", "start": [170, 55], "end": [190, 55], "width_pt": 0.6}]
        with self.assertRaisesRegex(ValueError, "mandatory requirements"):
            drawing.revise(self.project, child)

    def test_blocking_issue_stale_head_and_missing_view_masks(self):
        bundle = self.bundle()
        bundle["state"]["issues"] = [self.issue()]
        work.import_bundle(self.project, bundle)
        proposal = coordinated_proposal(self.project, value=50.8)
        with self.assertRaisesRegex(ValueError, "Workspace changed"):
            work.promote(self.project, work.hashed(self.head), proposal)
        result = work.impact(self.project, self.head_now(), proposal)
        self.assertIn("blocking issues", result["blockers"][0])
        bundle = self.bundle()
        bundle["state"]["issues"][0] = self.issue(resolved=True)
        work.import_bundle(self.project, bundle)
        proposal["targets"].pop()
        result = work.impact(self.project, self.head_now(), proposal)
        self.assertEqual(result["status"], "blocked")
        self.assertIn("enlargement", result["blockers"][0])

    def test_pictured_selection_exactness_and_staleness(self):
        head = self.head_now()
        study = {"id": "offset-options",
                 "basis_sha256": work.state_basis(head["source_sha256"], head["base"], head["state"]),
                 "checkpoint": four_interpretations(),
                 "proposals": {letter: coordinated_proposal(self.project, value=value)
                               for letter, value in zip("ABCD", (30, 40, 50, 60))}}
        bundle = self.bundle()
        bundle["state"]["studies"] = [study]
        work.import_bundle(self.project, bundle)
        head = self.head_now()
        selected = {"study": "offset-options", "option": "B"}
        valid = work.impact(self.project, head, study["proposals"]["B"], selected)
        self.assertEqual(valid["status"], "ready-for-generation")
        wrong = work.impact(self.project, head, study["proposals"]["A"], selected)
        self.assertIn("differs", wrong["blockers"][0])
        bundle = self.bundle()
        bundle["state"]["issues"] = [{**self.issue(), "blocking": False}]
        work.import_bundle(self.project, bundle)
        result = work.impact(self.project, self.head_now(), study["proposals"]["B"], selected)
        self.assertIn("stale", result["blockers"][0])

    def test_no_json_fact_proposal_and_portable_viewer_cli(self):
        bundle = self.bundle()
        bundle["state"]["scopes"] = [{"id": name, "page": view["page"],
                                     "allowed_rects_pt": [view["rect_pt"]],
                                     "protected_rects_pt": []}
                                    for name, view in contract()["views"].items()]
        work.import_bundle(self.project, bundle)
        head = self.head_now()
        fact = {"value": 50.8, "unit": "mm", "status": "confirmed", "source": "Synthetic client choice"}
        proposal = work.fact_proposal(self.project, head, "markup-01", {"mounting_offset": fact},
                                      "Satisfy explicit client offset")
        self.assertEqual(len(proposal["targets"]), 3)
        self.assertEqual(work.impact(self.project, head, proposal)["status"], "ready-for-generation")
        output = self.root / "workspace.html"
        result = work.render(self.project, output)
        self.assertEqual(result["status"], "source-inspection-not-apply")
        html = output.read_text(encoding="utf-8")
        self.assertNotIn(str(self.root), html)
        self.assertNotIn("__WORKSPACE__", html)
        self.assertIn("NOT a checked review", html)
        cli = self.project / "runtime" / "drawing_revision.py"
        execution = subprocess.run([sys.executable, str(cli), "workspace", "export",
                                    str(self.project), "--output", str(self.root / "export.json")],
                                   capture_output=True, text=True)
        self.assertEqual(execution.returncode, 0, execution.stderr)
        self.assertEqual(drawing.load_json(self.root / "export.json"), work.export_bundle(head))

    def test_svg_workspace_uses_existing_geometry_engine_and_replays(self):
        source = self.root / "source.svg"
        source.write_bytes(concept_source())
        project = self.root / "svg"
        svg_revision.initialize(source, project, concept_brief(), concept_contract())
        head = work.initialize(project)
        constraint = requirement()
        constraint["check"]["fact"] = "strip_face"
        constraint["check"]["value"] = 20
        bundle = work.export_bundle(head)
        bundle["state"]["requirements"] = [constraint]
        work.import_bundle(project, bundle)
        _, data, _, _ = work.project(project)
        head = work.read_head(project, data)
        proposal = concept_proposal(project)
        result = work.promote(project, work.hashed(head), proposal)
        self.assertEqual(result["status"], "checked-pending-review")
        self.assertEqual(source.read_bytes(), (project / "source.svg").read_bytes())
        self.assertEqual(svg_revision.verify(project, "markup-01")["status"], "verified-pending-review")


if __name__ == "__main__":
    unittest.main()
