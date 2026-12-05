"""Create polished RTL Arabic official letters as editable DOCX files."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn


def _set_rtl(paragraph, alignment=WD_ALIGN_PARAGRAPH.RIGHT) -> None:
    paragraph.alignment = alignment
    ppr = paragraph._p.get_or_add_pPr()
    bidi = ppr.find(qn("w:bidi"))
    if bidi is None:
        bidi = OxmlElement("w:bidi")
        ppr.append(bidi)


def _style_run(run, *, size=14, bold=False, color="24364B", font="Arial") -> None:
    run.font.name = font
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), font)
    run._element.get_or_add_rPr().rFonts.set(qn("w:cs"), font)
    run.font.size = Pt(size)
    run.bold = bold
    run.font.color.rgb = RGBColor.from_string(color)
    rpr = run._element.get_or_add_rPr()
    rtl = rpr.find(qn("w:rtl"))
    if rtl is None:
        rpr.append(OxmlElement("w:rtl"))


def _is_separator(line: str) -> bool:
    return bool(re.fullmatch(r"[\s\-_=ـ—–.]{4,}", line or ""))


def _is_list_item(line: str) -> bool:
    return bool(re.match(r"^\s*(?:[-•▪]|\d+\s*[-.)])\s*", line or ""))


def create_official_letter(text: str, destination: str | Path, *,
                           title: str | None = None) -> dict[str, Any]:
    """Create an editable Arabic DOCX from user-provided text without rewriting it."""
    source = str(text or "").replace("\r\n", "\n").replace("\r", "\n")
    if not source.strip():
        raise ValueError("اكتب نص الخطاب أولًا.")
    if len(source) > 100_000:
        raise ValueError("نص الخطاب أطول من الحد المسموح.")

    lines = source.split("\n")
    nonempty = [i for i, value in enumerate(lines) if value.strip()]
    if not nonempty:
        raise ValueError("لا يوجد نص صالح لإنشاء الخطاب.")

    doc = Document()
    section = doc.sections[0]
    section.page_width = Cm(21)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(2.0)
    section.bottom_margin = Cm(2.0)
    section.left_margin = Cm(2.2)
    section.right_margin = Cm(2.2)

    normal = doc.styles["Normal"]
    normal.font.name = "Arial"
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), "Arial")
    normal._element.rPr.rFonts.set(qn("w:cs"), "Arial")
    normal.font.size = Pt(14)
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = 1.25

    # The first short lines form the institutional letterhead until a separator
    # or the first recipient/greeting/body cue is encountered.
    header_end = 0
    for idx, line in enumerate(lines):
        value = line.strip()
        if not value:
            if idx <= 3:
                header_end = idx + 1
                continue
            break
        if _is_separator(value) or re.match(r"^(السيد|السادة|إلى|الي|تحية)", value):
            break
        if idx > 4:
            break
        header_end = idx + 1

    paragraph_count = 0
    for idx, raw in enumerate(lines):
        value = raw.strip()
        if not value:
            continue
        p = doc.add_paragraph()
        p.paragraph_format.keep_together = True
        p.paragraph_format.widow_control = True

        if _is_separator(value):
            _set_rtl(p, WD_ALIGN_PARAGRAPH.CENTER)
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(12)
            run = p.add_run("ــــــــــــــــــــــــــــــــــــــــــــــــــــــــــــ")
            _style_run(run, size=10, color="9AA9B8")
        elif idx < header_end:
            _set_rtl(p, WD_ALIGN_PARAGRAPH.CENTER)
            p.paragraph_format.space_after = Pt(2)
            run = p.add_run(value)
            _style_run(run, size=15 if idx == 0 else 13, bold=True, color="173B5E")
        elif re.match(r"^(السيد|السادة|إلى|الي)", value):
            _set_rtl(p)
            p.paragraph_format.space_before = Pt(3)
            p.paragraph_format.space_after = Pt(3)
            run = p.add_run(value)
            _style_run(run, size=14, bold=True, color="173B5E")
        elif re.match(r"^(تحية|السلام عليكم)", value):
            _set_rtl(p)
            p.paragraph_format.space_before = Pt(8)
            run = p.add_run(value)
            _style_run(run, bold=True)
        elif re.match(r"^(المرفقات|مرفقات)\s*[:：-]?", value):
            _set_rtl(p)
            p.paragraph_format.space_before = Pt(10)
            run = p.add_run(value)
            _style_run(run, bold=True, color="173B5E")
        elif _is_list_item(value):
            _set_rtl(p)
            p.paragraph_format.right_indent = Cm(0.35)
            p.paragraph_format.space_after = Pt(3)
            run = p.add_run(value)
            _style_run(run, size=13)
        elif any(token in value for token in ("وتفضلوا بقبول", "وتفضل بقبول")):
            _set_rtl(p)
            p.paragraph_format.space_before = Pt(12)
            p.paragraph_format.space_after = Pt(14)
            run = p.add_run(value)
            _style_run(run, bold=True)
        elif any(token in value for token in ("مدير شئون", "مدير شؤون", "المختص", "رئيس القسم", "عميد الكلية")):
            _set_rtl(p)
            p.paragraph_format.space_before = Pt(5)
            run = p.add_run(value)
            _style_run(run, size=13, bold=True)
        else:
            _set_rtl(p, WD_ALIGN_PARAGRAPH.JUSTIFY)
            p.paragraph_format.first_line_indent = Cm(0.45)
            p.paragraph_format.space_after = Pt(8)
            run = p.add_run(value)
            _style_run(run, size=14)
        paragraph_count += 1

    if title:
        doc.core_properties.title = str(title)[:200]
    else:
        doc.core_properties.title = "خطاب رسمي"
    doc.core_properties.subject = "مستند رسمي باللغة العربية"
    doc.core_properties.keywords = "خطاب رسمي، عربي، Word"
    target = Path(destination)
    target.parent.mkdir(parents=True, exist_ok=True)
    doc.save(target)
    return {
        "created": True,
        "path": str(target),
        "paragraphs": paragraph_count,
        "characters": len(source),
        "content_rewritten": False,
        "format": "docx",
    }
