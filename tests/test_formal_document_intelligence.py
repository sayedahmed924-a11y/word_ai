import unittest
from formal_document_intelligence import analyze_formal_document

class FormalDocumentIntelligenceTests(unittest.TestCase):
    def test_detects_student_status_and_academic_history(self):
        report = analyze_formal_document([
            "كلية الهندسة – جامعة القاهرة",
            "بيان حالة",
            "الطالب / أحمد محمد",
            "قيد بالسنة الإعدادية للعام الدراسي 2024/2025 وكانت نتيجته ناجح",
            "وتفضلوا بقبول فائق الاحترام",
        ])
        self.assertEqual(report["document_type"], "student_status")
        self.assertEqual(report["paragraphs"][3]["role"], "academic_history")
        self.assertEqual(report["paragraphs"][2]["role"], "student_identity")
        self.assertFalse(report["integrity"]["source_text_modified"])

    def test_detects_transfer_letter_and_attachments(self):
        report = analyze_formal_document([
            "السيد / مدير إدارة شئون التعليم والطلاب",
            "تحية طيبة وبعد",
            "بالإشارة إلى الخطاب الوارد إلينا بشأن تحويل الطالب وتسليم الملف",
            "مرفقات:",
            "1- أصل شهادة الميلاد وصورتين منها",
        ])
        self.assertEqual(report["document_type"], "transfer_letter")
        self.assertEqual(report["paragraphs"][3]["role"], "attachments_heading")
        self.assertEqual(report["paragraphs"][4]["role"], "attachment_item")

    def test_ambiguous_paragraph_is_reviewed_not_promoted(self):
        report = analyze_formal_document(["كلام عام لا يحمل علامة واضحة"])
        self.assertEqual(report["paragraphs"][0]["role"], "unknown")
        self.assertTrue(report["paragraphs"][0]["requires_review"])

    def test_mixed_bundle_is_detected(self):
        report = analyze_formal_document([
            "بيان حالة الطالب",
            "قرار ايقاف للتجنيد",
            "بيان فصل",
        ])
        self.assertEqual(report["document_type"], "mixed_official_bundle")

if __name__ == "__main__":
    unittest.main()
