import tempfile
import unittest
from pathlib import Path

from contextual_semantics import model_status, analyze_contextual_cohesion


class ContextualSemanticsTests(unittest.TestCase):
    def test_missing_model_is_reported_without_crashing(self):
        with tempfile.TemporaryDirectory() as folder:
            result = analyze_contextual_cohesion(["فقرة أولى", "فقرة ثانية"], folder)
            self.assertEqual(result["status"], "model_not_installed")
            self.assertEqual(len(result["missing_files"]), 3)

    def test_status_requires_all_model_files(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertFalse(model_status(folder)["available"])
            root = Path(folder)
            for name in ("model.onnx", "tokenizer.json", "config.json"):
                (root / name).write_text("placeholder", encoding="utf-8")
            self.assertTrue(model_status(folder)["available"])

    def test_short_text_does_not_require_model_when_missing(self):
        with tempfile.TemporaryDirectory() as folder:
            result = analyze_contextual_cohesion(["نص"], folder)
            self.assertEqual(result["status"], "model_not_installed")


if __name__ == "__main__":
    unittest.main()
