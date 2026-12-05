import json
import tempfile
import unittest
from pathlib import Path

from smart_engine import record_smart_format_feedback

class SmartFeedbackBridgeTests(unittest.TestCase):
    def test_formatter_result_can_be_learned_without_storing_document_content(self):
        with tempfile.TemporaryDirectory() as temp:
            feedback = Path(temp) / "feedback.json"
            result = {
                "feedback_profile_key": "official",
                "feedback_style_snapshot": {
                    "typography": {"font_name": "Tahoma", "font_size": 12},
                    "colors": {"accent": [20, 70, 120]},
                    "spacing": {"space_after": 8, "line_spacing": 1.2, "margin": 2.0},
                    "rtl": {"rtl_direction": "rtl"},
                },
                "document_text": "بيانات لا يجب تخزينها",
            }
            summary = record_smart_format_feedback(
                result, True, rating=5, feedback_path=feedback, rtl=True
            )
            self.assertEqual(summary["accepted"], 1)
            stored = json.loads(feedback.read_text(encoding="utf-8"))
            encoded = json.dumps(stored, ensure_ascii=False)
            self.assertNotIn("بيانات لا يجب تخزينها", encoded)
            self.assertIn("official", stored["profiles"])

if __name__ == "__main__":
    unittest.main()
