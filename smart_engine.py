"""Lightweight offline semantic formatting engine for Arabic/English DOCX files.

This module deliberately formats existing content instead of asking a small model
to rewrite it. That keeps names, IDs, dates, amounts and decisions unchanged.
"""
from __future__ import annotations

import re
from html import escape
from docx.text.paragraph import Paragraph
from docx.table import Table
from pathlib import Path
from docx import Document
from docx.shared import Cm, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

ARABIC_DIGITS = "٠١٢٣٤٥٦٧٨٩"
HEADING_WORDS = (
    "مقدمة", "تمهيد", "الخاتمة", "النتائج", "التوصيات", "المرفقات",
    "الهدف", "الأهداف", "النطاق", "الإجراءات", "المتطلبات", "الملاحظات",
    "أولاً", "ثانياً", "ثالثاً", "رابعاً", "خامساً", "سادساً",
    "سابعاً", "ثامناً", "تاسعاً", "عاشراً", "الباب", "الفصل", "القسم",
    "المادة", "الملحق", "بيانات الطالب", "بيانات الرسوم",
)
DOCUMENT_TYPES = {
    "تقرير إداري": ("تقرير", "ملخص", "توصيات", "نتائج", "الإجراءات"),
    "مستند شؤون طلاب": ("طالب", "الطلاب", "الاسم", "الفرقة", "القسم", "القيد", "النتيجة", "الرسوم"),
    "محضر اجتماع": ("محضر", "اجتماع", "الحضور", "جدول الأعمال", "التوصيات"),
    "كشف بيانات": ("الاسم", "الرقم", "الرقم الجامعي", "المجموع", "التقدير"),
    "مستند مالي": ("رسوم", "مبلغ", "إجمالي", "خصم", "مدفوع", "متبقي", "جنيه"),
    "مستند عام": (),
}


STYLE_PROFILES = {
    "official": {
        "label": "مستند رسمي",
        "font_size": 12, "title_size": 18, "heading_size": 14,
        "space_after": 7, "line_spacing": 1.18,
        "margin": 2.2, "accent": (31, 78, 121), "table_fill": "DCEAF5",
    },
    "report": {
        "label": "تقرير إداري",
        "font_size": 11, "title_size": 20, "heading_size": 14,
        "space_after": 7, "line_spacing": 1.2,
        "margin": 2.0, "accent": (36, 91, 130), "table_fill": "E4EFF7",
    },
    "minutes": {
        "label": "محضر اجتماع",
        "font_size": 11, "title_size": 17, "heading_size": 13,
        "space_after": 5, "line_spacing": 1.12,
        "margin": 1.8, "accent": (65, 82, 105), "table_fill": "E9EDF2",
    },
    "data": {
        "label": "كشف بيانات",
        "font_size": 10, "title_size": 16, "heading_size": 12,
        "space_after": 3, "line_spacing": 1.05,
        "margin": 1.4, "accent": (38, 99, 92), "table_fill": "E2F0ED",
    },
    "student": {
        "label": "شؤون الطلاب — جاهز مسبقًا",
        "font_size": 11, "title_size": 18, "heading_size": 13,
        "space_after": 6, "line_spacing": 1.15,
        "margin": 2.0, "accent": (31, 91, 125), "table_fill": "E5F0F6",
    },
    "letter": {
        "label": "خطاب رسمي — جاهز مسبقًا",
        "font_size": 13, "title_size": 17, "heading_size": 14,
        "space_after": 8, "line_spacing": 1.25,
        "margin": 2.5, "accent": (48, 72, 96), "table_fill": "E8EDF2",
    },
    "general": {
        "label": "مستند عام — جاهز مسبقًا",
        "font_size": 12, "title_size": 18, "heading_size": 14,
        "space_after": 7, "line_spacing": 1.18,
        "margin": 2.2, "accent": (67, 83, 105), "table_fill": "E9EEF3",
    },
}


def _set_rtl(paragraph):
    ppr = paragraph._p.get_or_add_pPr()
    bidi = ppr.find(qn("w:bidi"))
    if bidi is None:
        bidi = OxmlElement("w:bidi")
        ppr.append(bidi)
    bidi.set(qn("w:val"), "1")
    paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT


def _font(run, size=11, bold=None, color=None, font_name="Arial"):
    run.font.name = font_name
    rpr = run._element.get_or_add_rPr()
    fonts = rpr.rFonts
    if fonts is None:
        fonts = OxmlElement("w:rFonts")
        rpr.insert(0, fonts)
    for key in ("ascii", "hAnsi", "cs", "eastAsia"):
        fonts.set(qn("w:" + key), font_name)
    run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold
    if color:
        run.font.color.rgb = RGBColor(*color)


def _shade(cell, fill):
    tcpr = cell._tc.get_or_add_tcPr()
    shd = tcpr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        tcpr.append(shd)
    shd.set(qn("w:fill"), fill)

def _shade_paragraph(paragraph, fill):
    """Apply a subtle paragraph background without changing its text."""
    ppr = paragraph._p.get_or_add_pPr()
    shd = ppr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        ppr.append(shd)
    shd.set(qn("w:fill"), str(fill).lstrip("#").upper())


def _borders(cell, color="C6D2DC"):
    tcpr = cell._tc.get_or_add_tcPr()
    borders = tcpr.first_child_found_in("w:tcBorders")
    if borders is None:
        borders = OxmlElement("w:tcBorders")
        tcpr.append(borders)
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        tag = "w:" + edge
        el = borders.find(qn(tag))
        if el is None:
            el = OxmlElement(tag)
            borders.append(el)
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), "5")
        el.set(qn("w:color"), str(color).lstrip("#").upper())


def _clean(text):
    return re.sub(r"\s+", " ", (text or "")).strip()


def _looks_heading(text):
    s = _clean(text)
    if not s or len(s) > 100:
        return False
    if re.match(r"^(الباب|الفصل|القسم|المادة|الملحق)\s*[\d٠-٩]*", s):
        return True
    if re.match(r"^(أولاً|ثانياً|ثالثاً|رابعاً|خامساً|سادساً|سابعاً|ثامناً|تاسعاً|عاشراً)\b", s):
        return True
    if re.match(r"^[\d٠-٩]+(?:[.)\-ـ])\s*\S", s) and len(s) <= 85:
        return True
    if s.endswith(":") and len(s) <= 70:
        return True
    low = s.casefold()
    if any(low == word.casefold() or low.startswith(word.casefold() + " ") for word in HEADING_WORDS):
        return True
    # Short standalone labels are headings only if they contain no sentence punctuation.
    if len(s.split()) <= 5 and len(s) <= 42 and not re.search(r"[،؛.!؟]", s):
        if s.endswith(("؟", ".")):
            return False
        return bool(re.search(r"[\u0600-\u06FF]", s)) and not re.search(r"\d{4,}", s)
    return False


