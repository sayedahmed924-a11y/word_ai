import unittest
from docx import Document
from document_intelligence import analyze_document


class DocumentIntelligenceTests(unittest.TestCase):
    def test_student_grade_sheet_type_and_table_schema(self):
        doc = Document()
        doc.add_paragraph("كشف درجات الطلاب")
        table = doc.add_table(rows=1, cols=3)
        for cell, value in zip(table.rows[0].cells, ("اسم الطالب", "الرقم الجامعي", "التقدير")):
            cell.text = value
        for values in (("أحمد", "1001", "جيد"), ("محمود", "1002", "ممتاز")):
            row = table.add_row()
            for cell, value in zip(row.cells, values):
                cell.text = value
        result = analyze_document(doc)
        self.assertEqual(result["detected_type_candidate"], "كشف بيانات")
        self.assertEqual(result["structure"]["table_count"], 1)
        self.assertEqual(result["structure"]["tables"][0]["columns"], 3)
        self.assertFalse(result["text_modified"])

    def test_table_analysis_infers_column_types_and_flags_empty_cells(self):
        doc = Document()
        table = doc.add_table(rows=1, cols=3)
        for cell, value in zip(table.rows[0].cells, ("اسم الطالب", "الرقم الجامعي", "الدرجة")):
            cell.text = value
        row = table.add_row()
        for cell, value in zip(row.cells, ("أحمد", "20261234", "95")):
            cell.text = value
        row = table.add_row()
        for cell, value in zip(row.cells, ("محمود", "", "88")):
            cell.text = value
        result = analyze_document(doc)
        info = result["structure"]["tables"][0]
        self.assertEqual(info["header_row_candidate"], 0)
        self.assertEqual(info["column_profiles"][1]["inferred_type"], "identifier")
        self.assertEqual(info["column_profiles"][2]["inferred_type"], "number")
        self.assertEqual(info["empty_cells"], 1)
        self.assertTrue(any("الخلايا الفارغة" in item for item in result["recommendations"]))

    def test_outline_and_caption_detection(self):
        doc = Document()
        doc.add_paragraph("تقرير متابعة الطلاب")
        doc.add_paragraph("الفصل الأول: البيانات العامة")
        doc.add_paragraph("يعرض هذا الفصل البيانات الأساسية للطلاب.")
        doc.add_paragraph("جدول رقم 1: توزيع الطلاب")
        result = analyze_document(doc)
        roles = [item["role"] for item in result["paragraph_analysis"]]
        self.assertIn("title", roles)
        self.assertIn("heading_level_1", roles)
        self.assertIn("caption", roles)
        self.assertGreaterEqual(len(result["structure"]["outline"]), 2)

    def test_implicit_list_uses_neighbor_context(self):
        doc = Document()
        doc.add_paragraph("يجب على الطالب تقديم المستندات المطلوبة")
        doc.add_paragraph("يجب على الطالب سداد الرسوم المقررة")
        doc.add_paragraph("يجب على الطالب مراجعة الإدارة المختصة")
        result = analyze_document(doc)
        roles = [item["role"] for item in result["paragraph_analysis"]]
        self.assertGreaterEqual(roles.count("implicit_list_item"), 2)
        self.assertTrue(result["structure"]["list_groups"])

    def test_student_affairs_profile_recognizes_plural_student_data_heading(self):
        doc = Document()
        doc.add_paragraph("بيانات الطلاب")
        doc.add_paragraph("اسم الطالب: أحمد")
        doc.add_paragraph("الرقم الجامعي: 12345")
        result = analyze_document(doc)
        self.assertEqual(result["document_type"], "مستند شؤون طلاب")
        self.assertFalse(result["needs_review"])

    def test_ambiguous_document_uses_safe_generic_template(self):
        doc = Document()
        doc.add_paragraph("ملاحظات متنوعة")
        doc.add_paragraph("هذه فقرة عامة لا تحتوي على معلومات كافية.")
        result = analyze_document(doc)
        self.assertEqual(result["document_type"], "مستند عام")
        self.assertTrue(result["needs_review"])
        self.assertEqual(result["recommended_template"], "official")


if __name__ == "__main__":
    unittest.main()
