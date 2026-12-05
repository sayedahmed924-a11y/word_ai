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
    content_understanding: dict[str, Any] | None = None,
    table_analysis: dict[str, Any] | None = None,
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

    # Semantic cues influence presentation proposals, never source wording or order.
    semantic_by_paragraph: dict[int, list[dict[str, Any]]] = {}
    for sentence in (content_understanding or {}).get("sentences", []):
        semantic_by_paragraph.setdefault(int(sentence.get("paragraph_index", -1)), []).append(sentence)
    semantic_decisions = []
    semantic_styles = {
        "definition": ("definition_box", "تعريف محتمل؛ إبراز بصري هادئ دون إعادة صياغة",
                       {"kind":"definition","weight":"normal","color":"primary","background":"soft_neutral","border":"right_primary"}),
        "obligation": ("obligation_callout", "صيغة إلزام؛ إبرازها للتنبيه مع مراجعة السياق",
                       {"kind":"callout","weight":"bold","color":"warning","background":"soft_warning","border":"right_warning"}),
        "prohibition": ("prohibition_callout", "صيغة منع أو حظر؛ تنبيه بصري يحتاج مراجعة",
                       {"kind":"warning","weight":"bold","color":"warning","background":"soft_warning","border":"right_warning"}),
        "result": ("result_emphasis", "أداة نتيجة ظاهرة؛ إبراز استنتاج الفقرة",
                   {"kind":"conclusion","weight":"medium","color":"primary","background":"soft_neutral","border":"right_primary"}),
        "conclusion": ("result_emphasis", "مؤشر خاتمة ظاهر؛ إبراز ختامي هادئ",
                       {"kind":"conclusion","weight":"medium","color":"primary","background":"soft_neutral","border":"right_primary"}),
        "example": ("example_style", "مؤشر مثال ظاهر؛ تمييز المثال عن الشرح",
                    {"kind":"example","weight":"normal","color":"muted","background":"soft_neutral","border":"right_accent"}),
        "cause": ("explanation_style", "علاقة سببية مرشحة؛ عرضها كتفسير",
                  {"kind":"explanation","weight":"normal","color":"body","background":"none","border":"right_accent"}),
    }
    for index, sentences in semantic_by_paragraph.items():
        if index < 0 or index >= len(rows):
            continue
        paragraph = rows[index]
        if paragraph["decision"] in {"skip_blank", "manual_review"}:
            continue
        found = []
        for sentence in sentences:
            found.extend(item.get("type") for item in sentence.get("intent_evidence", []))
            found.extend(item.get("type") for item in sentence.get("functions", []))
        selected = next((key for key in ("prohibition","obligation","definition","conclusion","result","example","cause")
                         if key in found), None)
        if selected:
            decision, reason, style = semantic_styles[selected]
            semantic_decisions.append({"index":index,"text":paragraph["text"],
                "semantic_role":selected,"decision":decision,"reason":reason,
                "style":style,"evidence":sorted(set(found)),
                "confidence":"marker_detected","requires_review":True,
                "source_text_preserved":True})
        elif "sequence" in found:
            semantic_decisions.append({"index":index,"text":paragraph["text"],
                "semantic_role":"sequence","decision":"sequence_layout_candidate",
                "reason":"مؤشر ترتيب ظاهر؛ راجع وجود خطوات متتابعة قبل اعتماد قائمة مرقمة",
                "style":{"kind":"ordered_list_candidate","align":"right"},
                "evidence":["sequence"],"confidence":"marker_detected",
                "requires_review":True,"source_text_preserved":True})
    tables = (table_analysis or {}).get("tables", [])
    table_decisions = []
    for table in tables:
        table_decisions.append({"table_index":table.get("table_index"),
            "decision":"apply_table_header_style" if table.get("header_candidate") else "manual_table_review",
            "reason":"صف أول مرشح للعناوين" if table.get("header_candidate") else "لم يتأكد صف العناوين؛ لا تطبق تمييزًا آليًا",
            "column_count":table.get("column_count",0),"row_count":table.get("row_count",0),
            "header_candidate_values":table.get("header_candidate_values",[]),
            "source_cells_preserved":True})
    figurative = analysis.get("figurative_analysis", {}) or {}
    figurative_count = int(figurative.get("candidate_count", 0) or 0)
    return {
        "planner": "arabic_formatting_decisions_v1",
        "document_type": mode,
        "confidence_threshold": threshold,
        "decisions": rows,
        "semantic_decisions": semantic_decisions,
        "table_decisions": table_decisions,
        "summary": {
            "paragraphs": len(rows),
            "styles_proposed": applied,
            "manual_review": review + sum(1 for item in semantic_decisions if item["requires_review"]) + sum(1 for item in table_decisions if item["decision"] == "manual_table_review"),
            "semantic_suggestions": len(semantic_decisions),
            "table_suggestions": len(table_decisions),
            "figurative_candidates_for_review_only": figurative_count,
        },
        "policy": {
            "source_text_modified": False,
            "rewrite_allowed": False,
            "uncertain_items_keep_default_style": True,
            "figurative_candidates_auto_highlighted": False,
            "semantic_styles_are_proposals_only": True,
            "tables_are_never_restructured_automatically": True,
            "formal_documents_use_restrained_styles": mode in {"formal", "academic"},
        },
        "limitations": [
            "الخطة اقتراح تنسيق قابل للمراجعة وليست فهمًا يقينيًا لكل سياق.",
            "التعبير المجازي لا يتحول تلقائيًا إلى صندوق أو لون؛ يلزم اعتماد المستخدم.",
            "يجب مراجعة العناوين القصيرة والاقتباسات الملتبسة قبل التطبيق النهائي.",
        ],
    }