def _document_type(doc):
    # Rich explainable analysis is shared with the UI and formatting report.
    from document_intelligence import analyze_document
    return analyze_document(doc).get("document_type", "مستند عام")


def _content_snapshot(doc):
    """Collect all paragraph and table-cell text in document order for safety comparison."""
    values = []
    for p in doc.paragraphs:
        values.append(p.text)
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                values.append(cell.text)
    return values


def _content_signature(doc):
    """Return ordered text tokens while respecting paragraph/table document order."""
    chunks = []
    for block in doc.element.body.iterchildren():
        if block.tag.endswith("}p"):
            chunks.append(Paragraph(block, doc).text)
        elif block.tag.endswith("}tbl"):
            table = Table(block, doc)
            for row in table.rows:
                for cell in row.cells:
                    chunks.append(cell.text)
    return re.findall(r"\w+|[^\w\s]", " ".join(chunks), flags=re.UNICODE)


def _parse_label_value(text):
    raw = (text or "").strip()
    match = re.match(r"^(.{2,35}?)([:：=])\s*(.{1,180})$", raw)
    if not match or re.search(r"https?://|www\.", raw, flags=re.I):
        return None
    label, separator, value = match.groups()
    return (label.rstrip() + separator, value.strip()) if value.strip() else None


def convert_labeled_blocks(doc, rtl=True, minimum_rows=3, maximum_rows=15, profile=None):
    profile = profile or STYLE_PROFILES["official"]
    """Convert only consecutive, unambiguous 'label: value' paragraphs."""
    groups, current = [], []
    for paragraph in list(doc.paragraphs):
        pair = _parse_label_value(paragraph.text)
        if pair:
            current.append((paragraph, pair))
        else:
            if len(current) >= minimum_rows:
                groups.append(current)
            current = []
    if len(current) >= minimum_rows:
        groups.append(current)

    converted = 0
    for group in groups:
        for offset in range(0, len(group), maximum_rows):
            part = group[offset:offset + maximum_rows]
            if len(part) < minimum_rows:
                continue
            anchor = part[0][0]
            table = doc.add_table(rows=0, cols=2)
            table.style = "Table Grid"
            table.alignment = WD_TABLE_ALIGNMENT.CENTER
            anchor._p.addprevious(table._tbl)
            for row_index, (_, pair) in enumerate(part):
                cells = table.add_row().cells
                cells[0].text, cells[1].text = pair
                for cell in cells:
                    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
                    _borders(cell, profile.get("table_border", "C6D2DC"))
                    if row_index == 0:
                        _shade(cell, profile["table_fill"])
                    for paragraph in cell.paragraphs:
                        if rtl:
                            _set_rtl(paragraph)
                        for run in paragraph.runs:
                            _font(run, profile.get("table_font_size", 10), row_index == 0,
                                  tuple(profile.get("table_header_text", profile["accent"])) if row_index == 0 else tuple(profile.get("body_color", (38,50,56))),
                                  profile.get("font_name", "Arial"))
            for paragraph, _ in part:
                paragraph._element.getparent().remove(paragraph._element)
            converted += len(part)
    return converted






FIELD_ALIASES = {
    "اسم الطالب": ("الاسم", "اسم الطالب", "اسم الطالب بالكامل", "اسم الطالب رباعي", "الاسم بالكامل", "student name", "name"),
    "الرقم الجامعي": ("الرقم الجامعي", "رقم الطالب", "كود الطالب", "رقم القيد", "student id", "student number", "id"),
    "القسم": ("القسم", "الشعبة", "التخصص", "department", "major"),
    "الفرقة": ("الفرقة", "المستوى", "السنة الدراسية", "الصف", "level", "year"),
    "النتيجة": ("النتيجة", "الحالة", "نتيجة الطالب", "result", "status"),
    "المجموع": ("المجموع", "الإجمالي", "المجموع الكلي", "total", "score"),
    "التقدير": ("التقدير", "التقدير العام", "grade"),
    "العام الدراسي": ("العام الدراسي", "السنة الأكاديمية", "academic year"),
    "رقم الهاتف": ("رقم الهاتف", "المحمول", "الهاتف", "phone", "mobile"),
}
_ALIAS_LOOKUP = {
    re.sub(r"[\s:_：=\-]+", "", alias.casefold()): canonical
    for canonical, aliases in FIELD_ALIASES.items()
    for alias in aliases
}


def _canonical_field(label):
    key = re.sub(r"[\s:_：=\-]+", "", _clean(label).casefold())
    return _ALIAS_LOOKUP.get(key, _clean(label).strip(" :：="))


def _extract_existing_table_records(doc):
    """Extract records from flat header tables and vertical key/value form tables."""
    records = []
    for table_index, table in enumerate(doc.tables, start=1):
        if not table.rows:
            continue
        header_index = None
        recognized_positions = {}
        for candidate_index, candidate_row in enumerate(table.rows[:5]):
            labels = [_canonical_field(cell.text) for cell in candidate_row.cells]
            positions = {
                index: field for index, field in enumerate(labels)
                if field in FIELD_ALIASES
            }
            if len(set(positions.values())) >= 2:
                header_index, recognized_positions = candidate_index, positions
                break

        if header_index is not None:
            for row_index, row in enumerate(table.rows[header_index + 1:], start=header_index + 2):
                labels = [_canonical_field(cell.text) for cell in row.cells]
                if len(set(field for field in labels if field in FIELD_ALIASES)) >= 2:
                    continue
                fields = {}
                for col_index, field in recognized_positions.items():
                    if col_index < len(row.cells):
                        value = _clean(row.cells[col_index].text)
                        if value:
                            fields[field] = value
                if len(fields) >= 2:
                    records.append({
                        "fields": fields,
                        "recognized_fields": list(fields),
                        "confidence": "مرتفع" if len(fields) >= 3 else "متوسط",
                        "source": "table",
                        "table_index": table_index,
                        "row_index": row_index,
                    })
            continue

        # Some Word forms store one field per row: first cell is the label,
        # second cell is the value. Repeated labels start a new student record.
        groups, current = [], {}
        group_start = 1
        for row_index, row in enumerate(table.rows, start=1):
            if len(row.cells) < 2:
                continue
            label = _canonical_field(row.cells[0].text)
            value = _clean(row.cells[1].text)
            if label not in FIELD_ALIASES or not value:
                if current:
                    groups.append((group_start, current))
                    current = {}
                continue
            if label in current:
                groups.append((group_start, current))
                current = {}
                group_start = row_index
            elif not current:
                group_start = row_index
            current[label] = value
        if current:
            groups.append((group_start, current))
        for row_index, fields in groups:
            if len(fields) >= 2 and ("اسم الطالب" in fields or "الرقم الجامعي" in fields):
                records.append({
                    "fields": fields,
                    "recognized_fields": list(fields),
                    "confidence": "مرتفع" if len(fields) >= 3 else "متوسط",
                    "source": "table",
                    "table_index": table_index,
                    "row_index": row_index,
                })
    return records

