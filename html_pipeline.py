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
    """Export DOCX blocks and run-level formatting to safe semantic HTML."""
    import base64
    from smart_engine import _looks_heading
    doc = Document(str(docx_path))
    parts = [
        "<!doctype html><html lang=\"" + ("ar" if rtl else "en") + "\" dir=\"" + ("rtl" if rtl else "ltr") + "\"><head><meta charset=\"utf-8\">",
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">",
        "<title>" + escape(title) + "</title><style>", build_design_css(profile),
        "</style></head><body>"
    ]

    def run_html(run):
        value = escape(run.text).replace("\n", "<br>")
        rendered_image = ""
        try:
            for blip in run._r.xpath(".//a:blip"):
                rel_id = blip.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}embed")
                image_part = run.part.related_parts.get(rel_id)
                if image_part and image_part.content_type in (
                    "image/png", "image/jpeg", "image/gif", "image/bmp", "image/tiff"
                ):
                    encoded = base64.b64encode(image_part.blob).decode("ascii")
                    rendered_image += '<img alt="صورة من مستند Word" src="data:' + image_part.content_type + ';base64,' + encoded + '">'
        except Exception:
            pass
        if not value:
            return rendered_image
        styles = []
        if run.font.name:
            styles.append("font-family:" + run.font.name.replace('"', "") + ",Arial")
        if run.font.size:
            styles.append("font-size:%.2fpt" % run.font.size.pt)
        try:
            color = run.font.color.rgb
            if color:
                styles.append("color:#" + str(color))
        except Exception:
            pass
        if run.bold:
            styles.append("font-weight:bold")
        if run.italic:
            styles.append("font-style:italic")
        if run.underline:
            styles.append("text-decoration:underline")
        if run.font.superscript:
            value = "<sup>" + value + "</sup>"
        elif run.font.subscript:
            value = "<sub>" + value + "</sub>"
        if styles:
            value = '<span style="' + escape(";".join(styles), quote=True) + '">' + value + "</span>"
        return value + rendered_image

    def paragraph_html(paragraph):
        rendered = "".join(run_html(run) for run in paragraph.runs)
        return rendered or escape(paragraph.text or "").replace("\n", "<br>")

    def paragraph_alignment(paragraph):
        value = paragraph.alignment
        return {
            0: "left", 1: "center", 2: "right", 3: "justify"
        }.get(int(value) if value is not None else -1, None)

    first = True
    open_list = None

    def close_list():
        nonlocal open_list
        if open_list:
            parts.append("</" + open_list + ">")
            open_list = None

    for block in doc.element.body.iterchildren():
        if block.tag.endswith("}p"):
            paragraph = Paragraph(block, doc)
            text = paragraph.text or ""
            stripped = text.strip()
            has_picture = bool(paragraph._p.xpath(".//w:drawing"))
            if not stripped and not has_picture:
                close_list()
                continue
            style_name = (paragraph.style.name or "").lower()
            is_bullet = stripped[:1] in ("•", "●", "▪", "◦", "-", "–") or "bullet" in style_name
            is_number = "number" in style_name
            if is_bullet or is_number:
                list_tag = "ol" if is_number else "ul"
                if open_list != list_tag:
                    close_list()
                    parts.append("<" + list_tag + ">")
                    open_list = list_tag
                value = paragraph_html(paragraph)
                if stripped[:1] in ("•", "●", "▪", "◦", "-", "–"):
                    value = value.lstrip("•●▪◦-– ")
                parts.append("<li>" + value + "</li>")
                continue
            close_list()
            inline = paragraph_html(paragraph)
            alignment = paragraph_alignment(paragraph)
            css = []
            if alignment:
                css.append("text-align:" + alignment)
            if paragraph.paragraph_format.space_after is not None:
                css.append("margin-bottom:%.2fpt" % paragraph.paragraph_format.space_after.pt)
            if isinstance(paragraph.paragraph_format.line_spacing, (int, float)):
                css.append("line-height:%.2f" % paragraph.paragraph_format.line_spacing)
            attr = ' style="' + escape(";".join(css), quote=True) + '"' if css else ""
            if first:
                parts.append("<h1" + attr + ">" + inline + "</h1>")
                first = False
            elif style_name.startswith("heading"):
                match = __import__("re").search(r"heading\s*(\d+)", style_name)
                level = max(2, min(6, int(match.group(1)))) if match else 2
                parts.append(f"<h{level}{attr}>" + inline + f"</h{level}>")
            elif _looks_heading(stripped):
                parts.append("<h2" + attr + ">" + inline + "</h2>")
            else:
                parts.append("<p" + attr + ">" + inline + "</p>")
        elif block.tag.endswith("}tbl"):
            close_list()
            table = Table(block, doc)
            parts.append("<table>")
            for row_index, row in enumerate(table.rows):
                parts.append("<tr>")
                for cell in row.cells:
                    tag = "th" if row_index == 0 else "td"
                    styles = []
                    try:
                        shading = cell._tc.get_or_add_tcPr().find(
                            "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}shd"
                        )
                        fill = shading.get("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}fill") if shading is not None else None
                        if fill and fill.lower() != "auto":
                            styles.append("background-color:#" + fill)
                    except Exception:
                        pass
                    cell_html = "<br>".join(paragraph_html(p) for p in cell.paragraphs)
                    attr = ' style="' + escape(";".join(styles), quote=True) + '"' if styles else ""
                    parts.append("<" + tag + attr + ">" + cell_html + "</" + tag + ">")
                parts.append("</tr>")
            parts.append("</table>")
    close_list()
    parts.append("</body></html>")
    target = Path(html_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("".join(parts), encoding="utf-8")
    return target

def write_html_preview_for_word(docx_path, profile):
    target = Path(docx_path).with_suffix(".html")
    return export_docx_as_styled_html(docx_path, target, profile)

def import_styled_html_to_docx(html_path, docx_path, rtl=True):
    """Import semantic HTML into DOCX while retaining block order, tables and inline emphasis.

    Supported: h1-h6, p, div/section/article, ul/ol/li, table/tr/th/td,
    strong/b, em/i, u, br and a safe subset of CSS declarations.
    Scripts, external resources and active content are never executed.
    """
    import re
    import base64
    import binascii
    import io
    from html.parser import HTMLParser
    from pathlib import Path
    from urllib.parse import unquote
    from docx import Document
    from docx.shared import Cm, Pt, RGBColor, Inches
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    source = Path(html_path).resolve()
    target = Path(docx_path)
    raw = source.read_text(encoding="utf-8-sig", errors="replace")
    css_text = "\n".join(re.findall(r"<style\b[^>]*>(.*?)</style\s*>", raw, re.I | re.S))
    for href in re.findall(r"""<link\b[^>]*href\s*=\s*["']([^"']+\.css(?:\?[^"']*)?)["'][^>]*>""", raw, re.I):
        if re.match(r"^(?:[a-z]+:|//)", href, re.I):
            continue
        local = (source.parent / href.split("?", 1)[0].split("#", 1)[0]).resolve()
        try:
            if local.is_file() and source.parent in local.parents:
                css_text += "\n" + local.read_text(encoding="utf-8-sig", errors="replace")
        except OSError:
            pass

    def declarations(value):
        result = {}
        for item in (value or "").split(";"):
            if ":" in item:
                key, val = item.split(":", 1)
                result[key.strip().lower()] = val.strip()
        return result

    rules = []
    css_text = re.sub(r"/\*.*?\*/", "", css_text, flags=re.S)
    for selector_group, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css_text):
        props = declarations(body)
        for selector in selector_group.split(","):
            selector = selector.strip().lower()
            if selector and not selector.startswith("@"):
                rules.append((selector, props))

    def css_length(value, default=None):
        if not value:
            return default
        match = re.search(r"(-?\d+(?:\.\d+)?)\s*(pt|px|em|rem|cm|mm|in)?", value)
        if not match:
            return default
        amount = float(match.group(1))
        unit = (match.group(2) or "pt").lower()
        return amount * {"pt": 1, "px": .75, "em": 12, "rem": 12,
                         "cm": 28.3465, "mm": 2.83465, "in": 72}[unit]

    def css_color(value):
        if not value:
            return None
        value = value.strip().lower()
        named = {"black": "000000", "white": "FFFFFF", "red": "FF0000",
                 "blue": "0000FF", "green": "008000", "gray": "808080",
                 "grey": "808080", "navy": "000080"}
        if value in named:
            value = named[value]
        if re.fullmatch(r"#[0-9a-f]{3}", value):
            value = "#" + "".join(ch * 2 for ch in value[1:])
        if re.fullmatch(r"#[0-9a-f]{6}", value):
            return tuple(int(value[i:i+2], 16) for i in (1, 3, 5))
        rgb = re.fullmatch(r"rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)", value)
        if rgb:
            return tuple(max(0, min(255, int(rgb.group(i)))) for i in (1, 2, 3))
        return None

    global_style = {}
    for selector, props in rules:
        if selector in ("body", "html", "*"):
            global_style.update(props)

    def merge_style(tag, attrs):
        attrs = dict(attrs or [])
        result = dict(global_style)
        classes = attrs.get("class", "").lower().split()
        element_id = attrs.get("id", "").lower()
        for selector, props in rules:
            bits = selector.split()
            if len(bits) > 2:
                continue
            last = bits[-1]
            matches = last == tag or last == "*" or (last.startswith(".") and last[1:] in classes) or (last.startswith("#") and last[1:] == element_id)
            if len(bits) == 2:
                parent = bits[0]
                matches = matches and (parent in ("body", "html", "div", "section", "article"))
            if matches:
                result.update(props)
        result.update(declarations(attrs.get("style", "")))
        if tag in ("b", "strong"):
            result["font-weight"] = "bold"
        if tag in ("i", "em"):
            result["font-style"] = "italic"
        if tag == "u":
            result["text-decoration"] = "underline"
        return result

    warnings = []

    def load_image(attrs):
        """Load only bounded local images or bounded raster data URIs."""
        attrs = dict(attrs or [])
        src = (attrs.get("src") or "").strip()
        if not src:
            return None
        payload = None
        mime = ""
        image_style = declarations(attrs.get("style", ""))
        try:
            if src.lower().startswith("data:"):
                header, encoded = src.split(",", 1)
                mime = header[5:].split(";", 1)[0].lower()
                if mime not in ("image/png", "image/jpeg", "image/jpg", "image/gif", "image/bmp", "image/tiff"):
                    warnings.append("تم تجاهل صورة بنوع غير مدعوم أو غير آمن.")
                    return None
                if len(encoded) > 12 * 1024 * 1024:
                    warnings.append("تم تجاهل صورة مضمنة يتجاوز حجم بياناتها الحد المسموح.")
                    return None
                if ";base64" in header.lower():
                    payload = base64.b64decode(encoded, validate=True)
                else:
                    from urllib.parse import unquote_to_bytes
                    payload = unquote_to_bytes(encoded)
            else:
                if re.match(r"^(?:[a-z]+:|//)", src, re.I):
                    warnings.append("تم تجاهل صورة خارجية؛ لا يتم تحميل الصور من الإنترنت.")
                    return None
                local = (source.parent / unquote(src.split("?", 1)[0].split("#", 1)[0])).resolve()
                if source.parent not in local.parents or not local.is_file():
                    warnings.append("تم تجاهل صورة محلية خارج مجلد المصدر أو غير موجودة.")
                    return None
                if local.stat().st_size > 8 * 1024 * 1024:
                    warnings.append("تم تجاهل صورة يتجاوز حجمها 8 ميجابايت.")
                    return None
                payload = local.read_bytes()
                mime = ({"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg",
                         "gif": "image/gif", "bmp": "image/bmp", "tif": "image/tiff",
                         "tiff": "image/tiff"}.get(local.suffix.lower().lstrip("."), ""))
            if not payload or len(payload) > 8 * 1024 * 1024:
                warnings.append("تم تجاهل صورة فارغة أو يتجاوز حجمها 8 ميجابايت.")
                return None
            # python-docx depends on Pillow; reject malformed or oversized raster dimensions.
            from PIL import Image
            with Image.open(io.BytesIO(payload)) as image_check:
                width, height = image_check.size
                if width < 1 or height < 1 or width > 10000 or height > 10000 or width * height > 20000000:
                    warnings.append("تم تجاهل صورة تتجاوز حدود الأبعاد الآمنة.")
                    return None
                image_check.verify()
            return {"data": payload, "mime": mime, "attrs": attrs,
                    "style": image_style}
        except (OSError, ValueError, binascii.Error) as exc:
            warnings.append("تعذر قراءة صورة: " + str(exc))
            return None

    class Parser(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.blocks = []
            self.current = None
            self.table = None
            self.row = None
            self.cell = None
            self.skip = 0
            self.list_stack = []
            self.inline_stack = []

        def _new_para(self, tag="p", attrs=None, kind="paragraph"):
            style = merge_style(tag, attrs or [])
            level = len(self.list_stack)
            self.current = {"kind": kind, "tag": tag, "style": style,
                            "runs": [], "level": level,
                            "list_type": self.list_stack[-1] if self.list_stack else "ul"}
        def _flush(self):
            if self.current is not None:
                if any((run.get("kind") == "image") or run.get("text", "").strip()
                       for run in self.current["runs"]):
                    self.blocks.append(self.current)
                self.current = None
        def _add_text(self, value):
            if not value:
                return
            style = dict(self.inline_stack[-1]) if self.inline_stack else {}
            if self.cell is not None:
                self.cell["runs"].append({"text": value, "style": style})
                return
            if self.current is None:
                self._new_para("p")
            self.current["runs"].append({"text": value, "style": style})
        def _add_image(self, attrs):
            image = load_image(attrs)
            if image is None:
                alt = dict(attrs or []).get("alt", "").strip()
                if alt:
                    self._add_text("[صورة: " + alt + "]")
                return
            item = {"kind": "image", "image": image,
                    "style": dict(self.inline_stack[-1]) if self.inline_stack else {}}
            if self.cell is not None:
                self.cell["runs"].append(item)
            else:
                if self.current is None:
                    self._new_para("p")
                self.current["runs"].append(item)
        def handle_starttag(self, tag, attrs):
            attrs = dict(attrs)
            if tag in ("script", "noscript", "iframe", "object", "svg"):
                self.skip += 1
                return
            if self.skip:
                return
            if tag == "style":
                self.skip += 1
                return
            if tag in ("ul", "ol"):
                self._flush()
                self.list_stack.append(tag)
                return
            if tag == "table":
                self._flush()
                self.table = {"kind": "table", "rows": []}
                return
            if tag == "tr" and self.table is not None:
                self.row = []
                return
            if tag in ("td", "th") and self.row is not None:
                self.cell = {"runs": [], "header": tag == "th",
                             "style": merge_style(tag, list(attrs.items())),
                             "colspan": max(1, min(12, int(attrs.get("colspan", "1") or 1)))}
                return
            if tag == "br":
                self._add_text("\n")
                return
            if tag == "img":
                self._add_image(list(attrs.items()))
                return
            if tag in ("p", "h1", "h2", "h3", "h4", "h5", "h6", "li"):
                self._flush()
                kind = "list" if tag == "li" else "paragraph"
                self._new_para(tag, list(attrs.items()), kind)
                return
            if tag in ("div", "section", "article", "header", "footer"):
                if self.current is not None:
                    self._add_text("\n")
                elif self.cell is None:
                    self._new_para(tag, list(attrs.items()))
                return
            if tag in ("strong", "b", "em", "i", "u", "span", "a", "small", "sup", "sub"):
                base = dict(self.inline_stack[-1]) if self.inline_stack else {}
                base.update(merge_style(tag, list(attrs.items())))
                if tag == "sup":
                    base["vertical-align"] = "superscript"
                if tag == "sub":
                    base["vertical-align"] = "subscript"
                self.inline_stack.append(base)

        def handle_endtag(self, tag):
            if tag in ("script", "noscript", "iframe", "object", "svg", "style"):
                if self.skip:
                    self.skip -= 1
                return
            if self.skip:
                return
            if tag in ("strong", "b", "em", "i", "u", "span", "a", "small", "sup", "sub"):
                if self.inline_stack:
                    self.inline_stack.pop()
                return
            if tag in ("p", "h1", "h2", "h3", "h4", "h5", "h6", "li"):
                self._flush()
                return
            if tag in ("ul", "ol"):
                self._flush()
                if self.list_stack:
                    self.list_stack.pop()
                return
            if tag in ("td", "th") and self.cell is not None:
                self.row.append(self.cell)
                self.cell = None
                return
            if tag == "tr" and self.table is not None and self.row is not None:
                if self.row:
                    self.table["rows"].append(self.row)
                self.row = None
                return
            if tag == "table" and self.table is not None:
                if self.row:
                    self.table["rows"].append(self.row)
                    self.row = None
                self.blocks.append(self.table)
                self.table = None
                return
            if tag in ("div", "section", "article", "header", "footer"):
                self._flush()

        def handle_data(self, data):
            if not self.skip:
                self._add_text(data)

    parser = Parser()
    parser.feed(raw)
    parser.close()
    parser._flush()

    doc = Document()
    # Read basic page margins from @page declarations.
    page_rule = re.search(r"@page[^{]*\{([^}]*)\}", css_text, re.I)
    if page_rule:
        page_props = declarations(page_rule.group(1))
        margin = css_length(page_props.get("margin"))
        if margin is not None:
            for section in doc.sections:
                section.top_margin = section.bottom_margin = Pt(margin)
                section.left_margin = section.right_margin = Pt(margin)

    def apply_paragraph_style(paragraph, tag, style, level=0):
        align = style.get("text-align", "").lower()
        paragraph.alignment = {"right": WD_ALIGN_PARAGRAPH.RIGHT,
                               "left": WD_ALIGN_PARAGRAPH.LEFT,
                               "center": WD_ALIGN_PARAGRAPH.CENTER,
                               "justify": WD_ALIGN_PARAGRAPH.JUSTIFY}.get(align, WD_ALIGN_PARAGRAPH.RIGHT if rtl else WD_ALIGN_PARAGRAPH.LEFT)
        paragraph.paragraph_format.keep_with_next = tag in ("h1", "h2", "h3", "h4", "h5", "h6")
        margin_bottom = css_length(style.get("margin-bottom"))
        if margin_bottom is not None:
            paragraph.paragraph_format.space_after = Pt(margin_bottom)
        margin_top = css_length(style.get("margin-top"))
        if margin_top is not None:
            paragraph.paragraph_format.space_before = Pt(margin_top)
        indent = css_length(style.get("margin-right" if rtl else "margin-left"))
        if indent:
            paragraph.paragraph_format.left_indent = Pt(indent) if not rtl else None
            paragraph.paragraph_format.right_indent = Pt(indent) if rtl else None
        if rtl:
            ppr = paragraph._p.get_or_add_pPr()
            bidi = ppr.find(qn("w:bidi"))
            if bidi is None:
                bidi = OxmlElement("w:bidi")
                ppr.append(bidi)
            bidi.set(qn("w:val"), "1")
        line_height = style.get("line-height", "").strip()
        if line_height:
            try:
                if re.fullmatch(r"\d+(?:\.\d+)?", line_height):
                    paragraph.paragraph_format.line_spacing = float(line_height)
                else:
                    line_points = css_length(line_height)
                    if line_points:
                        paragraph.paragraph_format.line_spacing = Pt(line_points)
            except (TypeError, ValueError):
                paragraph.paragraph_format.line_spacing = 1.15
        else:
            paragraph.paragraph_format.line_spacing = 1.15

    def add_runs(paragraph, runs, base_style=None):
        base_style = base_style or {}
        for item in runs:
            if item.get("kind") == "image":
                image = item["image"]
                stream = io.BytesIO(image["data"])
                run = paragraph.add_run()
                attrs = image.get("attrs", {})
                width_value = attrs.get("width") or image.get("style", {}).get("width") or item.get("style", {}).get("width")
                height_value = attrs.get("height") or image.get("style", {}).get("height") or item.get("style", {}).get("height")
                width_pt = css_length(width_value)
                height_pt = css_length(height_value)
                if width_pt and height_pt:
                    run.add_picture(stream, width=Inches(min(width_pt / 72.0, 6.2)),
                                    height=Inches(min(height_pt / 72.0, 8.5)))
                elif width_pt:
                    run.add_picture(stream, width=Inches(min(width_pt / 72.0, 6.2)))
                elif height_pt:
                    run.add_picture(stream, height=Inches(min(height_pt / 72.0, 8.5)))
                else:
                    run.add_picture(stream, width=Inches(3.0))
                continue
            text_value = item.get("text", "")
            if not text_value:
                continue
            style = dict(base_style)
            style.update(item.get("style", {}))
            run = paragraph.add_run(text_value)
            weight = style.get("font-weight", "").lower()
            run.bold = weight in ("bold", "bolder") or (weight.isdigit() and int(weight) >= 600)
            run.italic = style.get("font-style", "").lower() == "italic"
            decoration = style.get("text-decoration", "").lower()
            run.underline = "underline" in decoration
            name = style.get("font-family")
            if name:
                run.font.name = name.strip(" '\"").split(",")[0]
                rpr = run._element.get_or_add_rPr()
                fonts = rpr.rFonts
                if fonts is None:
                    fonts = OxmlElement("w:rFonts")
                    rpr.insert(0, fonts)
                for key in ("ascii", "hAnsi", "cs", "eastAsia"):
                    fonts.set(qn("w:" + key), run.font.name)
            size = css_length(style.get("font-size"))
            if size:
                run.font.size = Pt(size)
            color = css_color(style.get("color"))
            if color:
                run.font.color.rgb = RGBColor(*color)
            background = css_color(style.get("background-color"))
            if background:
                rpr = run._element.get_or_add_rPr()
                highlight = OxmlElement("w:shd")
                highlight.set(qn("w:fill"), "%02X%02X%02X" % background)
                rpr.append(highlight)
            if style.get("vertical-align", "").lower() in ("super", "superscript"):
                run.font.superscript = True
            if style.get("vertical-align", "").lower() in ("sub", "subscript"):
                run.font.subscript = True

    for block in parser.blocks:
        if block["kind"] in ("paragraph", "list"):
            tag = block["tag"]
            if block["kind"] == "list":
                style_name = "List Number" if block.get("list_type") == "ol" else "List Bullet"
                try:
                    paragraph = doc.add_paragraph(style=style_name)
                except KeyError:
                    paragraph = doc.add_paragraph()
                    prefix = "1. " if style_name == "List Number" else "• "
                    paragraph.add_run(prefix)
                paragraph.paragraph_format.left_indent = Cm(0.5 * block.get("level", 1))
                paragraph.paragraph_format.right_indent = Cm(0.5 * block.get("level", 1)) if rtl else None
            else:
                level = int(tag[1]) if tag in ("h1", "h2", "h3", "h4", "h5", "h6") else 0
                paragraph = doc.add_paragraph(style=("Title" if tag == "h1" else f"Heading {level}" if level else "Normal"))
            apply_paragraph_style(paragraph, tag, block["style"], block.get("level", 0))
            add_runs(paragraph, block["runs"], block["style"])
        elif block["kind"] == "table":
            rows = block["rows"]
            if not rows:
                continue
            cols = max(len(row) for row in rows)
            table = doc.add_table(rows=0, cols=cols)
            table.alignment = WD_TABLE_ALIGNMENT.CENTER
            try:
                table.style = "Table Grid"
            except Exception:
                pass
            for row_index, source_row in enumerate(rows):
                cells = table.add_row().cells
                col = 0
                for source_cell in source_row:
                    if col >= cols:
                        break
                    count = min(source_cell["colspan"], cols - col)
                    cell = cells[col]
                    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
                    p = cell.paragraphs[0]
                    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT if rtl else WD_ALIGN_PARAGRAPH.LEFT
                    add_runs(p, source_cell["runs"], source_cell.get("style", {}))
                    cell_fill = css_color(source_cell.get("style", {}).get("background-color") or source_cell.get("style", {}).get("background"))
                    if source_cell["header"] or row_index == 0 or cell_fill:
                        tcpr = cell._tc.get_or_add_tcPr()
                        shade = OxmlElement("w:shd")
                        shade.set(qn("w:fill"), "%02X%02X%02X" % cell_fill if cell_fill else "DCEAF5")
                        tcpr.append(shade)
                    if count > 1:
                        try:
                            cell.merge(cells[col + count - 1])
                        except Exception:
                            warnings.append("تعذر تطبيق دمج بعض خلايا colspan في أحد الجداول.")
                    col += count
            # Header row and table grid are preserved; rowspan is intentionally not guessed.
    if not parser.blocks:
        raise ValueError("لم يتم العثور على محتوى HTML قابل للتحويل.")
    target.parent.mkdir(parents=True, exist_ok=True)
    doc.core_properties.title = source.stem
    doc.core_properties.comments = "تم الاستيراد من HTML محليًا مع الحفاظ على ترتيب الفقرات والعناوين والقوائم والجداول المدعومة."
    doc.save(str(target))
    return {
        "paragraphs": sum(1 for b in parser.blocks if b["kind"] in ("paragraph", "list")),
        "tables": sum(1 for b in parser.blocks if b["kind"] == "table"),
        "list_items": sum(1 for b in parser.blocks if b["kind"] == "list"),
        "warnings": warnings,
        "output": str(target),
    }
