import json
import tempfile
import unittest
from pathlib import Path

from feedback_learning import (
    CORRECTION_CATEGORIES,
    get_profile_feedback_summary,
    record_format_feedback,
)


class FeedbackLearningTests(unittest.TestCase):
    def test_records_aggregate_feedback_without_document_content(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "feedback.json"
            result = record_format_feedback(
                "blue-office", True, rating=5,
                corrections=["colors", "tables"], feedback_path=path
            )
            self.assertEqual(result["accepted"], 1)
            self.assertEqual(result["average_rating"], 5.0)
            raw = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(set(raw["profiles"]["blue-office"]["corrections"]), {"colors", "tables"})
            self.assertNotIn("document_text", path.read_text(encoding="utf-8"))

    def test_repeated_rejection_reduces_recommendation_adjustment(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "feedback.json"
            for _ in range(4):
                record_format_feedback("weak-style", False, feedback_path=path)
            summary = get_profile_feedback_summary("weak-style", path)
            self.assertEqual(summary["feedback_count"], 4)
            self.assertLess(summary["recommendation_adjustment"], 0)
            self.assertGreaterEqual(summary["recommendation_adjustment"], -0.10)

    def test_repeated_acceptance_increases_recommendation_adjustment(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "feedback.json"
            for _ in range(4):
                record_format_feedback("good-style", True, feedback_path=path)
            summary = get_profile_feedback_summary("good-style", path)
            self.assertGreater(summary["recommendation_adjustment"], 0)
            self.assertLessEqual(summary["recommendation_adjustment"], 0.10)

    def test_rejects_invalid_rating_and_unknown_correction(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "feedback.json"
            with self.assertRaises(ValueError):
                record_format_feedback("style", True, rating=8, feedback_path=path)
            with self.assertRaises(ValueError):
                record_format_feedback("style", True, corrections=["free text"], feedback_path=path)
            self.assertFalse(path.exists())

    def test_summary_handles_missing_or_corrupt_store(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "feedback.json"
            path.write_text("{bad json", encoding="utf-8")
            summary = get_profile_feedback_summary("missing", path)
            self.assertEqual(summary["feedback_count"], 0)
            self.assertEqual(summary["recommendation_adjustment"], 0.0)


if __name__ == "__main__":
    unittest.main()
