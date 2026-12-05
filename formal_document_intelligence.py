"""Explainable Arabic classifier for common official student-affairs documents.

This module proposes semantic roles only. It does not rewrite text or apply
formatting; low-confidence and unknown paragraphs remain review candidates.
"""
from __future__ import annotations

import re
from collections import Counter
from typing import Iterable

ROLE_LABELS = {
    "institution_header": "ترويسة الجهة",
    "recipient": "جهة المخاطبة",
    "greeting": "تحية",
    "subject": "موضوع الخطاب",
    "body": "متن",
    "student_identity": "بيانات الطالب",
    "academic_history": "التاريخ الدراسي",
    "military_legal_basis": "سند قانوني أو تجنيدي",
    "decision": "القرار",
    "attachments_heading": "عنوان المرفقات",
    "attachment_item": "مرفق",
    "signature": "توقيع أو اعتماد",
    "distribution": "جهات الإخطار أو صور",
    "date": "تاريخ",
    "page_marker": "فاصل أو ترقيم",
    "unknown": "يحتاج مراجعة",
}

DOC_TYPES = {
    "transfer_letter": "خطاب تحويل أو تسليم ملف",
    "student_status": "بيان حالة",
    "dismissal_statement": "بيان فصل",
    "military_decision": "قرار أو بيان تجنيد",
    "disciplinary_decision": "قرار تأديبي",
    "official_letter": "خطاب رسمي",
    "mixed_official_bundle": "مجموعة مستندات رسمية",
    "unknown": "مستند غير محدد",
}

def _norm(value: str) -> str:
    value = str(value or "").casefold()
    value = re.sub(r"[\u064b-\u065f\u0670\u0640]", "", value)
    value = value.translate(str.maketrans({"أ":"ا", "إ":"ا", "آ":"ا", "ى":"ي", "ة":"ه"}))
    return re.sub(r"\s+", " ", value).strip()

def _classify_role(text: str) -> tuple[str, float, str]:
    raw = str(text or "").strip()
    value = _norm(raw)
    if not value:
        return "unknown", 0.0, "فقرة فارغة"
    if re.fullmatch(r"[-_=ـ.\s]{3,}", raw):
        return "page_marker", 0.99, "فاصل طباعي صريح"
    if re.search(r"^(مرفقات|المرفقات)\s*[:：-]?", value):
        return "attachments_heading", 0.99, "عنوان مرفقات صريح"
    if re.search(r"^(السيد|الساده|السيد/|الساده/|الي السيد|الي السيده)", value):
        return "recipient", 0.94, "صيغة مخاطبة رسمية"
    if any(x in value for x in ("تحيه طيبه", "تحيه طيبه وبعد", "وبعد")) and len(value) < 100:
        return "greeting", 0.96, "صيغة تحية رسمية"
    if re.search(r"^(قرار|القرار التنفيذي|بيان حاله|بيان فصل|خطاب)", value) and len(value) < 140:
        return "subject", 0.96, "عنوان مستند أو قرار"
    if re.search(r"^(كلية|كليه|جامعة|جامعه|مراقبة الشئون|مراقبه الشئون|ادارة شئون)", value) and len(value) < 150:
        return "institution_header", 0.91, "اسم جهة أو إدارة في موضع ترويسة"
    if re.search(r"^(مرفق|اصل|أصل|عدد|صوره|صورة|نموذج)\b", value) or re.match(r"^[-•]?\s*\d+\s*[-.)]", raw):
        return "attachment_item", 0.91, "صيغة عنصر مرفقات أو قائمة مرقمة"
    if any(x in value for x in ("وتفضلوا بقبول", "مدير شئون", "مدير الشئون", "المختص", "وكيل الكليه", "وكيل الكلية", "رئيس القسم")) and len(value) < 180:
        return "signature", 0.88, "صيغة ختام أو منصب اعتماد"
    if any(x in value for x in ("صوره لمكتب", "صورة لمكتب", "ابلاغ الطالب", "إبلاغ الطالب", "ابلاغ ولي الامر", "ابلاغ الكنترول", "للحفظ بملف الطالب", "صوره للحفظ", "صورة للحفظ")):
        return "distribution", 0.91, "جهة إخطار أو حفظ نسخة"
    if re.search(r"(تاريخ القرار|بتاريخ|جلسة\s*\d|العام الجامعي\s*\d{4})", value):
        return "date", 0.83, "مؤشر تاريخ أو عام جامعي"
    if any(x in value for x in ("المادة ", "القانون رقم", "قانون", "للتجنيد", "الخدمة العسكرية", "مؤجل لسن")):
        return "military_legal_basis", 0.87, "إشارة قانونية أو تجنيدية"
    if any(x in value for x in ("قيد بالسنة", "قيد بالسنه", "قيد بالفرقة", "قيد بالفرقه", "قيد بالمستوى", "قيد بالمستوي", "تقدم لامتحانات", "حصل على معدل", "حصل علي معدل", "راسب", "منقول بمواد", "ايقاف قيد", "إيقاف قيد")):
        return "academic_history", 0.90, "تعبير عن قيد أو نتيجة أو حركة دراسية"
    if any(x in value for x in ("الطالب", "الطالبة", "الجنسية", "من مواليد", "الرقم القومي", "رقم جواز", "محل الميلاد")):
        return "student_identity", 0.86, "بيانات تعريف طالب"
    if any(x in value for x in ("قرر مجلس", "مجازاة الطالب", "الغاء امتحان", "إلغاء امتحان", "فصل الطالب", "يقرر")):
        return "decision", 0.92, "صيغة قرار أو جزاء"
    if any(x in value for x in ("بالاشارة", "بالإشارة", "نتشرف بالاحاطة", "نتشرف بالإحاطة", "تم تسليم الملف", "بناء على الطلب")):
        return "body", 0.82, "صيغة متن مراسلة رسمية"
    return "unknown", 0.35, "لا توجد علامة كافية لتحديد وظيفة الفقرة"

