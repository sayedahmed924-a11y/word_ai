"""Lightweight offline Arabic linguistic feature analysis.

This is a deterministic helper for document understanding, not a generative
language model. It never changes or stores source text.
"""
from __future__ import annotations
import re

_DIACRITICS = re.compile(r"[\\u064b-\\u065f\\u0670\\u0640]")
_WORDS = re.compile(r"[\\u0600-\\u06ff]+|[A-Za-z]+|[0-9٠-٩]+")
_SENTENCE_END = re.compile(r"[.!؟?؛]+\\s*$")

_MARKERS = {
    "definition": ("يقصد ب", "يعرف", "تعرف", "هو عبارة عن", "هي عبارة عن", "يعني"),
    "cause": ("بسبب", "نظرا ل", "نتيجة ل", "حيث ان", "لما كان", "لأن", "لان"),
    "effect": ("لذلك", "وبالتالي", "ومن ثم", "مما ادى الى", "يترتب على ذلك", "وعليه"),
    "contrast": ("لكن", "ولكن", "غير ان", "على الرغم من", "بالمقابل", "بينما"),
    "condition": ("اذا", "إن", "ان", "في حالة", "بشرط", "ما لم"),
    "addition": ("بالاضافة الى", "فضلا عن", "كذلك", "ايضا", "كما"),
    "sequence": ("اولا", "ثانيا", "ثالثا", "اخيرا", "لاحقا", "بعد ذلك", "قبل ذلك"),
    "purpose": ("بهدف", "من اجل", "لكي", "حتى يتم", "الغرض من"),
    "example": ("مثلا", "على سبيل المثال", "ومن امثلة ذلك"),
    "conclusion": ("خلاصة القول", "نستنتج", "يتضح مما سبق", "وبناء عليه"),
}
_QUESTION = ("هل ", "ما ", "ماذا ", "كيف ", "متى ", "اين ", "لماذا ", "كم ", "أي ", "اي ")
_COMMAND = ("يرجى ", "يجب ", "يلزم ", "يتعين ", "على الطالب ", "على السادة ", "يرجى من ")
_PRONOUNS = ("هو", "هي", "هم", "هن", "هذا", "هذه", "ذلك", "تلك", "الذي", "التي", "الذين")
_VERB_HINTS = ("يتم", "تم", "يقوم", "تقوم", "يكون", "تكون", "يجب", "يلتزم", "يلتزم", "اعتمد", "يقدم", "تقدم", "يسمح", "يمنع", "يحق", "يجوز")

def normalize_arabic(text):
    value = str(text or "").strip().casefold()
    value = _DIACRITICS.sub("", value)
    value = value.translate(str.maketrans({"أ":"ا", "إ":"ا", "آ":"ا", "ى":"ي", "ؤ":"و", "ئ":"ي", "ة":"ه"}))
    return re.sub(r"\\s+", " ", value)

def _starts(text, phrases):
    return next((phrase for phrase in phrases if text.startswith(phrase)), None)

def analyze_arabic_sentence(text):
    """Return explainable lexical, grammatical and discourse cues."""
    raw = str(text or "").strip()
    normalized = normalize_arabic(raw)
    tokens = _WORDS.findall(normalized)
    words = [w for w in tokens if re.search(r"[\\u0600-\\u06ff]", w)]
    discourse = []
    for label, phrases in _MARKERS.items():
        hit = next((p for p in phrases if p in normalized), None)
        if hit:
            discourse.append({"function": label, "marker": hit})
    sentence_type = "statement"
    if raw.endswith(("؟", "?")) or _starts(normalized, _QUESTION):
        sentence_type = "question"
    elif _starts(normalized, _COMMAND):
        sentence_type = "instruction"
    elif _starts(normalized, ("لا يجوز", "يحظر", "يمنع", "غير مسموح")):
        sentence_type = "prohibition"
    elif _starts(normalized, ("يعرف", "يقصد ب", "هو عبارة عن", "هي عبارة عن")):
        sentence_type = "definition"
    elif _starts(normalized, ("مثلا", "على سبيل المثال")):
        sentence_type = "example"
    has_verb_hint = any(w in words for w in _VERB_HINTS)
    has_pronoun = any(w in words for w in _PRONOUNS)
    has_finite_punctuation = bool(_SENTENCE_END.search(raw))
    has_numeric = bool(re.search(r"[0-9٠-٩]", raw))
    has_colon = ":" in raw or "：" in raw
    complete_sentence = (
        len(words) >= 5 and (has_verb_hint or has_pronoun or has_finite_punctuation)
    ) or sentence_type in ("question", "instruction", "prohibition", "definition")
    if sentence_type == "statement" and not complete_sentence and len(words) <= 7 and has_colon:
        sentence_type = "label_or_heading"
    return {
        "sentence_type": sentence_type,
        "discourse_functions": discourse,
        "grammar_signals": {
            "word_count": len(tokens),
            "arabic_word_count": len(words),
            "has_verb_hint": has_verb_hint,
            "has_pronoun_or_reference": has_pronoun,
            "has_sentence_punctuation": has_finite_punctuation,
            "has_numeric_value": has_numeric,
            "has_colon": has_colon,
            "looks_like_complete_sentence": complete_sentence,
        },
    }
