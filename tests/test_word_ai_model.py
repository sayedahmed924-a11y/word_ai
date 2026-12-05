import unittest
from unittest.mock import patch
from word_ai_model import WordAIModel, load_model, MODEL_NAME

class UnifiedWordAIModelTests(unittest.TestCase):
    def test_one_entry_point_reports_hybrid_architecture(self):
        model = load_model()
        self.assertIsInstance(model, WordAIModel)
        with patch("hybrid_engine.engine_status", return_value={"offline": True}):
            info = model.info()
        self.assertEqual(info["name"], MODEL_NAME)
        self.assertEqual(info["architecture"], "unified_hybrid_pipeline")
        self.assertTrue(info["single_entry_point"])
        self.assertFalse(info["neural_weights_are_unified"])
        self.assertIn("article_intelligence", info["components"])
        self.assertIn("semantic_format_feedback", info["components"])

    def test_analyze_text_uses_complete_article_pipeline(self):
        result = WordAIModel().analyze_text([
            "أهمية القراءة", "مقدمة",
            "تساعد القراءة على تنمية المعرفة.", "الخاتمة",
            "وفي الختام، القراءة مهمة للمجتمع."
        ])
        self.assertIn("document_structure", result)
        self.assertIn("semantic_map", result)
        self.assertEqual(result["word_ai_model"]["pipeline"], "unified_hybrid_pipeline")
        self.assertFalse(result["integrity"]["text_rewritten"])

    def test_feedback_router_rejects_unknown_kind(self):
        with self.assertRaises(ValueError):
            WordAIModel().remember(kind="unknown", accepted=True)

    def test_visual_feedback_routes_to_visual_learning(self):
        with patch("feedback_learning.record_format_feedback", return_value={"ok": True}) as mocked:
            result = WordAIModel().remember(kind="visual", accepted=True, profile_name="article")
        self.assertEqual(result, {"ok": True})
        self.assertEqual(mocked.call_args.kwargs["profile_name"], "article")

if __name__ == "__main__":
    unittest.main()