def _audit_student_records(records, headers):
    """Mark blank cells and likely duplicate identifiers without changing values."""
    required = [field for field in ("اسم الطالب", "الرقم الجامعي", "القسم") if field in headers]
    seen, duplicates = {}, []
    for record_index, record in enumerate(records, start=1):
        fields = record["fields"]
        record["missing_fields"] = [field for field in required if not _clean(fields.get(field, ""))]
        student_id = _clean(fields.get("الرقم الجامعي", ""))
        student_name = _clean(fields.get("اسم الطالب", ""))
        key = ("id", re.sub(r"\s+", "", student_id).casefold()) if student_id else (
            ("name", re.sub(r"\s+", "", student_name).casefold()) if student_name else None
        )
        if key and key[1]:
            if key in seen:
                duplicates.append({
                    "field": "الرقم الجامعي" if key[0] == "id" else "اسم الطالب",
                    "value": key[1],
                    "record_indices": [seen[key], record_index],
                })
            else:
                seen[key] = record_index
    return duplicates


def analyze_document_structure(source):
    """Analyze labeled paragraphs and simple existing student tables without editing the DOCX."""
    doc = Document(str(source))
    groups, current = [], []
    for paragraph in doc.paragraphs:
        pair = _parse_label_value(paragraph.text)
        if not pair:
            if current:
                groups.append(current)
                current = []
            continue
        label, value = pair
        canonical = _canonical_field(label.rstrip(":：="))
        if any(item[0] == canonical for item in current):
            groups.append(current)
            current = []
        current.append((canonical, value))
    if current:
        groups.append(current)

    records = []
    for group in groups:
        fields = dict(group)
        recognized = [key for key in fields if key in FIELD_ALIASES]
        has_student_identity = ("اسم الطالب" in fields or "الرقم الجامعي" in fields)
        if len(fields) >= 3 and (len(recognized) >= 2 or has_student_identity):
            records.append({
                "fields": fields,
                "recognized_fields": recognized,
                "confidence": "مرتفع" if len(recognized) >= 3 else "متوسط",
                "source": "paragraphs",
            })

    table_records = _extract_existing_table_records(doc)
    records.extend(table_records)
    headers = []
    for canonical in FIELD_ALIASES:
        if any(canonical in item["fields"] for item in records):
            headers.append(canonical)
    for item in records:
        for key in item["fields"]:
            if key not in FIELD_ALIASES and key not in headers:
                headers.append(key)

    duplicates = _audit_student_records(records, headers)
    missing_count = sum(1 for record in records if record.get("missing_fields"))
    return {
        "document_type": _document_type(doc),
        "paragraph_count": len(doc.paragraphs),
        "table_count": len(doc.tables),
        "candidate_count": len(records),
        "paragraph_record_count": sum(1 for item in records if item.get("source") == "paragraphs"),
        "table_record_count": len(table_records),
        "headers": headers,
        "records": records,
        "duplicate_groups": duplicates,
        "duplicate_count": len(duplicates),
        "records_with_missing_fields": missing_count,
        "warnings": [
            "تم تحليل الفقرات بصيغة (اسم الحقل: القيمة) والجداول التي يحتوي صفها الأول على عناوين حقول معروفة.",
            "التكرار المحتمل يعتمد على الرقم الجامعي، أو الاسم عند غياب الرقم؛ راجع الحالات يدويًا.",
            "الحقول الفارغة تُكتشف داخل الأعمدة الموجودة فقط؛ لم يتم تعديل المستند الأصلي.",
        ],
    }

def render_suggestion_preview(analysis):
    """Render extracted candidate records as escaped HTML for local review."""
    headers = analysis.get("headers", [])
    records = analysis.get("records", [])
    parts = [
        "<!doctype html><html lang='ar' dir='rtl'><head><meta charset='utf-8'>",
        "<style>body{font-family:Arial;direction:rtl;text-align:right;padding:20px;color:#243447}"
        "table{border-collapse:collapse;width:100%;margin-top:16px}th,td{border:1px solid #b9c8d5;padding:8px}"
        "th{background:#dceaf5} .note{color:#805b20}</style></head><body>",
        "<h2>اقتراح تنظيم بيانات المستند</h2>",
        "<p>عدد السجلات المرشحة: " + str(len(records)) + "</p>",
        "<p>تكرارات محتملة: " + str(analysis.get("duplicate_count", 0)) +
        " | سجلات بها حقول فارغة: " + str(analysis.get("records_with_missing_fields", 0)) + "</p>",
    ]
    if not records:
        parts.append("<p>لم يتم العثور على مجموعة حقول واضحة تكفي لاقتراح جدول.</p>")
    else:
        parts.append("<table><thead><tr>")
        parts.extend("<th>" + escape(str(header)) + "</th>" for header in headers)
        parts.append("</tr></thead><tbody>")
        for record in records:
            fields = record["fields"]
            parts.append("<tr>")
            parts.extend("<td>" + escape(str(fields.get(header, ""))) + "</td>" for header in headers)
            parts.append("</tr>")
        parts.append("</tbody></table>")
        if analysis.get("duplicate_groups"):
            parts.append("<h3>تكرارات محتملة تحتاج مراجعة</h3><ul>")
            for item in analysis["duplicate_groups"]:
                label = item["field"] + ": " + item["value"]
                rows = ", ".join(map(str, item["record_indices"]))
                parts.append("<li>" + escape(label + " — السجلات " + rows) + "</li>")
            parts.append("</ul>")
        incomplete = [item for item in records if item.get("missing_fields")]
        if incomplete:
            parts.append("<h3>سجلات بها حقول فارغة</h3><ul>")
            for index, item in enumerate(incomplete, start=1):
                parts.append("<li>سجل " + str(index) + ": " +
                             escape("، ".join(item["missing_fields"])) + "</li>")
            parts.append("</ul>")
    parts.append("<p class='note'>هذه معاينة اقتراح فقط؛ لم يتم تغيير الملف الأصلي أو إعادة كتابة البيانات.</p>")
    parts.append("</body></html>")
    return "".join(parts)


