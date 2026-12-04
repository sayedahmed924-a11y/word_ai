"""Offline example-based style learning from DOCX and HTML/CSS examples."""
from __future__ import annotations

import json
import re
import statistics
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path

from docx import Document
from docx.text.paragraph import Paragraph


def default_library_path():
    root = Path.home() / "Documents" / "WordAIFormatter"
    root.mkdir(parents=True, exist_ok=True)
    return root / "style_library.json"


def _mode(values, fallback):
    values = [v for v in values if v not in (None, "", 0)]
    return Counter(values).most_common(1)[0][0] if values else fallback


def _median(values, fallback):
    values = [float(v) for v in values if v is not None]
    return round(statistics.median(values), 2) if values else fallback


def _rgb(run):
    try:
        value = run.font.color.rgb
        if value is None:
            return None
        # python-docx exposes RGBColor as a tuple-like value, not a hex string.
        if isinstance(value, (tuple, list)):
            return tuple(int(channel) for channel in value[:3])
        raw = str(value).strip().lstrip("#")
        return tuple(int(raw[i:i+2], 16) for i in (0, 2, 4)) if len(raw) >= 6 else None
    except Exception:
        return None


def _docx_block_sequence(document):
    """Return semantic top-level block order, preserving paragraph/table interleaving."""
    sequence = []
    body = document.element.body
    for child in body.iterchildren():
        tag = child.tag.rsplit("}", 1)[-1]
        if tag == "p":
            paragraph = Paragraph(child, document)
            if not (paragraph.text or "").strip():
                continue
            style_name = (paragraph.style.name or "").lower()
            sequence.append("H" if "heading" in style_name or "title" in style_name else
                            "L" if "list" in style_name else "P")
        elif tag == "tbl":
            sequence.append("T")
    return sequence[:120]


