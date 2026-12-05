"""Conservative Arabic paragraph-role analysis for offline Word formatting.
Analysis only: source paragraph text is returned unchanged and never rewritten.
No document content is persisted by this module.
"""
from __future__ import annotations
import re
from collections import Counter

_RE_BULLET = re.compile(r"^\s*[•●▪◦‣⁃*-]\s+")
_RE_NUMBER = re.compile(r"^\s*(?:\d{1,3}|[٠-٩]{1,3})\s*[.)、-]\s*\S")
_RE_DATE = re.compile(r"^\s*(?:التاريخ\s*[:：]?\s*)?(?:\d{1,4}[/-]\d{1,2}[/-]\d{1,4}|[٠-٩]{1,4}[/-][٠-٩]{1,2}[/-][٠-٩]{1,4})\s*$")
_RE_REF = re.compile(r"^\s*(?:رقم|عدد|مرجع|الصادر|الوارد)\s*[:：#-]?\s*[\w٠-٩/-]{2,}\s*$")
_RE_LABEL = re.compile(r"^\s*([^:：=]{2,35})\s*[:：=]\s*(\S.*)$")
_END = ("وتفضلوا بقبول", "وتفضلوا بقبول فائق", "مع خالص", "ولسيادتكم جزيل")
_SALUTATIONS = ("السيد", "السادة", "الأستاذ", "السيد الأستاذ", "السيدة")
_CLOSINGS = ("وتفضلوا", "مع خالص", "وتقبلوا", "والسلام عليكم", "شاكرين")
_SIGNATURES = ("مدير", "رئيس", "المختص", "يعتمد", "التوقيع", "مقدمه لسيادتكم")
_SECTION_WORDS = ("مقدمة", "التمهيد", "الهدف", "النطاق", "النتائج", "التوصيات", "الخاتمة", "المرفقات", "أولاً", "ثانياً", "ثالثاً", "رابعاً")

def _text(item):
    return str(getattr(item, "text", item) or "")

def _norm(s):
    s = str(s or "").strip()
    s = re.sub(r"[\u064b-\u065f\u0670\u0640]", "", s)
    return s.translate(str.maketrans({"أ":"ا","إ":"ا","آ":"ا","ى":"ي"})).casefold()

def _features(raw, index, total, previous, following, style_name=""):
    s = raw.strip()
    return {
        "length": len(s), "word_count": len(s.split()), "index": index,
        "is_first": index == 0, "is_last": index == total - 1,
        "ends_colon": s.endswith((":", "：")),
        "ends_sentence": bool(re.search(r"[.!؟؛]\s*$", s)),
        "has_digits": bool(re.search(r"\d|[٠-٩]", s)),
        "has_comma": "،" in s or "," in s,
        "has_label_separator": bool(_RE_LABEL.match(s)),
        "starts_bullet": bool(_RE_BULLET.match(s)),
        "starts_number": bool(_RE_NUMBER.match(s)),
        "style_heading": "heading" in str(style_name).casefold(),
        "previous_short": 0 < len(previous.strip()) <= 70,
        "following_long": len(following.strip()) > 90,
        "normalized": _norm(s),
    }

