import unittest

from article_semantics import (
    analyze_article_context, analyze_sentence_context, normalize_arabic,
    split_sentences,
)


class ArabicDiscourseContextTests(unittest.TestCase):
    def test_normalization(self):
        self.assertEqual(normalize_arabic("إِنَّ القِراءةَ"), "ان القراءه")

    def test_sentence_splitting(self):
        self.assertEqual(split_sentences("الأولى. الثانية؟ الثالثة!"), ["الأولى.", "الثانية؟", "الثالثة!"])

    def test_cause_and_result_markers(self):
        cause = analyze_sentence_context("بسبب الأمطار ارتفع منسوب المياه.")
        result = analyze_sentence_context("ولذلك توقفت حركة المرور.")
        self.assertEqual(cause["relation"], "cause")
        self.assertEqual(result["relation"], "result")
        self.assertGreater(cause["confidence"], 0.7)

    def test_contrast_and_example(self):
        self.assertEqual(analyze_sentence_context("لكن النتائج كانت مختلفة.")["relation"], "contrast")
        self.assertEqual(analyze_sentence_context("على سبيل المثال، القراءة توسع المعرفة.")["relation"], "example")

    def test_paragraph_link_uses_explicit_discourse_marker(self):
        result = analyze_article_context([
            "تساقطت أمطار غزيرة طوال الليل.",
            "ولذلك ارتفع منسوب المياه في الشوارع."
        ])
        self.assertEqual(result["paragraph_links"][0]["relation"], "result")
        self.assertEqual(result["integrity"]["source_text_modified"], False)

    def test_topic_overlap_is_not_claimed_as_semantic_proof(self):
        result = analyze_article_context([
            "تساعد القراءة على زيادة المعرفة وتنمية التفكير.",
            "وتسهم المعرفة في تطوير التفكير لدى الطلاب."
        ])
        link = result["paragraph_links"][0]
        self.assertIn(link["relation"], {"topic_continuity", "uncertain"})
        self.assertIn("لا يثبت وحده", link["reason"])

    def test_preserves_source_paragraphs(self):
        source = ["عنوان المقال", "هذه فقرة كما هي، دون أي تعديل."]
        result = analyze_article_context(source)
        returned = [p["sentences"][0]["text"] for p in result["paragraphs"]]
        self.assertEqual(returned, source)
        self.assertFalse(result["integrity"]["text_rewritten"])


if __name__ == "__main__":
    unittest.main()