def create_suggestion_copy(source, destination, analysis=None):
    """Create a separate DOCX copy with suggested tables appended; preserve original text."""
    source, destination = Path(source), Path(destination)
    if source.resolve() == destination.resolve():
        raise ValueError("يجب أن يكون ملف الاقتراح منفصلًا عن الملف الأصلي.")
    analysis = analysis or analyze_document_structure(source)
    if not analysis["records"]:
        raise ValueError("لم يتم العثور على بيانات واضحة تكفي لإنشاء جدول مقترح.")
    doc = Document(str(source))
    doc.add_page_break()
    title = doc.add_paragraph("اقتراح جداول مستخرج من بيانات المستند")
    for run in title.runs:
        _font(run, 16, True, (31, 78, 121))
    table = doc.add_table(rows=1, cols=len(analysis["headers"]))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    for index, header in enumerate(analysis["headers"]):
        cell = table.rows[0].cells[index]
        cell.text = header
        _shade(cell, "DCEAF5")
        for paragraph in cell.paragraphs:
            _set_rtl(paragraph)
            for run in paragraph.runs:
                _font(run, 10, True, (31, 78, 121))
    for record in analysis["records"]:
        cells = table.add_row().cells
        for index, header in enumerate(analysis["headers"]):
            cells[index].text = str(record["fields"].get(header, ""))
            for paragraph in cells[index].paragraphs:
                _set_rtl(paragraph)
                for run in paragraph.runs:
                    _font(run, 10)
    doc.add_paragraph("ملاحظة: هذا جدول مقترح آليًا ويجب مراجعته قبل الاستخدام الرسمي.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(destination))
    return {"records": len(analysis["records"]), "headers": len(analysis["headers"]), "path": str(destination)}



def create_rebuilt_document(destination, analysis, source_name="المستند الأصلي"):
    """Create a clean, standalone DOCX from reviewed extracted records."""
    destination = Path(destination)
    headers = list(analysis.get("headers", []))
    records = list(analysis.get("records", []))
    if not headers or not records:
        raise ValueError("لا توجد سجلات وحقول كافية لإعادة بناء المستند.")
    doc = Document()
    section = doc.sections[0]
    section.top_margin = Cm(1.7)
    section.bottom_margin = Cm(1.7)
    section.left_margin = Cm(1.5)
    section.right_margin = Cm(1.5)

    heading = doc.add_heading("كشف بيانات الطلاب", level=0)
    heading.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for run in heading.runs:
        _font(run, 18, True, (31, 78, 121))

    info = doc.add_paragraph()
    info.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    info.add_run("مصدر البيانات: ").bold = True
    info.add_run(str(source_name))
    info.add_run("    عدد السجلات: ").bold = True
    info.add_run(str(len(records)))
    _set_rtl(info)

    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = True
    header_row = table.rows[0]
    trpr = header_row._tr.get_or_add_trPr()
    repeat = OxmlElement("w:tblHeader")
    repeat.set(qn("w:val"), "true")
    trpr.append(repeat)
    for index, header in enumerate(headers):
        cell = header_row.cells[index]
        cell.text = str(header)
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        _shade(cell, "DCEAF5")
        _borders(cell)
        for paragraph in cell.paragraphs:
            _set_rtl(paragraph)
            for run in paragraph.runs:
                _font(run, 10, True, (31, 78, 121))

    for record_index, record in enumerate(records, start=1):
        cells = table.add_row().cells
        for index, header in enumerate(headers):
            value = str(record.get("fields", {}).get(header, ""))
            cells[index].text = value
            cells[index].vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            _borders(cells[index])
            for paragraph in cells[index].paragraphs:
                _set_rtl(paragraph)
                for run in paragraph.runs:
                    _font(run, 9)
        if record_index % 2 == 0:
            for cell in cells:
                _shade(cell, "F4F7FA")

    note = doc.add_paragraph()
    note.add_run("ملاحظة: ").bold = True
    note.add_run("هذا مستند مُعاد بناؤه من البيانات المستخرجة بعد المراجعة. يجب مطابقته مع المصدر قبل الاعتماد الرسمي.")
    _set_rtl(note)
    destination.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(destination))
    return {"records": len(records), "headers": len(headers), "path": str(destination)}


def unique_output_path(directory, source_stem):
    """Return a new output path without overwriting a previous result."""
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    candidate = directory / (source_stem + "_formatted.docx")
    index = 2
    while candidate.exists():
        candidate = directory / (source_stem + "_formatted_" + str(index) + ".docx")
        index += 1
    return candidate


def render_docx_preview(path, title="معاينة المستند"):
    """Create a safe, local HTML preview of paragraphs and tables in document order."""
    doc = Document(str(path))
    parts = [
        "<!doctype html><html lang='ar' dir='rtl'><head><meta charset='utf-8'>",
        "<style>",
        "body{font-family:Arial,sans-serif;direction:rtl;text-align:right;color:#243447;background:#fff;padding:18px;line-height:1.65}",
        "h1{font-size:20px;color:#24527a;border-bottom:2px solid #dceaf5;padding-bottom:8px}",
        "p{margin:7px 0;white-space:pre-wrap}",
        "table{border-collapse:collapse;width:100%;margin:12px 0;table-layout:auto}",
        "td,th{border:1px solid #b9c8d5;padding:7px;vertical-align:middle}",
        "tr:first-child{background:#e8f1f8;font-weight:bold}",
        ".empty{color:#777;font-style:italic}",
        "</style></head><body>",
        "<h1>" + escape(title) + "</h1>",
    ]
    for block in doc.element.body.iterchildren():
        if block.tag.endswith("}p"):
            paragraph = Paragraph(block, doc)
            value = paragraph.text
            if value.strip():
                parts.append("<p>" + escape(value).replace("\n", "<br>") + "</p>")
            else:
                parts.append("<p>&nbsp;</p>")
        elif block.tag.endswith("}tbl"):
            table = Table(block, doc)
            parts.append("<table>")
            for row in table.rows:
                parts.append("<tr>")
                for cell in row.cells:
                    parts.append("<td>" + escape(cell.text).replace("\n", "<br>") + "</td>")
                parts.append("</tr>")
            parts.append("</table>")
    parts.append("</body></html>")
    return "".join(parts)

