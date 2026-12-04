import io
import unittest
from docx import Document
from html_server import app


class ArticleAnalysisApiTests(unittest.TestCase):
    def test_article_analysis_api_returns_contextual_report(self):
        document = Document()
        document.add_paragraph("عنوان المقال")
        document.add_paragraph("تتناول هذه الفقرة موضوع التعليم والتطوير.")
        document.add_paragraph("وتعرض الفقرة التالية نتائج الموضوع.")
        buffer = io.BytesIO()
        document.save(buffer)
        buffer.seek(0)
        client = app.test_client()
        response = client.post("/api/article/analyze", data={
            "document": (buffer, "article.docx"),
        }, content_type="multipart/form-data")
        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertTrue(payload["ok"])
        self.assertIn("contextual_model_analysis", payload["analysis"])
        self.assertFalse(payload["analysis"]["integrity"]["text_rewritten"])


if __name__ == "__main__":
    unittest.main()
