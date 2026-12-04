"""Contract tests for the unified hybrid orchestration layer."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import hybrid_engine


class HybridEngineTests(unittest.TestCase):
    def test_status_is_offline_and_reports_components(self):
        status = hybrid_engine.engine_status()
        self.assertTrue(status["offline"])
        self.assertIn("rule_formatter", status)
        self.assertIn("neural_style_learning", status)

    def test_format_rejects_non_docx(self):
        with self.assertRaises(ValueError):
            hybrid_engine.format_document("input.pdf", "output.docx")

    def test_format_rejects_overwrite(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "same.docx"
            with self.assertRaises(ValueError):
                hybrid_engine.format_document(source, source)

    def test_format_calls_existing_engine_with_safe_defaults(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "input.docx"
            target = Path(folder) / "output.docx"
            source.touch()
            report = {"content_verified": True, "warnings": []}
            with patch("smart_engine.format_smart_document", return_value=report) as mocked:
                result = hybrid_engine.format_document(source, target)
            kwargs = mocked.call_args.kwargs
            self.assertFalse(kwargs["convert_to_tables"])
            self.assertTrue(kwargs["rtl"])
            self.assertTrue(kwargs["format_tables"])
            self.assertTrue(result["hybrid_engine"]["offline"])

    def test_format_warns_when_content_integrity_not_verified(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "input.docx"
            target = Path(folder) / "output.docx"
            source.touch()
            report = {"content_verified": False, "warnings": []}
            with patch("smart_engine.format_smart_document", return_value=report):
                result = hybrid_engine.format_document(source, target)
            self.assertTrue(any("تعذر تأكيد تطابق النص" in x for x in result["warnings"]))


if __name__ == "__main__":
    unittest.main()
