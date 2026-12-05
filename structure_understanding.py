"""Lightweight Arabic/English paragraph-role understanding.

Classifies each paragraph from its wording, punctuation, layout cues and
neighbouring paragraphs. Analysis only: never edits source text.
"""
from __future__ import annotations
import re
import hashlib
import json
import os
import tempfile
from pathlib import Path
from collections import Counter
from arabic_linguistics import analyze_arabic_sentence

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
    if len(raw) <= 95 and LABEL_VALUE.match(raw):
        label = _norm(LABEL_VALUE.match(raw).group(1))
        if label in {_norm(x) for x in TABLE_HINTS}:
            return {"role":"table_candidate", "confidence":0.84, "reason":"حقل بيانات مسمى وقيمة"}
    if re.match(r"^(?:" + "|".join(SECTION_PREFIXES) + r")\s*\S", s):
        return {"role":"heading", "confidence":0.98, "reason":"بادئة تقسيم مثل الباب أو الفصل"}
    if s.rstrip(" :：") in {_norm(x) for x in HEADING_TERMS}:
        return {"role":"heading", "confidence":0.96, "reason":"عبارة عنوان معروفة"}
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

ROLE_LABELS = {
    "title", "heading", "paragraph", "bullet_item", "numbered_item",
    "list_item", "implicit_list_item", "table_candidate", "table_row_candidate",
    "caption", "quote",
}

def default_role_feedback_path():
    return Path.home() / "Documents" / "WordAIFormatter" / "paragraph_role_feedback.json"

def _hashed_features(text):
    """Privacy-preserving token/character features; raw text is never persisted."""
    normalized = _norm(text)
    words = re.findall(r"[a-z0-9_]+|[\u0600-\u06ff]+", normalized)
    features = set()
    for word in words:
        if len(word) >= 2:
            features.add(hashlib.sha256(("w:" + word).encode("utf-8")).hexdigest()[:20])
    compact = re.sub(r"\s+", "", normalized)
    for n in (3, 4):
        for i in range(max(0, len(compact) - n + 1)):
            features.add(hashlib.sha256(("c:" + compact[i:i+n]).encode("utf-8")).hexdigest()[:20])
    return sorted(features)[:160]

