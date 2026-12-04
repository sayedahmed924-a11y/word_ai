import unittest
from structure_understanding import classify_paragraphs

class ParagraphRoleTests(unittest.TestCase):
    def test_title_and_heading_context(self):
        rows = classify_paragraphs([
            "تقرير متابعة أعمال الإدارة",
            "مقدمة",
            "يهدف هذا التقرير إلى توضيح ما تم إنجازه خلال العام.",
        ])["paragraphs"]
        self.assertEqual(rows[0]["role"], "title")
        self.assertEqual(rows[1]["role"], "heading")
        self.assertEqual(rows[2]["role"], "paragraph")

    def test_bullets_and_numbered_items(self):
        rows = classify_paragraphs(["• مراجعة الملفات", "٢- اعتماد النتائج"])["paragraphs"]
        self.assertEqual(rows[0]["role"], "bullet_item")
        self.assertEqual(rows[1]["role"], "numbered_item")

    def test_repeated_fields_are_table_candidates(self):
        rows = classify_paragraphs([
            "اسم الطالب: أحمد محمد",
            "الرقم الجامعي: 12345",
            "القسم: بترول",
        ])["paragraphs"]
        self.assertTrue(all(row["role"] == "table_row_candidate" for row in rows))

    def test_implicit_list_and_caption_detection(self):
        rows = classify_paragraphs([
            "مراجعة الطلبات",
            "فحص المستندات",
            "اعتماد النتيجة",
            "جدول رقم ٢",
        ])["paragraphs"]
        self.assertTrue(all(rows[i]["role"] == "implicit_list_item" for i in range(3)))
        self.assertEqual(rows[3]["role"], "caption")

    def test_paragraph_text_is_not_modified(self):
        source = ["  الطالب: أحمد  ", "هذه جملة طويلة تشرح سبب الطلب وتفاصيله."]
        classify_paragraphs(source)
        self.assertEqual(source, ["  الطالب: أحمد  ", "هذه جملة طويلة تشرح سبب الطلب وتفاصيله."])

if __name__ == "__main__":
    unittest.main()
