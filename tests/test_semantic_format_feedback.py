import json
import tempfile
import unittest
from pathlib import Path
from semantic_format_feedback import record_semantic_feedback, get_semantic_role_preferences


class SemanticFormatFeedbackTests(unittest.TestCase):
    def test_records_role_approval_and_rejection_without_document_text(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"semantic.json"
            record_semantic_feedback("report","definition",True,path)
            record_semantic_feedback("report","definition",False,path)
            state=get_semantic_role_preferences("report",path)
            self.assertEqual(state["definition"],{"accepted":1,"rejected":1})
            self.assertNotIn("document_text",path.read_text(encoding="utf-8"))

    def test_feedback_is_isolated_by_profile(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"semantic.json"
            record_semantic_feedback("report","obligation",False,path)
            self.assertEqual(get_semantic_role_preferences("academic",path),{})

    def test_rejects_unknown_role_or_non_boolean_decision(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"semantic.json"
            with self.assertRaises(ValueError):
                record_semantic_feedback("report","paragraph",True,path)
            with self.assertRaises(ValueError):
                record_semantic_feedback("report","definition","yes",path)
            self.assertFalse(path.exists())


if __name__ == "__main__":
    unittest.main()
