import unittest
from docx import Document
from auto_format_repair import format_document_intelligently

class IntelligentFormattingIntegrationTests(unittest.TestCase):
    def test_analysis_only_does_not_change_content(self):
        doc = Document()
        doc.add_paragraph("تقرير متابعة الأعمال")
        doc.add_paragraph("مقدمة")
        doc.add_paragraph("يتناول هذا التقرير الأعمال التي تم تنفيذها خلال الفترة المحددة.")
        doc.add_paragraph("1- مراجعة البيانات")
        doc.add_paragraph("2- اعتماد النتائج")
        table = doc.add_table(rows=2, cols=2)
        table.cell(0, 0).text = "اسم الطالب"
        table.cell(0, 1).text = "الرقم الجامعي"
        table.cell(1, 0).text = "طالب تجريبي"
        table.cell(1, 1).text = "12345"

        before_paragraphs = [p.text for p in doc.paragraphs]
        before_tables = [[[c.text for c in row.cells] for row in t.rows] for t in doc.tables]
        result = format_document_intelligently(doc, apply=False)
        self.assertEqual([p.text for p in doc.paragraphs], before_paragraphs)
        self.assertEqual([[[c.text for c in row.cells] for row in t.rows] for t in doc.tables], before_tables)
        self.assertTrue(result["content_preserved"])
        self.assertFalse(result["content_modified"])
        self.assertIn("analysis", result)

    def test_apply_changes_formatting_only(self):
        doc = Document()
        doc.add_paragraph("تقرير إداري")
        doc.add_paragraph("مقدمة")
        doc.add_paragraph("هذا نص تجريبي يشرح موضوع التقرير بصورة واضحة.")
        before = [p.text for p in doc.paragraphs]
        result = format_document_intelligently(doc, apply=True)
        self.assertEqual([p.text for p in doc.paragraphs], before)
        self.assertTrue(result["content_preserved"])
        self.assertFalse(result["content_modified"])

if __name__ == "__main__":
    unittest.main()
