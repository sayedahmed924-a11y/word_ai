import json
import tempfile
import unittest
from pathlib import Path

from feedback_learning import (
    CORRECTION_CATEGORIES,
    apply_learned_style_preferences,
    build_style_snapshot,
    get_dimension_learning_summary,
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

    def test_approved_style_snapshots_are_learned_per_dimension(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "feedback.json"
            approved_good = {
                "typography": {"font_name": "Tahoma", "font_size": 12, "title_size": 20},
                "colors": {"accent": [20, 70, 120], "title_color": [20, 70, 120]},
                "spacing": {"space_after": 8, "line_spacing": 1.2, "margin": 2.2},
            }
            approved_bad = {
                "typography": {"font_name": "Tahoma", "font_size": 12, "title_size": 20},
                "colors": {"accent": [200, 10, 10], "title_color": [200, 10, 10]},
                "spacing": {"space_after": 8, "line_spacing": 1.2, "margin": 2.2},
            }
            record_format_feedback(
                "blue-office", True, style_snapshot=approved_good, feedback_path=path
            )
            record_format_feedback(
                "blue-office", True, style_snapshot=approved_bad, feedback_path=path
            )
            rejected = {
                "colors": {"accent": [200, 10, 10], "title_color": [200, 10, 10]}
            }
            record_format_feedback(
                "blue-office", False, corrections=["colors"],
                style_snapshot=rejected, feedback_path=path
            )
            candidate = {
                "font_name": "Arial", "font_size": 11, "title_size": 18,
                "accent": [0, 0, 0], "title_color": [0, 0, 0],
                "space_after": 4, "line_spacing": 1.0, "margin": 1.5,
            }
            learned, report = apply_learned_style_preferences(candidate, path)
            self.assertEqual(learned["accent"], [20, 70, 120])
            self.assertEqual(learned["font_name"], "Arial")
            self.assertEqual(learned["font_size"], 11)
            self.assertEqual(learned["space_after"], 4)
            self.assertEqual(report["dimensions"], ["colors"])
            self.assertEqual(report["changed_fields"], ["accent", "title_color"])


    def test_heading_dimension_learns_title_and_heading_design(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "feedback.json"
            approved = {"headings": {
                "title_size": 22, "heading_size": 15,
                "title_color": [20, 70, 120], "heading_color": [40, 90, 130],
            }}
            for _ in range(2):
                record_format_feedback("heading-style", True,
                                       style_snapshot=approved, feedback_path=path)
            record_format_feedback("heading-style", False, corrections=["headings"],
                                   style_snapshot={"headings": {
                                       "title_size": 18, "heading_size": 12,
                                       "title_color": [200, 10, 10],
                                       "heading_color": [200, 10, 10],
                                   }}, feedback_path=path)
            learned, report = apply_learned_style_preferences({
                "title_size": 18, "heading_size": 12,
                "title_color": [0, 0, 0], "heading_color": [0, 0, 0],
            }, path)
            self.assertEqual(learned["title_size"], 22)
            self.assertEqual(learned["heading_size"], 15)
            self.assertEqual(learned["title_color"], [20, 70, 120])
            self.assertEqual(report["dimensions"], ["headings"])

    def test_snapshot_contains_only_allowlisted_visual_fields(self):
        profile = {
            "font_name": "Tahoma", "font_size": 12, "accent": [1, 2, 3],
            "student_name": "بيانات شخصية", "document_text": "محتوى سري",
        }
        snapshot = build_style_snapshot(profile, rtl=True)
        encoded = json.dumps(snapshot, ensure_ascii=False)
        self.assertNotIn("بيانات شخصية", encoded)
        self.assertNotIn("محتوى سري", encoded)
        self.assertEqual(snapshot["rtl"]["rtl_direction"], "rtl")
        self.assertEqual(snapshot["typography"]["font_name"], "Tahoma")

    def test_dimension_summary_requires_positive_and_targeted_negative_examples(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "feedback.json"
            snapshot = {"colors": {"accent": [1, 2, 3]}}
            for _ in range(2):
                record_format_feedback("s", True, style_snapshot=snapshot, feedback_path=path)
            record_format_feedback("s", False, corrections=["colors"],
                                   style_snapshot=snapshot, feedback_path=path)
            summary = get_dimension_learning_summary(path)
            self.assertTrue(summary["colors"]["active"])
            self.assertFalse(summary["typography"]["active"])

    def test_legacy_feedback_store_is_preserved_when_upgraded(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "feedback.json"
            path.write_text(json.dumps({
                "version": 1,
                "profiles": {"legacy-style": {
                    "accepted": 3, "rejected": 1, "ratings_total": 4,
                    "ratings_count": 1, "corrections": {"colors": 1}
                }}
            }), encoding="utf-8")
            before = get_profile_feedback_summary("legacy-style", path)
            self.assertEqual(before["accepted"], 3)
            record_format_feedback(
                "legacy-style", True,
                style_snapshot={"typography": {"font_name": "Tahoma"}},
                feedback_path=path,
            )
            after = get_profile_feedback_summary("legacy-style", path)
            stored = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(stored["version"], 3)
            self.assertEqual(after["accepted"], 4)
            self.assertEqual(after["rejected"], 1)

    def test_summary_handles_missing_or_corrupt_store(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "feedback.json"
            path.write_text("{bad json", encoding="utf-8")
            summary = get_profile_feedback_summary("missing", path)
            self.assertEqual(summary["feedback_count"], 0)
            self.assertEqual(summary["recommendation_adjustment"], 0.0)


    def test_learned_preferences_are_isolated_by_document_profile(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "feedback.json"
            approved = {"colors": {"accent": [12, 70, 110]}}
            rejected = {"colors": {"accent": [220, 10, 10]}}
            for _ in range(2):
                record_format_feedback("report", True, style_snapshot=approved, feedback_path=path)
            record_format_feedback("report", False, corrections=["colors"],
                                   style_snapshot=rejected, feedback_path=path)
            for _ in range(2):
                record_format_feedback("data", True,
                                       style_snapshot={"colors": {"accent": [30, 120, 90]}},
                                       feedback_path=path)
            report_profile, report_state = apply_learned_style_preferences(
                {"accent": [0, 0, 0]}, path, profile_name="report"
            )
            data_profile, data_state = apply_learned_style_preferences(
                {"accent": [0, 0, 0]}, path, profile_name="data"
            )
            self.assertEqual(report_profile["accent"], [12, 70, 110])
            self.assertFalse(data_state["applied"])
            self.assertEqual(data_profile["accent"], [0, 0, 0])
            self.assertTrue(report_state["applied"])
            self.assertTrue(get_dimension_learning_summary(path, "report")["colors"]["active"])
            self.assertFalse(get_dimension_learning_summary(path, "data")["colors"]["active"])


if __name__ == "__main__":
    unittest.main()
