import json
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

import run_experiment as runner
from run_experiment import OPTIONS, attempt


class ExperimentTests(unittest.TestCase):
    def test_repository_fingerprint_verifies_offline_and_detects_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)/"solver_trial"
            old = Path(tmp)/"guardrail_trial"
            root.mkdir()
            old.mkdir()
            for name in runner.FROZEN:
                (root/name).write_text("qualification fixture\n", encoding="utf-8")
            (root/"pipeline_freeze.json").write_text("{}\n", encoding="utf-8")
            (old/"checker.py").write_text("qualification checker\n", encoding="utf-8")
            with mock.patch.multiple(runner, ROOT=root, OLD=old), mock.patch.object(
                    runner.urllib.request, "urlopen", side_effect=AssertionError("Network forbidden")):
                runner.dump(root/"current_tree_freeze.json", runner.pipeline_fingerprint())
                runner.run("verify")
                (root/"placement.py").write_text("changed\n", encoding="utf-8")
                with self.assertRaisesRegex(RuntimeError, "fingerprint changed"):
                    runner.run("verify")

    def test_missing_repository_fingerprint_blocks_before_readiness(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(
                runner, "ROOT", Path(tmp)), mock.patch.object(
                runner, "ready", side_effect=AssertionError("Readiness must not run")):
            with self.assertRaisesRegex(RuntimeError, "Missing repository fingerprint"):
                runner.run("explore")

    def test_invalid_intent_not_repaired_or_placed(self):
        sent = []
        def send(payload):
            sent.append(payload)
            return json.dumps(dict(response='{"code":"exec()"}', done_reason="stop",
                                   eval_count=8)).encode()
        def place(intent):
            self.fail("Invalid intent must never reach placement")
        with tempfile.TemporaryDirectory() as tmp:
            result = attempt(Path(tmp)/"1", 111, "test", send, place)
            self.assertEqual(len(sent), 1)
            self.assertFalse(result["screen_pass"])
            self.assertFalse(result["raw_intent_valid"])
            self.assertEqual(sent[0]["options"], dict(OPTIONS, seed=111))
            self.assertTrue((Path(tmp)/"1"/"raw.txt").exists())

    def test_transport_failure_has_evidence_and_no_retry(self):
        def send(payload):
            raise urllib.error.URLError("qualification failure")
        with tempfile.TemporaryDirectory() as tmp:
            result = attempt(Path(tmp)/"1", 111, "test", send)
            self.assertEqual(result["status"], "transport_failure_no_retry")
            self.assertTrue((Path(tmp)/"1"/"transport_failure.json").exists())

    def test_valid_intent_failed_search_never_uses_reference(self):
        intent = dict(bath_corner="SW", sleep_corner="NE", kitchen_side="N",
                      window_sides=["N", "E"], priority="open_center", reason="mock test")
        def send(payload):
            return json.dumps(dict(response=json.dumps(intent), done_reason="stop", eval_count=50)).encode()
        def place(got):
            self.assertEqual(got, intent)
            return dict(layout=None, stats=dict(stop="bounded_search_limit", elapsed_seconds=.01))
        with tempfile.TemporaryDirectory() as tmp:
            result = attempt(Path(tmp)/"1", 111, "test", send, place)
            self.assertTrue(result["raw_intent_valid"])
            self.assertFalse(result["screen_pass"])
            self.assertFalse((Path(tmp)/"1"/"layout.json").exists())


if __name__ == "__main__":
    unittest.main()