def classify_paragraphs(paragraphs):
    """Return ordered paragraph roles, confidence, evidence and untouched text."""
    raw_items = list(paragraphs)
    texts = [_text(p) for p in raw_items]
    results = []
    for i, raw in enumerate(texts):
        prev = texts[i-1] if i else ""
        nxt = texts[i+1] if i+1 < len(texts) else ""
        style = getattr(getattr(raw_items[i], "style", None), "name", "")
        f = _features(raw, i, len(texts), prev, nxt, style)
        s, n = raw.strip(), f["normalized"]
        role, confidence, reason = "paragraph", .78, "نص فقرة عادية"
        if not s:
            role, confidence, reason = "blank", 1.0, "فقرة فارغة"
        elif f["starts_bullet"]:
            role, confidence, reason = "bullet_item", .99, "علامة تعداد صريحة"
        elif f["starts_number"]:
            role, confidence, reason = "numbered_item", .99, "ترقيم رقمي صريح"
        elif _RE_DATE.match(s) or n.startswith("التاريخ:") or n.startswith("تحريرا في"):
            role, confidence, reason = "date", .96, "نمط تاريخ"
        elif _RE_REF.match(s):
            role, confidence, reason = "reference_number", .93, "حقل رقم أو مرجع"
        elif any(n.startswith(_norm(x)) for x in _CLOSINGS + _END):
            role, confidence, reason = "closing", .94, "صيغة ختامية"
        elif any(n.startswith(_norm(x)) for x in _SALUTATIONS):
            role, confidence, reason = "salutation", .91, "صيغة مخاطبة"
        elif n.startswith("الموضوع") and (":" in s or "：" in s or len(s.split()) <= 12):
            role, confidence, reason = "subject", .95, "حقل موضوع الخطاب"
        elif n.startswith(("الى:", "إلى:", "من:", "السيد/")):
            role, confidence, reason = "recipient_or_sender", .88, "حقل جهة أو مرسل إليه"
        elif any(n.startswith(_norm(x)) for x in _SIGNATURES) and len(s) <= 100:
            role, confidence, reason = "signature", .84, "مؤشر صفة أو توقيع"
        elif re.match(r"^(شكل|جدول|صورة|رسم)\s*(رقم)?\s*[0-9٠-٩]+", s):
            role, confidence, reason = "caption", .98, "تسمية شكل أو جدول"
        elif f["style_heading"]:
            role, confidence, reason = "heading", .95, "نمط عنوان Word"
        elif any(n.rstrip(" :：") == _norm(x) for x in _SECTION_WORDS):
            role, confidence, reason = "heading", .92, "عنوان قسم معروف"
        elif f["has_label_separator"] and len(s) <= 130:
            role, confidence, reason = "label_value", .87, "حقل مسمى وقيمة"
        elif f["is_first"] and len(s.split()) <= 10 and len(s) <= 100 and not f["ends_sentence"]:
            role, confidence, reason = "title_candidate", .76, "أول فقرة قصيرة؛ تحتاج مراجعة"
        elif len(s.split()) <= 7 and len(s) <= 65 and f["ends_colon"]:
            role, confidence, reason = "heading_candidate", .73, "عبارة قصيرة تنتهي بنقطتين"
        results.append({
            "index": i, "text": raw, "role": role,
            "confidence": confidence, "reason": reason,
            "needs_review": confidence < .85 or role.endswith("_candidate"),
            "features": {k:v for k,v in f.items() if k != "normalized"},
        })
    counts = Counter(x["role"] for x in results)
    groups, current = [], []
    for item in results:
        if item["role"] in {"bullet_item", "numbered_item"}:
            current.append(item["index"])
        else:
            if len(current) >= 2:
                groups.append({"paragraph_indices": current[:]})
            current = []
    if len(current) >= 2:
        groups.append({"paragraph_indices": current[:]})
    return {
        "paragraphs": results, "role_counts": dict(counts),
        "list_groups": groups,
        "text_preserved": all(a == b["text"] for a,b in zip(texts, results)),
        "content_modified": False,
        "review_required": any(x["needs_review"] for x in results),
    }

def correction_record(paragraph, corrected_role):
    """Privacy-conscious learning record: features only, never raw text."""
    allowed = {"title","heading","paragraph","bullet_item","numbered_item","caption",
               "signature","date","subject","salutation","reference_number","label_value","closing"}
    if corrected_role not in allowed:
        raise ValueError("Unsupported paragraph role")
    f = _features(_text(paragraph), 0, 1, "", "")
    f.pop("normalized", None)
    return {"features": f, "label": corrected_role, "schema_version": 1}
