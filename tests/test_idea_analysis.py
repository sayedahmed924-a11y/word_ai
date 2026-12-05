import unittest

from idea_analysis import analyze_main_and_supporting_ideas


class ArabicIdeaAnalysisTests(unittest.TestCase):
    def test_extracts_main_and_supporting_candidates_without_rewriting(self):
        paragraphs = [
            "أهمية التعليم في بناء المجتمع",
            "يسهم التعليم في بناء المجتمع وتطوير قدرات الأفراد ورفع مستوى الوعي.",
            "كما يساعد التعليم على تنمية المهارات وتحسين فرص العمل والإنتاج.",
            "وفي الختام، يمثل التعليم أساسا مهما لتقدم المجتمع."
        ]
        result = analyze_main_and_supporting_ideas(paragraphs)
        self.assertEqual(result["status"], "ready")
        self.assertIsNotNone(result["main_idea"])
        self.assertTrue(result["supporting_ideas"])
        self.assertFalse(result["integrity"]["text_rewritten"])
        self.assertIn(result["main_idea"]["text"], paragraphs)

    def test_empty_document_is_safe(self):
        result = analyze_main_and_supporting_ideas(["", "  "])
        self.assertEqual(result["status"], "empty")
        self.assertIsNone(result["main_idea"])


if __name__ == "__main__":
    unittest.main()
