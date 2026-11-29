import tempfile
import unittest
from pathlib import Path
from docx import Document

from html_pipeline import import_styled_html_to_docx


class HtmlToWordImportTests(unittest.TestCase):
    def test_import_preserves_blocks_lists_tables_and_inline_styles(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            html = root / "sample.html"
            output = root / "sample.docx"
            html.write_text("""<!doctype html>
<html lang="ar" dir="rtl"><head><meta charset="utf-8">
<style>
body { font-family: Tahoma; font-size: 14pt; color: #333333; }
h1 { font-size: 22pt; color: #145078; text-align: center; }
p { margin-bottom: 10pt; }
.highlight { color: #cc0000; font-weight: bold; }
th { background-color: #dceaf5; color: #145078; font-weight: bold; }
</style></head><body>
<h1>عنوان المستند</h1>
<p>فقرة عربية <strong>غامقة</strong> <span class="highlight">مميزة</span></p>
<ul><li>العنصر الأول</li><li>العنصر الثاني</li></ul>
<table><tr><th>اسم الطالب</th><th>القسم</th></tr>
<tr><td>أحمد</td><td>مدني</td></tr></table>
<script>document.write("MALICIOUS");</script>
</body></html>""", encoding="utf-8")
            result = import_styled_html_to_docx(html, output)
            doc = Document(output)
            texts = [p.text for p in doc.paragraphs]
            self.assertIn("عنوان المستند", texts)
            self.assertIn("فقرة عربية غامقة مميزة", texts)
            self.assertIn("العنصر الأول", texts)
            self.assertIn("العنصر الثاني", texts)
            self.assertEqual(len(doc.tables), 1)
            self.assertEqual(doc.tables[0].cell(1, 0).text, "أحمد")
            self.assertEqual(doc.tables[0].cell(1, 1).text, "مدني")
            header_shading = doc.tables[0].cell(0, 0)._tc.tcPr.find(
                "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}shd"
            )
            self.assertEqual(header_shading.get(
                "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}fill"
            ), "DCEAF5")
            self.assertNotIn("MALICIOUS", "\\n".join(texts))
            self.assertEqual(result["tables"], 1)
            paragraph = next(p for p in doc.paragraphs if p.text.startswith("فقرة"))
            bold_run = next(run for run in paragraph.runs if run.text == "غامقة")
            self.assertTrue(bold_run.bold)
            self.assertEqual(bold_run.font.name, "Tahoma")
            highlight = next(run for run in paragraph.runs if run.text == "مميزة")
            self.assertTrue(highlight.bold)
            self.assertEqual(str(highlight.font.color.rgb), "CC0000")

    def test_import_reads_local_linked_css_without_network(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "styles.css").write_text(
                "body { font-family: Tahoma; } h1 { color: #176044; font-size: 20pt; }",
                encoding="utf-8"
            )
            html = root / "linked.html"
            html.write_text(
                '<link rel="stylesheet" href="styles.css"><h1>عنوان مرتبط</h1><p>نص محلي</p>',
                encoding="utf-8"
            )
            output = root / "linked.docx"
            import_styled_html_to_docx(html, output)
            doc = Document(output)
            heading = next(p for p in doc.paragraphs if p.text == "عنوان مرتبط")
            self.assertEqual(str(heading.runs[0].font.color.rgb), "176044")
            self.assertEqual(heading.runs[0].font.name, "Tahoma")


if __name__ == "__main__":
    unittest.main()
