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

    def test_links_paragraphs_to_document_sections_and_attachments(self):
        report = analyze_formal_document([
            "خطاب تحويل الطالب",
            "السيد / مدير شئون الطلاب",
            "بالإشارة إلى طلب التحويل وتسليم الملف",
            "مرفقات:",
            "1- أصل شهادة الميلاد",
            "بيان حالة",
            "الطالب / أحمد محمد",
            "قيد بالسنة الإعدادية وكانت نتيجته ناجح",
        ])
        self.assertEqual(report["summary"]["section_count"], 2)
        self.assertEqual(report["paragraphs"][3]["relation"], "introduces")
        self.assertEqual(report["paragraphs"][4]["relation"], "belongs_to_attachments")
        self.assertEqual(report["paragraphs"][6]["relation"], "identifies_student")
        self.assertEqual(report["paragraphs"][7]["relation"], "belongs_to_student_record")
        self.assertNotEqual(report["paragraphs"][0]["section_id"], report["paragraphs"][5]["section_id"])

    def test_unlinked_attachment_item_is_flagged_for_review(self):
        report = analyze_formal_document(["بيان حالة", "1- صورة بطاقة"])
        self.assertTrue(report["paragraphs"][1]["requires_review"])
        self.assertEqual(report["paragraphs"][1]["relation"], "unlinked_list_item")

if __name__ == "__main__":
    unittest.main()
