import unittest

from formatting_decisions import build_formatting_plan


class FormattingDecisionTests(unittest.TestCase):
    def test_confident_article_title_gets_role_style(self):
        report = {"paragraphs": [
            {"index": 0, "text": "عنوان المقال", "role": "title",
             "confidence": 0.91, "style": {"kind": "display"}}
        ]}
        plan = build_formatting_plan(report)
        self.assertEqual(plan["decisions"][0]["decision"], "apply_role_style")
        self.assertEqual(plan["summary"]["styles_proposed"], 1)

    def test_low_confidence_stays_default_and_requires_review(self):
        report = {"paragraphs": [
            {"index": 0, "text": "عبارة قصيرة", "role": "subheading",
             "confidence": 0.52, "style": {"kind": "heading"}}
        ]}
        plan = build_formatting_plan(report)
        self.assertEqual(plan["decisions"][0]["decision"], "manual_review")
        self.assertEqual(plan["summary"]["manual_review"], 1)
        self.assertTrue(plan["policy"]["uncertain_items_keep_default_style"])

    def test_formal_document_uses_restrained_heading(self):
        report = {"paragraphs": [
            {"index": 0, "text": "الفصل الأول", "role": "section_heading",
             "confidence": 0.98, "style": {"kind": "heading"}},
            {"index": 1, "text": "تنبيه: نص إداري", "role": "callout",
             "confidence": 0.93, "style": {"kind": "callout"}}
        ]}
        plan = build_formatting_plan(report, document_type="formal")
        self.assertEqual(plan["decisions"][0]["decision"], "apply_restrained_heading")
        self.assertEqual(plan["decisions"][1]["decision"], "keep_body_style")
        self.assertTrue(plan["policy"]["formal_documents_use_restrained_styles"])

    def test_figurative_candidates_are_not_automatically_highlighted(self):
        report = {"paragraphs": [], "figurative_analysis": {"candidate_count": 3}}
        plan = build_formatting_plan(report)
        self.assertEqual(plan["summary"]["figurative_candidates_for_review_only"], 3)
        self.assertFalse(plan["policy"]["figurative_candidates_auto_highlighted"])

    def test_source_text_is_preserved(self):
        text = "هذه جملة أصلية لا يجب تغييرها."
        report = {"paragraphs": [
            {"index": 4, "text": text, "role": "body", "confidence": 0.95,
             "style": {"kind": "body"}}
        ]}
        plan = build_formatting_plan(report)
        self.assertEqual(plan["decisions"][0]["text"], text)
        self.assertTrue(plan["decisions"][0]["source_text_preserved"])
        self.assertFalse(plan["policy"]["source_text_modified"])

    def test_blank_paragraph_is_skipped(self):
        plan = build_formatting_plan({"paragraphs": [
            {"index": 2, "text": "  ", "role": "blank", "confidence": 1.0}
        ]})
        self.assertEqual(plan["decisions"][0]["decision"], "skip_blank")


if __name__ == "__main__":
    unittest.main()
