import json
import tempfile
import unittest
from pathlib import Path

from docx import Document

from training_library.docx_teacher_workflow import create_review, approve_review


class DocxTeacherWorkflowTests(unittest.TestCase):
    def make_docx(self, path):
        doc = Document()
        doc.add_paragraph("الفصل الأول")
        doc.add_paragraph(
            "يهدف هذا التقرير إلى توضيح الإجراءات والنتائج التي تم التوصل إليها خلال العمل."
        )
        doc.save(path)

    def test_review_file_contains_preview_but_no_automatic_learning(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "sample.docx"
            review = Path(folder) / "review.json"
            self.make_docx(source)
            result = create_review(source, review)
            payload = json.loads(review.read_text(encoding="utf-8"))
            self.assertGreaterEqual(result["proposed_count"], 1)
            self.assertTrue(payload["review_required"])
            self.assertFalse(result["automatic_training"])
            self.assertIn("preview", payload["items"][0])

    def test_approval_saves_only_selected_current_proposals(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "sample.docx"
            review = Path(folder) / "review.json"
            feedback = Path(folder) / "feedback.json"
            self.make_docx(source)
            create_review(source, review)
            payload = json.loads(review.read_text(encoding="utf-8"))
            proposal_id = payload["items"][0]["proposal_id"]
            result = approve_review(source, review, [proposal_id], feedback_path=feedback)
            self.assertEqual(result["saved_feedback_records"], 1)
            self.assertTrue(feedback.exists())
            self.assertNotIn("الفصل الأول", feedback.read_text(encoding="utf-8"))
            self.assertFalse(result["training_started"])

    def test_stale_or_forged_id_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "sample.docx"
            review = Path(folder) / "review.json"
            feedback = Path(folder) / "feedback.json"
            self.make_docx(source)
            create_review(source, review)
            result = approve_review(source, review, ["forged-id"], feedback_path=feedback)
            self.assertEqual(result["saved_feedback_records"], 0)
            self.assertFalse(feedback.exists())


    def test_review_cannot_inject_low_confidence_proposal(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "sample.docx"
            review = Path(folder) / "review.json"
            feedback = Path(folder) / "feedback.json"
            self.make_docx(source)
            create_review(source, review)
            payload = json.loads(review.read_text(encoding="utf-8"))
            payload["min_confidence"] = 0.01
            payload["items"].append({"proposal_id": "forged-low-confidence-id"})
            review.write_text(json.dumps(payload), encoding="utf-8")
            result = approve_review(source, review, ["forged-low-confidence-id"], feedback_path=feedback)
            self.assertEqual(result["saved_feedback_records"], 0)
            self.assertFalse(feedback.exists())

if __name__ == "__main__":
    unittest.main()
