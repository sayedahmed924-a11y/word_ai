import unittest

from arabic_reference_resolution import analyze_arabic_references


class ArabicReferenceResolutionTests(unittest.TestCase):
    def test_resolves_clear_feminine_reference(self):
        result = analyze_arabic_references(
            "المدرسة مؤسسة تعليمية مهمة. وهي تقدم خدمات للطلاب."
        )
        item = next(x for x in result["references"] if x["pronoun"] == "هي")
        self.assertEqual(item["status"], "resolved")
        self.assertEqual(item["selected_antecedent"], "المدرسة")

    def test_detects_pronoun_with_attached_conjunction(self):
        result = analyze_arabic_references("الجامعة مؤسسة كبيرة. وهي تقدم خدمات.")
        item = next(x for x in result["references"] if x["pronoun"] == "هي")
        self.assertEqual(item["surface_form"], "وهي")

    def test_does_not_invent_antecedent_at_document_start(self):
        result = analyze_arabic_references("هو عنصر مهم في هذه العملية.")
        item = result["references"][0]
        self.assertEqual(item["status"], "unresolved")
        self.assertIsNone(item["selected_antecedent"])

    def test_preserves_input_and_reports_limits(self):
        source = "الجامعة مؤسسة كبيرة. وهي تضم كليات متعددة."
        result = analyze_arabic_references(source)
        self.assertEqual(result["integrity"], {
            "source_text_modified": False, "text_rewritten": False
        })
        self.assertTrue(result["limitations"])

    def test_detects_demonstrative(self):
        result = analyze_arabic_references(
            "المشروع خطة واضحة. وهذا يحتاج إلى متابعة."
        )
        self.assertTrue(any(x["pronoun"] == "هذا" for x in result["references"]))


if __name__ == "__main__":
    unittest.main()
