import importlib.util
import json
from pathlib import Path
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("draft_punk_qualifier", ROOT / "tools" / "qualify_package.py")
qualifier = importlib.util.module_from_spec(spec)
spec.loader.exec_module(qualifier)


class PublicationTests(unittest.TestCase):
    def test_build_paths_in_plain_or_json_escaped_handoffs_are_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            bundle = root / "bundle"
            bundle.mkdir()
            origin = root / "private-build"
            handoff = bundle / "handoff.json"
            for value in (str(origin), origin.as_posix(), str(origin).upper()):
                for content in (value, json.dumps({"review_page": value})):
                    handoff.write_text(content, encoding="utf-8")
                    with self.subTest(content=content), self.assertRaisesRegex(ValueError, "filesystem path"):
                        qualifier.check_portable_text(bundle, (origin,))
            handoff.write_text(json.dumps({"review_page": "revisions/markup-02/review.html"}), encoding="utf-8")
            qualifier.check_portable_text(bundle, (origin,))


if __name__ == "__main__":
    unittest.main()
