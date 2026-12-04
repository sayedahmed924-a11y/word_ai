"""Lightweight Arabic/English paragraph-role understanding.

Classifies each paragraph from its wording, punctuation, layout cues and
neighbouring paragraphs. Analysis only: never edits source text.
"""
from __future__ import annotations
import re
from collections import Counter

ARABIC_ORDINALS = (
    "اولا", "ثانيا", "ثالثا", "رابعا", "خامسا", "سادسا",
    "سابعا", "ثامنا", "تاسعا", "عاشرا",
)
BULLET_RE = re.compile(r"^\s*([•●▪◦‣⁃*]|[-–—])\s+")
NUMBER_RE = re.compile(r"^\s*(?:\d{1,3}|[٠-٩]{1,3})\s*[.)、-]\s*\S")
ORDINAL_RE = re.compile(r"^\s*(?:" + "|".join(ARABIC_ORDINALS) + r")\s*[:：.)-]?\s*")
HEADING_TERMS = {
    "مقدمة", "التمهيد", "الخاتمة", "النتائج", "التوصيات", "المرفقات",
    "الهدف", "الأهداف", "النطاق", "الإجراءات", "المتطلبات", "الملاحظات",
    "بيانات الطالب", "بيانات الطلاب", "بيانات الرسوم", "جدول الأعمال",
    "الحضور", "القرارات", "البيانات الأساسية", "أسباب الطلب",
}
SECTION_PREFIXES = ("الباب", "الفصل", "القسم", "المادة", "الملحق", "الجزء", "المبحث")
LABEL_VALUE = re.compile(r"^\s*([^:：=]{2,38})\s*[:：=]\s*(\S.*)$")
SENTENCE_END = re.compile(r"[.!؟؛؛:]\s*$")
TABLE_HINTS = {
    "الاسم", "اسم الطالب", "الرقم الجامعي", "رقم الطالب", "الكود",
    "القسم", "الفرقة", "المستوى", "النتيجة", "التقدير", "المجموع",
    "الدرجة", "المادة", "التاريخ", "المبلغ", "المدفوع", "المتبقي",
    "البيان", "الإجمالي", "الهاتف",
}

def _norm(value):
    value = str(value or "").strip().casefold()
    value = re.sub(r"[\u064b-\u065f\u0670\u0640]", "", value)
    value = value.translate(str.maketrans({"أ":"ا","إ":"ا","آ":"ا","ى":"ي","ؤ":"و","ئ":"ي"}))
    return re.sub(r"\s+", " ", value)

def _role(text, index, nonempty_index, previous="", following="", total=1):
    raw = str(text or "").strip()
    s = _norm(raw)
    if not s:
        return {"role":"blank", "confidence":1.0, "reason":"فقرة فارغة"}
    if BULLET_RE.match(raw):
        return {"role":"bullet_item", "confidence":0.99, "reason":"علامة تعداد نقطي"}
    if NUMBER_RE.match(raw):
        return {"role":"numbered_item", "confidence":0.99, "reason":"بادئة ترقيم واضحة"}
    if ORDINAL_RE.match(s) and len(s.split()) > 2:
        return {"role":"numbered_item", "confidence":0.88, "reason":"ترتيب لفظي مثل أولاً وثانياً"}
    if re.match(r"^(?:[-•●▪◦]|\(?[٠-٩0-9]+\)?[.)])\s*$", raw):
        return {"role":"list_item", "confidence":0.85, "reason":"علامة قائمة مستقلة"}
    if re.match(r"^(?:" + "|".join(SECTION_PREFIXES) + r")\s*\S", s):
        return {"role":"heading", "confidence":0.98, "reason":"بادئة تقسيم مثل الباب أو الفصل"}
    if s.rstrip(" :：") in {_norm(x) for x in HEADING_TERMS}:
        return {"role":"heading", "confidence":0.96, "reason":"عبارة عنوان معروفة"}
    if len(raw) <= 95 and LABEL_VALUE.match(raw):
        label = _norm(LABEL_VALUE.match(raw).group(1))
        if label in {_norm(x) for x in TABLE_HINTS}:
            return {"role":"table_candidate", "confidence":0.84, "reason":"حقل بيانات مسمى وقيمة"}
    words = s.split()
    if len(words) <= 9 and len(raw) <= 75 and not SENTENCE_END.search(raw):
        if raw.endswith((":", "：")) or (len(words) <= 6 and not re.search(r"[،؛.!؟]", raw)):
            return {"role":"heading_candidate", "confidence":0.72, "reason":"عبارة قصيرة مستقلة بلا صياغة جملة"}
    if len(words) <= 4 and index == 0:
        return {"role":"title_candidate", "confidence":0.68, "reason":"أول فقرة قصيرة وقد تكون عنوان المستند"}
    if raw.endswith("?") or raw.endswith("؟") or len(words) >= 7:
        return {"role":"paragraph", "confidence":0.91, "reason":"صياغة جملة أو فقرة"}
    if len(words) >= 5 and SENTENCE_END.search(raw):
        return {"role":"paragraph", "confidence":0.88, "reason":"علامات اكتمال الجملة"}
    return {"role":"paragraph", "confidence":0.70, "reason":"النمط الافتراضي الآمن"}

