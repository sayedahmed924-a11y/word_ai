import unittest
from ai_dashboard import build_dashboard_summary


class AIDashboardTests(unittest.TestCase):
    def test_summarizes_training_state(self):
        result = build_dashboard_summary({"general": {
            "label": "المكتبة العامة", "sample_count": 7,
            "tiny_format_ai": {"version": 1},
            "tiny_format_ai_training": {"available": True, "sample_count": 7, "loss": 0.012},
            "semantic_training": {"validation_accuracy": 0.875},
            "trained_at": "2026-11-29T10:00:00+02:00"
        }})
        self.assertEqual(result["profile_count"], 1)
        self.assertEqual(result["total_examples"], 7)
        self.assertEqual(result["trained_profiles"], 1)
        self.assertEqual(result["profiles"][0]["semantic_accuracy"], "87.5%")

    def test_untrained_profile_has_clear_reason(self):
        result = build_dashboard_summary({"small": {
            "sample_count": 3,
            "tiny_format_ai_training": {"available": False, "sample_count": 3, "reason": "يلزم 4 نماذج صالحة"}
        }})
        self.assertEqual(result["trained_profiles"], 0)
        self.assertEqual(result["profiles"][0]["status"], "يلزم 4 نماذج صالحة")
        self.assertEqual(result["profiles"][0]["semantic_accuracy"], "غير متاحة")


if __name__ == "__main__":
    unittest.main()
