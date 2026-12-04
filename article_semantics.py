"""Lightweight Arabic discourse/context analysis for offline article formatting.

This module identifies explicit discourse relations and paragraph continuity.
It is an explainable heuristic layer, not a general-purpose language model.
It never rewrites source text.
"""
from __future__ import annotations

import re
from collections import Counter
from typing import Iterable

_DIACRITICS = re.compile(r"[\u064b-\u065f\u0670\u0640]")
_SENTENCE_SPLIT = re.compile(r"(?<=[.!؟؛])\s+|\n+")
_WORD = re.compile(r"[\u0600-\u06ff]+|[A-Za-z]+|[0-9٠-٩]+")
_NORMALIZE = str.maketrans({"أ":"ا", "إ":"ا", "آ":"ا", "ى":"ي", "ؤ":"و", "ئ":"ي"})

# Ordered longest/most-specific markers first. Markers are evidence, not proof.
_MARKERS = {
    "cause": ("بسبب", "نظرا ل", "نتيجة ل", "يرجع ذلك إلى", "لان", "لأن"),
    "result": ("لذلك", "ولذلك", "ومن ثم", "وبالتالي", "مما يؤدي إلى", "نتيجة لذلك", "لهذا السبب"),
    "contrast": ("على النقيض", "في المقابل", "بالمقابل", "بينما", "في حين", "لكن", "غير أن", "إلا أن"),
    "concession": ("على الرغم من", "رغم ذلك", "ومع ذلك", "بالرغم من"),
    "addition": ("بالإضافة إلى ذلك", "علاوة على ذلك", "فضلا عن", "كما أن", "كذلك", "أيضا"),
    "example": ("على سبيل المثال", "مثلا", "ومن أمثلة ذلك", "ومن ذلك"),
    "explanation": ("بمعنى آخر", "أي أن", "والمقصود بذلك", "بعبارة أخرى", "حيث إن"),
    "sequence": ("في البداية", "أولا", "ثانيا", "ثالثا", "بعد ذلك", "لاحقا", "أخيرا", "ثم"),
    "condition": ("إذا", "إن", "في حال", "بشرط أن", "ما لم"),
    "purpose": ("من أجل", "بهدف", "لكي", "حتى يتم", "بغرض"),
    "summary": ("خلاصة القول", "باختصار", "ومجمل القول", "يمكن إجمال ما سبق"),
    "conclusion": ("وفي الختام", "ختاما", "نستنتج مما سبق", "وبناء على ما تقدم"),
}
_MARKER_INDEX = sorted(
    ((marker, relation) for relation, markers in _MARKERS.items() for marker in markers),
    key=lambda item: len(item[0]), reverse=True,
)

def normalize_arabic(text: str) -> str:
    text = _DIACRITICS.sub("", str(text or "").casefold())
    text = text.translate(_NORMALIZE)
    return re.sub(r"\s+", " ", text).strip()

def split_sentences(text: str) -> list[str]:
    return [part.strip() for part in _SENTENCE_SPLIT.split(str(text or "")) if part.strip()]

def _find_marker(sentence: str) -> tuple[str | None, str | None]:
    normalized = normalize_arabic(sentence)
    for marker, relation in _MARKER_INDEX:
        m = normalize_arabic(marker)
        if re.search(r"(?<![\u0600-\u06ff])" + re.escape(m) + r"(?![\u0600-\u06ff])", normalized):
            return marker, relation
        if re.match(r"^" + re.escape(m) + r"(?=$|[\\s،؛:,.!?؟])", normalized):
            return marker, relation
    return None, None

def analyze_sentence_context(sentence: str, index: int = 0) -> dict:
    raw = str(sentence or "")
    marker, relation = _find_marker(raw)
    words = _WORD.findall(normalize_arabic(raw))
    if relation:
        confidence = 0.88 if len(normalize_arabic(marker or "")) >= 6 else 0.76
        reason = "أداة ربط لغوية صريحة: " + str(marker)
    else:
        relation, confidence = "unspecified", 0.35
        reason = "لا توجد أداة ربط صريحة كافية؛ يلزم فهم أعمق للسياق"
    return {
        "index": index, "text": raw, "relation": relation,
        "marker": marker, "confidence": confidence, "reason": reason,
        "word_count": len(words),
    }

def _paragraph_topic_signature(text: str) -> set[str]:
    words = normalize_arabic(text)
    tokens = set(_WORD.findall(words))
    # Ignore very common function words; this is only a continuity hint.
    stop = {"من", "في", "على", "الى", "إلى", "عن", "مع", "هذا", "هذه", "ذلك",
            "التي", "الذي", "هو", "هي", "كان", "كانت", "تم", "قد", "ما", "لا",
            "ان", "أن", "ثم", "او", "أو", "و", "ف", "ب", "ل"}
    return {token for token in tokens if len(token) > 2 and token not in stop}

def analyze_article_context(paragraphs: Iterable[str]) -> dict:
    """Return sentence relations and conservative links between adjacent paragraphs."""
    texts = [str(p or "") for p in paragraphs]
    paragraph_results = []
    for p_index, text in enumerate(texts):
        sentences = split_sentences(text)
        sentence_results = [analyze_sentence_context(s, i) for i, s in enumerate(sentences)]
        relation_counts = Counter(item["relation"] for item in sentence_results)
        paragraph_results.append({
            "index": p_index,
            "sentence_count": len(sentences),
            "sentences": sentence_results,
            "dominant_relation": relation_counts.most_common(1)[0][0] if relation_counts else "empty",
            "relation_counts": dict(relation_counts),
        })

    links = []
    for i in range(1, len(texts)):
        left, right = _paragraph_topic_signature(texts[i-1]), _paragraph_topic_signature(texts[i])
        overlap = left & right
        denominator = len(left | right)
        similarity = round(len(overlap) / denominator, 3) if denominator else 0.0
        first_sentence = split_sentences(texts[i])[0] if split_sentences(texts[i]) else ""
        marker, relation = _find_marker(first_sentence)
        if relation in {"result", "cause", "contrast", "concession", "addition", "example", "explanation", "sequence"}:
            link_type, confidence = relation, 0.86
            reason = "أداة ربط في بداية الفقرة التالية"
        elif similarity >= 0.18:
            link_type, confidence = "topic_continuity", min(0.72, 0.45 + similarity)
            reason = "تداخل مفردات الموضوع بين الفقرتين؛ لا يثبت وحده علاقة دلالية"
        else:
            link_type, confidence = "uncertain", 0.30
            reason = "لا توجد قرينة لغوية كافية على نوع العلاقة"
        links.append({
            "from_paragraph": i-1, "to_paragraph": i,
            "relation": link_type, "marker": marker,
            "topic_overlap": sorted(overlap)[:12],
            "topic_similarity": similarity,
            "confidence": round(confidence, 3), "reason": reason,
        })

    relation_counts = Counter()
    for item in paragraph_results:
        relation_counts.update(item["relation_counts"])
    return {
        "analyzer": "arabic_discourse_context_v1",
        "paragraph_count": len(texts),
        "paragraphs": paragraph_results,
        "paragraph_links": links,
        "relation_counts": dict(relation_counts),
        "integrity": {"source_text_modified": False, "text_rewritten": False},
        "limitations": [
            "العلاقات المكتشفة قرائن لغوية وليست حكمًا يقينيًا على المعنى.",
            "تحديد معنى الكلمة متعدد الدلالات يحتاج نموذجًا لغويًا سياقيًا مدربًا.",
            "تشابه المفردات بين فقرتين لا يثبت وحده وجود علاقة دلالية.",
        ],
    }