def classify_paragraphs(paragraphs):
    """Return one role record per paragraph, using adjacent context conservatively."""
    texts = [str(getattr(p, "text", p) or "") for p in paragraphs]
    nonempty = [i for i, value in enumerate(texts) if value.strip()]
    position = {idx: n for n, idx in enumerate(nonempty)}
    results = []
    for i, value in enumerate(texts):
        prev = texts[i-1] if i else ""
        nxt = texts[i+1] if i+1 < len(texts) else ""
        n = position.get(i, -1)
        result = _role(value, i, n, prev, nxt, len(nonempty))
        results.append(result)
    # Detect repeated key/value records: several adjacent fields are a table,
    # not independent prose. Do not convert them automatically.
    i = 0
    while i < len(results):
        if results[i]["role"] != "table_candidate":
            i += 1
            continue
        j = i
        while j < len(results) and results[j]["role"] == "table_candidate":
            j += 1
        if j-i >= 3:
            for k in range(i, j):
                results[k] = {"role":"table_row_candidate", "confidence":0.93,
                              "reason":"مجموعة متتابعة من حقول البيانات تصلح لجدول"}
        i = j
    # Promote the first short standalone line only when it looks like a document title.
    first = next((i for i, value in enumerate(texts) if value.strip()), None)
    if first is not None and results[first]["role"] in ("title_candidate", "heading_candidate"):
        results[first] = {"role":"title", "confidence":0.82,
                          "reason":"أول سطر مستقل قصير في المستند"}
    # A short line followed by prose is likely a section heading.
    for i in range(len(results)-1):
        if results[i]["role"] == "heading_candidate" and results[i+1]["role"] == "paragraph":
            results[i] = {"role":"heading", "confidence":0.84,
                          "reason":"عنوان قصير يتبعه نص شارح"}
    # Repeated short, sentence-like fragments often form an unmarked list.
    i = 0
    while i < len(results):
        def is_fragment(k):
            words = _norm(texts[k]).split()
            return (results[k]["role"] in ("paragraph", "heading_candidate")
                    and 2 <= len(words) <= 14
                    and not SENTENCE_END.search(texts[k].strip())
                    and not LABEL_VALUE.match(texts[k].strip()))
        if not is_fragment(i):
            i += 1
            continue
        j = i
        while j < len(results) and is_fragment(j):
            j += 1
        if j - i >= 3:
            for k in range(i, j):
                results[k] = {"role":"implicit_list_item", "confidence":0.73,
                              "reason":"ثلاث عبارات قصيرة متتابعة بصياغة متشابهة"}
        i = max(j, i + 1)
    # Captions and quotations are distinct from body paragraphs.
    for i, value in enumerate(texts):
        s = _norm(value)
        if re.match(r"^(?:شكل|جدول|صورة|رسم)\\s*(?:رقم)?\\s*[٠-٩0-9]+", s):
            results[i] = {"role":"caption", "confidence":0.91, "reason":"تسمية شكل أو جدول"}
        elif value.strip().startswith(("«", "“", '"')) and value.strip().endswith(("»", "”", '"')):
            results[i] = {"role":"quote", "confidence":0.88, "reason":"نص محاط بعلامات اقتباس"}
    counts = Counter(item["role"] for item in results)
    return {"paragraphs":results, "counts":dict(counts),
            "table_groups":sum(1 for item in results if item["role"]=="table_row_candidate")//3}
