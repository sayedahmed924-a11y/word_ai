"""Explainable offline Arabic document intelligence (analysis only).

Detects document family, heading hierarchy, list groups, captions, table schemas,
and likely layout profile. It never edits source text or stores document content.
"""
from __future__ import annotations
import re
from collections import Counter
from docx.text.paragraph import Paragraph
from docx.table import Table

_TYPES = {
    "مستند شؤون طلاب": {
        "strong": ("شؤون الطلاب", "بيانات الطالب", "بيانات الطلاب", "اسم الطالب", "رقم الطالب", "الرقم الجامعي", "إفادة قيد", "حالة القيد", "الفرقة الدراسية", "بيان حالة"),
        "words": ("الطالب", "الطلاب", "القيد", "الفرقة", "القسم", "النتيجة", "التخصص", "الكلية"),
    },
    "كشف بيانات": {
        "strong": ("كشف أسماء", "كشف درجات", "الرقم الجامعي", "بيان الدرجات", "أسماء الطلاب"),
        "words": ("الاسم", "الكود", "الرقم", "المجموع", "التقدير", "الدرجة", "المادة", "الحالة"),
    },
    "مستند مالي": {
        "strong": ("إيصال سداد", "بيان المصروفات", "المستحقات المالية", "إذن دفع", "كشف حساب"),
        "words": ("رسوم", "مبلغ", "إجمالي", "خصم", "مدفوع", "متبقي", "جنيه", "توريد", "سداد"),
    },
    "محضر اجتماع": {
        "strong": ("محضر اجتماع", "جدول الأعمال", "محضر الجلسة"),
        "words": ("الحضور", "الغياب", "التوصيات", "القرارات", "الجلسة", "انعقد", "المناقشة"),
    },
    "تقرير إداري": {
        "strong": ("التقرير الإداري", "تقرير عن", "تقرير متابعة"),
        "words": ("تقرير", "ملخص", "توصيات", "نتائج", "الإجراءات", "مقدمة", "خاتمة", "المؤشرات"),
    },
    "خطاب رسمي": {
        "strong": ("السيد الأستاذ", "تحية طيبة وبعد", "نحيط سيادتكم علما", "وتفضلوا بقبول"),
        "words": ("السيد", "السادة", "تحية", "الموضوع", "يرجى", "سيادتكم", "وتفضلوا", "المرفقات"),
    },
}
_TABLE_HEADERS = {
    "كشف بيانات": {"الاسم", "اسم الطالب", "الرقم الجامعي", "الكود", "الدرجة", "التقدير", "المجموع"},
    "مستند شؤون طلاب": {"اسم الطالب", "الرقم الجامعي", "الفرقة", "القسم", "حالة القيد", "النتيجة"},
    "مستند مالي": {"البيان", "المبلغ", "المدفوع", "المتبقي", "الخصم", "الإجمالي"},
    "محضر اجتماع": {"م", "الاسم", "التوقيع", "الصفة", "الحضور"},
}
_AR_ORDINAL = ("أولاً", "ثانياً", "ثالثاً", "رابعاً", "خامساً", "سادساً", "سابعاً", "ثامناً", "تاسعاً", "عاشراً")
_BULLET = re.compile(r"^\s*(?:[•●▪◦‣⁃*]|[-–—])\s+")
_NUMBER = re.compile(r"^\s*(?:\d{1,3}|[٠-٩]{1,3})\s*[.)、-]\s*\S")
_CAPTION = re.compile(r"^\s*(?:شكل|جدول|صورة|رسم|مخطط)\s*(?:رقم)?\s*[0-9٠-٩]+", re.I)
_SECTION = re.compile(r"^\s*(الباب|الفصل|القسم|المادة|الملحق|الجزء|المبحث)\s*([0-9٠-٩IVXivx.-]*)", re.I)
_SENTENCE_END = re.compile(r"[.!؟؛]\s*$")
_LABEL = re.compile(r"^\s*[^:：=]{2,38}\s*[:：=]\s*\S")

def _norm(value):
    value = str(value or "").casefold()
    value = re.sub(r"[\u064b-\u065f\u0670\u0640]", "", value)
    value = value.translate(str.maketrans({"أ":"ا","إ":"ا","آ":"ا","ى":"ي","ؤ":"و","ئ":"ي"}))
    return re.sub(r"\s+", " ", value).strip()

def _blocks(document):
    """Preserve paragraph/table order from the DOCX body."""
    for node in document.element.body.iterchildren():
        if node.tag.endswith("}p"):
            yield ("paragraph", Paragraph(node, document))
        elif node.tag.endswith("}tbl"):
            yield ("table", Table(node, document))

