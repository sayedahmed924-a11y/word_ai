import tempfile
import unittest
from pathlib import Path
from docx import Document

from smart_engine import format_smart_document, unique_output_path, render_docx_preview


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

    def test_converts_only_labeled_paragraph_runs_and_preserves_tokens(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "labels.docx"
            output = Path(tmp) / "labels_out.docx"
            doc = Document()
            doc.add_paragraph("بيانات الطالب")
            doc.add_paragraph("الاسم: أحمد محمد")
            doc.add_paragraph("الرقم الجامعي: 20270001")
            doc.add_paragraph("القسم: مدني")
            doc.add_paragraph("يرجى مراجعة البيانات.")
            doc.save(source)

            stats = format_smart_document(source, output, convert_to_tables=True)
            result = Document(output)
            self.assertEqual(stats["converted_paragraphs"], 3)
            self.assertTrue(stats["content_verified"])
            self.assertGreaterEqual(len(result.tables), 1)
            self.assertIn("أحمد محمد", result.tables[-1].cell(0, 1).text)

    def test_unique_output_path_does_not_overwrite_existing_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            first = unique_output_path(tmp, "sample")
            first.write_text("keep", encoding="utf-8")
            second = unique_output_path(tmp, "sample")
            self.assertNotEqual(first, second)
            self.assertEqual(first.read_text(encoding="utf-8"), "keep")

    def test_preview_escapes_document_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "preview.docx"
            doc = Document()
            doc.add_paragraph("<script>alert('x')</script>")
            doc.add_paragraph("اسم الطالب: أحمد")
            doc.save(source)
            html = render_docx_preview(source)
            self.assertIn("&lt;script&gt;", html)
            self.assertNotIn("<script>", html)
            self.assertIn("أحمد", html)

    def test_auto_style_profile_for_minutes(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "minutes.docx"
            output = Path(tmp) / "minutes_out.docx"
            doc = Document()
            doc.add_paragraph("محضر اجتماع")
            doc.add_paragraph("الحضور: أحمد")
            doc.add_paragraph("جدول الأعمال: مناقشة النتائج")
            doc.add_paragraph("التوصيات: استكمال المراجعة")
            doc.save(source)
            stats = format_smart_document(source, output)
            self.assertEqual(stats["document_type"], "محضر اجتماع")
            self.assertEqual(stats["style_profile"], "محضر اجتماع")
            self.assertTrue(stats["content_verified"])

    def test_rejects_unknown_style_profile(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "input.docx"
            output = Path(tmp) / "output.docx"
            Document().save(source)
            with self.assertRaises(ValueError):
                format_smart_document(source, output, style_profile="unknown")


if __name__ == "__main__":
    unittest.main()
