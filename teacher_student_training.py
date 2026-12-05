"""Teacher-student self-training workflow for Arabic Word document structure.

The teacher is an ensemble of two independent explainable analyzers. It only
proposes labels when both agree with sufficient confidence. Nothing is learned
from pseudo-labels until an operator explicitly approves the proposal IDs.
Raw text is used in memory only; accepted feedback is persisted as hashes.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Iterable

from structure_understanding import (
    ROLE_LABELS,
    _hashed_features,
    _role as structure_teacher,
    record_role_correction,
)

VALID_LABELS = set(ROLE_LABELS)
DEFAULT_CONFIDENCE = 0.88


def _canonical(role: str) -> str | None:
    aliases = {
        "title_candidate": "title",
        "heading_candidate": "heading",
        "section_heading": "heading",
        "subheading": "heading",
        "body": "paragraph",
        "intro": "paragraph",
        "list_item": "list_item",
    }
    role = aliases.get(role, role)
    return role if role in VALID_LABELS else None


def _proposal_id(features, previous_features, following_features, role):
    payload = "|".join([
        role, ",".join(features), ",".join(previous_features),
        ",".join(following_features),
    ])
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:20]


def propose_teacher_labels(paragraphs: Iterable[str], *,
                           min_confidence: float = DEFAULT_CONFIDENCE) -> dict:
    """Generate conservative pseudo-label proposals; never persists them."""
    from article_intelligence import _classify as article_teacher

    texts = [str(value or "") for value in paragraphs]
    nonempty = [i for i, value in enumerate(texts) if value.strip()]
    ordinal = {position: i for i, position in enumerate(nonempty)}
    proposals, rejected = [], 0

    for index, text in enumerate(texts):
        if not text.strip():
            continue
        previous = texts[index - 1] if index else ""
        following = texts[index + 1] if index + 1 < len(texts) else ""
        nonempty_index = ordinal[index]
        first = structure_teacher(
            text, index, nonempty_index, previous, following, len(nonempty)
        )
        second = article_teacher(
            text, index, nonempty_index, len(nonempty), previous, following,
            None,
        )
        first_role = _canonical(first.get("role", ""))
        second_role = _canonical(second.get("role", ""))
        confidence = min(float(first.get("confidence", 0)),
                         float(second.get("confidence", 0)))
        if (not first_role or first_role != second_role
                or confidence < min_confidence):
            rejected += 1
            continue
        features = _hashed_features(text)
        previous_features = _hashed_features(previous)
        following_features = _hashed_features(following)
        proposal = {
            "proposal_id": _proposal_id(
                features, previous_features, following_features, first_role
            ),
            "index": index,
            "role": first_role,
            "confidence": round(confidence, 4),
            "teacher_agreement": True,
            "evidence": [
                {"analyzer": "structure_understanding",
                 "role": first.get("role"), "reason": first.get("reason")},
                {"analyzer": "article_intelligence",
                 "role": second.get("role"), "reason": second.get("reason")},
            ],
            "features": features,
            "previous_features": previous_features,
            "following_features": following_features,
        }
        proposals.append(proposal)

    return {
        "teacher": "explainable_two_analyzer_ensemble",
        "student": "arabic_paragraph_onnx",
        "proposals": proposals,
        "proposed_count": len(proposals),
        "rejected_or_uncertain_count": rejected,
        "min_confidence": min_confidence,
        "automatic_training": False,
        "privacy": "النص الخام لا يُحفظ؛ المقترحات تحتوي بصمات رقمية فقط",
        "warning": "هذه تسميات آلية مقترحة وليست حقيقة مؤكدة؛ يلزم اعتمادها قبل التدريب.",
    }


def approve_teacher_labels(paragraphs: Iterable[str], approved_ids: Iterable[str], *,
                           feedback_path: str | Path | None = None,
                           min_confidence: float = DEFAULT_CONFIDENCE) -> dict:
    """Persist only explicitly approved teacher proposals as hashed feedback."""
    texts = [str(value or "") for value in paragraphs]
    requested = {str(value) for value in approved_ids}
    report = propose_teacher_labels(texts, min_confidence=min_confidence)
    selected = [item for item in report["proposals"]
                if item["proposal_id"] in requested]
    found = {item["proposal_id"] for item in selected}
    unknown = sorted(requested - found)
    saved = 0

    nonempty = [i for i, value in enumerate(texts) if value.strip()]
    for item in selected:
        index = item["index"]
        result = record_role_correction(
            texts[index], item["role"], feedback_path=feedback_path,
            previous=texts[index - 1] if index else "",
            following=texts[index + 1] if index + 1 < len(texts) else "",
        )
        saved += int(bool(result.get("saved")))

    return {
        "approved_requested": len(requested),
        "approved_found": len(selected),
        "saved_feedback_records": saved,
        "unknown_or_low_confidence_ids": unknown,
        "training_started": False,
        "next_step": "شغّل train_paragraph_onnx.py بعد مراجعة كفاية الأمثلة وتوازن الفئات.",
        "privacy": "حُفظت بصمات الخصائص فقط دون نص الفقرات",
    }
