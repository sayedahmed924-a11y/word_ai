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


    def test_format_feedback_api_learns_approved_and_corrected_dimensions(self):
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as folder:
            feedback_file = Path(folder) / "format_feedback.json"
            client = app.test_client()
            snapshot = {
                "typography": {"font_name": "Tahoma", "font_size": 12},
                "colors": {"accent": [20, 70, 120], "table_fill": "DCEAF5"},
                "tables": {"table_fill": "DCEAF5", "table_font_size": 10},
                "headings": {"title_size": 22, "heading_size": 15, "title_color": [20, 70, 120]},
            }
            with patch("feedback_learning.default_feedback_path", return_value=feedback_file):
                for _ in range(2):
                    approved = client.post("/api/format/feedback", json={
                        "profile_name": "test-style", "accepted": True,
                        "style_snapshot": snapshot,
                    })
                    self.assertEqual(approved.status_code, 200)
                corrected = client.post("/api/format/feedback", json={
                    "profile_name": "test-style", "accepted": False,
                    "corrections": ["colors", "tables", "headings"],
                    "style_snapshot": {
                        "colors": {"accent": [200, 10, 10], "table_fill": "FF0000"},
                        "tables": {"table_fill": "FF0000", "table_font_size": 9},
                        "headings": {"title_size": 18, "heading_size": 12, "title_color": [200, 10, 10]},
                    },
                })
                self.assertEqual(corrected.status_code, 200)
                learning = client.get("/api/format/learning")
                self.assertEqual(learning.status_code, 200)
                summary = learning.get_json()["learning"]
                self.assertTrue(summary["colors"]["active"])
                self.assertTrue(summary["tables"]["active"])
                self.assertTrue(summary["headings"]["active"])

    def test_semantic_format_feedback_api_remembers_role_decisions(self):
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        import semantic_format_feedback
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"semantic.json"
            client=app.test_client()
            with patch.object(semantic_format_feedback,"DEFAULT_PATH",path):
                accepted=client.post("/api/semantic-format/feedback",json={
                    "profile_name":"report","role":"definition","accepted":True})
                rejected=client.post("/api/semantic-format/feedback",json={
                    "profile_name":"report","role":"definition","accepted":False})
            self.assertEqual(accepted.status_code,200)
            self.assertEqual(rejected.status_code,200)
            self.assertEqual(rejected.get_json()["feedback"]["rejected"],1)

    def test_format_feedback_api_rejects_unknown_dimension(self):
        client = app.test_client()
        response = client.post("/api/format/feedback", json={
            "profile_name": "test-style", "accepted": False,
            "corrections": ["document_text"],
        })
        self.assertEqual(response.status_code, 400)


if __name__ == "__main__":
    unittest.main()
