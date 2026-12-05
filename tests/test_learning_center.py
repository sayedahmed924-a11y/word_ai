import unittest
from learning_center import format_status_text

class LearningCenterTextTests(unittest.TestCase):
    def test_formats_profile_and_feedback_status_in_arabic(self):
        text = format_status_text({
            "profile_count": 1,
            "profiles": [{
                "name": "Arabic Office", "sample_count": 12,
                "source_types": {"DOCX": 8, "HTML": 4},
                "document_types": {"تقرير إداري": 12},
                "training_method": "statistical_style_imitation",
                "neural_training": {"available": True},
                "semantic_training": {"available": False},
            }],
            "feedback_dimensions": {
                "colors": {"approved_examples": 3, "correction_examples": 1, "active": True}
            },
        })
        self.assertIn("Arabic Office", text)
        self.assertIn("12", text)
        self.assertIn("التخصيص نشط", text)
        self.assertIn("النموذج العصبي: متاح", text)
    def test_empty_status_prompts_for_training(self):
        text = format_status_text({"profile_count": 0, "profiles": [], "feedback_dimensions": {}})
        self.assertIn("ابدأ التدريب", text)

if __name__ == "__main__":
    unittest.main()
