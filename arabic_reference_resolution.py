"""Conservative Arabic reference tracking for offline article analysis.

This is a transparent heuristic for a small set of standalone pronouns and
demonstratives. It abstains when antecedents are unclear and never edits text.
"""
from __future__ import annotations

import re
from collections import Counter

_DIACRITICS = re.compile(r"[\u064b-\u065f\u0670\u0640]")
_TOKEN = re.compile(r"[\u0600-\u06ff]+")
_SENTENCE = re.compile(r"(?<=[.!؟؛])\s+|\n+")
_PRONOUNS = {
    "هو": ("masculine", "singular"), "هي": ("feminine", "singular"),
    "هما": ("any", "dual"), "هم": ("masculine", "plural"),
    "هن": ("feminine", "plural"), "هذا": ("masculine", "singular"),
    "هذه": ("feminine", "singular"), "ذلك": ("masculine", "singular"),
    "تلك": ("feminine", "singular"), "هؤلاء": ("any", "plural"),
}
_STOP = {
    "هو", "هي", "هما", "هم", "هن", "هذا", "هذه", "ذلك", "تلك", "هؤلاء",
    "انا", "انت", "انتم", "نحن", "كان", "كانت", "يكون", "تكون", "قد",
    "تم", "سوف", "ليس", "ليست", "ان", "أن", "من", "في", "على", "الى",
    "عن", "مع", "ما", "لا", "لم", "لن", "ثم", "او", "و", "ف", "ب", "ل",
    "الذي", "التي", "الذين", "حيث", "كما", "كل", "بعض", "بعد", "قبل",
}


def _norm(value: str) -> str:
    value = _DIACRITICS.sub("", str(value or ""))
    return value.translate(str.maketrans({"أ":"ا", "إ":"ا", "آ":"ا", "ى":"ي"}))


def _gender(token: str) -> str:
    return "feminine" if token.endswith(("ة", "ات", "اء")) else "masculine"


def _number(token: str) -> str:
    if token.endswith(("ون", "ين", "ات")):
        return "plural"
    return "singular"


def _compatibility(pronoun: str, antecedent: str) -> float:
    gender, number = _PRONOUNS[pronoun]
    g, n = _gender(antecedent), _number(antecedent)
    score = 0.0
    if gender == "any":
        score += 0.18
    elif gender == g:
        score += 0.32
    else:
        score -= 0.18
    if number == "dual":
        score += 0.08
    elif number == n:
        score += 0.22
    else:
        score -= 0.12
    return score


def analyze_arabic_references(text: str) -> dict:
    """Suggest likely antecedents for explicit standalone Arabic references."""
    raw = str(text or "")
    sentences = [s.strip() for s in _SENTENCE.split(raw) if s.strip()]
    history: list[dict] = []
    references: list[dict] = []
    mention_counts: Counter[str] = Counter()

    for sentence_index, sentence in enumerate(sentences):
        tokens = _TOKEN.findall(_norm(sentence))
        for token_index, token in enumerate(tokens):
            reference = token
            # Arabic conjunctions/prepositions are often attached directly:
            # وهي، وهذا، فذلك، وبها. Resolve only known standalone forms.
            if reference not in _PRONOUNS and len(reference) > 2 and reference[0] in "وفبكل":
                candidate = reference[1:]
                if candidate in _PRONOUNS:
                    reference = candidate
            if reference not in _PRONOUNS:
                continue
            candidates = []
            for item in history[-45:]:
                distance = sentence_index - item["sentence_index"]
                recency = max(0.0, 0.30 - 0.055 * max(0, distance - 1))
                repetition = min(0.12, mention_counts[item["text"]] * 0.025)
                subject_hint = 0.16 if item.get("sentence_initial") else 0.0
                score = 0.40 + recency + repetition + subject_hint + _compatibility(reference, item["text"])
                candidates.append((score, item))
            candidates.sort(key=lambda pair: pair[0], reverse=True)
            best = candidates[0] if candidates else None
            second_score = candidates[1][0] if len(candidates) > 1 else 0.0
            if best:
                margin = best[0] - second_score
                confidence = round(min(0.94, max(0.0, best[0] - 0.10)), 3)
                if confidence >= 0.68 and margin >= 0.09:
                    status = "resolved"
                    selected = best[1]["text"]
                    reason = "توافق تقريبي في النوع والعدد مع مرشح سابق، مع أفضلية سياقية واضحة"
                else:
                    status, selected = "ambiguous", None
                    reason = "توجد أسماء سابقة متقاربة أو لا تكفي قرائن النوع والعدد؛ لم يتم التخمين"
            else:
                status, selected, confidence = "unresolved", None, 0.0
                reason = "لم يظهر مرجع سابق مناسب داخل النص"
            references.append({
                "sentence_index": sentence_index,
                "pronoun": reference,
                "surface_form": token,
                "selected_antecedent": selected,
                "status": status,
                "confidence": confidence,
                "candidates": [
                    {"text": item["text"], "sentence_index": item["sentence_index"],
                     "score": round(score, 3)}
                    for score, item in candidates[:3]
                ],
                "reason": reason,
            })
        # Record content words after analyzing this sentence so pronouns do not
        # incorrectly point forward to nouns later in the same sentence.
        first_content_seen = False
        for token in tokens:
            if len(token) >= 3 and token not in _STOP and token not in _PRONOUNS:
                history.append({
                    "text": token,
                    "sentence_index": sentence_index,
                    "sentence_initial": not first_content_seen,
                })
                first_content_seen = True
                mention_counts[token] += 1

    return {
        "analyzer": "arabic_reference_resolution_v1",
        "sentence_count": len(sentences),
        "references": references,
        "resolved_count": sum(x["status"] == "resolved" for x in references),
        "ambiguous_count": sum(x["status"] == "ambiguous" for x in references),
        "unresolved_count": sum(x["status"] == "unresolved" for x in references),
        "integrity": {"source_text_modified": False, "text_rewritten": False},
        "limitations": [
            "التحليل يغطي الضمائر وأسماء الإشارة المنفصلة الشائعة فقط.",
            "تقدير النوع والعدد تقريبي في العربية وقد يخطئ مع الأسماء غير القياسية.",
            "لا يعالج الضمائر المتصلة أو الإحالة الضمنية أو فهم الكيانات العميق.",
            "النتائج اقتراحات قابلة للمراجعة وليست حسمًا لغويًا.",
        ],
    }
