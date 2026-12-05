"""Conservative, content-preserving repairs for formatted DOCX files."""
from __future__ import annotations

from docx.shared import Cm, Pt
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.text import WD_ALIGN_PARAGRAPH


def _is_rtl(paragraph):
    ppr = paragraph._p.pPr
    return ppr is not None and ppr.find(qn("w:bidi")) is not None


def _set_rtl(paragraph):
    ppr = paragraph._p.get_or_add_pPr()
    bidi = ppr.find(qn("w:bidi"))
    if bidi is None:
        bidi = OxmlElement("w:bidi")
        ppr.append(bidi)
    bidi.set(qn("w:val"), "1")
    paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT


def _set_run_size(run, size):
    run.font.size = Pt(size)


def _has_fill(cell):
    tcpr = cell._tc.tcPr
    return tcpr is not None and tcpr.find(qn("w:shd")) is not None


def _shade(cell, fill):
    tcpr = cell._tc.get_or_add_tcPr()
    shd = tcpr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        tcpr.append(shd)
    shd.set(qn("w:fill"), str(fill))


def repair_formatting_safely(document, profile, rtl=True):
    """Repair only measurable presentation defects; never alter text or structure.

    The function is intentionally conservative: it does not invent headings,
    change paragraph order, split/merge blocks, or rewrite any run text.
    """
    actions = []
    title_size = float(profile.get("title_size", 18))
    body_size = float(profile.get("font_size", 11))
    margin = float(profile.get("margin", 2.0))
    fill = profile.get("table_fill", "DCEAF5")

    nonempty = [p for p in document.paragraphs if (p.text or "").strip()]
    if nonempty:
        # Match the formatter's established convention: first short paragraph is
        # treated as the title. Do not create or replace a title.
        title = nonempty[0]
        if (len(title.text.strip()) <= 60 and len(title.text.strip().split()) <= 8
                and not title.text.strip().endswith((".", "؟", "!", "؛", "،"))):
            title_runs = [r for r in title.runs if r.text.strip()]
            measurable = [r.font.size.pt for r in title_runs if r.font.size is not None]
            if title_runs and (not measurable or max(measurable) < title_size * 0.85):
                for run in title_runs:
                    _set_run_size(run, title_size)
                    run.bold = True
                title.paragraph_format.keep_with_next = True
                actions.append("ضبط حجم وتمييز العنوان الموجود")

        # Repair only ordinary body paragraphs. Built-in heading styles and
        # recognizable heading text are deliberately left untouched.
        for paragraph in nonempty[1:]:
            style_name = (getattr(paragraph.style, "name", "") or "").lower()
            if "heading" in style_name or len(paragraph.text.strip()) <= 100 and paragraph.text.strip().rstrip(":：").startswith(
                ("مقدمة", "تمهيد", "الخاتمة", "النتائج", "التوصيات", "المرفقات", "الفصل", "القسم", "الباب", "المادة")
            ):
                continue
            runs = [r for r in paragraph.runs if r.text.strip()]
            sizes = [r.font.size.pt for r in runs if r.font.size is not None]
            if runs and (not sizes or any(abs(s - body_size) > max(1.0, body_size * 0.15) for s in sizes)):
                for run in runs:
                    _set_run_size(run, body_size)
                actions.append("توحيد حجم خط فقرات المتن")

        if rtl:
            changed = False
            for paragraph in nonempty:
                if not _is_rtl(paragraph):
                    _set_rtl(paragraph)
                    changed = True
            if changed:
                actions.append("تصحيح اتجاه الفقرات إلى اليمين لليسار")

    margin_changed = False
    for section in document.sections:
        for attr in ("top_margin", "bottom_margin", "left_margin", "right_margin"):
            current = getattr(section, attr)
            if current is None or abs(current.cm - margin) > 0.15:
                setattr(section, attr, Cm(margin))
                margin_changed = True
    if margin_changed:
        actions.append("مطابقة هوامش الصفحات مع القالب")

    # A first row is styled only when it looks like a genuine header:
    # at least two distinct, non-empty cells and every cell has text.
    for table in document.tables:
        if not table.rows:
            continue
        row = table.rows[0]
        values = [cell.text.strip() for cell in row.cells]
        if len(values) >= 2 and all(values) and len(set(values)) == len(values):
            if not all(_has_fill(cell) for cell in row.cells):
                for cell in row.cells:
                    _shade(cell, fill)
                actions.append("تمييز صف عناوين جدول واضح")

    return {
        "enabled": True,
        "changed": bool(actions),
        "actions": actions,
        "content_policy": "لا تغيير للنصوص أو الأرقام أو الأسماء أو ترتيب العناصر",
        "repair_passes": 1,
    }


