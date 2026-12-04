import tempfile
import unittest
from pathlib import Path
from docx import Document

from smart_engine import (format_smart_document, unique_output_path, render_docx_preview, analyze_document_structure, create_suggestion_copy, create_rebuilt_document)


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

    def test_student_affairs_uses_ready_builtin_profile_without_training_library(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "student.docx"
            output = Path(tmp) / "student_formatted.docx"
            doc = Document()
            doc.add_paragraph("بيانات الطلاب")
            doc.add_paragraph("اسم الطالب: أحمد محمد")
            doc.add_paragraph("الرقم الجامعي: 20270001")
            doc.save(source)
            stats = format_smart_document(source, output)
            self.assertEqual(stats["document_type"], "مستند شؤون طلاب")
            self.assertIn("شؤون الطلاب", stats["style_profile"])
            self.assertTrue(stats["content_verified"])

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

    def test_student_field_analysis_groups_repeated_student_records(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "students.docx"
            doc = Document()
            for label, value in [
                ("اسم الطالب", "أحمد محمد"),
                ("الرقم الجامعي", "20270001"),
                ("القسم", "مدني"),
                ("الفرقة", "الإعدادية"),
                ("اسم الطالب", "سارة علي"),
                ("الرقم الجامعي", "20270002"),
                ("القسم", "عمارة"),
                ("الفرقة", "الإعدادية"),
            ]:
                doc.add_paragraph(f"{label}: {value}")
            doc.save(source)
            result = analyze_document_structure(source)
            self.assertEqual(result["candidate_count"], 2)
            self.assertIn("اسم الطالب", result["headers"])
            self.assertEqual(result["records"][1]["fields"]["الرقم الجامعي"], "20270002")

    def test_suggestion_copy_keeps_original_unchanged(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "students.docx"
            output = Path(tmp) / "students_suggestion.docx"
            doc = Document()
            doc.add_paragraph("اسم الطالب: أحمد محمد")
            doc.add_paragraph("الرقم الجامعي: 20270001")
            doc.add_paragraph("القسم: مدني")
            doc.save(source)
            analysis = analyze_document_structure(source)
            result = create_suggestion_copy(source, output, analysis)
            self.assertEqual(result["records"], 1)
            original = Document(source)
            suggested = Document(output)
            self.assertEqual(len(original.tables), 0)
            self.assertEqual(len(suggested.tables), 1)
            self.assertIn("أحمد محمد", suggested.tables[0].cell(1, 0).text)

    def test_conversion_uses_selected_profile_without_name_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "labels.docx"
            output = Path(tmp) / "labels_out.docx"
            doc = Document()
            doc.add_paragraph("الاسم: أحمد")
            doc.add_paragraph("الرقم: 12345")
            doc.add_paragraph("القسم: مدني")
            doc.save(source)
            stats = format_smart_document(source, output, convert_to_tables=True, style_profile="minutes")
            self.assertEqual(stats["converted_paragraphs"], 3)
            self.assertTrue(stats["content_verified"])

    def test_analyzes_existing_student_table_and_detects_duplicates_and_missing_values(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "existing_table.docx"
            doc = Document()
            table = doc.add_table(rows=1, cols=3)
            for index, value in enumerate(["اسم الطالب", "الرقم الجامعي", "القسم"]):
                table.rows[0].cells[index].text = value
            first = table.add_row().cells
            first[0].text, first[1].text, first[2].text = "أحمد", "20270001", "مدني"
            second = table.add_row().cells
            second[0].text, second[1].text, second[2].text = "سارة", "20270001", ""
            doc.save(source)

            result = analyze_document_structure(source)
            self.assertEqual(result["table_record_count"], 2)
            self.assertEqual(result["duplicate_count"], 1)
            self.assertEqual(result["records_with_missing_fields"], 1)
            self.assertEqual(result["records"][1]["missing_fields"], ["القسم"])
            self.assertEqual(result["records"][0]["fields"]["القسم"], "مدني")

    def test_suggestion_copy_combines_existing_table_records(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "table_source.docx"
            output = Path(tmp) / "table_suggestion.docx"
            doc = Document()
            table = doc.add_table(rows=2, cols=3)
            for index, value in enumerate(["اسم الطالب", "الرقم الجامعي", "القسم"]):
                table.rows[0].cells[index].text = value
            for index, value in enumerate(["أحمد", "20270001", "مدني"]):
                table.rows[1].cells[index].text = value
            doc.save(source)
            analysis = analyze_document_structure(source)
            result = create_suggestion_copy(source, output, analysis)
            self.assertEqual(result["records"], 1)
            self.assertEqual(len(Document(output).tables), 2)
            self.assertEqual(len(Document(source).tables), 1)


    def test_table_extraction_finds_headers_after_title_row(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "title_before_header.docx"
            doc = Document()
            table = doc.add_table(rows=1, cols=3)
            table.cell(0, 0).merge(table.cell(0, 2)).text = "كشف طلاب الفرقة الإعدادية"
            header = table.add_row().cells
            for index, value in enumerate(["اسم الطالب", "الرقم الجامعي", "القسم"]):
                header[index].text = value
            row = table.add_row().cells
            row[0].text, row[1].text, row[2].text = "أحمد", "20270001", "مدني"
            doc.save(source)
            result = analyze_document_structure(source)
            self.assertEqual(result["table_record_count"], 1)
            self.assertEqual(result["records"][0]["fields"]["اسم الطالب"], "أحمد")

    def test_rebuild_creates_clean_document_from_reviewed_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "rebuilt.docx"
            analysis = {
                "headers": ["اسم الطالب", "الرقم الجامعي", "القسم"],
                "records": [
                    {"fields": {"اسم الطالب": "أحمد محمد", "الرقم الجامعي": "20270001", "القسم": "مدني"}},
                    {"fields": {"اسم الطالب": "سارة علي", "الرقم الجامعي": "20270002", "القسم": "عمارة"}},
                ],
            }
            result = create_rebuilt_document(output, analysis, "sample.docx")
            rebuilt = Document(output)
            self.assertEqual(result["records"], 2)
            self.assertEqual(len(rebuilt.tables), 1)
            self.assertEqual(rebuilt.tables[0].cell(1, 0).text, "أحمد محمد")
            self.assertEqual(rebuilt.tables[0].cell(2, 2).text, "عمارة")


    def test_extracts_vertical_key_value_student_forms(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "vertical_form.docx"
            doc = Document()
            table = doc.add_table(rows=0, cols=2)
            for label, value in [
                ("اسم الطالب", "أحمد"),
                ("الرقم الجامعي", "20270001"),
                ("القسم", "مدني"),
                ("اسم الطالب", "سارة"),
                ("الرقم الجامعي", "20270002"),
                ("القسم", "عمارة"),
            ]:
                cells = table.add_row().cells
                cells[0].text, cells[1].text = label, value
            doc.save(source)
            result = analyze_document_structure(source)
            self.assertEqual(result["table_record_count"], 2)
            self.assertEqual(result["records"][1]["fields"]["اسم الطالب"], "سارة")


    def test_format_result_exposes_safe_style_snapshot_for_feedback(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "feedback-source.docx"
            output = Path(tmp) / "feedback-output.docx"
            doc = Document()
            doc.add_paragraph("تقرير تجريبي")
            doc.add_paragraph("هذا نص كاف لاختبار إخراج لقطة التنسيق.")
            doc.save(source)

            result = format_smart_document(source, output, style_profile="official")

            snapshot = result["feedback_style_snapshot"]
            self.assertIn("typography", snapshot)
            self.assertIn("font_name", snapshot["typography"])
            self.assertIn("colors", snapshot)
            self.assertIn("accent", snapshot["colors"])
            self.assertIn("learned_preferences", result)
            self.assertTrue(output.exists())



if __name__ == "__main__":
    unittest.main()
