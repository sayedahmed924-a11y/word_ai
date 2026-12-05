import io
import unittest
from docx import Document
from html_server import app

class FormalDocumentApiTests(unittest.TestCase):
    def test_formal_analysis_endpoint_returns_document_type_and_paragraph_roles(self):
        document = Document()
        document.add_paragraph("كلية الهندسة – جامعة القاهرة")
        document.add_paragraph("بيان حالة")
        document.add_paragraph("الطالب / أحمد محمد")
        document.add_paragraph("قيد بالسنة الإعدادية للعام الدراسي 2024/2025 وكانت نتيجته ناجح")
        stream = io.BytesIO()
        document.save(stream)
        stream.seek(0)
        client = app.test_client()
        response = client.post("/api/formal/analyze", data={
            "document": (stream, "sample.docx")
        }, content_type="multipart/form-data")
        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertTrue(payload["ok"])
        report = payload["analysis"]
        self.assertEqual(report["document_type"], "student_status")
        self.assertTrue(any(item["role"] == "academic_history" for item in report["paragraphs"]))
        self.assertTrue(all("text" in item for item in report["paragraphs"]))

if __name__ == "__main__":
    unittest.main()