def _cell_kind(value):
    """Infer a coarse column data type without retaining or changing cell values."""
    raw = str(value or "").strip()
    if not raw:
        return "empty"
    compact = raw.replace(" ", "")
    if re.fullmatch(r"[\d٠-٩۰-۹]+(?:[.,٫][\d٠-٩٩۰-۹]+)?%?", compact):
        return "percentage" if compact.endswith("%") else "number"
    if re.fullmatch(r"[\d٠-٩۰-۹]{1,4}[/\-][\d٠-٩۰-۹]{1,2}[/\-][\d٠-٩۰-۹]{1,4}", compact):
        return "date"
    if re.fullmatch(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", raw):
        return "email"
    if re.fullmatch(r"(?:\+?[\d٠-٩۰-۹][\d٠-٩۰-۹\s()-]{6,})", raw):
        return "phone_or_id"
    if re.fullmatch(r"[\d٠-٩۰-۹A-Za-z/_-]{4,}", compact) and re.search(r"\d", compact):
        return "identifier"
    if any(token in raw for token in ("جنيه", "ريال", "دولار", "درهم", "£", "$", "€")):
        return "currency"
    return "text"


def _table_info(table, index):
    rows = [[str(cell.text or "").strip() for cell in row.cells] for row in table.rows]
    known = {"الاسم","اسم الطالب","الرقم الجامعي","الكود","الدرجة","التقدير","المجموع",
             "الفرقة","القسم","حالة القيد","النتيجة","البيان","المبلغ","المدفوع",
             "المتبقي","الخصم","الإجمالي","التاريخ","الهاتف","التوقيع","الصفة","الحضور",
             "رقم الجلوس","رقم الطالب","المادة","الساعات المعتمدة","التقدير العام"}
    header_row = None
    header_hits = []
    for row_index, row in enumerate(rows[:5]):
        normalized = [_norm(x).strip(" :：") for x in row if x.strip()]
        hits = [x for x in normalized if x in known]
        # Prefer a row with several recognized labels; do not assume the first row is a header.
        if len(set(hits)) > len(header_hits):
            header_hits = list(dict.fromkeys(hits))
            header_row = row_index if hits else None

    width = max((len(row) for row in rows), default=0)
    column_profiles = []
    for col_index in range(width):
        values = [row[col_index] if col_index < len(row) else ""
                  for row_index, row in enumerate(rows) if row_index != header_row]
        nonempty = [value for value in values if value.strip()]
        kinds = Counter(_cell_kind(value) for value in nonempty)
        dominant = kinds.most_common(1)[0][0] if kinds else "empty"
        ratio = round(kinds[dominant] / len(nonempty), 2) if nonempty else 0
        header = (rows[header_row][col_index] if header_row is not None
                  and col_index < len(rows[header_row]) else "")
        header_norm = _norm(header)
        if dominant in ("number", "phone_or_id") and any(token in header_norm for token in ("رقم", "كود", "معرف", "id")):
            dominant = "identifier"
        column_profiles.append({
            "column": col_index + 1,
            "header": header,
            "inferred_type": dominant if ratio >= .7 else "mixed",
            "type_confidence": ratio,
            "nonempty_cells": len(nonempty),
        })

    row_widths = [len(row) for row in rows]
    return {
        "table": index,
        "rows": len(rows),
        "columns": width,
        "header_candidates": header_hits[:10],
        "header_row_candidate": header_row,
        "header_confidence": round(min(1.0, len(header_hits) / 3), 2),
        "empty_rows": sum(not any(value.strip() for value in row) for row in rows),
        "empty_cells": sum(not value.strip() for row in rows for value in row),
        "column_profiles": column_profiles,
        "inconsistent_row_widths": len(set(row_widths)) > 1 if row_widths else False,
        "merged_cell_hint": any(len(set(row)) < len(row) for row in rows if row),
    }

def _paragraph_role(text, index, previous="", following=""):
    raw = str(text or "").strip()
    s = _norm(raw)
    if not raw:
        return "blank", 1.0, "فقرة فارغة"
    if _BULLET.match(raw):
        return "bullet_item", .99, "علامة تعداد صريحة"
    if _NUMBER.match(raw):
        return "numbered_item", .99, "ترقيم رقمي صريح"
    if any(s.startswith(_norm(x)) for x in _AR_ORDINAL) and len(s.split()) > 2:
        return "numbered_item", .94, "ترتيب لفظي عربي"
    # Detect repeated list-like sentences using parallel starts or connectors.
    connectors = ("يتم ", "يجب ", "يلتزم ", "يشترط ", "على الطالب ", "أولا ", "ثانيا ", "ثالثا ")
    if any(s.startswith(_norm(x)) for x in connectors) and len(s.split()) <= 24:
        prev, nxt = _norm(previous), _norm(following)
        if any(prev.startswith(_norm(x)) for x in connectors) or any(nxt.startswith(_norm(x)) for x in connectors):
            return "implicit_list_item", .83, "توازٍ لغوي مع بند مجاور دون علامة تعداد"
    if _CAPTION.match(raw):
        return "caption", .98, "بادئة تسمية شكل أو جدول"
    if _SECTION.match(raw):
        return "heading_level_1", .97, "بادئة باب أو فصل أو مادة"
    if s.rstrip(" :：") in {_norm(x) for x in ("مقدمة","تمهيد","الخاتمة","النتائج","التوصيات","المرفقات","الحضور","القرارات","جدول الأعمال","الهدف","النطاق")}:
        return "heading", .95, "عنوان قسم معروف"
    if _LABEL.match(raw) and len(raw) <= 120:
        return "label_value", .82, "حقل مسمى وقيمة"
    words = s.split()
    if len(words) <= 9 and len(raw) <= 85 and not _SENTENCE_END.search(raw):
        if raw.endswith((":", "：")) or (len(words) <= 6 and not re.search(r"[،؛.!؟]", raw)):
            return "heading_candidate", .72, "عبارة قصيرة مستقلة"
    if index == 0 and len(words) <= 8 and len(raw) <= 100:
        return "title_candidate", .68, "أول فقرة قصيرة"
    return "paragraph", .88 if _SENTENCE_END.search(raw) else .72, "صياغة فقرة عادية"

def analyze_document(document, filename=""):
    blocks = list(_blocks(document))
    paragraphs = [obj for kind, obj in blocks if kind == "paragraph"]
    nonempty = [p for p in paragraphs if p.text.strip()]
    all_text = []
    table_infos = []
    for i, (kind, obj) in enumerate(blocks, 1):
        if kind == "paragraph":
            if obj.text.strip():
                all_text.append(obj.text.strip())
        else:
            info = _table_info(obj, len(table_infos)+1)
            table_infos.append(info)
            all_text.extend(cell.text for row in obj.rows for cell in row.cells)
    text = _norm(" ".join(all_text))
    file_hint = _norm(filename)
    scores, evidence = {}, {}
    for label, rules in _TYPES.items():
        points, reasons = 0.0, []
        for phrase in rules["strong"]:
            if _norm(phrase) in text:
                points += 3.0
                reasons.append("عبارة مميزة: " + phrase)
        for word in rules["words"]:
            if _norm(word) in text:
                points += .65
                reasons.append("مؤشر لغوي: " + word)
        headers = sorted({_norm(x) for t in table_infos for x in t["header_candidates"]} & {_norm(x) for x in _TABLE_HEADERS.get(label, set())})
        if headers:
            points += min(4.0, 1.15*len(headers))
            reasons.append("رؤوس أعمدة: " + "، ".join(headers[:5]))
        if label == "كشف بيانات" and any(t["rows"] >= 3 and t["columns"] >= 3 for t in table_infos):
            points += 1.2
            reasons.append("جدول متعدد الصفوف والأعمدة")
        if label in ("كشف بيانات","مستند شؤون طلاب") and any(x in file_hint for x in ("كشف","درجات","طلاب")):
            points += .35
        scores[label], evidence[label] = round(points,3), reasons[:8]
    ranked = sorted(scores.items(), key=lambda x:x[1], reverse=True)
    best, top = ranked[0] if ranked else ("مستند عام",0)
    second = ranked[1][1] if len(ranked)>1 else 0
    total = sum(scores.values())
    confidence = top/total if total else 0
    review = top < 2.6 or top-second < .8 or confidence < .34
    selected = "مستند عام" if review else best

    # Build ordered outline and conservative heading levels.
    outline, roles = [], []
    heading_stack = []
    nonempty_index = 0
    raw_paras = [p.text for p in paragraphs]
    for paragraph_index, p in enumerate(paragraphs):
        raw = p.text.strip()
        prev = next((paragraphs[j].text.strip() for j in range(paragraph_index-1, -1, -1) if paragraphs[j].text.strip()), "")
        nxt = next((paragraphs[j].text.strip() for j in range(paragraph_index+1, len(paragraphs)) if paragraphs[j].text.strip()), "")
        idx = nonempty_index if raw else -1
        role, conf, why = _paragraph_role(raw, idx, prev, nxt)
        if raw:
            nonempty_index += 1
        first_nonempty = not any(item.get("role") == "title" for item in roles)
        if first_nonempty and role in ("title_candidate", "heading_candidate") and raw:
            role, conf = "title", .84
        elif role == "title_candidate":
            role, conf = "title", .84
        elif role == "heading_candidate":
            next_role = _paragraph_role(nxt, idx+1, raw, "")[0] if nxt else ""
            if next_role == "paragraph":
                role, conf = "heading", .84
        if role == "heading_level_1":
            level = 1
        elif role == "heading":
            level = 2 if heading_stack else 1
        else:
            level = None
        if level:
            heading_stack = [x for x in heading_stack if x["level"] < level]
            heading_stack.append({"text":raw[:100],"level":level})
        roles.append({"text_preview":raw[:90],"role":role,"confidence":round(conf,2),"reason":why})
        if role in ("title","heading","heading_level_1"):
            outline.append({"text":raw[:100],"level":level or 1,"role":role})
    counts = Counter(x["role"] for x in roles)
    list_runs, run = [], []
    for item in roles:
        if item["role"] in ("bullet_item","numbered_item","implicit_list_item"):
            run.append(item)
        else:
            if len(run)>=2:
                list_runs.append({"items":len(run),"types":dict(Counter(x["role"] for x in run))})
            run=[]
    if len(run)>=2:
        list_runs.append({"items":len(run),"types":dict(Counter(x["role"] for x in run))})

    template_map = {
        "مستند شؤون طلاب":"official", "كشف بيانات":"data", "مستند مالي":"data",
        "محضر اجتماع":"minutes", "تقرير إداري":"report", "خطاب رسمي":"official",
        "مستند عام":"official",
    }
    template = template_map[selected]
    recommendations = []
    if table_infos:
        recommendations.append("تنسيق رؤوس الجداول وحدودها مع الحفاظ على ترتيب الصفوف والخلايا.")
        if any(t["empty_rows"] for t in table_infos):
            recommendations.append("مراجعة الصفوف الفارغة قبل الطباعة دون حذفها تلقائيًا.")
    if any(t.get("empty_cells", 0) for t in table_infos):
        recommendations.append("مراجعة الخلايا الفارغة في الجداول؛ لم يتم حذفها أو ملؤها تلقائيًا.")
    if any(t.get("inconsistent_row_widths") for t in table_infos):
        recommendations.append("يوجد اختلاف في عدد الخلايا بين بعض صفوف الجداول؛ يلزم فحص التخطيط قبل الطباعة.")
    if any(any(c.get("inferred_type") == "mixed" for c in t.get("column_profiles", [])) for t in table_infos):
        recommendations.append("بعض أعمدة الجداول تحتوي أنواع بيانات مختلطة؛ راجع محاذاتها وتنسيقها.")
    if counts["implicit_list_item"]:
        recommendations.append("مراجعة البنود المتوازية لغويًا وتحويلها إلى تعداد بعد موافقة المستخدم.")
    if counts["heading"] or counts["heading_level_1"]:
        recommendations.append("تطبيق مستويات عناوين متدرجة وفق التسلسل المكتشف.")
    if counts["caption"]:
        recommendations.append("ربط تسميات الأشكال والجداول بصريًا بالعناصر القريبة منها.")
    if review:
        recommendations.append("الأدلة غير كافية: استخدام القالب العام وطلب مراجعة النوع قبل اعتماد التنسيق.")
    return {
        "document_type":selected, "detected_type_candidate":best,
        "confidence":round(confidence,4), "needs_review":review,
        "reason":"اختيار محافظ مبني على العبارات ومؤشرات الجداول." if not review else "الأدلة متقاربة أو ضعيفة؛ تم اختيار قالب عام آمن.",
        "ranking":[{"type":k,"score":v,"evidence":evidence[k]} for k,v in ranked[:4]],
        "recommended_template":template,
        "structure":{
            "paragraph_count":len(paragraphs),"nonempty_paragraph_count":len(nonempty),
            "table_count":len(table_infos),"tables":table_infos,
            "role_counts":dict(counts),"outline":outline[:80],
            "list_groups":list_runs[:40],
        },
        "paragraph_analysis":roles[:500],
        "recommendations":recommendations,
        "text_modified":False,
    }