def record_role_correction(text, role, feedback_path=None, previous="", following=""):
    """Store a corrected role and neighbouring context as hashes only.

    Re-correcting the same text in the same context replaces the older label,
    so the user's latest explicit decision wins instead of accumulating
    contradictory examples.
    """
    if role not in ROLE_LABELS or role == "blank":
        raise ValueError("نوع الفقرة غير مدعوم.")
    features = _hashed_features(text)
    if not features:
        raise ValueError("لا يمكن التعلم من فقرة فارغة.")
    previous_features = _hashed_features(previous)
    following_features = _hashed_features(following)
    target = Path(feedback_path) if feedback_path else default_role_feedback_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        data = json.loads(target.read_text(encoding="utf-8")) if target.exists() else {"version":1,"examples":[]}
    except (OSError, ValueError, TypeError):
        data = {"version":1,"examples":[]}
    examples = data.get("examples", [])
    if not isinstance(examples, list):
        examples = []
    # Replace an exact text+context example rather than keeping conflicting labels.
    replaced = False
    for existing in reversed(examples):
        if (isinstance(existing, dict)
                and existing.get("features") == features
                and existing.get("previous_features", []) == previous_features
                and existing.get("following_features", []) == following_features):
            existing["role"] = role
            existing["updated_at_utc"] = __import__("datetime").datetime.now(
                __import__("datetime").timezone.utc
            ).isoformat()
            replaced = True
            break
    if not replaced:
        from datetime import datetime, timezone
        examples.append({
            "features": features,
            "previous_features": previous_features,
            "following_features": following_features,
            "role": role,
            "created_at_utc": datetime.now(timezone.utc).isoformat(),
        })
    data = {"version":2, "examples":examples[-500:]}
    fd, temporary = tempfile.mkstemp(prefix=target.name+".", suffix=".tmp", dir=str(target.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(data, stream, ensure_ascii=False)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, target)
    except Exception:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise
    return {"saved":True, "examples":len(data["examples"]),
            "replaced_existing":replaced,
            "privacy":"يُحفظ تمثيل رقمي للكلمات دون النص الأصلي"}


def get_role_learning_summary(feedback_path=None):
    """Expose aggregate learning state without revealing saved text or hashes."""
    target = Path(feedback_path) if feedback_path else default_role_feedback_path()
    try:
        data = json.loads(target.read_text(encoding="utf-8")) if target.exists() else {}
        examples = data.get("examples", []) if isinstance(data, dict) else []
    except (OSError, ValueError, TypeError):
        examples = []
    if not isinstance(examples, list):
        examples = []
    counts = Counter(
        item.get("role") for item in examples
        if isinstance(item, dict) and item.get("role") in ROLE_LABELS
    )
    return {
        "enabled": True,
        "examples": len(examples),
        "roles": dict(counts),
        "max_examples": 500,
        "privacy": "لا يتم حفظ نص الفقرات؛ تحفظ بصمات رقمية وسياق مجاور فقط",
    }


def _jaccard(left, right):
    left, right = set(left or []), set(right or [])
    if not left and not right:
        return 1.0
    if not left or not right:
        return 0.0
    return len(left & right) / max(1, len(left | right))


def _learned_role(text, examples, previous="", following=""):
    features = _hashed_features(text)
    previous_features = _hashed_features(previous)
    following_features = _hashed_features(following)
    best = None
    for example in examples[-500:]:
        if not isinstance(example, dict) or example.get("role") not in ROLE_LABELS:
            continue
        known = example.get("features", [])
        if not known:
            continue
        target_score = _jaccard(features, known)
        has_context = "previous_features" in example or "following_features" in example
        if has_context:
            previous_score = _jaccard(previous_features, example.get("previous_features", []))
            following_score = _jaccard(following_features, example.get("following_features", []))
            context_score = (previous_score + following_score) / 2
            score = 0.58 * target_score + 0.42 * context_score
            # Context-aware examples require a real match in both the text
            # and its surrounding passage to avoid unrelated overrides.
            accepted = target_score >= 0.12 and context_score >= 0.16 and score >= 0.30
        else:
            score = target_score
            accepted = score >= 0.24
        if accepted and (best is None or score >= best[0]):
            best = (score, example["role"], target_score, has_context)
    if best:
        score, role, target_score, has_context = best
        reason = ("تعلم من تشابه الفقرة وسياقها السابق واللاحق"
                  if has_context else "تصحيح سابق مشابه تعلمه النظام محليًا")
        return {"role":role, "confidence":round(min(0.96, 0.66 + score*0.30), 2),
                "reason":reason}
    return None

_ONNX_MODEL_CACHE = {"path": None, "model": None, "error": None}

def _predict_onnx_role(text, previous="", following="", model_path=None):
    """Use the optional compact ONNX specialist when installed and safely available."""
    candidate = Path(model_path) if model_path else Path(__file__).resolve().parent / "models" / "model_quantized.onnx"
    if not candidate.is_file():
        return None
    key = str(candidate.resolve())
    if _ONNX_MODEL_CACHE["path"] != key:
        _ONNX_MODEL_CACHE.update({"path": key, "model": None, "error": None})
        try:
            from arabic_paragraph_onnx_runtime import ArabicParagraphONNX
            _ONNX_MODEL_CACHE["model"] = ArabicParagraphONNX(candidate)
        except Exception as exc:
            _ONNX_MODEL_CACHE["error"] = str(exc)
    model = _ONNX_MODEL_CACHE.get("model")
    if model is None:
        return None
    try:
        return model.predict(text, previous=previous, following=following)
    except Exception as exc:
        _ONNX_MODEL_CACHE["error"] = str(exc)
        return None


def classify_paragraphs(paragraphs, feedback_path=None, use_onnx=True, onnx_model_path=None,
                        onnx_confidence_threshold=0.82):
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
            role = results[k]["role"]
            heuristic_title = role == "title" and results[k].get("reason") == "أول سطر مستقل قصير في المستند"
            return ((role in ("paragraph", "heading_candidate", "title_candidate") or heuristic_title)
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
        if re.match(r"^(?:شكل|جدول|صورة|رسم)\s*(?:رقم)?\s*[٠-٩0-9]+", s):
            results[i] = {"role":"caption", "confidence":0.91, "reason":"تسمية شكل أو جدول"}
        elif value.strip().startswith(("«", "“", '"')) and value.strip().endswith(("»", "”", '"')):
            results[i] = {"role":"quote", "confidence":0.88, "reason":"نص محاط بعلامات اقتباس"}
    # Optional ONNX specialist: only resolve ambiguous classifications. Explicit
    # bullets, numbering, labels, captions, quotes and detected table groups stay
    # under deterministic rules. Human corrections below always take precedence.
    onnx_applied = 0
    onnx_unavailable_reason = None
    if use_onnx:
        for i, value in enumerate(texts):
            current = results[i]
            role = current.get("role")
            reason = current.get("reason", "")
            ambiguous = (
                role == "paragraph"
                or (role == "title" and reason == "أول سطر مستقل قصير في المستند")
                or (role == "heading" and reason == "عنوان قصير يتبعه نص شارح")
            )
            if not value.strip() or not ambiguous:
                continue
            prediction = _predict_onnx_role(
                value, previous=texts[i-1] if i else "",
                following=texts[i+1] if i+1 < len(texts) else "",
                model_path=onnx_model_path,
            )
            if not prediction:
                onnx_unavailable_reason = _ONNX_MODEL_CACHE.get("error") or "ملف النموذج غير موجود؛ استمر محرك القواعد."
                continue
            predicted_role = prediction.get("role")
            confidence = float(prediction.get("confidence", 0.0))
            if predicted_role in ROLE_LABELS and confidence >= float(onnx_confidence_threshold):
                results[i] = {
                    "role": predicted_role,
                    "confidence": round(confidence, 3),
                    "reason": "تصنيف النموذج العربي المحلي ONNX مع مراعاة السياق",
                    "source": "onnx_int8",
                }
                onnx_applied += 1
    # Apply local corrections only when a previous example is sufficiently similar.
    target = Path(feedback_path) if feedback_path else default_role_feedback_path()
    try:
        learned_data = json.loads(target.read_text(encoding="utf-8")) if target.exists() else {}
        examples = learned_data.get("examples", []) if isinstance(learned_data, dict) else []
    except (OSError, ValueError, TypeError):
        examples = []
    learned_count = 0
    for i, value in enumerate(texts):
        if value.strip():
            learned = _learned_role(
                value, examples,
                previous=texts[i-1] if i else "",
                following=texts[i+1] if i+1 < len(texts) else "",
            )
            if learned:
                results[i] = learned
                learned_count += 1
    # Add transparent linguistic cues so the UI can explain why a sentence
    # reads as a definition, instruction, cause, result, contrast, etc.
    for i, value in enumerate(texts):
        if value.strip():
            results[i]["linguistic_analysis"] = analyze_arabic_sentence(value)
    counts = Counter(item["role"] for item in results)
    linguistic_counts = Counter(
        cue["function"]
        for item in results
        for cue in item.get("linguistic_analysis", {}).get("discourse_functions", [])
    )
    return {"paragraphs":results, "counts":dict(counts),
            "linguistic_function_counts":dict(linguistic_counts),
            "table_groups":sum(1 for item in results if item["role"]=="table_row_candidate")//3,
            "learned_corrections_applied":learned_count,
            "onnx_model_applied":onnx_applied,
            "onnx_model_available":_ONNX_MODEL_CACHE.get("model") is not None,
            "onnx_unavailable_reason":onnx_unavailable_reason}
