"""DOCX to styled HTML preview/export using the same learned design tokens as Word."""
from __future__ import annotations

from html import escape
from pathlib import Path
from docx import Document
from docx.text.paragraph import Paragraph
from docx.table import Table


def _rgb(value, fallback="#1F4E79"):
    if isinstance(value, (list, tuple)) and len(value) == 3:
        return "#{:02X}{:02X}{:02X}".format(*[max(0, min(255, int(v))) for v in value])
    if isinstance(value, str) and len(value) == 6:
        return "#" + value
    return fallback


def build_design_css(profile):
    accent = _rgb(profile.get("accent"))
    body_color = _rgb(profile.get("body_color"), "#263238")
    title_color = _rgb(profile.get("title_color"), accent)
    heading_color = _rgb(profile.get("heading_color"), accent)
    border = _rgb(profile.get("table_border"), "#C6D2DC")
    title_align = profile.get("title_align", "center")
    heading_align = profile.get("heading_align", "right")
    return """
:root { --accent: %s; --body: %s; --title: %s; --heading: %s; --table-fill: #%s; --border: %s; }
@page { size: A4; margin: %.2fcm; }
* { box-sizing: border-box; }
html { direction: rtl; }
body { direction: rtl; text-align: right; font-family: "%s", Arial, sans-serif;
       font-size: %.2fpt; line-height: %.2f; color: var(--body); margin: %.2fcm;
       background: #fff; }
h1 { font-size: %.2fpt; color: var(--title); text-align: %s; font-weight: 700;
     margin: 5pt 0 14pt; padding-bottom: 8pt; border-bottom: 2px solid var(--table-fill); }
h2, h3, h4 { font-size: %.2fpt; color: var(--heading); text-align: %s;
             font-weight: 700; margin: 11pt 0 6pt; page-break-after: avoid; }
p { margin: 0 0 %.2fpt; line-height: %.2f; white-space: pre-wrap; }
ul, ol { padding-right: 1.2em; }
li { margin-bottom: 4pt; }
table { border-collapse: collapse; width: 100%%; margin: 12pt 0; }
th, td { border: 1px solid var(--border); padding: 7pt; vertical-align: middle; }
th { background: var(--table-fill); color: var(--heading); font-size: %.2fpt; font-weight: 700; }
td { font-size: %.2fpt; }
""" % (
        accent, body_color, title_color, heading_color,
        profile.get("table_fill", "DCEAF5"), border,
        profile.get("margin", 2.0),
        profile.get("font_name", "Arial"), profile.get("font_size", 11),
        profile.get("line_spacing", 1.15), profile.get("margin", 2.0),
        profile.get("title_size", 18), title_align,
        profile.get("heading_size", 14), heading_align,
        profile.get("space_after", 6), profile.get("line_spacing", 1.15),
        profile.get("table_font_size", 10), profile.get("table_font_size", 10)
    )


def export_docx_as_styled_html(docx_path, html_path, profile, title="معاينة المستند المنسق", rtl=True):
    """Export document paragraphs/tables in order; text is escaped, never executed."""
    from smart_engine import _looks_heading
    doc = Document(str(docx_path))
    parts = [
        "<!doctype html><html lang=\"" + ("ar" if rtl else "en") + "\" dir=\"" + ("rtl" if rtl else "ltr") + "\"><head><meta charset=\"utf-8\">",
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">",
        "<title>" + escape(title) + "</title><style>", build_design_css(profile),
        "</style></head><body>"
    ]
    first = True
    list_open = False
    for block in doc.element.body.iterchildren():
        if block.tag.endswith("}p"):
            p = Paragraph(block, doc)
            text = p.text or ""
            stripped = text.strip()
            if not stripped:
                if list_open:
                    parts.append("</ul>")
                    list_open = False
                continue
            if stripped[:1] in ("•", "●", "▪", "◦", "-", "–"):
                if not list_open:
                    parts.append("<ul>")
                    list_open = True
                parts.append("<li>" + escape(stripped.lstrip("•●▪◦-– ")) + "</li>")
                continue
            if list_open:
                parts.append("</ul>")
                list_open = False
            inline = []
            for run in p.runs:
                value = escape(run.text).replace("\n", "<br>")
                if not value:
                    continue
                if run.bold:
                    value = "<strong>" + value + "</strong>"
                if run.italic:
                    value = "<em>" + value + "</em>"
                if run.underline:
                    value = "<u>" + value + "</u>"
                inline.append(value)
            rendered = "".join(inline) or escape(text).replace("\n", "<br>")
            if first:
                parts.append("<h1>" + rendered + "</h1>")
                first = False
            elif _looks_heading(stripped):
                parts.append("<h2>" + rendered + "</h2>")
            else:
                parts.append("<p>" + rendered + "</p>")
        elif block.tag.endswith("}tbl"):
            if list_open:
                parts.append("</ul>")
                list_open = False
            table = Table(block, doc)
            parts.append("<table>")
            for row_index, row in enumerate(table.rows):
                parts.append("<tr>")
                for cell in row.cells:
                    tag = "th" if row_index == 0 else "td"
                    parts.append("<" + tag + ">" + escape(cell.text).replace("\n", "<br>") + "</" + tag + ">")
                parts.append("</tr>")
            parts.append("</table>")
    if list_open:
        parts.append("</ul>")
    parts.append("</body></html>")
    target = Path(html_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("".join(parts), encoding="utf-8")
    return target


def write_html_preview_for_word(docx_path, profile):
    target = Path(docx_path).with_suffix(".html")
    return export_docx_as_styled_html(docx_path, target, profile)
