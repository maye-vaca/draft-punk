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
from test_workbench import requirement
from archkit import workbench as work, workspace_merge as merge


def issue(name="datum"):
    return {"id": name, "anchor": {"page": 1, "rect_pt": [10, 10, 30, 40],
                                  "frame": "crop-lower-left-pt"},
            "question": "Which mounting datum?", "status": "open", "blocking": False,
            "response": "", "resolution": "", "dependencies": ["mounting_offset"]}


def resolved(record, answer):
    return {**deepcopy(record), "status": "resolved", "response": answer,
            "resolution": "Synthetic review evidence: " + answer}


def reviewer_fixture(project):
    head = work.initialize(project)
    bundle = work.export_bundle(head)
    bundle["state"]["issues"] = [issue()]
    work.import_bundle(project, bundle)
    _, data, _, _ = work.project(project)
    head = work.read_head(project, data)
    response = work.export_bundle(head)
    response["state"]["issues"][0] = resolved(issue(), "Reviewer proposes outer face")
    response["state"]["issues"].append({**issue("reviewer-clearance"),
                                        "question": "Confirm clearance before editing"})
    current = work.export_bundle(head)
    current["state"]["issues"][0] = resolved(issue(), "Client selected mounting face")
    work.import_bundle(project, current)
    report = merge.preview(project, response)
    drawing.write_json(project / "reviewer-response.json", response)
    drawing.write_json(project / "merge-preview.json", report)
    merge.render(report, project / "merge-review.html")
    return report


class WorkspaceMergeTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        source = self.root / "source.pdf"
        make_pdf(source)
        self.project = self.root / "study"
        drawing.initialize(source, self.project, coordinated_brief(), contract())
        work.initialize(self.project)
        self.add_issues("datum", "clearance")
        self.base = self.head()

    def tearDown(self):
        self.temporary.cleanup()

    def head(self):
        _, data, _, _ = work.project(self.project)
        return work.read_head(self.project, data)

    def add_issues(self, *names):
        bundle = work.export_bundle(self.head())
        bundle["state"]["issues"].extend(issue(name) for name in names)
        work.import_bundle(self.project, bundle)

    def response(self):
        return work.export_bundle(self.base)

    def apply_local(self, name, answer):
        bundle = work.export_bundle(self.head())
        index = next(i for i, record in enumerate(bundle["state"]["issues"]) if record["id"] == name)
        bundle["state"]["issues"][index] = resolved(bundle["state"]["issues"][index], answer)
        work.import_bundle(self.project, bundle)

    def commit(self, report):
        return merge.commit(self.project, report, work.hashed(self.head()))

    def test_disjoint_answers_merge_without_losing_current_records(self):
        response = self.response()
        response["state"]["issues"][1] = resolved(issue("clearance"), "Reviewer clearance")
        self.apply_local("datum", "Client datum")
        before = self.head()
        report = merge.preview(self.project, response)
        self.assertEqual(self.head(), before, "Preview must be read-only")
        self.assertEqual(report["status"], "ready")
        self.assertEqual(report["changes"], [{"collection": "issues", "id": "clearance",
                                               "action": "update"}])
        self.commit(report)
        records = {record["id"]: record for record in self.head()["state"]["issues"]}
        self.assertEqual(records["datum"]["response"], "Client datum")
        self.assertEqual(records["clearance"]["response"], "Reviewer clearance")
        self.assertEqual(self.head()["response_sha256"], work.hashed(response))
        self.assertFalse(any((self.project / "revisions").iterdir()))

    def test_whole_issue_conflict_requires_explicit_choice(self):
        response = self.response()
        response["state"]["issues"][0] = resolved(issue(), "Reviewer datum")
        self.apply_local("datum", "Client datum")
        report = merge.preview(self.project, response)
        self.assertEqual(report["status"], "conflicts")
        self.assertEqual(len(report["conflicts"]), 1)
        self.assertEqual(report["conflicts"][0]["base"], issue())
        original = self.head()
        with self.assertRaisesRegex(ValueError, "Choose current or incoming"):
            self.commit(report)
        self.assertEqual(self.head(), original)
        report["conflicts"][0]["choice"] = "incoming"
        self.commit(report)
        actual = self.head()["state"]["issues"][0]
        self.assertEqual(actual, response["state"]["issues"][0])

    def test_declined_conflict_is_remembered_and_duplicate_cannot_reopen_later_work(self):
        response = self.response()
        response["state"]["issues"][0] = resolved(issue(), "Reviewer datum")
        self.apply_local("datum", "Client datum")
        report = merge.preview(self.project, response)
        report["conflicts"][0]["choice"] = "current"
        self.commit(report)
        self.apply_local("datum", "Later agreement")
        before = self.head()
        duplicate = merge.preview(self.project, response)
        self.assertEqual(duplicate["status"], "already-integrated")
        self.assertEqual(self.commit(duplicate)["status"], "unchanged")
        self.assertEqual(self.head(), before)
        changed_response = deepcopy(response)
        changed_response["state"]["issues"][0]["response"] = "Different content with same record ID"
        self.assertEqual(merge.preview(self.project, changed_response)["status"], "conflicts")

    def test_same_id_additions_conflict_and_reorder_is_not_a_conflict(self):
        response = self.response()
        response["state"]["issues"].append({**issue("new-question"), "question": "Reviewer question"})
        self.add_issues("new-question")
        report = merge.preview(self.project, response)
        self.assertIsNone(report["conflicts"][0]["base"])
        self.assertEqual(report["conflicts"][0]["id"], "new-question")
        response = self.response()
        response["state"]["issues"].reverse()
        self.assertEqual(merge.preview(self.project, response)["conflicts"], [])

    def test_stale_commit_and_modified_report_are_rejected_without_state_change(self):
        response = self.response()
        response["state"]["issues"][1] = resolved(issue("clearance"), "Reviewer")
        report = merge.preview(self.project, response)
        bad = deepcopy(report)
        bad["changes"] = []
        with self.assertRaisesRegex(ValueError, "context or conflict details"):
            self.commit(bad)
        self.add_issues("later")
        before = self.head()
        with self.assertRaisesRegex(ValueError, "Workspace changed"):
            self.commit(report)
        self.assertEqual(self.head(), before)

    def test_foreign_unknown_and_changed_drawing_bases_are_rejected(self):
        for field in ("source_sha256", "expected_head_sha256"):
            response = self.response()
            response[field] = "0" * 64
            with self.assertRaises(ValueError):
                merge.preview(self.project, response)
        response = self.response()
        work.promote(self.project, work.hashed(self.head()),
                     coordinated_proposal(self.project, value=50.8))
        with self.assertRaisesRegex(ValueError, "different drawing revision"):
            merge.preview(self.project, response)

    def test_issue_deletion_and_invalid_incoming_coordinates_are_rejected(self):
        response = self.response()
        response["state"]["issues"].pop()
        with self.assertRaisesRegex(ValueError, "Retain existing issues"):
            merge.preview(self.project, response)
        response = self.response()
        response["state"]["issues"][0]["anchor"]["rect_pt"] = [-10, 0, 20, 20]
        with self.assertRaisesRegex(ValueError, "outside sheet"):
            merge.preview(self.project, response)

    def test_changed_evidence_unconfirms_facts_and_reopens_resolutions(self):
        bundle = work.export_bundle(self.head())
        evidence = {"id": "measurement", "anchor": issue()["anchor"], "excerpt": "25.4 mm",
                    "source": "Synthetic client measurement", "method": "manual"}
        bundle["state"]["evidence"] = [evidence]
        bundle["state"]["facts"] = [{
            "id": "mounting_offset", "fact": coordinated_brief()["dimensions"]["mounting_offset"],
            "evidence": ["measurement"], "disposition": "confirmed"}]
        work.import_bundle(self.project, bundle)
        self.apply_local("datum", "Client confirms")
        response = work.export_bundle(self.head())
        response["state"]["evidence"][0]["excerpt"] = "Different datum; value not established"
        report = merge.preview(self.project, response)
        self.assertEqual(report["unconfirmed_facts"], ["mounting_offset"])
        self.assertIn("datum", report["rechecks"])
        self.commit(report)
        self.assertEqual(self.head()["state"]["facts"][0]["disposition"], "proposed")
        self.assertEqual(self.head()["state"]["issues"][0]["status"], "needs_recheck")

    def test_cross_record_reference_conflicts_never_commit_invalid_state(self):
        bundle = work.export_bundle(self.head())
        bundle["state"]["evidence"] = [{"id": "measurement", "anchor": issue()["anchor"],
                                       "excerpt": "25.4", "source": "Synthetic", "method": "manual"}]
        work.import_bundle(self.project, bundle)
        self.base = self.head()
        response = self.response()
        response["state"]["evidence"] = []
        local = self.response()
        local["state"]["facts"] = [{
            "id": "mounting_offset", "fact": coordinated_brief()["dimensions"]["mounting_offset"],
            "evidence": ["measurement"], "disposition": "confirmed"}]
        work.import_bundle(self.project, local)
        before = self.head()
        report = merge.preview(self.project, response)
        self.assertEqual(report["status"], "invalid")
        self.assertTrue(report["validation_errors"])
        with self.assertRaisesRegex(ValueError, "current evidence"):
            self.commit(report)
        self.assertEqual(self.head(), before)

    def test_failed_publication_is_retryable_and_receipt_is_in_same_snapshot(self):
        response = self.response()
        response["state"]["issues"][1] = resolved(issue("clearance"), "Reviewer")
        report = merge.preview(self.project, response)
        before = self.head()
        with patch("archkit.workbench.os.rename", side_effect=OSError("Injected interruption")):
            with self.assertRaisesRegex(OSError, "Injected"):
                self.commit(report)
        self.assertEqual(self.head(), before)
        self.assertNotEqual(merge.preview(self.project, response)["status"], "already-integrated")
        self.commit(report)
        self.assertEqual(merge.preview(self.project, response)["status"], "already-integrated")

    def test_merge_receipts_survive_drawing_promotion_and_relocated_replay(self):
        response = self.response()
        response["state"]["issues"][1] = resolved(issue("clearance"), "Reviewer")
        self.commit(merge.preview(self.project, response))
        work.promote(self.project, work.hashed(self.head()),
                     coordinated_proposal(self.project, value=50.8))
        copied = self.root / "relocated"
        shutil.copytree(self.project, copied)
        self.assertEqual(drawing.verify(copied, "markup-01")["status"], "verified-pending-review")
        _, data, _, _ = work.project(copied)
        before = work.read_head(copied, data)
        duplicate = merge.preview(copied, response)
        self.assertEqual(duplicate["status"], "already-integrated")
        self.assertEqual(merge.commit(copied, duplicate, work.hashed(before))["status"], "unchanged")

    def test_copied_cli_and_inert_offline_conflict_review(self):
        response = self.response()
        response["state"]["issues"][0]["question"] = "<script>window.injected=true</script>"
        self.apply_local("datum", "Client datum")
        incoming, output, review = (self.root / name for name in
                                    ("response.json", "merge.json", "review.html"))
        drawing.write_json(incoming, response)
        cli = self.project / "runtime" / "drawing_revision.py"
        run = subprocess.run([sys.executable, str(cli), "workspace", "reconcile", str(self.project),
                              "--input", str(incoming), "--output", str(output),
                              "--review-output", str(review)], capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stderr)
        report = drawing.load_json(output)
        self.assertEqual(report["status"], "conflicts")
        html = review.read_text(encoding="utf-8")
        self.assertNotIn("<script>window.injected=true</script>", html)
        self.assertNotIn(str(self.root), html)
        report["conflicts"][0]["choice"] = "current"
        decisions = self.root / "decisions.json"
        drawing.write_json(decisions, report)
        run = subprocess.run([sys.executable, str(cli), "workspace", "merge", str(self.project),
                              "--input", str(decisions), "--expected-head", work.hashed(self.head())],
                             capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stderr)


if __name__ == "__main__":
    unittest.main()
