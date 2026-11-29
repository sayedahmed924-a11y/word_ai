import tempfile
import unittest
from pathlib import Path
from docx import Document

from html_pipeline import import_styled_html_to_docx, export_docx_as_styled_html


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

    def test_word_to_html_to_word_keeps_inline_formatting_and_tables(self):
        from docx.shared import Pt, RGBColor
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            original = root / "original.docx"
            html = root / "roundtrip.html"
            rebuilt = root / "rebuilt.docx"
            doc = Document()
            doc.add_paragraph("عنوان رئيسي", style="Title")
            paragraph = doc.add_paragraph()
            run = paragraph.add_run("نص مهم")
            run.bold = True
            run.font.name = "Tahoma"
            run.font.size = Pt(16)
            run.font.color.rgb = RGBColor(190, 20, 30)
            doc.add_paragraph("عنصر قائمة", style="List Bullet")
            table = doc.add_table(rows=1, cols=2)
            table.cell(0, 0).text = "الاسم"
            table.cell(0, 1).text = "أحمد"
            shade = OxmlElement("w:shd")
            shade.set(qn("w:fill"), "E2F0ED")
            table.cell(0, 0)._tc.get_or_add_tcPr().append(shade)
            doc.save(original)
            profile = {
                "accent": (31, 78, 121), "body_color": (38, 50, 56),
                "title_color": (31, 78, 121), "heading_color": (31, 78, 121),
                "table_border": "C6D2DC", "table_fill": "DCEAF5",
                "font_name": "Arial", "font_size": 11, "title_size": 18,
                "heading_size": 14, "space_after": 6, "line_spacing": 1.15,
                "margin": 2.0, "table_font_size": 10,
            }
            export_docx_as_styled_html(original, html, profile)
            html_text = html.read_text(encoding="utf-8")
            self.assertIn("font-weight:bold", html_text)
            self.assertIn("font-family:Tahoma", html_text)
            self.assertIn("<ul>", html_text)
            self.assertIn("background-color:#E2F0ED", html_text)
            import_styled_html_to_docx(html, rebuilt)
            result = Document(rebuilt)
            self.assertTrue(any(p.text == "عنوان رئيسي" for p in result.paragraphs))
            self.assertTrue(any(p.text == "عنصر قائمة" for p in result.paragraphs))
            imported_run = next(r for p in result.paragraphs for r in p.runs if r.text == "نص مهم")
            self.assertTrue(imported_run.bold)
            self.assertEqual(imported_run.font.name, "Tahoma")
            self.assertEqual(str(imported_run.font.color.rgb), "BE141E")
            self.assertEqual(result.tables[0].cell(0, 0).text, "الاسم")

    def test_word_html_roundtrip_keeps_embedded_image(self):
        import base64
        from io import BytesIO
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            png = base64.b64decode(
                "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/"
                "l9sAAAAASUVORK5CYII="
            )
            original = root / "picture.docx"
            html = root / "picture.html"
            rebuilt = root / "picture_rebuilt.docx"
            doc = Document()
            doc.add_paragraph("قبل الصورة")
            doc.add_picture(BytesIO(png))
            doc.add_paragraph("بعد الصورة")
            doc.save(original)
            profile = {
                "accent": (31, 78, 121), "body_color": (38, 50, 56),
                "title_color": (31, 78, 121), "heading_color": (31, 78, 121),
                "table_border": "C6D2DC", "table_fill": "DCEAF5",
                "font_name": "Arial", "font_size": 11, "title_size": 18,
                "heading_size": 14, "space_after": 6, "line_spacing": 1.15,
                "margin": 2.0, "table_font_size": 10,
            }
            export_docx_as_styled_html(original, html, profile)
            markup = html.read_text(encoding="utf-8")
            self.assertIn("data:image/png;base64,", markup)
            import_styled_html_to_docx(html, rebuilt)
            result = Document(rebuilt)
            pictures = sum(len(p._p.xpath(".//w:drawing")) for p in result.paragraphs)
            self.assertEqual(pictures, 1)
            self.assertIn("قبل الصورة", [p.text for p in result.paragraphs])
            self.assertIn("بعد الصورة", [p.text for p in result.paragraphs])

    def test_imports_local_and_embedded_raster_images_safely(self):
        import base64
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            png = base64.b64decode(
                "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/"
                "l9sAAAAASUVORK5CYII="
            )
            (root / "pixel.png").write_bytes(png)
            html = root / "images.html"
            html.write_text(
                '<p>محلي <img src="pixel.png" alt="pixel"></p>'
                '<p>مضمن <img src="data:image/png;base64,' + base64.b64encode(png).decode("ascii") + '"></p>'
                '<p>خارجي <img src="https://example.invalid/image.png" alt="remote"></p>'
                '<p>SVG <img src="data:image/svg+xml,%3Csvg%3E"></p>',
                encoding="utf-8"
            )
            output = root / "images.docx"
            result = import_styled_html_to_docx(html, output)
            doc = Document(output)
            pictures = sum(len(p._p.xpath(".//w:drawing")) for p in doc.paragraphs)
            self.assertEqual(pictures, 2)
            self.assertTrue(any("لا يتم تحميل الصور من الإنترنت" in w for w in result["warnings"]))
            self.assertTrue(any("غير مدعوم أو غير آمن" in w for w in result["warnings"]))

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
