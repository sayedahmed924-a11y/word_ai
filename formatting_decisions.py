"""Conservative, explainable formatting decisions from Arabic analysis.

The planner proposes visual roles; it never edits source text. Ambiguous
paragraphs remain in the default body style. Figurative-language candidates
are annotations for review, not automatic triggers for decorative formatting.
"""
from __future__ import annotations

from typing import Any

_DEFAULT_STYLE = {
    "kind": "body", "size": "normal", "weight": "normal",
    "color": "body", "align": "justify",
}


def build_formatting_plan(
    analysis: dict[str, Any],
    *,
    document_type: str = "article",
    confidence_threshold: float = 0.78,
) -> dict[str, Any]:
    """Build a reviewable plan for article/formal/academic documents.

    document_type accepts article, report, academic, or formal. Non-article
    types use a deliberately restrained palette and never elevate figurative
    candidates into callouts.
    """
    mode = str(document_type or "article").strip().lower()
    if mode not in {"article", "report", "academic", "formal"}:
        mode = "article"
    threshold = min(0.99, max(0.50, float(confidence_threshold)))
    rows = []
    applied = 0
    review = 0
    for item in analysis.get("paragraphs", []):
        role = str(item.get("role", "paragraph"))
        confidence = float(item.get("confidence", 0.0) or 0.0)
        index = int(item.get("index", len(rows)))
        source_text = str(item.get("text", ""))
        if not source_text.strip():
            decision, reason, style = "skip_blank", "فقرة فارغة؛ لا تحتاج تنسيقًا", {}
        elif confidence < threshold:
            decision, reason, style = (
                "manual_review",
                "الثقة أقل من الحد المعتمد؛ احتفظ بالتنسيق الأساسي حتى المراجعة",
                dict(_DEFAULT_STYLE),
            )
            review += 1
        elif mode in {"formal", "academic"} and role in {"title", "section_heading", "subheading"}:
            decision, reason = "apply_restrained_heading", "عنوان واضح؛ استخدم نمطًا رسميًا هادئًا"
            style = {
                "kind": "heading", "size": "medium" if role != "title" else "large",
                "weight": "bold", "color": "primary", "align": "right",
                "keep_with_next": True,
            }
            applied += 1
        elif mode in {"formal", "academic"} and role in {"callout", "quote", "conclusion", "intro"}:
            decision, reason, style = (
                "keep_body_style",
                "المستند رسمي/أكاديمي؛ لا تفرض صندوقًا أو إبرازًا دلاليًا آليًا",
                dict(_DEFAULT_STYLE),
            )
        else:
            style = dict(item.get("style") or _DEFAULT_STYLE)
            decision, reason = "apply_role_style", "تصنيف بنيوي واضح مع قرينة وثقة كافيتين"
            applied += 1

        rows.append({
            "index": index,
            "text": source_text,
            "role": role,
            "confidence": round(confidence, 3),
            "decision": decision,
            "reason": reason,
            "style": style,
            "source_text_preserved": True,
        })

    figurative = analysis.get("figurative_analysis", {}) or {}
    figurative_count = int(figurative.get("candidate_count", 0) or 0)
    return {
        "planner": "arabic_formatting_decisions_v1",
        "document_type": mode,
        "confidence_threshold": threshold,
        "decisions": rows,
        "summary": {
            "paragraphs": len(rows),
            "styles_proposed": applied,
            "manual_review": review,
            "figurative_candidates_for_review_only": figurative_count,
        },
        "policy": {
            "source_text_modified": False,
            "rewrite_allowed": False,
            "uncertain_items_keep_default_style": True,
            "figurative_candidates_auto_highlighted": False,
            "formal_documents_use_restrained_styles": mode in {"formal", "academic"},
        },
        "limitations": [
            "الخطة اقتراح تنسيق قابل للمراجعة وليست فهمًا يقينيًا لكل سياق.",
            "التعبير المجازي لا يتحول تلقائيًا إلى صندوق أو لون؛ يلزم اعتماد المستخدم.",
            "يجب مراجعة العناوين القصيرة والاقتباسات الملتبسة قبل التطبيق النهائي.",
        ],
    }
