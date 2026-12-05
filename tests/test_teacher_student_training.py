import tempfile
import unittest
from pathlib import Path

from teacher_student_training import (
    approve_teacher_labels,
    propose_teacher_labels,
)


class TeacherStudentTrainingTests(unittest.TestCase):
    def test_teacher_proposes_only_agreed_high_confidence_roles(self):
        text = [
            "الفصل الأول",
            "يهدف هذا التقرير إلى توضيح الإجراءات والنتائج التي تم التوصل إليها خلال العمل.",
        ]
        report = propose_teacher_labels(text)
        self.assertEqual(report["teacher"], "explainable_two_analyzer_ensemble")
        self.assertGreaterEqual(report["proposed_count"], 1)
        self.assertTrue(all(item["teacher_agreement"] for item in report["proposals"]))
        self.assertTrue(all(item["confidence"] >= 0.88 for item in report["proposals"]))
        self.assertFalse(report["automatic_training"])
        self.assertNotIn(text[0], str(report))
        self.assertNotIn(text[1], str(report))

    def test_no_feedback_is_saved_until_explicit_approval(self):
        text = [
            "الفصل الأول",
            "يهدف هذا التقرير إلى توضيح الإجراءات والنتائج التي تم التوصل إليها خلال العمل.",
        ]
        report = propose_teacher_labels(text)
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "feedback.json"
            self.assertFalse(target.exists())
            approved = approve_teacher_labels(
                text, [report["proposals"][0]["proposal_id"]],
                feedback_path=target,
            )
            self.assertEqual(approved["saved_feedback_records"], 1)
            self.assertTrue(target.exists())
            self.assertNotIn(text[0], target.read_text(encoding="utf-8"))
            self.assertFalse(approved["training_started"])

    def test_unknown_and_low_confidence_ids_are_not_saved(self):
        text = ["عنوان قصير"]
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "feedback.json"
            result = approve_teacher_labels(
                text, ["not-a-real-proposal"], feedback_path=target
            )
            self.assertEqual(result["saved_feedback_records"], 0)
            self.assertEqual(result["unknown_or_low_confidence_ids"], ["not-a-real-proposal"])
            self.assertFalse(target.exists())


if __name__ == "__main__":
    unittest.main()
