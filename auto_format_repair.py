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