def _document_type(text: str) -> tuple[str, float, list[str]]:
    value = _norm(text)
    scores = {
        "transfer_letter": sum(k in value for k in ("تحويل", "تسليم الملف", "كليتكم", "استكمال اجراءات قيده")),
        "student_status": sum(k in value for k in ("بيان حاله", "بيان حالة", "الطالب لا يزال مقيد", "الرقم الثالثي")),
        "dismissal_statement": sum(k in value for k in ("بيان فصل", "استنفاذ عدد مرات الرسوب", "فرصه استثنائيه")),
        "military_decision": sum(k in value for k in ("قرار ايقاف للتجنيد", "الخدمه العسكريه", "مؤجل لسن", "نموذج 7 جند")),
        "disciplinary_decision": sum(k in value for k in ("مجلس التاديب", "مجلس التأديب", "الغاء امتحانه", "إلغاء امتحانه", "مخالفه")),
        "official_letter": sum(k in value for k in ("السيد/", "تحيه طيبه وبعد", "بالاشاره الى الخطاب")),
    }
    ranked = sorted(scores.items(), key=lambda item: item[1], reverse=True)
    positive = [(key, score) for key, score in ranked if score]
    # "official_letter" is a broad fallback; it must not turn a specific
    # transfer/status/decision document into a mixed bundle by itself.
    if any(key != "official_letter" for key, _ in positive):
        positive = [(key, score) for key, score in positive if key != "official_letter"]
    if not positive:
        return "unknown", 0.30, []
    top_key, top_score = positive[0]
    evidence = [key for key, score in positive if score]
    if len(positive) >= 2 and positive[1][1] >= max(1, top_score - 1):
        return "mixed_official_bundle", 0.78, evidence
    return top_key, min(0.98, 0.66 + 0.08 * top_score), evidence


def _is_document_boundary(text: str) -> bool:
    value = _norm(text)
    return bool(re.match(r"^(بيان حاله|بيان فصل|قرار|القرار التنفيذي|خطاب تحويل|خطاب تسليم|خطاب)", value)) and len(value) < 140

def _paragraph_relation(index: int, role: str, roles: list[str], section_index: int) -> tuple[str, str]:
    previous = roles[index - 1] if index > 0 else None
    following = roles[index + 1] if index + 1 < len(roles) else None
    if role == "attachments_heading":
        return "introduces", "تبدأ بعده قائمة المرفقات التابعة لهذا المستند"
    if role == "attachment_item":
        return "belongs_to_attachments", "عنصر تابع لعنوان المرفقات السابق داخل المستند نفسه"
    if role == "student_identity":
        return "identifies_student", "بيانات تعريف تخص الطالب المذكور في هذا القسم"
    if role == "academic_history":
        return "belongs_to_student_record", "جزء من السجل الدراسي للطالب في هذا القسم"
    if role == "military_legal_basis":
        return "supports_decision", "سند أو مرجع قد يرتبط بقرار لاحق؛ يلزم التحقق من نصه"
    if role == "decision":
        return "decision_in_section", "قرار ضمن المستند الحالي"
    if role == "signature":
        return "closes_or_approves", "اعتماد أو توقيع مرتبط بالمستند الحالي"
    if role == "distribution":
        return "copies_and_notifications", "جهات إخطار أو حفظ نسخ للمستند الحالي"
    if role == "recipient":
        return "addressed_to", "جهة المخاطبة في هذا المستند"
    if role == "greeting":
        return "opening", "افتتاحية الخطاب"
    if role == "subject":
        return "section_title", "عنوان يحدد موضوع المستند أو القسم"
    if role == "body":
        return "explains_subject", "متن يشرح موضوع المستند"
    if role == "date":
        return "dates_section", "تاريخ متعلق بالقسم الحالي ويحتاج مراجعة سياقه"
    return "same_document_section", "فقرة ضمن القسم الحالي"

