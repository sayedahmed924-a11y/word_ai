"""Private, offline, per-dimension formatting feedback for Word AI.

Only allow-listed style values and aggregate decisions are stored. Document text,
student names, source paths and document contents are never written to this file.
"""
from __future__ import annotations

import json
import os
import statistics
import tempfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path


CORRECTION_CATEGORIES = {
    "typography", "headings", "colors", "spacing", "tables", "rtl", "layout", "other"
}
DIMENSION_FIELDS = {
    "typography": ("font_name", "font_size", "title_size", "heading_size", "table_font_size"),
    "headings": ("title_size", "heading_size", "title_color", "heading_color", "title_align", "heading_align"),
    "colors": ("accent", "title_color", "heading_color", "body_color", "table_fill", "table_border"),
    "spacing": ("space_after", "line_spacing", "margin"),
    "tables": ("table_fill", "table_border", "table_font_size"),
    "rtl": ("rtl_direction",),
    "layout": ("title_align", "heading_align", "paragraph_align", "margin"),
    "other": (),
}
MAX_EXAMPLES_PER_DIMENSION = 50


def default_feedback_path():
    return Path.home() / "Documents" / "WordAIFormatter" / "format_feedback.json"


def _empty_store():
    return {"version": 3, "profiles": {}, "preferences": {}, "preferences_by_profile": {}}


def _read_store(path=None):
    target = Path(path) if path else default_feedback_path()
    if not target.exists():
        return _empty_store()
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return _empty_store()
    if not isinstance(data, dict) or not isinstance(data.get("profiles"), dict):
        return _empty_store()
    data.setdefault("version", 1)
    data.setdefault("preferences", {})
    if not isinstance(data["preferences"], dict):
        data["preferences"] = {}
    data.setdefault("preferences_by_profile", {})
    if not isinstance(data["preferences_by_profile"], dict):
        data["preferences_by_profile"] = {}
    return data


