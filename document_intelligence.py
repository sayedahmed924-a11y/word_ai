"""Explainable Arabic document-type and structure intelligence.

This is a deterministic, offline analysis layer. It only reads document text;
it never rewrites, normalizes, or stores the source content.
"""
from __future__ import annotations

import re
from collections import Counter

_TYPES = {
    "مستند شؤون طلاب": {
        "strong": ("شؤون الطلاب", "بيانات الطالب", "الرقم الجامعي", "إفادة قيد", "حالة القيد", "الفرقة الدراسية"),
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


def _norm(value: str) -> str:
    value = str(value or "").casefold()
    value = re.sub(r"[\u064b-\u065f\u0670\u0640]", "", value)
    value = value.translate(str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ؤ": "و", "ئ": "ي"}))
    return re.sub(r"\s+", " ", value).strip()


def _document_text(document) -> tuple[list[str], list[list[str]]]:
    paragraphs = [str(p.text or "").strip() for p in document.paragraphs]
    tables = [[str(cell.text or "").strip() for cell in row.cells]
              for table in document.tables for row in table.rows]
    return paragraphs, tables


def analyze_document(document, filename: str = "") -> dict:
    """Return type ranking, structural counts, and conservative next-step advice."""
    paragraphs, rows = _document_text(document)
    nonempty = [p for p in paragraphs if p]
    title = next((p for p in nonempty[:5] if len(p) <= 120), "")
    text = _norm(" ".join(nonempty + [cell for row in rows for cell in row]))
    file_hint = _norm(filename)
    scores: dict[str, float] = {}
    evidence: dict[str, list[str]] = {}
    table_headers = {_norm(cell).strip(" :：") for row in rows[:8] for cell in row}
    for label, rules in _TYPES.items():
        points, reasons = 0.0, []
        for phrase in rules["strong"]:
            term = _norm(phrase)
            if term and term in text:
                points += 3.0
                reasons.append("عبارة مميزة: " + phrase)
        for word in rules["words"]:
            term = _norm(word)
            if term and term in text:
                points += 0.65
                reasons.append("مؤشر لغوي: " + word)
        matched_headers = sorted(table_headers & {_norm(x) for x in _TABLE_HEADERS.get(label, set())})
        if matched_headers:
            points += min(4.0, 1.15 * len(matched_headers))
            reasons.append("رؤوس أعمدة: " + "، ".join(matched_headers[:5]))
        if label == "كشف بيانات" and len(rows) >= 3 and len(table_headers) >= 3:
            points += 1.2
            reasons.append("جدول متعدد الصفوف والأعمدة")
        if label == "محضر اجتماع" and any(x in text for x in ("الحضور", "جدول الاعمال")):
            points += 0.8
        if label == "خطاب رسمي" and any(x in text for x in ("السيد", "السادة")) and len(nonempty) >= 3:
            points += 0.8
        if any(token in file_hint for token in ("كشف", "درجات", "طلاب")) and label in ("كشف بيانات", "مستند شؤون طلاب"):
            points += 0.35
        scores[label] = round(points, 3)
        evidence[label] = reasons[:8]

    ranked = sorted(scores.items(), key=lambda item: item[1], reverse=True)
    best_label, best_score = ranked[0] if ranked else ("مستند عام", 0.0)
    second_score = ranked[1][1] if len(ranked) > 1 else 0.0
    total = sum(scores.values())
    confidence = (best_score / total) if total else 0.0
    margin = best_score - second_score
    needs_review = best_score < 2.6 or margin < 0.8 or confidence < 0.34
    if needs_review:
        selected = "مستند عام"
        reason = "الأدلة غير كافية أو متقاربة؛ تم اختيار قالب عام آمن."
    else:
        selected = best_label
        reason = "اختير النوع من مؤشرات العنوان والمفردات ورؤوس الجداول."

    role_counts = Counter()
    for value in nonempty:
        s = _norm(value)
        if re.match(r"^(?:[•●▪◦*-]|\d+[.)]|[٠-٩]+[.)])\s*", value):
            role_counts["قوائم"] += 1
        elif re.match(r"^(?:الباب|الفصل|القسم|المادة|مقدمة|الخاتمة|التوصيات)\b", s):
            role_counts["عناوين محتملة"] += 1
        elif re.match(r"^(?:شكل|جدول|صورة|رسم)\s*(?:رقم)?\s*[0-9٠-٩]+", s):
            role_counts["تسميات"] += 1
        else:
            role_counts["فقرات"] += 1

    recommendations = []
    if rows:
        recommendations.append("الحفاظ على الجداول الحالية وتنسيق صفوف العناوين دون إعادة بناء البيانات.")
    if role_counts["قوائم"]:
        recommendations.append("مراجعة مستويات التعداد وترقيم القوائم.")
    if role_counts["عناوين محتملة"]:
        recommendations.append("تطبيق أنماط العناوين مع إبقاء نصوصها كما هي.")
    if needs_review:
        recommendations.append("مراجعة نوع المستند والقالب المقترح قبل اعتماد التنسيق.")

    return {
        "document_type": selected,
        "detected_type_candidate": best_label,
        "confidence": round(confidence, 4),
        "needs_review": needs_review,
        "reason": reason,
        "ranking": [{"type": label, "score": score, "evidence": evidence[label]}
                    for label, score in ranked[:4]],
        "structure": {
            "paragraph_count": len(paragraphs),
            "nonempty_paragraph_count": len(nonempty),
            "table_count": len(getattr(document, "tables", [])),
            "table_row_count": len(rows),
            "role_hints": dict(role_counts),
            "title_candidate": title[:120],
        },
        "recommendations": recommendations,
        "text_modified": False,
    }
