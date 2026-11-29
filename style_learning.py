"""Offline example-based learning of reusable DOCX formatting styles."""
from __future__ import annotations
import json, statistics
from collections import Counter
from pathlib import Path
from docx import Document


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
        return tuple(int(value[i:i+2], 16) for i in (0, 2, 4)) if value else None
    except Exception:
        return None


def extract_style_sample(path):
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
    return {
        "source": path.name, "document_type": _document_type(doc),
        "font_size": _median(body, 11),
        "title_size": _median(sizes["title"], max(body)+6),
        "heading_size": _median(sizes["heading"], max(body)+2),
        "font_name": _mode(fonts, "Arial"),
        "accent": list(_mode(colors, (31,78,121))),
        "table_fill": _mode(fills, "DCEAF5"),
        "space_after": _median(after, 6),
        "line_spacing": _median(spacing, 1.15),
        "margin": _median(margins, 2.0),
        "table_font_size": _median(table_sizes, 10),
        "paragraph_count": len(paragraphs), "table_count": len(doc.tables)
    }


def load_style_library(library_path=None):
    path = Path(library_path) if library_path else default_library_path()
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def train_style_profile(paths, name, library_path=None):
    paths = [Path(p) for p in paths]
    if not paths:
        raise ValueError("اختر نموذج Word واحدًا على الأقل.")
    name = str(name).strip()
    if not name:
        raise ValueError("اكتب اسمًا للأسلوب التدريبي.")
    samples, errors = [], []
    for path in paths:
        try:
            if path.suffix.lower() != ".docx":
                raise ValueError("الملف ليس DOCX")
            samples.append(extract_style_sample(path))
        except Exception as exc:
            errors.append(f"{path.name}: {exc}")
    if not samples:
        raise ValueError("لم يتم تحليل أي نموذج صالح.\n" + "\n".join(errors))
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
        "sample_count": len(samples),
        "document_types": dict(Counter(s["document_type"] for s in samples)),
        "sources": [s["source"] for s in samples],
        "samples": samples,
        "training_method": "statistical_style_imitation"
    }
    path = Path(library_path) if library_path else default_library_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    library = load_style_library(path)
    library[name] = profile
    path.write_text(json.dumps(library, ensure_ascii=False, indent=2), encoding="utf-8")
    return profile


def get_learned_profile(name, library_path=None):
    library = load_style_library(library_path)
    if name not in library:
        raise ValueError(f"لم يتم العثور على الأسلوب المدرّب: {name}")
    item = library[name]
    return {
        "label": item.get("label", name),
        "font_size": item.get("font_size", 11),
        "title_size": item.get("title_size", 18),
        "heading_size": item.get("heading_size", 14),
        "space_after": item.get("space_after", 6),
        "line_spacing": item.get("line_spacing", 1.15),
        "margin": item.get("margin", 2.0),
        "accent": tuple(item.get("accent", (31,78,121))),
        "table_fill": item.get("table_fill", "DCEAF5"),
        "font_name": item.get("font_name", "Arial"),
        "table_font_size": item.get("table_font_size", 10)
    }