def format_smart_document(source, destination, rtl=True, format_tables=True, convert_to_tables=False, style_profile="auto", style_library_path=None, tiny_color_db_path=None):
    source = Path(source)
    destination = Path(destination)
    if source.suffix.lower() != ".docx":
        raise ValueError("هذه النسخة تدعم ملفات DOCX فقط، ولا تدعم DOC القديم.")
    if source.resolve() == destination.resolve():
        raise ValueError("يجب حفظ الناتج في ملف جديد حتى لا يتغير الملف الأصلي.")

    doc = Document(str(source))
    before = _content_signature(doc)
    kind = _document_type(doc)
    semantic_prediction = None
    tiny_color_selected = False
    if style_profile == "tiny-ai":
        # Optional 0.5B Arabic model classifies the document; rule-based fallback is immediate.
        try:
            from tiny_model import classify_document_type
            model_text = "\\n".join(
                [p.text for p in doc.paragraphs] +
                [cell.text for table in doc.tables for row in table.rows for cell in row.cells]
            )[:2500]
            model_kind = classify_document_type(model_text)
            if model_kind:
                kind = model_kind
        except Exception:
            pass
        try:
            from tiny_color_ai import select_style_profile
            tiny_profile = select_style_profile(kind, db_path=tiny_color_db_path)
        except Exception:
            tiny_profile = None
        if tiny_profile:
            profile = tiny_profile
            tiny_color_selected = True
        else:
            style_profile = "auto"
    style_recommendation = None
    if style_profile == "auto":
        try:
            from style_learning import load_style_library
            from style_recommender import get_recommended_profile
            library = load_style_library(style_library_path)
            style_recommendation, recommended = get_recommended_profile(
                doc, library, document_type=kind, top_k=3,
                library_path=style_library_path
            )
            if recommended:
                style_profile = "learned:" + style_recommendation["selected_profile"]
            else:
                # Semantic fallback: let every locally trained Arabic classifier
                # inspect the document before selecting a built-in visual template.
                from semantic_learning import predict_classifier
                semantic_text = "\\n".join(
                    [p.text for p in doc.paragraphs] +
                    [cell.text for table in doc.tables for row in table.rows for cell in row.cells]
                )[:12000]
                best_semantic = None
                for profile_name, learned_item in library.items():
                    training = learned_item.get("semantic_training", {})
                    labels = training.get("labels", [])
                    prediction = None
                    # Prefer the exported INT8 ONNX model when present; the pure-Python
                    # classifier remains the no-dependency fallback.
                    safe_name = re.sub(r"[^A-Za-z0-9_-]+", "_", str(profile_name)).strip("_")[:64] or "word_ai_style"
                    onnx_path = Path(__file__).resolve().parent / "models" / (safe_name + "_arabic_semantic_int8.onnx")
                    if training.get("available") and onnx_path.is_file() and labels:
                        try:
                            from semantic_onnx_runtime import predict_arabic_document
                            prediction = predict_arabic_document(semantic_text, onnx_path, labels, filename=source.name, feature_version=training.get("feature_version", 1))
                        except Exception:
                            prediction = None
                    if prediction is None:
                        prediction = predict_classifier({
                            "available": training.get("available", False),
                            "model": learned_item.get("semantic_model"),
                            "labels": labels,
                        }, semantic_text, filename=source.name)
                    if prediction and (best_semantic is None or
                                       prediction["confidence"] > best_semantic["confidence"]):
                        best_semantic = dict(prediction, profile_name=profile_name)
                if best_semantic and best_semantic["confidence"] >= 0.58 and not best_semantic.get("needs_review", False):
                    kind = best_semantic["document_type"]
                    semantic_prediction = {
                        "document_type": kind,
                        "confidence": best_semantic["confidence"],
                        "source_profile": best_semantic["profile_name"],
                    }
                    style_profile = "learned:" + best_semantic["profile_name"]
                    style_recommendation = {
                        "selected_profile": best_semantic["profile_name"],
                        "confidence": best_semantic["confidence"],
                        "needs_review": best_semantic["confidence"] < 0.60,
                        "ranked": [],
                        "reason": "اختير القالب بعد تصنيف لغوي عربي محلي للمستند.",
                    }
                else:
                    style_profile = {
                        "محضر اجتماع": "minutes",
                        "كشف بيانات": "data",
                        "مستند مالي": "data",
                        "تقرير إداري": "report",
                        "مستند شؤون طلاب": "student",
                        "خطاب رسمي": "letter",
                    }.get(kind, "general")
        except Exception as exc:
            style_recommendation = {
                "selected_profile": None, "confidence": 0.0,
                "needs_review": True, "ranked": [],
                "reason": "تعذر تشغيل محرك توصية الأنماط: " + str(exc),
            }
            style_profile = {
                "محضر اجتماع": "minutes",
                "كشف بيانات": "data",
                "مستند مالي": "data",
                "تقرير إداري": "report",
                "مستند شؤون طلاب": "student",
                "خطاب رسمي": "letter",
            }.get(kind, "general")
    if style_profile.startswith("learned:"):
        from style_learning import load_style_library
        from semantic_learning import predict_classifier
        learned_name = style_profile.split(":", 1)[1]
        library = load_style_library(style_library_path)
        learned_item = library.get(learned_name, {})
        text_for_classification = "\n".join(
            [p.text for p in doc.paragraphs] +
            [cell.text for table in doc.tables for row in table.rows for cell in row.cells]
        )[:12000]
        semantic_prediction = predict_classifier(
            {"available": learned_item.get("semantic_training", {}).get("available", False),
             "model": learned_item.get("semantic_model"),
             "labels": learned_item.get("semantic_training", {}).get("labels", [])},
            text_for_classification, filename=source.name
        )
        if semantic_prediction and semantic_prediction["confidence"] >= 0.58 and not semantic_prediction.get("needs_review", False):
            kind = semantic_prediction["document_type"]
    if style_profile == "auto":
        style_profile = {
            "محضر اجتماع": "minutes",
            "كشف بيانات": "data",
            "مستند مالي": "data",
            "تقرير إداري": "report",
        }.get(kind, "official")
    if tiny_color_selected:
        pass
    elif style_profile.startswith("learned:"):
        from style_learning import get_learned_profile
        learned_name = style_profile.split(":", 1)[1]
        profile = get_learned_profile(
            learned_name, style_library_path, document_type=kind, document=doc
        )
    else:
        if style_profile not in STYLE_PROFILES:
            raise ValueError("قالب التنسيق المحدد غير معروف.")
        profile = STYLE_PROFILES[style_profile]
    from feedback_learning import apply_learned_style_preferences, build_style_snapshot
    feedback_profile_key = style_profile.split(":", 1)[1] if style_profile.startswith("learned:") else style_profile
    profile, preference_report = apply_learned_style_preferences(
        profile, profile_name=feedback_profile_key
    )
    from document_intelligence import analyze_document
    document_intelligence_report = analyze_document(doc, filename=source.name)
    stats = {
        "document_intelligence": document_intelligence_report,
        "paragraphs": len(doc.paragraphs),
        "headings": 0,
        "tables": len(doc.tables),
        "list_items": 0,
        "document_type": kind,
        "semantic_prediction": semantic_prediction,
        "style_profile": profile["label"],
        "tiny_color_profile_id": profile.get("tiny_color_profile_id"),
        "matched_example": profile.get("matched_example"),
        "structure_match_score": profile.get("structure_match_score"),
        "style_recommendation": style_recommendation,
        "recommendation_confidence": profile.get("recommendation_confidence"),
        "recommendation_ranked": profile.get("recommendation_ranked", []),
        "profile_feedback": None,
        "learned_preferences": preference_report,
        "feedback_style_snapshot": build_style_snapshot(profile, rtl=rtl),
        "content_verified": False,
        "converted_paragraphs": 0,
        "warnings": [],
    }

    for section in doc.sections:
        section.top_margin = Cm(profile["margin"])
        section.bottom_margin = Cm(profile["margin"])
        section.left_margin = Cm(profile["margin"])
        section.right_margin = Cm(profile["margin"])

    for style_name in ("Normal", "Body Text"):
        try:
            style = doc.styles[style_name]
            style.font.name = profile.get("font_name", "Arial")
            style._element.rPr.rFonts.set(qn("w:eastAsia"), profile.get("font_name", "Arial"))
            style._element.rPr.rFonts.set(qn("w:cs"), profile.get("font_name", "Arial"))
            style.font.size = Pt(profile["font_size"])
        except Exception:
            pass

    # Contextual linguistic structure analysis: meaning + sentence form + sequence.
    from structure_understanding import classify_paragraphs
    structure_report = classify_paragraphs(doc.paragraphs)
    stats["structure_understanding"] = structure_report
    # Article-specific semantic cues complement the existing classifier.
    # Only high-confidence roles may override it.
    from article_intelligence import analyze_article_paragraphs
    table_text = [[[cell.text for cell in row.cells] for row in table.rows] for table in doc.tables]
    article_report = analyze_article_paragraphs([p.text for p in doc.paragraphs], tables=table_text)
    semantic_plan = article_report.get("formatting_plan", {})
    semantic_decisions = {item.get("index"): item for item in semantic_plan.get("semantic_decisions", [])}
    from semantic_format_feedback import get_semantic_role_preferences
    semantic_feedback = get_semantic_role_preferences(feedback_profile_key)
    semantic_applied = []
    semantic_skipped = []
    stats["semantic_formatting"] = {
        "suggestions": semantic_plan.get("semantic_decisions", []),
        "applied": semantic_applied,
        "skipped_by_user_feedback": semantic_skipped,
        "table_decisions": semantic_plan.get("table_decisions", []),
        "feedback_memory": semantic_feedback,
    }
    stats["article_intelligence"] = {
        "analyzer": article_report["analyzer"],
        "role_counts": article_report["role_counts"],
        "quality": article_report["quality"],
        "integrity": article_report["integrity"],
    }
    nonempty_index = 0
    for paragraph_index, paragraph in enumerate(doc.paragraphs):
        text = _clean(paragraph.text)
        role_info = structure_report["paragraphs"][paragraph_index]
        role = role_info["role"]
        article_info = article_report["paragraphs"][paragraph_index]
        article_role = article_info["role"]
        article_confidence = article_info["confidence"]
        article_override = {
            "title": "title", "section_heading": "heading",
            "subheading": "heading", "list_item": "list_item",
            "caption": "caption", "quote": "quote",
        }
        if article_confidence >= 0.80 and article_role in article_override:
            role = article_override[article_role]
        semantic_item = semantic_decisions.get(paragraph_index)
        semantic_role = semantic_item.get("semantic_role") if semantic_item else None
        semantic_preference = semantic_feedback.get(semantic_role, {}) if semantic_role else {}
        semantic_rejected = int(semantic_preference.get("rejected", 0)) > int(semantic_preference.get("accepted", 0))
        if rtl:
            _set_rtl(paragraph)
        paragraph.paragraph_format.space_after = Pt(profile["space_after"])
        paragraph.paragraph_format.line_spacing = profile["line_spacing"]
        if not text:
            continue
        nonempty_index += 1
        is_title = role == "title" and len(text) <= 60 and len(text.split()) <= 8 and not text.rstrip().endswith((".", "؟", "!", "؛", "،"))
        is_heading = role == "heading" or _looks_heading(text)
        is_list = role in ("bullet_item", "numbered_item", "list_item", "implicit_list_item") or bool(
            re.match(r"^\s*([•●▪◦\-–]|\d+[.)]|[٠-٩]+[.)])\s+", text)
        )
        if semantic_item and not semantic_rejected and role not in {"title","heading","caption","quote"}:
            semantic_applied.append({"index":paragraph_index,"role":semantic_role,"decision":semantic_item.get("decision")})
            paragraph.paragraph_format.keep_together = True
            paragraph.paragraph_format.space_before = Pt(5)
            paragraph.paragraph_format.space_after = Pt(8)
            if semantic_role in {"definition","obligation","prohibition"}:
                fill = "FFF4D6" if semantic_role in {"obligation","prohibition"} else profile.get("table_fill", "E8F1F8")
                color = (150, 85, 0) if semantic_role in {"obligation","prohibition"} else tuple(profile["accent"])
                _shade_paragraph(paragraph, fill)
                paragraph.paragraph_format.right_indent = Cm(0.25)
                for run in paragraph.runs:
                    _font(run, profile["font_size"], semantic_role != "definition", color, profile.get("font_name","Arial"))
            elif semantic_role in {"result","conclusion"}:
                paragraph.paragraph_format.space_before = Pt(8)
                for run in paragraph.runs:
                    _font(run, profile["font_size"], True, tuple(profile.get("heading_color",profile["accent"])), profile.get("font_name","Arial"))
            elif semantic_role == "example":
                paragraph.paragraph_format.right_indent = Cm(0.3)
                for run in paragraph.runs:
                    _font(run, profile["font_size"], False, tuple(profile.get("body_color",(70,80,90))), profile.get("font_name","Arial"))
                    run.italic = True
            elif semantic_role == "cause":
                paragraph.paragraph_format.right_indent = Cm(0.2)
                for run in paragraph.runs:
                    _font(run, profile["font_size"], False, tuple(profile.get("body_color",(38,50,56))), profile.get("font_name","Arial"))
            elif semantic_role == "sequence":
                paragraph.paragraph_format.right_indent = Cm(0.45)
                paragraph.paragraph_format.keep_together = True
        elif semantic_item and semantic_rejected:
            semantic_skipped.append({"index":paragraph_index,"role":semantic_role,"reason":"رفض المستخدم هذا الدور غالبًا لهذا القالب"})
        elif article_role == "subtitle" and article_confidence >= 0.70:
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            paragraph.paragraph_format.space_after = Pt(10)
            for run in paragraph.runs:
                _font(run, profile["heading_size"], False,
                      tuple(profile.get("body_color", (85, 95, 105))), profile.get("font_name", "Arial"))
                run.italic = True
        elif article_role == "callout" and article_confidence >= 0.90:
            _shade_paragraph(paragraph, profile.get("table_fill", "E8F1F8"))
            paragraph.paragraph_format.right_indent = Cm(0.25)
            paragraph.paragraph_format.space_before = Pt(5)
            paragraph.paragraph_format.space_after = Pt(8)
            for run in paragraph.runs:
                _font(run, profile["font_size"], True, tuple(profile["accent"]), profile.get("font_name", "Arial"))
        elif article_role == "conclusion" and article_confidence >= 0.90:
            paragraph.paragraph_format.space_before = Pt(7)
            paragraph.paragraph_format.space_after = Pt(9)
            for run in paragraph.runs:
                _font(run, profile["font_size"], True,
                      tuple(profile.get("heading_color", profile["accent"])), profile.get("font_name", "Arial"))
        elif article_role == "intro" and article_confidence >= 0.68:
            paragraph.paragraph_format.space_after = Pt(profile["space_after"] + 3)
            paragraph.paragraph_format.line_spacing = max(profile["line_spacing"], 1.25)
            for run in paragraph.runs:
                _font(run, profile["font_size"] + 1, color=tuple(profile.get("body_color", (38,50,56))),
                      font_name=profile.get("font_name", "Arial"))
        elif is_title:
            paragraph.paragraph_format.space_before = Pt(5)
            paragraph.paragraph_format.space_after = Pt(14)
            paragraph.paragraph_format.keep_with_next = True
            align = profile.get("title_align", "center")
            paragraph.alignment = {"right": WD_ALIGN_PARAGRAPH.RIGHT, "left": WD_ALIGN_PARAGRAPH.LEFT,
                                   "justify": WD_ALIGN_PARAGRAPH.JUSTIFY}.get(align, WD_ALIGN_PARAGRAPH.CENTER)
            for run in paragraph.runs:
                _font(run, profile["title_size"], True, tuple(profile.get("title_color", profile["accent"])), profile.get("font_name", "Arial"))
        elif is_heading:
            stats["headings"] += 1
            paragraph.paragraph_format.space_before = Pt(11)
            paragraph.paragraph_format.space_after = Pt(6)
            paragraph.paragraph_format.keep_with_next = True
            align = profile.get("heading_align", "right")
            paragraph.alignment = {"center": WD_ALIGN_PARAGRAPH.CENTER, "left": WD_ALIGN_PARAGRAPH.LEFT,
                                   "justify": WD_ALIGN_PARAGRAPH.JUSTIFY}.get(align, WD_ALIGN_PARAGRAPH.RIGHT)
            for run in paragraph.runs:
                _font(run, profile["heading_size"], True, tuple(profile.get("heading_color", profile["accent"])), profile.get("font_name", "Arial"))
        elif is_list:
            stats["list_items"] += 1
            paragraph.paragraph_format.right_indent = Cm(0.35)
            paragraph.paragraph_format.keep_together = True
            for run in paragraph.runs:
                _font(run, profile["font_size"], color=tuple(profile.get("body_color", (38,50,56))),
                      font_name=profile.get("font_name", "Arial"))
        elif role == "caption":
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            paragraph.paragraph_format.space_before = Pt(4)
            paragraph.paragraph_format.space_after = Pt(8)
            for run in paragraph.runs:
                _font(run, max(9, profile["font_size"] - 1), False,
                      tuple(profile.get("body_color", (70,80,90))), profile.get("font_name", "Arial"))
        elif role == "quote":
            paragraph.paragraph_format.right_indent = Cm(0.7)
            paragraph.paragraph_format.left_indent = Cm(0.4)
            for run in paragraph.runs:
                _font(run, profile["font_size"], False,
                      tuple(profile.get("body_color", (38,50,56))), profile.get("font_name", "Arial"))
                run.italic = True
        elif role in ("table_candidate", "table_row_candidate"):
            # Keep table conversion opt-in; never infer a destructive layout change.
            paragraph.paragraph_format.right_indent = Cm(0.25)
            paragraph.paragraph_format.keep_together = True
            for run in paragraph.runs:
                _font(run, profile["font_size"], color=tuple(profile.get("body_color", (38,50,56))),
                      font_name=profile.get("font_name", "Arial"))
        else:
            align = profile.get("paragraph_align", "right")
            paragraph.alignment = {"center": WD_ALIGN_PARAGRAPH.CENTER, "left": WD_ALIGN_PARAGRAPH.LEFT,
                                   "justify": WD_ALIGN_PARAGRAPH.JUSTIFY}.get(align, WD_ALIGN_PARAGRAPH.RIGHT)
            for run in paragraph.runs:
                _font(run, profile["font_size"], color=tuple(profile.get("body_color", (38,50,56))),
                      font_name=profile.get("font_name", "Arial"))

    if convert_to_tables:
        stats["converted_paragraphs"] = convert_labeled_blocks(doc, rtl=rtl, profile=profile)

    if format_tables:
        for table_index, table in enumerate(doc.tables):
            table.alignment = WD_TABLE_ALIGNMENT.CENTER
            try:
                table.style = "Table Grid"
            except Exception:
                pass
            table_decision = next((item for item in semantic_plan.get("table_decisions", [])
                                   if item.get("table_index") == table_index), None)
            header_is_confident = table_decision is None or table_decision.get("decision") == "apply_table_header_style"
            for row_index, row in enumerate(table.rows):
                for cell in row.cells:
                    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
                    _borders(cell, profile.get("table_border", "C6D2DC"))
                    if row_index == 0 and header_is_confident:
                        _shade(cell, profile["table_fill"])
                    for paragraph in cell.paragraphs:
                        if rtl:
                            _set_rtl(paragraph)
                        paragraph.paragraph_format.space_after = Pt(2)
                        for run in paragraph.runs:
                            _font(run, profile.get("table_font_size", 10), row_index == 0 and header_is_confident,
                                  tuple(profile.get("table_header_text", profile["accent"])) if row_index == 0 else tuple(profile.get("body_color", (38,50,56))),
                                  profile.get("font_name", "Arial"))

    # Add only a footer to an empty footer paragraph; never overwrite existing text.
    for section in doc.sections:
        footer = section.footer
        if footer and footer.paragraphs and not any(p.text.strip() for p in footer.paragraphs):
            p = footer.paragraphs[0]
            p.text = "نسخة منسقة آليًا — يرجى مراجعة البيانات قبل الاعتماد"
            if rtl:
                _set_rtl(p)
            for run in p.runs:
                _font(run, 8, False, (110, 110, 110))

    doc.core_properties.comments = (
        "تم تطبيق تنسيق محلي دون إعادة صياغة النصوص أو تغيير القيم. "
        "يجب مراجعة الملف قبل الاعتماد الرسمي."
    )
    # Run one conservative repair pass, then assess the repaired candidate.
    from auto_format_repair import repair_formatting_safely
    stats["auto_repair_report"] = repair_formatting_safely(doc, profile, rtl=rtl)
    # Assess the candidate in memory after the repair and before saving DOCX.
    from quality_assessment import evaluate_format_quality
    from feedback_learning import get_profile_feedback_summary
    stats["quality_report"] = evaluate_format_quality(doc, profile, rtl=rtl)
    stats["quality_report"]["learned_preferences"] = preference_report
    stats["feedback_profile_key"] = feedback_profile_key
    stats["profile_feedback"] = get_profile_feedback_summary(feedback_profile_key)
    stats["quality_report"]["feedback_summary"] = stats["profile_feedback"]
    if stats["quality_report"]["score"] < 75:
        stats["warnings"].append(
            "تقييم جودة التنسيق أقل من 75/100؛ راجع توصيات الجودة قبل اعتماد الملف."
        )
    destination.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(destination))

    # Generate a matching styled HTML counterpart beside the Word output.
    try:
        from html_pipeline import export_docx_as_styled_html
        html_path = destination.with_suffix(".html")
        export_docx_as_styled_html(destination, html_path, profile, title=destination.stem, rtl=rtl)
        stats["html_output"] = str(html_path)
    except Exception as exc:
        stats["html_output"] = None
        stats["warnings"].append("تعذر إنشاء نسخة HTML المصاحبة: " + str(exc))

    check = Document(str(destination))
    after = _content_signature(check)
    stats["content_verified"] = before == after
    if not stats["content_verified"]:
        stats["warnings"].append(
            "اختلف استخراج النص بعد الحفظ؛ راجع المستندين يدويًا قبل الاعتماد."
        )
    stats["warnings"].append(
        "تم تحويل مجموعات العناوين والقيم الواضحة فقط عند تفعيل الخيار؛ راجع ملاءمة الجداول الناتجة."
        if convert_to_tables else "لم يتم تحويل الفقرات إلى جداول لأن الخيار غير مفعّل."
    )
    stats["warnings"].append(
        "قد لا تحتفظ python-docx بكل خصائص Word المتقدمة مثل SmartArt والماكرو وبعض الأشكال والحقول."
    )
    # Auditable end-to-end report built only from measured pipeline outputs.
    quality = stats.get("quality_report") or {}
    stats["intelligence_report"] = {
        "engine": "word_ai_specialist_orchestrator_v1",
        "specialization": "تنسيق ملفات Word فقط",
        "offline": True,
        "stages": [
            {"id": "understand", "label": "فهم نوع المستند ومحتواه", "status": "completed" if stats.get("document_intelligence") else "partial", "result": stats.get("document_type", "غير محدد")},
            {"id": "structure", "label": "تحليل بنية الفقرات والجداول", "status": "completed" if stats.get("structure_understanding") else "partial", "paragraphs": len(doc.paragraphs), "tables": len(doc.tables)},
            {"id": "select_style", "label": "اختيار القالب والتفضيلات", "status": "completed", "profile": profile.get("label"), "recommendation": stats.get("style_recommendation")},
            {"id": "format", "label": "تطبيق التنسيق", "status": "completed", "headings": stats.get("headings", 0), "list_items": stats.get("list_items", 0)},
            {"id": "repair", "label": "إصلاح عيوب التنسيق القابلة للقياس", "status": "completed", "actions": (stats.get("auto_repair_report") or {}).get("actions", [])},
            {"id": "evaluate", "label": "تقييم جودة النتيجة", "status": "completed" if quality else "partial", "score": quality.get("score"), "label_result": quality.get("label"), "recommendations": quality.get("recommendations", [])},
            {"id": "integrity", "label": "التحقق من الحفاظ على المحتوى", "status": "passed" if stats.get("content_verified") else "needs_review"},
        ],
        "quality_score": quality.get("score"),
        "content_verified": bool(stats.get("content_verified")),
        "requires_human_review": (not bool(stats.get("content_verified"))) or bool(stats.get("warnings")) or int(quality.get("score", 0) or 0) < 75,
        "learning": {"style_feedback_profile": feedback_profile_key, "learned_preferences_applied": preference_report, "semantic_feedback_available": bool(semantic_feedback)},
        "honest_capability_note": "نظام متخصص هجين للتحليل والتنسيق والتعلم من الأمثلة والتصحيحات؛ ليس نموذجًا توليديًا عامًا ولا يدّعي فهمًا بشريًا كاملًا.",
    }
    return stats
