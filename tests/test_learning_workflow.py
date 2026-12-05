import tempfile
import unittest
from pathlib import Path
from learning_workflow import discover_training_examples, get_learning_status, record_user_review

class LearningWorkflowTests(unittest.TestCase):
    def test_discovers_docx_and_html_recursively_and_ignores_other_files(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "one.docx").write_bytes(b"not parsed during discovery")
            (root / "two.HTML").write_text("<html></html>", encoding="utf-8")
            (root / "ignore.pdf").write_bytes(b"x")
            nested = root / "nested"
            nested.mkdir()
            (nested / "three.htm").write_text("<html></html>", encoding="utf-8")
            (nested / "~$locked.docx").write_bytes(b"x")
            found = discover_training_examples(root)
            self.assertEqual([p.name for p in found], ["one.docx", "three.htm", "two.HTML"])

    def test_rejects_missing_folder_and_file_limit(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with self.assertRaises(NotADirectoryError):
                discover_training_examples(root / "missing")
            (root / "a.docx").write_bytes(b"x")
            (root / "b.docx").write_bytes(b"x")
            with self.assertRaises(ValueError):
                discover_training_examples(root, max_files=1)

    def test_review_records_only_visual_allowlisted_fields(self):
        with tempfile.TemporaryDirectory() as temp:
            feedback = Path(temp) / "feedback.json"
            profile = {
                "label": "blue-office", "font_name": "Tahoma", "font_size": 12,
                "title_size": 20, "accent": [20, 70, 120],
                "student_name": "لا يجب تخزينه", "document_text": "لا يجب تخزينه",
            }
            result = record_user_review(
                "blue-office", True, profile, rating=5,
                feedback_path=feedback, rtl=True,
            )
            self.assertEqual(result["accepted"], 1)
            stored = feedback.read_text(encoding="utf-8")
            self.assertNotIn("لا يجب تخزينه", stored)
            self.assertNotIn("student_name", stored)

    def test_status_reports_profiles_and_learning_dimensions(self):
        with tempfile.TemporaryDirectory() as temp:
            library = Path(temp) / "library.json"
            library.write_text(
                '{"blue":{"sample_count":3,"source_types":{"DOCX":2,"HTML":1}}}',
                encoding="utf-8",
            )
            status = get_learning_status(library_path=library)
            self.assertEqual(status["profile_count"], 1)
            self.assertEqual(status["profiles"][0]["name"], "blue")
            self.assertIn("colors", status["feedback_dimensions"])

if __name__ == "__main__":
    unittest.main()
