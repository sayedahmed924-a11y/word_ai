import unittest
from docx import Document
from docx.shared import Cm, Pt

from auto_format_repair import repair_formatting_safely


PROFILE = {
    "title_size": 18, "font_size": 11, "margin": 2.0,
    "table_fill": "DCEAF5",
}


class SafeAutoRepairTests(unittest.TestCase):
    def test_repairs_presentation_without_changing_text(self):
        doc = Document()
        title = doc.add_paragraph("عنوان المستند")
        title.runs[0].font.size = Pt(8)
        body = doc.add_paragraph("رقم الطالب 12345 والمبلغ 2500 جنيه")
        body.runs[0].font.size = Pt(20)
        doc.sections[0].left_margin = Cm(4)
        before = [p.text for p in doc.paragraphs]

        result = repair_formatting_safely(doc, PROFILE, rtl=True)

        self.assertTrue(result["changed"])
        self.assertEqual(before, [p.text for p in doc.paragraphs])
        self.assertEqual(title.runs[0].font.size.pt, 18)
        self.assertEqual(body.runs[0].font.size.pt, 11)
        self.assertAlmostEqual(doc.sections[0].left_margin.cm, 2.0, places=1)

    def test_does_not_style_ambiguous_table_header(self):
        doc = Document()
        for section in doc.sections:
            section.top_margin = Cm(2.0)
            section.bottom_margin = Cm(2.0)
            section.left_margin = Cm(2.0)
            section.right_margin = Cm(2.0)
        table = doc.add_table(rows=2, cols=2)
        table.cell(0, 0).text = "اسم"
        table.cell(0, 1).text = ""
        result = repair_formatting_safely(doc, PROFILE, rtl=False)
        self.assertFalse(result["changed"])
        self.assertEqual(result["actions"], [])

    def test_styles_clear_table_header_without_editing_values(self):
        doc = Document()
        table = doc.add_table(rows=2, cols=2)
        table.cell(0, 0).text = "اسم الطالب"
        table.cell(0, 1).text = "الرقم الجامعي"
        table.cell(1, 0).text = "أحمد"
        table.cell(1, 1).text = "1001"
        before = [[c.text for c in row.cells] for row in table.rows]

        result = repair_formatting_safely(doc, PROFILE, rtl=False)

        after = [[c.text for c in row.cells] for row in table.rows]
        self.assertTrue(result["changed"])
        self.assertEqual(before, after)
        self.assertIn("w:shd", table.cell(0, 0)._tc.xml)


if __name__ == "__main__":
    unittest.main()