def analyze_formal_document(paragraphs: Iterable[str]) -> dict:
    """Analyze document/paragraph roles and their local relationships without editing source."""
    values = [str(item or "") for item in paragraphs]
    initial = [_classify_role(value) for value in values]
    roles = [item[0] for item in initial]

    # Split bundles conservatively only at explicit document-title cues.
    sections = []
    current = []
    for index, value in enumerate(values):
        if _is_document_boundary(value) and current:
            sections.append(current)
            current = []
        current.append(index)
    if current:
        sections.append(current)

    section_for = {}
    section_reports = []
    for section_number, indices in enumerate(sections, 1):
        for index in indices:
            section_for[index] = section_number
        section_text = "\n".join(values[index] for index in indices)
        kind, confidence, evidence = _document_type(section_text)
        section_reports.append({
            "section_id": section_number,
            "paragraph_start": indices[0],
            "paragraph_end": indices[-1],
            "document_type": kind,
            "document_type_label": DOC_TYPES[kind],
            "confidence": round(confidence, 2),
            "evidence": evidence,
            "paragraph_count": len(indices),
        })

    rows = []
    for index, value in enumerate(values):
        role, confidence, evidence = initial[index]
        section_number = section_for.get(index, 1)
        relation, relation_explanation = _paragraph_relation(index, role, roles, section_number)
        # An attachment item without a preceding heading in the same section is uncertain.
        section_start = next((s["paragraph_start"] for s in section_reports if s["section_id"] == section_number), 0)
        previous_attachment_heading = any(
            roles[j] == "attachments_heading" and section_for.get(j) == section_number
            for j in range(section_start, index)
        )
        if role == "attachment_item" and not previous_attachment_heading:
            confidence = min(confidence, 0.68)
            evidence = "صيغة قائمة محتملة دون عنوان مرفقات سابق"
            relation = "unlinked_list_item"
            relation_explanation = "لم يُعثر على عنوان مرفقات سابق في القسم نفسه"
        rows.append({
            "paragraph_index": index,
            "section_id": section_number,
            "role": role,
            "label": ROLE_LABELS[role],
            "confidence": round(confidence, 2),
            "evidence": evidence,
            "relation": relation,
            "relation_explanation": relation_explanation,
            "related_to_previous_role": roles[index - 1] if index > 0 and section_for.get(index - 1) == section_number else None,
            "requires_review": confidence < 0.80,
            "source_text_preserved": True,
        })

    counts = Counter(row["role"] for row in rows)
    unique_types = {item["document_type"] for item in section_reports if item["document_type"] != "unknown"}
    if len(unique_types) > 1:
        doc_type, doc_confidence = "mixed_official_bundle", 0.88
    elif section_reports:
        best = max(section_reports, key=lambda item: item["confidence"])
        doc_type, doc_confidence = best["document_type"], best["confidence"]
    else:
        doc_type, doc_confidence = "unknown", 0.30

    return {
        "analyzer": "arabic_formal_document_intelligence_v2",
        "document_type": doc_type,
        "document_type_label": DOC_TYPES[doc_type],
        "document_type_confidence": round(doc_confidence, 2),
        "sections": section_reports,
        "paragraphs": rows,
        "summary": {
            "paragraph_count": len(rows),
            "section_count": len(section_reports),
            "role_counts": dict(counts),
            "needs_review": sum(row["requires_review"] for row in rows) + int(doc_confidence < 0.80),
        },
        "integrity": {"source_text_modified": False, "text_rewritten": False, "paragraph_order_changed": False},
        "policy": {"formatting_is_proposal_only": True, "uncertain_roles_keep_default_style": True},
        "limitations": [
            "تقسيم المستندات يعتمد على عناوين صريحة؛ قد لا يكتشف بداية نموذج بلا عنوان واضح.",
            "العلاقات الدلالية مقترحات سياقية وليست إثباتًا قانونيًا أو إداريًا.",
            "قد يحتاج ربط التوقيع أو السند القانوني إلى مراجعة بشرية.",
        ],
    }
