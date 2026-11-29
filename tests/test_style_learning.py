import tempfile
import unittest
from pathlib import Path
from docx import Document
from docx.shared import Pt, RGBColor
from docx.enum.text import WD_BREAK

from style_learning import train_style_profile, get_learned_profile, load_style_library, extract_style_sample, _structure_distance
from smart_engine import format_smart_document


class StyleLearningTests(unittest.TestCase):
    def test_learns_profile_from_multiple_docx_examples_and_persists_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first, second = root / "first.docx", root / "second.docx"
            for path, size, title_size in ((first, 12, 20), (second, 14, 22)):
                doc = Document()
                p = doc.add_paragraph("عنوان المستند")
                p.runs[0].font.size = Pt(title_size)
                p.runs[0].font.color.rgb = RGBColor(20, 80, 120)
                body = doc.add_paragraph("نص تجريبي للتنسيق")
                body.runs[0].font.size = Pt(size)
                body.runs[0].font.name = "Arial"
                doc.add_table(rows=1, cols=2).cell(0, 0).text = "الاسم"
                doc.save(path)
            library_path = root / "styles.json"
            profile = train_style_profile([first, second], "شؤون الطلاب", library_path)
            self.assertEqual(profile["sample_count"], 2)
            self.assertEqual(profile["font_size"], 13)
            self.assertEqual(profile["title_size"], 21)
            self.assertIn("شؤون الطلاب", load_style_library(library_path))
            applied = get_learned_profile("شؤون الطلاب", library_path)
            self.assertEqual(applied["font_size"], 13)
            self.assertEqual(applied["accent"], (20, 80, 120))

    def test_training_reports_batch_progress_and_text_retention(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            examples = []
            for index in range(2):
                path = root / f"progress_{index}.html"
                path.write_text(
                    f"<html><head><style>body{{font-family:Arial}} h1{{font-size:{20+index}pt;color:#145078}}</style></head>"
                    f"<body><h1>عنوان التقرير {index}</h1><p>نص تدريبي كافٍ لتصنيف نوع التقرير الإداري.</p></body></html>",
                    encoding="utf-8"
                )
                examples.append(path)
            events = []
            profile = train_style_profile(
                examples, "تدريب مع تقدم", root / "progress.json",
                document_type="تقرير إداري",
                progress_callback=lambda *args: events.append(args)
            )
            self.assertEqual(events[0][0:2], (1, 2))
            self.assertEqual(events[1][0:2], (2, 2))
            self.assertIn("تدريب الشبكات العصبية", events[-1][2])
            self.assertEqual(profile["semantic_text_samples_retained"], 2)

    def test_selects_closest_template_by_document_structure(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            compact = root / "compact.html"
            long = root / "long.html"
            compact.write_text(
                '<style>body{font-size:12pt} h1{font-size:22pt;color:#123456}</style>'
                '<h1>تقرير إداري</h1><p>ملخص موجز</p><p>نتائج التقرير</p>'
                '<table><tr><th>البند</th><th>القيمة</th></tr></table>',
                encoding="utf-8"
            )
            long.write_text(
                '<style>body{font-size:10pt} h1{font-size:15pt;color:#654321}</style>'
                '<h1>تقرير إداري مطول</h1>'
                + "".join(f"<p>فقرة طويلة رقم {i} تحتوي على تفاصيل كثيرة حول الموضوع الإداري.</p>" for i in range(8)),
                encoding="utf-8"
            )
            library = root / "styles.json"
            train_style_profile(
                [compact, long], "تقارير متنوعة", library,
                document_type="تقرير إداري"
            )
            target_path = root / "target.docx"
            target = Document()
            target.add_paragraph("تقرير إداري")
            target.add_paragraph("ملخص موجز")
            target.add_table(rows=1, cols=2)
            target.save(target_path)
            selected = get_learned_profile(
                "تقارير متنوعة", library, "تقرير إداري", Document(target_path)
            )
            self.assertEqual(selected["matched_example"], "compact.html")
            self.assertEqual(selected["font_size"], 12.0)
            self.assertIsNotNone(selected["structure_match_score"])
            self.assertGreaterEqual(selected["structure_match_score"], 0.0)
            self.assertLessEqual(selected["structure_match_score"], 1.0)

    def test_learns_html_layout_sequence_sections_images_and_table_shape(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            html = root / "layout.html"
            html.write_text(
                '<style>body{font-size:12pt} h1{font-size:22pt;color:#123456}</style>'
                '<section><h1>عنوان</h1><p>مقدمة</p><ul><li>أول</li><li>ثان</li></ul>'
                '<table><tr><th>أ</th><th>ب</th><th>ج</th></tr>'
                '<tr><td>1</td><td>2</td><td>3</td></tr></table>'
                '<img src="local.png" alt="صورة"></section>',
                encoding="utf-8"
            )
            sample = extract_style_sample(html)
            layout = sample["structure"]
            self.assertEqual(layout["section_count"], 1)
            self.assertEqual(layout["image_count"], 1)
            self.assertEqual(layout["table_shapes"], ["2x3"])
            self.assertEqual(layout["max_table_columns"], 3)
            self.assertEqual(layout["block_sequence"], ["H", "P", "L", "L", "T"])

    def test_learns_docx_page_furniture_and_table_layout(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "layout.docx"
            doc = Document()
            doc.add_heading("عنوان رئيسي", level=1)
            doc.add_paragraph("مقدمة")
            doc.add_paragraph("عنصر قائمة", style="List Bullet")
            doc.add_table(rows=2, cols=3)
            doc.sections[0].header.paragraphs[0].text = "ترويسة تجريبية"
            doc.sections[0].footer.paragraphs[0].text = "تذييل تجريبي"
            doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
            doc.save(path)
            layout = extract_style_sample(path)["structure"]
            self.assertEqual(layout["table_shapes"], ["2x3"])
            self.assertEqual(layout["max_table_columns"], 3)
            self.assertGreater(layout["header_text_length"], 0)
            self.assertGreater(layout["footer_text_length"], 0)
            self.assertEqual(layout["section_count"], 1)
            self.assertGreaterEqual(layout["page_break_count"], 1)
            self.assertEqual(layout["block_sequence"][:4], ["H", "P", "L", "T"])

    def test_layout_distance_considers_block_order_and_table_shape(self):
        first = {
            "block_sequence": ["H", "P", "T", "L"],
            "table_shapes": ["2x3"], "paragraph_count": 2, "table_count": 1,
            "table_cell_count": 6, "table_column_count": 3, "max_table_columns": 3
        }
        reordered = dict(first, block_sequence=["T", "H", "L", "P"], table_shapes=["2x3"])
        different_table = dict(first, table_shapes=["10x8"], table_cell_count=80,
                               table_column_count=8, max_table_columns=8)
        self.assertGreater(_structure_distance(first, reordered), 0)
        self.assertGreater(_structure_distance(first, different_table), 0)

    def test_rejects_low_confidence_template_and_uses_category_profile(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first = root / "first.docx"
            second = root / "second.docx"
            first_doc = Document()
            first_doc.add_heading("تقرير", level=1)
            first_doc.add_paragraph("فقرة قصيرة")
            first_doc.save(first)
            second_doc = Document()
            second_doc.add_heading("تقرير مطول", level=1)
            for i in range(12):
                second_doc.add_paragraph(f"فقرة طويلة جدًا رقم {i} تتضمن تفاصيل كثيرة.")
            second_doc.add_table(rows=4, cols=3)
            second_doc.save(second)
            library = root / "styles.json"
            profile = train_style_profile(
                [first, second], "ملف الثقة", library,
                document_type="تقرير إداري"
            )
            distant_document = Document()
            distant_document.add_heading("ملف مختلف تمامًا", level=1)
            for i in range(300):
                distant_document.add_paragraph(
                    f"محتوى طويل مختلف رقم {i} " + ("تفاصيل إضافية " * 8)
                )
            for _ in range(100):
                distant_document.add_table(rows=4, cols=3)
            selected = get_learned_profile(
                "ملف الثقة", library, "تقرير إداري", distant_document
            )
            self.assertFalse(selected["structure_match_accepted"])
            self.assertIsNone(selected["matched_example"])
            self.assertIsNotNone(selected["structure_match_score"])
            self.assertLess(selected["structure_match_score"], 0.55)
            self.assertEqual(selected["font_size"], profile["font_size"])

    def test_rejects_empty_training_set(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                train_style_profile([], "empty", Path(tmp) / "styles.json")

    def test_applies_a_trained_profile_to_a_new_document(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sample = root / "sample.docx"
            source = root / "new_document.docx"
            output = root / "formatted.docx"
            sample_doc = Document()
            title = sample_doc.add_paragraph("عنوان النموذج")
            title.runs[0].font.size = Pt(20)
            body = sample_doc.add_paragraph("نص النموذج")
            body.runs[0].font.size = Pt(13)
            body.runs[0].font.name = "Arial"
            sample_doc.save(sample)
            train_style_profile([sample], "نمط تجريبي", root / "styles.json")
            source_doc = Document()
            source_doc.add_paragraph("عنوان المستند الجديد")
            source_doc.add_paragraph("هذه فقرة للاختبار.")
            source_doc.save(source)
            stats = format_smart_document(
                source, output, style_profile="learned:نمط تجريبي",
                style_library_path=root / "styles.json"
            )
            self.assertEqual(stats["style_profile"], "نمط تجريبي")
            self.assertTrue(stats["content_verified"])
            self.assertTrue(Path(stats["html_output"]).exists())
            html_text = Path(stats["html_output"]).read_text(encoding="utf-8")
            self.assertIn("<!doctype html>", html_text.lower())
            self.assertIn("عنوان المستند الجديد", html_text)
            self.assertIn("font-size:", html_text)
            result = Document(output)
            self.assertEqual(result.paragraphs[0].runs[0].font.size.pt, 20)


    def test_learns_profile_from_html_css_examples(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            html = root / "sample.html"
            html.write_text("""<!doctype html>
<html lang="ar" dir="rtl"><head><style>
body { font-family: Tahoma, sans-serif; font-size: 16px; line-height: 1.6; margin: 2cm; }
h1 { font-size: 24pt; color: #145078; }
h2 { font-size: 18pt; color: rgb(20, 80, 120); }
p { margin-bottom: 8pt; }
table { border-collapse: collapse; }
th { background-color: #DCEAF5; font-size: 12pt; }
</style></head><body>
<h1>عنوان التقرير</h1><h2>عنوان فرعي</h2>
<p>نص تجريبي باللغة العربية.</p>
<table><tr><th>الاسم</th></tr></table>
</body></html>""", encoding="utf-8")
            profile = train_style_profile([html], "HTML شؤون الطلاب", root / "styles.json")
            self.assertEqual(profile["sample_count"], 1)
            self.assertEqual(profile["source_types"], {"HTML": 1})
            self.assertEqual(profile["font_name"], "Tahoma")
            self.assertEqual(profile["title_size"], 24)
            self.assertEqual(profile["heading_size"], 18)
            self.assertEqual(profile["font_size"], 12)
            self.assertEqual(profile["line_spacing"], 1.6)
            self.assertEqual(profile["accent"], [20, 80, 120])
            self.assertEqual(profile["table_fill"], "DCEAF5")

    def test_deep_neural_autoencoder_trains_and_persists_weights(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            library = root / "styles.json"
            examples = []
            for index in range(4):
                html = root / f"neural_{index}.html"
                html.write_text(
                    "<html><head><style>"
                    f"body{{font-family:Tahoma;font-size:{12 + index}pt;line-height:1.4;margin:2cm;color:#263238}}"
                    f"h1{{font-size:{22 + index}pt;color:#145078;text-align:center}}"
                    "h2{font-size:16pt;color:#145078} table{border:1px solid #C6D2DC}"
                    "th{background-color:#DCEAF5}"
                    "</style></head><body><h1>عنوان</h1><h2>قسم</h2><p>نص تجريبي</p></body></html>",
                    encoding="utf-8"
                )
                examples.append(html)
            profile = train_style_profile(examples, "شبكة عصبية", library)
            self.assertTrue(profile["neural_training"]["available"])
            self.assertEqual(profile["neural_training"]["algorithm"], "deep_denoising_autoencoder")
            self.assertEqual(profile["neural_training"]["sample_count"], 4)
            self.assertEqual(profile["neural_training"]["epochs"], 25)
            saved = load_style_library(library)["شبكة عصبية"]
            self.assertIsNotNone(saved["neural_model"])
            self.assertEqual(saved["neural_model"]["features"], 45)
            applied = get_learned_profile("شبكة عصبية", library)
            self.assertIn("neural_training", applied)

    def test_supervised_semantic_classifier_learns_two_document_types(self):
        from semantic_learning import predict_classifier
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            library = root / "styles.json"
            students = []
            finance = []
            for index in range(2):
                student = root / f"student_{index}.html"
                student.write_text(
                    "<style>body{font-family:Arial;font-size:12pt}h1{font-size:20pt;color:#145078}</style>"
                    "<h1>بيانات الطالب</h1><p>اسم الطالب الرقم الجامعي الفرقة القسم نتيجة الطالب</p>",
                    encoding="utf-8"
                )
                finance_file = root / f"finance_{index}.html"
                finance_file.write_text(
                    "<style>body{font-family:Tahoma;font-size:11pt}h1{font-size:19pt;color:#176044}</style>"
                    "<h1>بيان مالي</h1><p>رسوم توريد مبلغ إجمالي مدفوع متبقي جنيه</p>",
                    encoding="utf-8"
                )
                students.append(student)
                finance.append(finance_file)

            train_style_profile(students, "semantic", library, document_type="مستند شؤون طلاب")
            profile = train_style_profile(finance, "semantic", library, document_type="مستند مالي")
            self.assertTrue(profile["semantic_training"]["available"])
            self.assertEqual(set(profile["semantic_training"]["labels"]), {"مستند شؤون طلاب", "مستند مالي"})
            prediction = predict_classifier(
                {"available": True, "model": profile["semantic_model"],
                 "labels": profile["semantic_training"]["labels"]},
                "اسم الطالب الرقم الجامعي الفرقة والقسم ونتيجة الطالب"
            )
            self.assertEqual(prediction["document_type"], "مستند شؤون طلاب")
            self.assertIsNotNone(profile["document_profiles"]["مستند شؤون طلاب"])
            self.assertIsNotNone(profile["document_profiles"]["مستند مالي"])
            student_profile = get_learned_profile("semantic", library, "مستند شؤون طلاب")
            finance_profile = get_learned_profile("semantic", library, "مستند مالي")
            self.assertEqual(student_profile["font_size"], 12.0)
            self.assertEqual(finance_profile["font_size"], 11.0)

    def test_semantic_classifier_reports_unseen_holdout_accuracy(self):
        from semantic_learning import train_classifier
        samples = []
        for index in range(5):
            samples.append({
                "document_type": "مستند شؤون طلاب",
                "training_text": f"اسم الطالب الرقم الجامعي الفرقة القسم نتيجة الطالب سجل {index}"
            })
            samples.append({
                "document_type": "مستند مالي",
                "training_text": f"رسوم توريد مبلغ إجمالي مدفوع متبقي جنيه حساب مالي {index}"
            })
        result = train_classifier(samples, epochs=20)
        self.assertTrue(result["available"])
        self.assertEqual(result["validation_count"], 2)
        self.assertEqual(result["sample_count"], 8)
        self.assertIsNotNone(result["validation_accuracy"])
        self.assertGreaterEqual(result["validation_accuracy"], 0.0)
        self.assertLessEqual(result["validation_accuracy"], 1.0)
        self.assertEqual(len(result["confusion_matrix"]), 2)
        self.assertEqual(set(result["per_class_metrics"]), {"مستند شؤون طلاب", "مستند مالي"})
        for metrics in result["per_class_metrics"].values():
            self.assertIn("precision", metrics)
            self.assertIn("recall", metrics)
            self.assertEqual(metrics["support"], 1)

    def test_html_training_reads_local_linked_stylesheet(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "style.css").write_text(
                "body {font-family: Tahoma; font-size: 14pt;} "
                "h1 {font-size: 22pt; color: #123456;}",
                encoding="utf-8"
            )
            html = root / "linked.html"
            html.write_text(
                '<html><head><link rel="stylesheet" href="style.css"></head>'
                '<body><h1>عنوان</h1><p>نص</p></body></html>',
                encoding="utf-8"
            )
            profile = train_style_profile([html], "HTML linked", root / "styles.json")
            self.assertEqual(profile["font_name"], "Tahoma")
            self.assertEqual(profile["title_size"], 22)
            self.assertEqual(profile["accent"], [18, 52, 86])



    def test_retraining_same_profile_accumulates_examples(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            library = root / "styles.json"
            first = root / "first.html"
            second = root / "second.html"
            first.write_text(
                '<html><style>body{font-size:12pt} h1{font-size:20pt;color:#123456}</style><body><h1>A</h1></body></html>',
                encoding="utf-8"
            )
            second.write_text(
                '<html><style>body{font-size:16pt} h1{font-size:24pt;color:#123456}</style><body><h1>B</h1></body></html>',
                encoding="utf-8"
            )
            initial = train_style_profile([first], "مستمر", library)
            updated = train_style_profile([second], "مستمر", library)
            self.assertEqual(initial["sample_count"], 1)
            self.assertEqual(updated["sample_count"], 2)
            self.assertEqual(updated["font_size"], 14)
            self.assertEqual(updated["title_size"], 22)


if __name__ == "__main__":
    unittest.main()