def _write_store(data, path=None):
    target = Path(path) if path else default_feedback_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(
        prefix=target.name + ".", suffix=".tmp", dir=str(target.parent)
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(data, stream, ensure_ascii=False, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, target)
    except Exception:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


def _safe_value(value):
    if isinstance(value, (tuple, list)):
        if len(value) > 8:
            return None
        values = [_safe_value(item) for item in value]
        return values if all(item is not None for item in values) else None
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value if abs(float(value)) < 1000000 else None
    if isinstance(value, str):
        value = value.strip()
        return value[:80] if value else None
    return None


def build_style_snapshot(profile, rtl=False):
    """Extract allow-listed visual style fields, never document content."""
    if not isinstance(profile, dict):
        return {}
    snapshot = {}
    for category, fields in DIMENSION_FIELDS.items():
        values = {}
        for field in fields:
            if field == "rtl_direction":
                value = "rtl" if rtl else "ltr"
            elif field == "font_name":
                value = profile.get(field, "Arial")
            elif field == "table_font_size":
                value = profile.get(field, 10)
            elif field in ("title_color", "heading_color"):
                value = profile.get(field, profile.get("accent"))
            elif field == "table_border":
                value = profile.get(field, "C6D2DC")
            else:
                value = profile.get(field)
            safe = _safe_value(value)
            if safe is not None:
                values[field] = safe
        if values:
            snapshot[category] = values
    return snapshot


def _append_preference(preferences, category, decision, values):
    if not values:
        return
    item = preferences.setdefault(category, {"liked": [], "disliked": []})
    bucket = item.setdefault(decision, [])
    bucket.append(values)
    del bucket[:-MAX_EXAMPLES_PER_DIMENSION]


def _aggregate_values(values):
    values = [value for value in values if value is not None]
    if not values:
        return None
    if all(type(value) in (int, float) for value in values):
        return round(float(statistics.median(values)), 3)
    encoded = [json.dumps(value, ensure_ascii=False, sort_keys=True) for value in values]
    return json.loads(Counter(encoded).most_common(1)[0][0])


def _preferences_for_profile(store, profile_name=None):
    """Return isolated profile preferences, or an aggregate for the UI summary."""
    legacy = store.get("preferences", {})
    scoped_all = store.get("preferences_by_profile", {})
    if profile_name:
        scoped = scoped_all.get(str(profile_name), {})
        if isinstance(scoped, dict) and scoped:
            return scoped
        return legacy
    merged = {}
    sources = [legacy] + [
        value for value in scoped_all.values() if isinstance(value, dict)
    ]
    for source in sources:
        for category, item in source.items():
            if not isinstance(item, dict):
                continue
            target = merged.setdefault(category, {"liked": [], "disliked": []})
            for decision in ("liked", "disliked"):
                target[decision].extend(item.get(decision, []) or [])
                del target[decision][:-MAX_EXAMPLES_PER_DIMENSION]
    return merged


def get_dimension_learning_summary(feedback_path=None, profile_name=None):
    """Summarize feedback for one document type, or legacy/global feedback."""
    store = _read_store(feedback_path)
    preferences = _preferences_for_profile(store, profile_name)
    result = {}
    for category in DIMENSION_FIELDS:
        item = preferences.get(category, {})
        liked = item.get("liked", []) if isinstance(item, dict) else []
        disliked = item.get("disliked", []) if isinstance(item, dict) else []
        result[category] = {
            "approved_examples": len(liked),
            "correction_examples": len(disliked),
            "active": len(liked) >= 2 and len(disliked) >= 1,
        }
    return result


def apply_learned_style_preferences(profile, feedback_path=None, profile_name=None):
    """Personalize one document profile only after >=2 approvals and >=1 correction."""
    if not isinstance(profile, dict):
        return profile, {"applied": False, "dimensions": [], "changed_fields": []}
    result = dict(profile)
    store = _read_store(feedback_path)
    applied_dimensions, changed_fields = [], []
    preferences = _preferences_for_profile(store, profile_name)
    for category, fields in DIMENSION_FIELDS.items():
        if not fields:
            continue
        item = preferences.get(category, {})
        if not isinstance(item, dict):
            continue
        liked, disliked = item.get("liked", []), item.get("disliked", [])
        if len(liked) < 2 or len(disliked) < 1:
            continue
        dimension_changed = []
        for field in fields:
            disliked_values = {
                json.dumps(sample[field], ensure_ascii=False, sort_keys=True)
                for sample in disliked if isinstance(sample, dict) and field in sample
            }
            values = [
                sample[field] for sample in liked
                if isinstance(sample, dict) and field in sample
                and json.dumps(sample[field], ensure_ascii=False, sort_keys=True) not in disliked_values
            ]
            preferred = _aggregate_values(values)
            if preferred is not None and result.get(field) != preferred:
                result[field] = preferred
                dimension_changed.append(field)
        if dimension_changed:
            applied_dimensions.append(category)
            changed_fields.extend(dimension_changed)
    return result, {
        "applied": bool(changed_fields),
        "dimensions": applied_dimensions,
        "changed_fields": changed_fields,
        "summary": get_dimension_learning_summary(feedback_path, profile_name),
    }


def get_profile_feedback_summary(profile_name, feedback_path=None):
    """Return aggregate feedback and a bounded recommendation adjustment."""
    if not isinstance(profile_name, str) or not profile_name.strip():
        raise ValueError("اسم أسلوب التنسيق مطلوب.")
    store = _read_store(feedback_path)
    item = store["profiles"].get(profile_name, {})
    accepted = max(0, int(item.get("accepted", 0) or 0))
    rejected = max(0, int(item.get("rejected", 0) or 0))
    total = accepted + rejected
    adjustment = 0.0
    if total >= 3:
        rate = (accepted + 1.0) / (total + 2.0)
        adjustment = max(-0.10, min(0.10, (rate - 0.5) * 0.20))
    ratings_total = max(0, int(item.get("ratings_total", 0) or 0))
    ratings_count = max(0, int(item.get("ratings_count", 0) or 0))
    return {
        "profile_name": profile_name, "accepted": accepted, "rejected": rejected,
        "feedback_count": total,
        "average_rating": round(ratings_total / ratings_count, 2) if ratings_count else None,
        "corrections": dict(item.get("corrections", {})) if isinstance(item.get("corrections", {}), dict) else {},
        "recommendation_adjustment": round(adjustment, 4),
        "enough_feedback": total >= 3,
        "dimension_learning": get_dimension_learning_summary(feedback_path, profile_name),
    }


def record_format_feedback(
    profile_name, accepted, rating=None, corrections=None,
    style_snapshot=None, feedback_path=None,
):
    """Record a decision and safe visual features for dimension-specific learning.

    Accepted snapshots become positive examples for their supplied dimensions.
    Rejections become negative examples only for selected correction categories.
    """
    if not isinstance(profile_name, str) or not profile_name.strip():
        raise ValueError("اسم أسلوب التنسيق مطلوب.")
    if type(accepted) is not bool:
        raise ValueError("يجب تحديد قبول التنسيق أو رفضه.")
    if rating is not None and (type(rating) is not int or not 1 <= rating <= 5):
        raise ValueError("التقييم يجب أن يكون رقمًا صحيحًا من 1 إلى 5.")
    categories = set(corrections or [])
    unknown = categories - CORRECTION_CATEGORIES
    if unknown:
        raise ValueError("فئات التصحيح غير معروفة: " + ", ".join(sorted(unknown)))

    snapshot = {}
    if isinstance(style_snapshot, dict):
        for category, fields in DIMENSION_FIELDS.items():
            values = style_snapshot.get(category, {})
            if not isinstance(values, dict):
                continue
            allowed = {}
            for field in fields:
                if field in values:
                    safe = _safe_value(values[field])
                    if safe is not None:
                        allowed[field] = safe
            if allowed:
                snapshot[category] = allowed

    store = _read_store(feedback_path)
    item = store["profiles"].setdefault(profile_name, {
        "accepted": 0, "rejected": 0, "ratings_total": 0,
        "ratings_count": 0, "corrections": {},
    })
    decision = "accepted" if accepted else "rejected"
    item[decision] = int(item.get(decision, 0)) + 1
    if rating is not None:
        item["ratings_total"] = int(item.get("ratings_total", 0)) + rating
        item["ratings_count"] = int(item.get("ratings_count", 0)) + 1
    correction_counts = item.setdefault("corrections", {})
    scoped_preferences = store.setdefault("preferences_by_profile", {}).setdefault(
        profile_name.strip(), {}
    )
    for category in sorted(categories):
        correction_counts[category] = int(correction_counts.get(category, 0)) + 1
        if category in snapshot:
            _append_preference(scoped_preferences, category, "disliked", snapshot[category])
    if accepted:
        for category, values in snapshot.items():
            _append_preference(scoped_preferences, category, "liked", values)
    item["last_feedback_utc"] = datetime.now(timezone.utc).isoformat()
    store["version"] = 3
    _write_store(store, feedback_path)
    return get_profile_feedback_summary(profile_name, feedback_path)


def feedback_path_for_display(feedback_path=None):
    return str(Path(feedback_path) if feedback_path else default_feedback_path())