def _docx_sample(path):
    path = Path(path)
    doc = Document(str(path))
    from smart_engine import _document_type, _clean
    sizes = {"title": [], "heading": [], "body": []}
    fonts, colors, after, spacing = [], [], [], []
    paragraphs = [p for p in doc.paragraphs if _clean(p.text)]
    for index, paragraph in enumerate(paragraphs):
        style_name = (paragraph.style.name or "").lower()
        runs = [r for r in paragraph.runs if r.text.strip()]
        role = "title" if index == 0 or "title" in style_name else (
            "heading" if "heading" in style_name or (runs and sum(bool(r.bold) for r in runs) >= max(1, len(runs)//2))
            else "body")
        if paragraph.paragraph_format.space_after is not None:
            after.append(paragraph.paragraph_format.space_after.pt)
        if isinstance(paragraph.paragraph_format.line_spacing, (int, float)):
            spacing.append(float(paragraph.paragraph_format.line_spacing))
        for run in runs:
            if run.font.size:
                sizes[role].append(run.font.size.pt)
            if run.font.name:
                fonts.append(run.font.name)
            color = _rgb(run)
            if color and role in ("title", "heading"):
                colors.append(color)
    fills, table_sizes = [], []
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                try:
                    shd = cell._tc.get_or_add_tcPr().find("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}shd")
                    fill = shd.get("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}fill") if shd is not None else None
                    if fill and fill.lower() not in ("auto", "ffffff"):
                        fills.append(fill.upper())
                except Exception:
                    pass
                for p in cell.paragraphs:
                    for run in p.runs:
                        if run.font.size:
                            table_sizes.append(run.font.size.pt)
                        if run.font.name:
                            fonts.append(run.font.name)
    section = doc.sections[0]
    margins = [v.cm for v in (section.top_margin, section.bottom_margin, section.left_margin, section.right_margin) if v]
    body = sizes["body"] or [11]
    table_shapes = [f"{len(table.rows)}x{max((len(row.cells) for row in table.rows), default=0)}" for table in doc.tables]
    block_sequence = _docx_block_sequence(doc)
    section = doc.sections[0] if doc.sections else None
    header_text = sum(len(p.text) for sec in doc.sections for p in sec.header.paragraphs)
    footer_text = sum(len(p.text) for sec in doc.sections for p in sec.footer.paragraphs)
    image_count = len(doc.element.xpath(".//a:blip"))
    page_break_count = sum(1 for p in doc.paragraphs for run in p.runs
                           if run._element.xpath(".//w:br[@w:type='page']"))
    structure = {
        "paragraph_count": len(paragraphs),
        "table_count": len(doc.tables),
        "list_count": sum(1 for p in paragraphs if p.style and "list" in (p.style.name or "").lower()),
        "heading_count": sum(1 for p in paragraphs if "heading" in (p.style.name or "").lower()),
        "average_paragraph_length": round(sum(len(p.text) for p in paragraphs) / max(1, len(paragraphs)), 2),
        "text_length": sum(len(p.text) for p in paragraphs) + sum(len(cell.text) for table in doc.tables for row in table.rows for cell in row.cells),
        "table_cell_count": sum(len(row.cells) for table in doc.tables for row in table.rows),
        "table_column_count": sum(max((len(row.cells) for row in table.rows), default=0) for table in doc.tables),
        "max_table_columns": max((max((len(row.cells) for row in table.rows), default=0) for table in doc.tables), default=0),
        "section_count": len(doc.sections),
        "image_count": image_count,
        "header_text_length": header_text,
        "footer_text_length": footer_text,
        "page_break_count": page_break_count,
        "page_width_cm": round(section.page_width.cm, 2) if section and section.page_width else 0,
        "page_height_cm": round(section.page_height.cm, 2) if section and section.page_height else 0,
        "block_sequence": block_sequence[:120],
        "table_shapes": table_shapes[:40],
    }
    return {
        "source": path.name, "source_type": "DOCX", "document_type": _document_type(doc),
        "structure": structure,
        "training_text": "\\n".join([p.text for p in doc.paragraphs] + [cell.text for table in doc.tables for row in table.rows for cell in row.cells])[:12000],
        "font_size": _median(body, 11), "title_size": _median(sizes["title"], max(body)+6),
        "heading_size": _median(sizes["heading"], max(body)+2),
        "font_name": _mode(fonts, "Arial"), "accent": list(_mode(colors, (31,78,121))),
        "table_fill": _mode(fills, "DCEAF5"), "space_after": _median(after, 6),
        "line_spacing": _median(spacing, 1.15), "margin": _median(margins, 2.0),
        "table_font_size": _median(table_sizes, 10),
        "paragraph_count": len(paragraphs), "table_count": len(doc.tables)
    }


def _css_size(value):
    if not value:
        return None
    match = re.search(r"(-?\d+(?:\.\d+)?)\s*(px|pt|rem|em|cm|mm|in)?", str(value), re.I)
    if not match:
        return None
    number, unit = float(match.group(1)), (match.group(2) or "px").lower()
    factor = {"px": 0.75, "pt": 1.0, "rem": 12.0, "em": 12.0,
              "cm": 28.3465, "mm": 2.83465, "in": 72.0}[unit]
    return round(number * factor, 2)


def _line_height(value, font_size=12):
    if not value:
        return None
    raw = str(value).strip().lower()
    if re.fullmatch(r"\d+(?:\.\d+)?", raw):
        return max(0.8, min(2.5, float(raw)))
    points = _css_size(raw)
    return max(0.8, min(2.5, points / max(font_size, 1))) if points else None


def _color(value):
    if not value:
        return None
    value = value.strip().lower()
    short = re.fullmatch(r"#([0-9a-f]{3})", value)
    if short:
        value = "#" + "".join(ch*2 for ch in short.group(1))
    full = re.fullmatch(r"#([0-9a-f]{6})", value)
    if full:
        raw = full.group(1)
        return tuple(int(raw[i:i+2], 16) for i in (0,2,4))
    rgb = re.fullmatch(r"rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)", value)
    if rgb:
        return tuple(int(rgb.group(i)) for i in (1,2,3))
    named = {"navy": (0,0,128), "blue": (0,0,255), "black": (0,0,0),
             "white": (255,255,255), "red": (255,0,0), "green": (0,128,0),
             "gray": (128,128,128), "grey": (128,128,128)}
    return named.get(value)


def _declarations(style):
    result = {}
    for item in (style or "").split(";"):
        if ":" in item:
            key, value = item.split(":", 1)
            result[key.strip().lower()] = re.sub(r"\s*!important\s*$", "", value.strip(), flags=re.I)
    return result


class _HTMLStyleParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.inline = []
        self.rules = []
        self.text_count = 0
        self.text_parts = []
        self.table_count = 0
        self.title_count = 0
        self.paragraph_count = 0
        self.heading_count = 0
        self.list_count = 0
        self.table_cell_count = 0
        self.text_length = 0
        self.heading_levels = Counter()
        self.section_count = 0
        self.image_count = 0
        self.table_rows = 0
        self.table_columns = 0
        self.current_row_cells = 0
        self.table_shapes = []
        self.block_sequence = []
        self.in_style = False
        self.style_buffer = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "style":
            self.in_style = True
        if tag == "table":
            self.table_count += 1
            self.table_rows = 0
            self.table_columns = 0
            self.block_sequence.append("T")
        if tag == "tr" and self.table_count:
            self.table_rows += 1
            self.current_row_cells = 0
        if tag in ("td", "th"):
            self.table_cell_count += 1
            if self.table_count:
                self.current_row_cells += 1
        if tag == "p":
            self.paragraph_count += 1
            self.block_sequence.append("P")
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self.heading_count += 1
            self.heading_levels[tag] += 1
            self.block_sequence.append("H")
        if tag in ("h1", "title"):
            self.title_count += 1
        if tag == "section":
            self.section_count += 1
        if tag == "img":
            self.image_count += 1
        if tag in ("li",):
            self.list_count += 1
            self.block_sequence.append("L")
        if tag not in ("style", "script", "meta", "link"):
            self.inline.append((
                tag, attrs.get("class", ""), attrs.get("id", ""),
                _declarations(attrs.get("style", "")),
            ))

    def handle_endtag(self, tag):
        if tag == "tr" and self.table_count:
            self.table_columns = max(self.table_columns, self.current_row_cells)
        if tag == "table" and self.table_count:
            self.table_shapes.append(f"{self.table_rows}x{self.table_columns}")
        if tag == "style":
            self.in_style = False
            css = "".join(self.style_buffer)
            self.rules.extend(_parse_css_rules(css))
            self.style_buffer = []

    def handle_data(self, data):
        if self.in_style:
            self.style_buffer.append(data)
        elif data.strip():
            self.text_count += len(data.strip())
            self.text_length += len(data.strip())
            self.text_parts.append(data.strip())


def _split_css_selectors(value):
    parts, current, depth = [], [], 0
    for char in value:
        if char == "(":
            depth += 1
        elif char == ")":
            depth = max(0, depth - 1)
        if char == "," and depth == 0:
            item = "".join(current).strip()
            if item:
                parts.append(item)
            current = []
        else:
            current.append(char)
    item = "".join(current).strip()
    if item:
        parts.append(item)
    return parts


def _parse_css_rules(css):
    """Parse ordinary CSS rules and nested media/supports blocks."""
    rules = []
    css = re.sub(r"/\*.*?\*/", "", css or "", flags=re.S)
    i, start = 0, 0
    while i < len(css):
        if css[i] != "{":
            i += 1
            continue
        selector_text = css[start:i].strip()
        depth, j = 1, i + 1
        while j < len(css) and depth:
            if css[j] == "{":
                depth += 1
            elif css[j] == "}":
                depth -= 1
            j += 1
        if depth:
            break
        body = css[i + 1:j - 1]
        if selector_text.lower().startswith(("@media", "@supports", "@layer")):
            rules.extend(_parse_css_rules(body))
        elif not selector_text.startswith("@"):
            declarations = _declarations(body)
            for selector in _split_css_selectors(selector_text):
                rules.append((selector.strip().lower(), declarations))
        i, start = j, j
    return rules


def _selector_matches(selector, tag, classes, element_id):
    """Match a conservative subset of CSS selectors to an HTML element."""
    selector = re.sub(r"\s*([>+~])\s*", " ", selector.strip())
    compound = selector.split()[-1] if selector else ""
    compound = re.sub(r":{1,2}[\w-]+(?:\([^)]*\))?", "", compound)
    compound = re.sub(r"\[[^]]*\]", "", compound)
    if not compound or compound == "*":
        return True
    tag_match = re.match(r"^[a-zA-Z][\w-]*", compound)
    if tag_match and tag_match.group(0).lower() != tag.lower():
        return False
    if any(ident != element_id for ident in re.findall(r"#([\w-]+)", compound)):
        return False
    if any(cls not in classes for cls in re.findall(r"\.([\w-]+)", compound)):
        return False
    return True


def _effective_element_styles(elements, rules):
    """Apply matching stylesheet rules and then inline style overrides."""
    resolved = []
    for tag, class_text, element_id, inline in elements:
        classes = set((class_text or "").split())
        merged = {}
        for selector, declarations in rules:
            if _selector_matches(selector, tag, classes, element_id):
                merged.update(declarations)
        merged.update(inline or {})
        if merged:
            resolved.append((tag, class_text, merged))
    return resolved


def _html_sample(path):
    path = Path(path)
    raw = path.read_text(encoding="utf-8-sig", errors="replace")
    if len(raw) > 20 * 1024 * 1024:
        raise ValueError("حجم ملف HTML يتجاوز الحد الآمن البالغ 20 ميجابايت.")
    parser = _HTMLStyleParser()
    parser.feed(raw)
    parser.close()
    css_parts = []
    for href in re.findall(r"""<link\b[^>]*href\s*=\s*["']([^"']+)["'][^>]*>""", raw, re.I):
        if re.match(r"^[a-z]+://", href, re.I) or href.startswith("//"):
            continue
        css_path = (path.parent / href.split("?", 1)[0].split("#", 1)[0]).resolve()
        try:
            if css_path.is_file() and path.parent.resolve() in css_path.parents:
                css_parts.append(css_path.read_text(encoding="utf-8-sig", errors="replace"))
        except OSError:
            pass
    rules = parser.rules + [rule for css in css_parts for rule in _parse_css_rules(css)]
    resolved_elements = _effective_element_styles(parser.inline, rules)
    declarations = [d for _, _, d in resolved_elements]
    if not declarations:
        raise ValueError("لم يتم العثور على تنسيقات CSS داخلية أو مضمنة أو في ملف CSS محلي مرتبط.")
    sizes, heading_sizes, title_sizes, table_sizes = [], [], [], []
    fonts, accent_colors, table_fills = [], [], []
    margins, after, line_heights = [], [], []
    body_colors, title_colors, heading_colors, borders = [], [], [], []
    alignments, title_alignments, heading_alignments = [], [], []
    for tag, classes, inline in resolved_elements:
        role = "title" if tag in ("h1", "title") else "heading" if tag in ("h2","h3","h4") else "body"
        size = _css_size(inline.get("font-size"))
        if size:
            (title_sizes if role == "title" else heading_sizes if role == "heading" else sizes).append(size)
        if inline.get("font-family"):
            fonts.append(inline["font-family"].split(",")[0].strip(" '\""))
        color = _color(inline.get("color"))
        if color and role in ("title", "heading"):
            accent_colors.append(color)
        if color and role == "title":
            title_colors.append(color)
        elif color and role == "heading":
            heading_colors.append(color)
        elif color and role == "body":
            body_colors.append(color)
        align = inline.get("text-align", "").lower()
        if align in ("right", "left", "center", "justify"):
            (title_alignments if role == "title" else heading_alignments if role == "heading" else alignments).append(align)
        border_color = _color(inline.get("border-color"))
        if border_color:
            borders.append("%02X%02X%02X" % border_color)
        bg = _color(inline.get("background-color") or inline.get("background"))
        if tag in ("table","th","td","thead","tr") and bg:
            table_fills.append("%02X%02X%02X" % bg)
        if inline.get("margin-bottom"):
            val = _css_size(inline["margin-bottom"])
            if val is not None:
                after.append(val)
        if inline.get("line-height"):
            val = _line_height(inline["line-height"], size or 12)
            if val:
                line_heights.append(val)
    for selector, d in rules:
        size = _css_size(d.get("font-size"))
        if size:
            if re.search(r"(^|[\s>])h1\b|\.title\b|#title\b", selector):
                title_sizes.append(size)
            elif re.search(r"(^|[\s>])h[2-6]\b|\.heading\b", selector):
                heading_sizes.append(size)
            elif selector in ("body", "p", ".content", ".document"):
                sizes.append(size)
            if "table" in selector or "td" in selector or "th" in selector:
                table_sizes.append(size)
        if d.get("font-family"):
            fonts.append(d["font-family"].split(",")[0].strip(" '\""))
        color = _color(d.get("color"))
        if color and re.search(r"h[1-6]|\.title|\.heading", selector):
            accent_colors.append(color)
            if re.search(r"h1|\.title|#title", selector):
                title_colors.append(color)
            else:
                heading_colors.append(color)
        elif color and re.search(r"(^|[ ,>])body\b|p\b|\.content", selector):
            body_colors.append(color)
        align = d.get("text-align", "").lower()
        if align in ("right", "left", "center", "justify"):
            if re.search(r"h1|\.title|#title", selector):
                title_alignments.append(align)
            elif re.search(r"h[2-6]|\.heading", selector):
                heading_alignments.append(align)
            else:
                alignments.append(align)
        border_color = _color(d.get("border-color"))
        if border_color:
            borders.append("%02X%02X%02X" % border_color)
        bg = _color(d.get("background-color") or d.get("background"))
        if bg and re.search(r"table|thead|th|\.table-header", selector):
            table_fills.append("%02X%02X%02X" % bg)
        for key in ("margin-bottom", "padding-bottom"):
            val = _css_size(d.get(key))
            if val is not None and re.search(r"p\b|\.paragraph|body", selector):
                after.append(val)
        if d.get("line-height"):
            val = _line_height(d["line-height"], _css_size(d.get("font-size")) or 12)
            if val:
                line_heights.append(val)
        for key in ("margin", "padding"):
            match = re.search(r"(-?\d+(?:\.\d+)?)\s*(cm|mm|in|px|pt)", d.get(key, ""), re.I)
            if match:
                cm = float(match.group(1)) * {"cm":1,"mm":.1,"in":2.54,"px":.02646,"pt":.03528}[match.group(2).lower()]
                margins.append(cm)
    body_sizes = sizes or [12]
    return {
        "source": path.name, "source_type": "HTML", "document_type": "HTML",
        "css_rules_applied": len(rules), "styled_elements_detected": len(resolved_elements),
        "training_text": "\\n".join(parser.text_parts)[:12000],
        "font_size": _median(body_sizes, 12),
        "title_size": _median(title_sizes, max(body_sizes)+6),
        "heading_size": _median(heading_sizes, max(body_sizes)+2),
        "font_name": _mode(fonts, "Arial"),
        "accent": list(_mode(accent_colors, (31,78,121))),
        "table_fill": _mode(table_fills, "DCEAF5"),
        "space_after": _median(after, 6),
        "line_spacing": _median(line_heights, 1.15),
        "margin": _median(margins, 2.0),
        "table_font_size": _median(table_sizes, 10),
        "body_color": list(_mode(body_colors, (38, 50, 56))),
        "title_color": list(_mode(title_colors, _mode(accent_colors, (31,78,121)))),
        "heading_color": list(_mode(heading_colors, _mode(accent_colors, (31,78,121)))),
        "table_border": _mode(borders, "C6D2DC"),
        "title_align": _mode(title_alignments, "center"),
        "heading_align": _mode(heading_alignments, "right"),
        "paragraph_align": _mode(alignments, "right"),
        "paragraph_count": parser.paragraph_count,
        "table_count": parser.table_count,
        "structure": {
            "paragraph_count": parser.paragraph_count,
            "table_count": parser.table_count,
            "list_count": parser.list_count,
            "heading_count": parser.heading_count,
            "average_paragraph_length": round(parser.text_length / max(1, parser.paragraph_count), 2),
            "text_length": parser.text_length,
            "table_cell_count": parser.table_cell_count,
            "table_column_count": sum(int(shape.split("x")[1]) for shape in parser.table_shapes),
            "max_table_columns": max((int(shape.split("x")[1]) for shape in parser.table_shapes), default=0),
            "section_count": parser.section_count,
            "image_count": parser.image_count,
            "header_text_length": 0,
            "footer_text_length": 0,
            "page_break_count": len(re.findall(r"page-break-(?:before|after)\\s*:\\s*always", raw, re.I)),
            "page_width_cm": 0,
            "page_height_cm": 0,
            "block_sequence": parser.block_sequence[:120],
            "table_shapes": parser.table_shapes[:40],
        }
    }


def extract_style_sample(path):
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix == ".docx":
        return _docx_sample(path)
    if suffix in (".html", ".htm"):
        return _html_sample(path)
    raise ValueError("الصيغ المدعومة للتدريب: DOCX وHTML وHTM")


def load_style_library(library_path=None):
    path = Path(library_path) if library_path else default_library_path()
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _build_training_report(samples, errors, total_files):
    """Create an explainable audit of what the offline trainer actually learned."""
    feature_groups = {
        "typography": ("font_name", "font_size", "title_size", "heading_size"),
        "colors": ("accent", "body_color", "title_color", "heading_color"),
        "spacing": ("space_after", "line_spacing", "margin"),
        "tables": ("table_fill", "table_border", "table_font_size"),
        "structure": ("structure",),
    }
    coverage = {}
    for group, fields in feature_groups.items():
        covered = sum(1 for sample in samples if any(
            sample.get(field) not in (None, "", [], {}) for field in fields
        ))
        coverage[group] = {"samples": covered, "ratio": round(covered / max(1, len(samples)), 3)}
    diagnostics = []
    for sample in samples:
        structure = sample.get("structure", {})
        diagnostics.append({
            "source": sample.get("source", ""),
            "source_type": sample.get("source_type", "unknown"),
            "document_type": sample.get("document_type", "مستند عام"),
            "paragraph_count": int(structure.get("paragraph_count", sample.get("paragraph_count", 0)) or 0),
            "table_count": int(structure.get("table_count", sample.get("table_count", 0)) or 0),
            "heading_count": int(structure.get("heading_count", 0) or 0),
            "image_count": int(structure.get("image_count", 0) or 0),
            "text_length": int(structure.get("text_length", 0) or 0),
            "css_rules_applied": int(sample.get("css_rules_applied", 0) or 0),
            "styled_elements_detected": int(sample.get("styled_elements_detected", 0) or 0),
        })
    source_types = dict(Counter(item.get("source_type", "unknown") for item in samples))
    return {
        "version": 1, "files_total": int(total_files),
        "files_accepted": len(samples), "files_rejected": len(errors),
        "source_types": source_types, "mixed_sources": len(source_types) > 1,
        "feature_coverage": coverage, "samples": diagnostics,
        "rejected_files": list(errors),
        "notes": [
            "التقرير يوضح الخصائص التي استخرجها المحلل، ولا يعني تطابقًا بصريًا كاملًا.",
            "قد لا تظهر خصائص الصور والترويسات والخطوط الخارجية في ملف Word الناتج.",
        ],
    }


def train_style_profile(paths, name, library_path=None, document_type=None, progress_callback=None):
    paths = [Path(p) for p in paths]
    if not paths:
        raise ValueError("اختر نموذج Word أو HTML واحدًا على الأقل.")
    name = str(name).strip()
    if not name:
        raise ValueError("اكتب اسمًا للأسلوب التدريبي.")
    samples, errors = [], []
    for index, path in enumerate(paths, start=1):
        try:
            samples.append(extract_style_sample(path))
        except Exception as exc:
            errors.append(f"{path.name}: {exc}")
        if progress_callback is not None:
            progress_callback(index, len(paths), path.name, len(samples), len(errors))
    if not samples:
        raise ValueError("لم يتم تحليل أي نموذج صالح.\n" + "\n".join(errors))
    if document_type:
        for sample in samples:
            sample["document_type"] = str(document_type)
    else:
        from semantic_learning import infer_document_type
        for sample in samples:
            sample["document_type"] = infer_document_type(sample.get("training_text", ""), sample.get("source", ""))

    # Continue learning an existing named profile instead of replacing its history.
    library_path_obj = Path(library_path) if library_path else default_library_path()
    existing_library = load_style_library(library_path_obj)
    previous = existing_library.get(name, {})
    previous_samples = previous.get("samples", []) if isinstance(previous, dict) else []
    samples = list(previous_samples) + samples

    # Keep every visual example for style statistics, but bound retained text
    # examples per category so very large HTML libraries remain practical on 4GB RAM.
    from collections import defaultdict
    text_indices = defaultdict(list)
    for index, sample in enumerate(samples):
        if sample.get("training_text", "").strip():
            text_indices[sample.get("document_type", "مستند عام")].append(index)
    semantic_limit = 64
    retained_text_indices = {
        index for indices in text_indices.values()
        for index in indices[-semantic_limit:]
    }
    for index, sample in enumerate(samples):
        if index not in retained_text_indices:
            sample["training_text"] = ""
    semantic_text_sample_count = len(retained_text_indices)

    profile = {
        "label": name,
        "font_size": _median([s["font_size"] for s in samples], 11),
        "title_size": _median([s["title_size"] for s in samples], 18),
        "heading_size": _median([s["heading_size"] for s in samples], 14),
        "space_after": _median([s["space_after"] for s in samples], 6),
        "line_spacing": _median([s["line_spacing"] for s in samples], 1.15),
        "margin": _median([s["margin"] for s in samples], 2.0),
        "accent": list(_mode([tuple(s["accent"]) for s in samples], (31,78,121))),
        "table_fill": _mode([s["table_fill"] for s in samples], "DCEAF5"),
        "font_name": _mode([s["font_name"] for s in samples], "Arial"),
        "table_font_size": _median([s["table_font_size"] for s in samples], 10),
        "body_color": list(_mode([tuple(s.get("body_color", (38,50,56))) for s in samples], (38,50,56))),
        "title_color": list(_mode([tuple(s.get("title_color", s.get("accent", (31,78,121)))) for s in samples], (31,78,121))),
        "heading_color": list(_mode([tuple(s.get("heading_color", s.get("accent", (31,78,121)))) for s in samples], (31,78,121))),
        "table_border": _mode([s.get("table_border", "C6D2DC") for s in samples], "C6D2DC"),
        "title_align": _mode([s.get("title_align", "center") for s in samples], "center"),
        "heading_align": _mode([s.get("heading_align", "right") for s in samples], "right"),
        "paragraph_align": _mode([s.get("paragraph_align", "right") for s in samples], "right"),
        "sample_count": len(samples),
        "source_types": dict(Counter(s["source_type"] for s in samples)),
        "document_types": dict(Counter(s["document_type"] for s in samples)),
        "sources": [s["source"] for s in samples],
        "samples": samples,
        "semantic_text_samples_retained": semantic_text_sample_count,
        "semantic_text_samples_per_category_limit": semantic_limit,
        "training_method": "statistical_style_imitation",
        "training_report": _build_training_report(samples, errors, len(paths))
    }

    if progress_callback is not None:
        progress_callback(len(paths), len(paths), "جارٍ تدريب الشبكات العصبية وحفظ المكتبة", len(samples), len(errors))

    # Train a compact deep denoising autoencoder on a bounded, representative subset.
    from neural_style import train_neural_style
    neural_samples = samples
    if len(neural_samples) > 160:
        step = (len(neural_samples) - 1) / 159
        neural_samples = [neural_samples[round(i * step)] for i in range(160)]
    neural = train_neural_style(neural_samples, epochs=25)
    profile["neural_training"] = {
        key: neural.get(key) for key in ("available", "algorithm", "sample_count", "epochs", "loss", "reason")
        if key in neural
    }
    profile["neural_model"] = neural.get("model")
    profile["neural_profile"] = neural.get("neural_profile")

    # Train semantic model only from explicitly/heuristically labeled text examples.
    from semantic_learning import train_classifier
    semantic = train_classifier(samples, epochs=20)
    profile["semantic_training"] = {
        key: semantic.get(key) for key in ("available", "algorithm", "features", "hidden", "labels", "feature_version", "epochs", "sample_count", "validation_count", "validation_accuracy", "confusion_matrix", "per_class_metrics", "loss", "reason")
        if key in semantic
    }
    profile["semantic_model"] = semantic.get("model")

    # Keep separate visual prototypes for each labeled document category.
    document_profiles = {}
    for kind in sorted(set(s.get("document_type", "مستند عام") for s in samples)):
        rows = [s for s in samples if s.get("document_type") == kind]
        if not rows:
            continue
        document_profiles[kind] = {
            "font_size": _median([s["font_size"] for s in rows], 11),
            "title_size": _median([s["title_size"] for s in rows], 18),
            "heading_size": _median([s["heading_size"] for s in rows], 14),
            "space_after": _median([s["space_after"] for s in rows], 6),
            "line_spacing": _median([s["line_spacing"] for s in rows], 1.15),
            "margin": _median([s["margin"] for s in rows], 2.0),
            "accent": list(_mode([tuple(s["accent"]) for s in rows], (31,78,121))),
            "table_fill": _mode([s["table_fill"] for s in rows], "DCEAF5"),
            "font_name": _mode([s["font_name"] for s in rows], "Arial"),
            "table_font_size": _median([s["table_font_size"] for s in rows], 10),
            "body_color": list(_mode([tuple(s.get("body_color", (38,50,56))) for s in rows], (38,50,56))),
            "title_color": list(_mode([tuple(s.get("title_color", s.get("accent", (31,78,121)))) for s in rows], (31,78,121))),
            "heading_color": list(_mode([tuple(s.get("heading_color", s.get("accent", (31,78,121)))) for s in rows], (31,78,121))),
            "table_border": _mode([s.get("table_border", "C6D2DC") for s in rows], "C6D2DC"),
            "title_align": _mode([s.get("title_align", "center") for s in rows], "center"),
            "heading_align": _mode([s.get("heading_align", "right") for s in rows], "right"),
            "paragraph_align": _mode([s.get("paragraph_align", "right") for s in rows], "right"),
            "sample_count": len(rows),
        }
    profile["document_profiles"] = document_profiles
    if neural.get("available"):
        profile["training_method"] = "deep_denoising_autoencoder_plus_statistical_features"

    path = library_path_obj
    path.parent.mkdir(parents=True, exist_ok=True)
    library = load_style_library(path)
    library[name] = profile
    path.write_text(json.dumps(library, ensure_ascii=False, indent=2), encoding="utf-8")
    return profile


def _document_structure(document):
    paragraphs = [p for p in document.paragraphs if (p.text or "").strip()]
    tables = list(document.tables)
    table_cells = sum(len(row.cells) for table in tables for row in table.rows)
    list_count = sum(1 for p in paragraphs if p.style and "list" in (p.style.name or "").lower())
    heading_count = sum(1 for p in paragraphs if p.style and "heading" in (p.style.name or "").lower())
    text_length = sum(len(p.text) for p in paragraphs) + sum(
        len(cell.text) for table in tables for row in table.rows for cell in row.cells
    )
    table_shapes = [f"{len(table.rows)}x{max((len(row.cells) for row in table.rows), default=0)}" for table in tables]
    block_sequence = _docx_block_sequence(document)
    sections = list(document.sections)
    section = sections[0] if sections else None
    header_text = sum(len(p.text) for sec in sections for p in sec.header.paragraphs)
    footer_text = sum(len(p.text) for sec in sections for p in sec.footer.paragraphs)
    image_count = len(document.element.xpath(".//a:blip"))
    page_break_count = sum(1 for p in document.paragraphs for run in p.runs
                           if run._element.xpath(".//w:br[@w:type='page']"))
    return {
        "paragraph_count": len(paragraphs), "table_count": len(tables),
        "list_count": list_count, "heading_count": heading_count,
        "average_paragraph_length": round(sum(len(p.text) for p in paragraphs) / max(1, len(paragraphs)), 2),
        "text_length": text_length, "table_cell_count": table_cells,
        "table_column_count": sum(max((len(row.cells) for row in table.rows), default=0) for table in tables),
        "max_table_columns": max((max((len(row.cells) for row in table.rows), default=0) for table in tables), default=0),
        "section_count": len(sections), "image_count": image_count,
        "header_text_length": header_text, "footer_text_length": footer_text,
        "page_break_count": page_break_count,
        "page_width_cm": round(section.page_width.cm, 2) if section and section.page_width else 0,
        "page_height_cm": round(section.page_height.cm, 2) if section and section.page_height else 0,
        "block_sequence": block_sequence[:120], "table_shapes": table_shapes[:40],
    }


def _sequence_distance(left, right):
    left, right = list(left or [])[:120], list(right or [])[:120]
    if not left and not right:
        return 0.0
    if not left or not right:
        return 1.0
    previous = list(range(len(right) + 1))
    for i, a in enumerate(left, 1):
        current = [i]
        for j, b in enumerate(right, 1):
            current.append(min(current[-1] + 1, previous[j] + 1,
                               previous[j - 1] + (a != b)))
        previous = current
    return previous[-1] / max(len(left), len(right), 1)


def _structure_distance(left, right):
    weights = {
        "paragraph_count": 1.0, "table_count": 1.8, "list_count": 1.0,
        "heading_count": 1.1, "average_paragraph_length": 0.7,
        "text_length": 0.5, "table_cell_count": 1.2,
        "table_column_count": 1.1, "max_table_columns": 0.8,
        "section_count": 0.7, "image_count": 0.8,
        "header_text_length": 0.4, "footer_text_length": 0.4,
        "page_break_count": 0.5, "page_width_cm": 0.3, "page_height_cm": 0.3,
    }
    total = sum(weights.values()) + 1.5
    distance = 0.0
    for key, weight in weights.items():
        a, b = max(0.0, float(left.get(key, 0))), max(0.0, float(right.get(key, 0)))
        ratio = abs(a - b) / max(1.0, a, b)
        distance += weight * ratio
    distance += 1.5 * _sequence_distance(left.get("block_sequence"), right.get("block_sequence"))
    left_shapes, right_shapes = left.get("table_shapes", []), right.get("table_shapes", [])
    if left_shapes or right_shapes:
        shape_distance = _sequence_distance(left_shapes, right_shapes)
        distance += 0.8 * shape_distance
        total += 0.8
    return distance / total


def get_learned_profile(name, library_path=None, document_type=None, document=None):
    library = load_style_library(library_path)
    if name not in library:
        raise ValueError(f"لم يتم العثور على الأسلوب المدرّب: {name}")
    item = dict(library[name])
    selected_sample = None
    structure_match_score = None
    if document_type and document_type in item.get("document_profiles", {}):
        item.update(item["document_profiles"][document_type])
    if document is not None:
        target = _document_structure(document)
        candidates = [
            sample for sample in item.get("samples", [])
            if isinstance(sample, dict)
            and sample.get("structure")
            and (not document_type or sample.get("document_type") == document_type)
        ]
        if candidates:
            ranked = sorted(
                ((_structure_distance(target, sample["structure"]), sample) for sample in candidates),
                key=lambda pair: pair[0]
            )
            distance, best_sample = ranked[0]
            structure_match_score = round(max(0.0, min(1.0, 1.0 - distance)), 3)
            # Reject weak matches: a wrong template is worse than the category average.
            minimum_match_score = 0.55
            if structure_match_score >= minimum_match_score:
                selected_sample = best_sample
                for key in (
                    "font_size", "title_size", "heading_size", "space_after", "line_spacing",
                    "margin", "accent", "table_fill", "font_name", "table_font_size",
                    "body_color", "title_color", "heading_color", "table_border",
                    "title_align", "heading_align", "paragraph_align"
                ):
                    if key in selected_sample:
                        item[key] = selected_sample[key]
        # Keep the library name stable; the predicted category is reported separately.
    neural = (item.get("neural_profile")
              if not document_type and item.get("neural_training", {}).get("available")
              else None)
    def learned(key, default, weight=0.35):
        base = item.get(key, default)
        candidate = neural.get(key) if neural else None
        if candidate is None:
            return base
        if isinstance(base, (int, float)) and isinstance(candidate, (int, float)):
            return round((1.0 - weight) * base + weight * candidate, 2)
        if isinstance(base, list) and isinstance(candidate, list) and len(base) == len(candidate):
            return [int(round((1.0 - weight) * a + weight * b)) for a, b in zip(base, candidate)]
        return candidate if weight >= 0.5 else base

    return {
        "label": item.get("label", name),
        "font_size": learned("font_size", 11),
        "title_size": learned("title_size", 18),
        "heading_size": learned("heading_size", 14),
        "space_after": learned("space_after", 6),
        "line_spacing": learned("line_spacing", 1.15),
        "margin": learned("margin", 2.0),
        "accent": tuple(learned("accent", [31,78,121])),
        "table_fill": learned("table_fill", "DCEAF5", 0.35),
        "font_name": item.get("font_name", "Arial"),
        "table_font_size": learned("table_font_size", 10),
        "body_color": tuple(learned("body_color", [38,50,56])),
        "title_color": tuple(learned("title_color", item.get("accent", [31,78,121]))),
        "heading_color": tuple(learned("heading_color", item.get("accent", [31,78,121]))),
        "table_border": learned("table_border", "C6D2DC", 0.35),
        "title_align": learned("title_align", "center", 0.5),
        "heading_align": learned("heading_align", "right", 0.5),
        "paragraph_align": learned("paragraph_align", "right", 0.5),
        "neural_training": item.get("neural_training", {"available": False}),
        "semantic_training": item.get("semantic_training", {"available": False}),
        "semantic_model": item.get("semantic_model"),
        "structure_match_score": structure_match_score,
        "matched_example": selected_sample.get("source") if selected_sample else None,
        "structure_match_accepted": selected_sample is not None
    }