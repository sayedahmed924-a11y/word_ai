import unittest
from pathlib import Path

from docx import Document

from html_server import OUTPUTS, app


class OfficialLetterGeneratorTests(unittest.TestCase):
    def setUp(self):
        app.config.update(TESTING=True)
        self.client = app.test_client()
        self.created = []

    def tearDown(self):
        for path in self.created:
            path.unlink(missing_ok=True)

    def test_create_official_letter_docx_from_arabic_text(self):
        source = (
            "كلية الهندسة – جامعة القاهرة\n"
            "مراقبة الشئون التعليمية\n"
            "ــــــــــــــــــــ\n"
            "السيد/ مدير إدارة شئون التعليم والطلاب\n"
            "تحية طيبة وبعد،،،\n"
            "نتشرف بالإحاطة بأنه تم تسليم الملف.\n"
            "وتفضلوا بقبول فائق الاحترام،،،\n"
            "المختص                         مدير شئون الطلاب\n"
            "المرفقات:\n"
            "1- أصل شهادة الميلاد."
        )
        response = self.client.post(
            "/api/official-letter/create",
            json={"text": source, "title": "خطاب تسليم ملف"},
        )
        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertTrue(payload["ok"])
        self.assertFalse(payload["report"]["content_rewritten"])
        filename = payload["download"].rsplit("/", 1)[-1]
        path = OUTPUTS / filename
        self.created.append(path)
        self.assertTrue(path.is_file())
        doc = Document(path)
        result = "\n".join(p.text for p in doc.paragraphs)
        self.assertIn("كلية الهندسة", result)
        self.assertIn("تم تسليم الملف", result)
        self.assertIn("1- أصل شهادة الميلاد.", result)

    def test_empty_text_is_rejected(self):
        response = self.client.post(
            "/api/official-letter/create", json={"text": "   "}
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(response.get_json()["ok"])


if __name__ == "__main__":
    unittest.main()
