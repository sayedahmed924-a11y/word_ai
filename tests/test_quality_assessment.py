import unittest

from docx import Document
from docx.shared import Cm, Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

from quality_assessment import evaluate_format_quality


class FormatQualityTests(unittest.TestCase):
    def _profile(self):
        return {"font_size": 12, "title_size": 20, "margin": 2.0,
                "structure_match_score": 0.92}

    def test_scores_well_formatted_document_and_reports_success(self):
        doc = Document()
        doc.sections[0].top_margin = Cm(2)
        doc.sections[0].bottom_margin = Cm(2)
        doc.sections[0].left_margin = Cm(2)
        doc.sections[0].right_margin = Cm(2)
        title = doc.add_paragraph("عنوان التقرير")
        title.alignment = WD_ALIGN_PARAGRAPH.CENTER
        title.paragraph_format  # ensure the paragraph is initialized
        run = title.runs[0]
        run.bold = True
        run.font.size = Pt(20)
        body = doc.add_paragraph("نص تجريبي للمراجعة")
        body.runs[0].font.size = Pt(12)
        body._p.get_or_add_pPr().append(OxmlElement("w:bidi"))
        table = doc.add_table(rows=2, cols=2)
        for cell in table.rows[0].cells:
            shd = OxmlElement("w:shd")
            shd.set(qn("w:fill"), "DCEAF5")
            cell._tc.get_or_add_tcPr().append(shd)
        report = evaluate_format_quality(doc, self._profile())
        self.assertGreaterEqual(report["score"], 85)
        self.assertEqual(report["label"], "ممتاز")
        self.assertTrue(report["evaluated_before_save"])
        self.assertFalse(report["automatic_content_changes"])

    def test_flags_missing_title_and_table_header_style(self):
        doc = Document()
        doc.add_paragraph("نص")
        doc.add_table(rows=2, cols=2)
        report = evaluate_format_quality(doc, self._profile(), rtl=False)
        titles = [item["title"] for item in report["recommendations"]]
        self.assertIn("راجع تنسيق العنوان الرئيسي", titles)
        self.assertIn("بعض الجداول بلا تمييز واضح للرأس", titles)
        self.assertLess(report["score"], 100)

    def test_reports_weak_template_similarity(self):
        doc = Document()
        doc.add_paragraph("عنوان")
        profile = dict(self._profile(), structure_match_score=0.3)
        report = evaluate_format_quality(doc, profile, rtl=False)
        self.assertTrue(any("نموذج تدريبي قريب" in item["title"]
                            for item in report["recommendations"]))


if __name__ == "__main__":
    unittest.main()
