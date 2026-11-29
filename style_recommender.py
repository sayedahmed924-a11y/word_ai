"""Explainable nearest-example style recommendation for offline DOCX formatting.

This is a lightweight, dependency-free retrieval layer. It remembers examples and
ranks them by document structure and semantic category; it is not a neural model.
"""
from __future__ import annotations

from style_learning import _document_structure, _structure_distance, get_learned_profile


MIN_RECOMMENDATION_SCORE = 0.55


def recommend_style_profiles(document, library, document_type=None, top_k=3, feedback_path=None):
    """Rank learned profiles by their closest compatible training example."""
    if not isinstance(library, dict) or not library:
        return {
            "selected_profile": None,
            "confidence": 0.0,
            "needs_review": True,
            "ranked": [],
            "reason": "لا توجد أنماط تدريب محفوظة.",
        }

    from feedback_learning import get_profile_feedback_summary
    target = _document_structure(document)
    ranked = []
    for profile_name, profile in library.items():
        if not isinstance(profile, dict):
            continue
        samples = profile.get("samples", [])
        feedback = get_profile_feedback_summary(profile_name, feedback_path)
        adjustment = feedback["recommendation_adjustment"]
        best = None
        for sample in samples:
            if not isinstance(sample, dict) or not isinstance(sample.get("structure"), dict):
                continue
            sample_type = sample.get("document_type")
            distance = _structure_distance(target, sample["structure"])
            structural_score = max(0.0, min(1.0, 1.0 - distance))
            type_match = bool(document_type and sample_type == document_type)
            # A category mismatch is penalized, not silently discarded: this
            # permits a useful structural match when no same-category example exists.
            base_score = max(0.0, min(1.0, structural_score + (0.08 if type_match else -0.18 if document_type and sample_type else 0.0)))
            # Apply feedback after normalizing the structural score; otherwise a
            # perfect match is clamped to 1.0 before feedback can change ranking.
            score = max(0.0, min(1.0, base_score + adjustment))
            candidate = {
                "score": score,
                "structural_score": structural_score,
                "base_score": max(0.0, min(1.0, base_score)),
                "feedback_adjustment": adjustment,
                "feedback_count": feedback["feedback_count"],
                "average_rating": feedback["average_rating"],
                "type_match": type_match,
                "sample_type": sample_type or "غير محدد",
                "source": sample.get("source", ""),
                "profile_name": profile_name,
            }
            if best is None or candidate["score"] > best["score"]:
                best = candidate
        if best:
            ranked.append(best)

    ranked.sort(key=lambda item: (item["score"], item["structural_score"]), reverse=True)
    top = ranked[:max(1, min(int(top_k), 10))]
    best = top[0] if top else None
    accepted = bool(best and best["score"] >= MIN_RECOMMENDATION_SCORE)
    return {
        "selected_profile": best["profile_name"] if accepted else None,
        "confidence": round(best["score"], 3) if best else 0.0,
        "needs_review": not accepted,
        "ranked": [
            {
                "profile_name": item["profile_name"],
                "score": round(item["score"], 3),
                "structural_score": round(item["structural_score"], 3),
                "base_score": round(item["base_score"], 3),
                "feedback_adjustment": item["feedback_adjustment"],
                "feedback_count": item["feedback_count"],
                "average_rating": item["average_rating"],
                "type_match": item["type_match"],
                "sample_type": item["sample_type"],
                "matched_example": item["source"],
            }
            for item in top
        ],
        "reason": (
            "تم اختيار أقرب نموذج تدريبي حسب بنية المستند ونوعه."
            if accepted else
            "لا توجد مطابقة قوية بما يكفي؛ يلزم اختيار القالب أو مراجعته يدويًا."
        ),
    }


def get_recommended_profile(document, library, document_type=None, top_k=3, library_path=None, feedback_path=None):
    """Return recommendation metadata and a resolved learned style profile."""
    recommendation = recommend_style_profiles(document, library, document_type, top_k, feedback_path)
    selected = recommendation["selected_profile"]
    profile = None
    if selected:
        profile = get_learned_profile(selected, library_path=library_path, document_type=document_type, document=document)
        profile["recommendation_confidence"] = recommendation["confidence"]
        profile["recommendation_ranked"] = recommendation["ranked"]
        profile["recommendation_reason"] = recommendation["reason"]
    return recommendation, profile
