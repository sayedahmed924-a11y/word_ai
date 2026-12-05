import unittest
from arabic_document_structure import classify_paragraphs, correction_record

class ArabicDocumentStructureTests(unittest.TestCase):
    def test_roles_and_exact_text_preservation(self):
        source = [
            "طلب إفادة قيد",
            "السيد الأستاذ مدير إدارة شئون الطلاب",
            "الموضوع: طلب إفادة",
            "تحية طيبة وبعد،،،",
            "يرجى التكرم بمراجعة البيانات الواردة في الملف المرفق.",
            "1- مراجعة الرقم الجامعي",
            "2- مراجعة حالة القيد",
            "وتفضلوا بقبول فائق الاحترام",
            "مدير الإدارة",
            "2026/12/05",
        ]
        result = classify_paragraphs(source)
        self.assertEqual([x["text"] for x in result["paragraphs"]], source)
        self.assertTrue(result["text_preserved"])
        self.assertFalse(result["content_modified"])
        roles = [x["role"] for x in result["paragraphs"]]
        self.assertIn("subject", roles)
        self.assertIn("numbered_item", roles)
        self.assertIn("date", roles)
        self.assertIn("closing", roles)

    def test_explicit_list_group(self):
        result = classify_paragraphs(["• بند أول", "• بند ثان", "فقرة ختامية."])
        self.assertEqual(len(result["list_groups"]), 1)
        self.assertEqual(len(result["list_groups"][0]["paragraph_indices"]), 2)

    def test_correction_does_not_store_text(self):
        record = correction_record("عنوان تجريبي", "heading")
        self.assertEqual(record["label"], "heading")
        self.assertNotIn("text", record)
        self.assertNotIn("normalized", record["features"])

if __name__ == "__main__":
    unittest.main()
