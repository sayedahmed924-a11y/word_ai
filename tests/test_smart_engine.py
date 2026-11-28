import tempfile
import unittest
from pathlib import Path
from docx import Document

from smart_engine import format_smart_document


class SmartEngineTests(unittest.TestCase):
    def test_preserves_paragraphs_and_table_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "input.docx"
            output = Path(tmp) / "output.docx"
            doc = Document()
            doc.add_paragraph("بيان حالة طالب")
            doc.add_paragraph("الرقم الجامعي: 20270001")
            table = doc.add_table(rows=2, cols=2)
            table.cell(0, 0).text = "الاسم"
            table.cell(0, 1).text = "النتيجة"
            table.cell(1, 0).text = "أحمد"
            table.cell(1, 1).text = "جيد جدًا"
            doc.save(source)

            stats = format_smart_document(source, output)
            result = Document(output)
            self.assertTrue(stats["content_verified"])
            self.assertEqual(result.paragraphs[1].text, "الرقم الجامعي: 20270001")
            self.assertEqual(result.tables[0].cell(1, 0).text, "أحمد")
            self.assertEqual(stats["document_type"], "مستند شؤون طلاب")

    def test_refuses_overwriting_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "input.docx"
            Document().save(source)
            with self.assertRaises(ValueError):
                format_smart_document(source, source)


if __name__ == "__main__":
    unittest.main()
