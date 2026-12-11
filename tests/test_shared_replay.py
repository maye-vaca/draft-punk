from copy import deepcopy
import json
import unittest

from test_pdf_revision import brief, drawing
from archkit.shared import checkpoint, revision


def four_interpretations():
    return {
        "schema_version": 1, "question": "Which datum and which sensor face?",
        "view": "Synthetic comparable section", "bounds_mm": [[0, 0], [100, 100]],
        "fixed": ["Same screen, orientation and scale in all alternatives"],
        "options": [
            {"id": letter, "title": title, "material": [[[10, 10], [20, 10], [20, 80], [10, 80]]],
             "voids": [], "labels": [{"at": [25, 50], "text": title}]}
            for letter, title in (
                ("A", "Crest to mounting face"), ("B", "Crest to outermost face"),
                ("C", "Flat to mounting face"), ("D", "Flat to outermost face"))],
    }


def long_interpretations():
    result = four_interpretations()
    result["question"] = "Which illustrative support arrangement should be investigated?"
    for option in result["options"]:
        option["title"] += (
            " - independent concrete-supported arm with isolated conduit through a shared "
            "screen clearance opening; anchorage, movement, sealing and all sizes remain unverified")
    return result


class SharedReplayTests(unittest.TestCase):
    def test_multiple_fact_changes_replay_independent_of_json_object_order(self):
        baseline = brief()
        baseline["dimensions"]["opening_count"] = {
            "value": 2, "unit": "opening", "status": "assumed", "source": "Synthetic baseline"}
        updates = {
            "opening_count": {"value": 1, "unit": "opening", "status": "confirmed",
                              "source": "Synthetic client selection"},
            "mounting_offset": {"value": 38.1, "unit": "mm", "status": "confirmed",
                                "source": "Synthetic client correction"},
        }
        original = revision.advance_revision(baseline, "two-facts", "Two fact changes", updates=updates)
        replayed = revision.advance_revision(
            baseline, "two-facts", "Two fact changes",
            updates=json.loads(revision.canonical(updates)))
        self.assertEqual(revision.make_snapshot(original), revision.make_snapshot(replayed))

    def test_multiple_decision_updates_and_retirements_are_order_independent(self):
        baseline = brief()
        awaiting = {"status": "awaiting_choice", "blocks_modeling": True,
                    "selected_option": None, "source": "Synthetic unresolved choice"}
        baseline["decisions"] = {name: deepcopy(awaiting) for name in ("zeta", "alpha", "old-z", "old-a")}
        selected = {"status": "selected", "blocks_modeling": True,
                    "selected_option": "Study only", "source": "Synthetic selection"}
        updates = {
            "retire_decisions": {
                "old-z": {"replaced_by": "zeta", "source": "Synthetic retirement"},
                "old-a": {"replaced_by": "alpha", "source": "Synthetic retirement"}},
            "decisions": {"zeta": deepcopy(selected), "alpha": deepcopy(selected)},
        }
        original = revision.advance_revision(baseline, "decisions", "Select and retire", brief_updates=updates)
        replay = revision.advance_revision(
            baseline, "decisions", "Select and retire",
            brief_updates=json.loads(revision.canonical(updates)))
        self.assertEqual(revision.make_snapshot(original), revision.make_snapshot(replay))

    def test_four_pictured_options_have_exactly_one_label_each_and_two_still_work(self):
        proposal = four_interpretations()
        rendered = checkpoint.render(proposal)
        for letter in "ABCD":
            self.assertEqual(rendered.count(f"<h2>{letter}:"), 1)
        self.assertNotIn("A: C:", rendered)
        self.assertIn("Choose A, B, C or D", rendered)
        proposal["options"] = proposal["options"][:2]
        rendered = checkpoint.render(proposal)
        self.assertEqual(rendered.count("<section>"), 2)
        self.assertIn("Choose A or B", rendered)

    def test_checkpoint_rejects_mismatched_labels_instead_of_renaming_them(self):
        proposal = four_interpretations()
        proposal["options"][2]["id"] = "A"
        with self.assertRaisesRegex(ValueError, "Alternatives"):
            checkpoint.render(proposal)


if __name__ == "__main__":
    unittest.main()