def _set_run_color(run, hex_color):
    from docx.shared import RGBColor
    value = str(hex_color or "1F4E78").lstrip("#")
    if len(value) == 6:
        run.font.color.rgb = RGBColor.from_string(value.upper())


def format_document_intelligently(document, profile=None, rtl=True, apply=True):
    """Use document-intelligence roles to style an existing DOCX without rewriting it.

    Only presentation properties are changed. No paragraph/table is inserted,
    removed, split, merged, reordered, or rewritten. Ambiguous roles stay body text.
    """
    from document_intelligence import analyze_document

    before_paragraphs = [p.text for p in document.paragraphs]
    before_tables = [[[cell.text for cell in row.cells] for row in table.rows]
                     for table in document.tables]
    analysis = analyze_document(document)
    selected_profile = dict(profile or {})
    detected = analysis.get("document_type", "مستند عام")
    template = analysis.get("recommended_template", "official")
    palette = {
        "official": ("1F4E78", 18, 14),
        "data": ("4472C4", 17, 12),
        "minutes": ("404040", 17, 13),
        "report": ("243B53", 19, 13),
    }
    default_accent, default_title, default_heading = palette.get(template, palette["official"])
    accent = selected_profile.get("accent", default_accent)
    title_size = float(selected_profile.get("title_size", default_title))
    heading_size = float(selected_profile.get("heading_size", default_heading))
    body_size = float(selected_profile.get("body_size", 12))
    actions = []

    if apply:
        # Keep the conservative baseline repairs for margins, RTL and clear table headers.
        base = repair_formatting_safely(document, {
            "title_size": title_size, "font_size": body_size,
            "margin": selected_profile.get("margin", 2.0),
            "table_fill": selected_profile.get("table_fill", "DCEAF5"),
        }, rtl=rtl)
        actions.extend(base.get("actions", []))

        roles = analysis.get("paragraph_analysis", [])
        for index, paragraph in enumerate(document.paragraphs):
            if index >= len(roles):
                continue
            role = roles[index].get("role", "paragraph")
            confidence = float(roles[index].get("confidence", 0))
            if role in ("title", "heading", "heading_level_1") and confidence >= 0.82:
                size = title_size if role == "title" else heading_size
                for run in paragraph.runs:
                    if run.text:
                        run.font.size = Pt(size)
                        run.bold = True
                        _set_run_color(run, accent)
                paragraph.paragraph_format.keep_with_next = True
                if role == "title":
                    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
                actions.append("تنسيق " + ("العنوان الرئيسي" if role == "title" else "عنوان قسم"))
            elif role == "signature":
                paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                paragraph.paragraph_format.keep_together = True
            elif role == "date":
                paragraph.paragraph_format.keep_together = True
            elif role in ("bullet_item", "numbered_item", "implicit_list_item"):
                paragraph.paragraph_format.keep_together = True

    after_paragraphs = [p.text for p in document.paragraphs]
    after_tables = [[[cell.text for cell in row.cells] for row in table.rows]
                    for table in document.tables]
    preserved = before_paragraphs == after_paragraphs and before_tables == after_tables
    if not preserved:
        raise RuntimeError("Formatting pass changed document text or table content; refusing result.")
    return {
        "enabled": bool(apply), "document_type": detected,
        "confidence": analysis.get("confidence", 0),
        "needs_review": analysis.get("needs_review", True),
        "recommended_template": template,
        "analysis": analysis, "actions": actions,
        "content_preserved": preserved, "content_modified": False,
        "policy": "تغيير خصائص العرض فقط؛ لا تعديل للنص أو الأرقام أو ترتيب العناصر.",
    }
