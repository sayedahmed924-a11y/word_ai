"""Generate editable Arabic DOCX starter templates for every catalogued report type."""
from __future__ import annotations
import re
from pathlib import Path
from docx import Document
from docx.shared import Cm, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from arabic_report_catalog import REPORT_CATALOG, STYLE_PROFILES

OUTPUT = Path(__file__).with_name("generated_arabic_templates")

def set_rtl_paragraph(paragraph):
    ppr = paragraph._p.get_or_add_pPr()
    bidi = ppr.find(qn("w:bidi"))
    if bidi is None:
        bidi = OxmlElement("w:bidi")
        ppr.append(bidi)
    bidi.set(qn("w:val"), "1")
    paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT

def set_cell_shading(cell, fill):
    tcpr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), fill)
    tcpr.append(shd)

def set_cell_rtl(cell):
    for paragraph in cell.paragraphs:
        set_rtl_paragraph(paragraph)

def safe_name(value):
    return re.sub(r"[^\w\u0600-\u06ff-]+", "_", value).strip("_")

def build_template(report_type, item):
    profile = STYLE_PROFILES[item["style"]]
    doc = Document()
    section = doc.sections[0]
    section.top_margin = Cm(2.0)
    section.bottom_margin = Cm(2.0)
    section.left_margin = Cm(2.0)
    section.right_margin = Cm(2.0)

    normal = doc.styles["Normal"]
    normal.font.name = profile["font"]
    normal.font.size = Pt(profile["body_size"])
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), profile["font"])
    normal._element.rPr.rFonts.set(qn("w:cs"), profile["font"])

    header = section.header.paragraphs[0]
    header.text = "اسم المؤسسة / الجهة: ........................................................"
    set_rtl_paragraph(header)
    header.runs[0].font.size = Pt(9)

    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_rtl_paragraph(title)
    run = title.add_run(report_type)
    run.bold = True
    run.font.name = profile["font"]
    run.font.size = Pt(profile["title_size"])
    run.font.color.rgb = RGBColor.from_string(profile["accent"])

    meta = doc.add_table(rows=2, cols=2)
    meta.alignment = WD_TABLE_ALIGNMENT.CENTER
    meta.style = "Table Grid"
    for row, values in zip(meta.rows, [("رقم التقرير", "........................"), ("التاريخ", "........................")]):
        for cell, value in zip(row.cells, values):
            cell.text = value
            set_cell_rtl(cell)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            set_cell_shading(cell, "EAF0F6")

    doc.add_paragraph()
    for index, heading in enumerate(item["sections"], 1):
        p = doc.add_paragraph()
        set_rtl_paragraph(p)
        p.paragraph_format.keep_with_next = True
        r = p.add_run(f"{index}. {heading}")
        r.bold = True
        r.font.name = profile["font"]
        r.font.size = Pt(profile["heading_size"])
        r.font.color.rgb = RGBColor.from_string(profile["accent"])
        body = doc.add_paragraph("................................................................................................")
        set_rtl_paragraph(body)
        body.paragraph_format.space_after = Pt(10)

    signature = doc.add_table(rows=2, cols=2)
    signature.style = "Table Grid"
    signature.alignment = WD_TABLE_ALIGNMENT.CENTER
    labels = [("إعداد", "مراجعة"), ("الاسم والتوقيع: ................", "الاسم والتوقيع: ................")]
    for row, values in zip(signature.rows, labels):
        for cell, value in zip(row.cells, values):
            cell.text = value
            set_cell_rtl(cell)

    footer = section.footer.paragraphs[0]
    footer.text = "نموذج استرشادي قابل للتعديل — لا يُعد مستندًا رسميًا معتمدًا"
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    footer.runs[0].font.size = Pt(8)
    doc.core_properties.title = report_type
    doc.core_properties.subject = "قالب عربي استرشادي مولد من مكتبة Word AI"
    return doc

def main():
    OUTPUT.mkdir(exist_ok=True)
    for report_type, item in REPORT_CATALOG.items():
        target = OUTPUT / (safe_name(report_type) + ".docx")
        build_template(report_type, item).save(target)
    print(f"Generated {len(REPORT_CATALOG)} editable Arabic DOCX templates in: {OUTPUT}")

if __name__ == "__main__":
    main()
