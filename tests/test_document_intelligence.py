import tempfile
import unittest
from pathlib import Path

from docx import Document

from smart_engine import format_smart_document\n\nfrom document_intelligence import (
    analyze_docx, analyze_html_template, build_format_plan,
    classify_document, compare_docx_text, extract_signals,
)


class DocumentIntelligenceTests(unittest.TestCase):
    def test_classifies_student_document(self):
        result = classify_document("شؤون الطلاب\nاسم الطالب: أحمد\nالرقم الجامعي: 12345\nالفرقة: الأولى")
        self.assertEqual(result["document_type"], "مستند شؤون طلاب")

    def test_extracts_values_without_rewriting(self):
        result = extract_signals("الرقم الجامعي: 001234\nالمبلغ: 2,500 جنيه\nالتاريخ: 29/11/2026")
        self.assertEqual(result["fields"][0]["value"], "001234")
        self.assertIn("2,500 جنيه", result["currency_values"])
        self.assertIn("29/11/2026", result["dates"])

    def test_analyzes_docx_block_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "student.docx"
            doc = Document()
            doc.add_paragraph("بيان حالة طالب", style="Title")
            doc.add_paragraph("اسم الطالب: أحمد محمد")
            table = doc.add_table(rows=2, cols=2)
            table.cell(0, 0).text = "المادة"
            table.cell(0, 1).text = "الدرجة"
            table.cell(1, 0).text = "رياضيات"
            table.cell(1, 1).text = "90"
            doc.add_paragraph("التوصيات")
            doc.save(path)
            result = analyze_docx(path)
            self.assertEqual([b["kind"] for b in result["blocks"]], ["paragraph", "paragraph", "table", "paragraph"])
            self.assertEqual(result["blocks"][0]["role"], "title")
            self.assertEqual(result["blocks"][2]["role"], "data_table")
            self.assertFalse(result["safety"]["content_rewritten"])
            self.assertTrue(build_format_plan(result)["constraints"]["never_rewrite_text"])

    def test_semantic_analysis_is_connected_to_real_formatter(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "input.docx"
            output = Path(tmp) / "formatted.docx"
            doc = Document()
            doc.add_paragraph("بيان حالة طالب", style="Title")
            doc.add_paragraph("اسم الطالب: أحمد محمد")
            doc.add_paragraph("الرقم الجامعي: 001234")
            doc.add_paragraph("تنبيه: يجب مراجعة البيانات")
            doc.add_paragraph("التوصيات")
            doc.add_paragraph("يرجى اعتماد النتيجة")
            doc.save(source)
            stats = format_smart_document(source, output, style_profile="auto")
            self.assertTrue(output.exists())
            self.assertTrue(stats["content_verified"])
            self.assertIn("semantic_analysis", stats)
            self.assertIn("semantic_plan", stats)
            self.assertGreater(stats["semantic_analysis"]["structure"]["paragraph_count"], 0)
            self.assertFalse(stats["semantic_plan"]["constraints"]["never_rewrite_text"] is False)

    def test_compares_docx_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            source, output = Path(tmp) / "a.docx", Path(tmp) / "b.docx"
            doc = Document()
            doc.add_paragraph("رقم الطالب 00123 والمبلغ 500")
            doc.save(source)
            doc.save(output)
            self.assertTrue(compare_docx_text(source, output)["preserved"])

    def test_reads_html_semantics_and_css(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "report.html"
            path.write_text("<html><style>h1{font-size:22px;color:#123456}</style><h1>تقرير إداري</h1><p>التوصيات</p><table><tr><th>الاسم</th></tr></table></html>", encoding="utf-8")
            result = analyze_html_template(path)
            self.assertEqual(result["structure"]["heading_count"], 1)
            self.assertIn("22px", result["style_tokens"]["font_sizes"])
            self.assertEqual(result["classification"]["document_type"], "تقرير إداري")


if __name__ == "__main__":
    unittest.main()
