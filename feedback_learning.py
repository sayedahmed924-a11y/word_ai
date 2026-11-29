"""Private, offline feedback memory for Word AI formatting.

Only aggregate ratings and correction categories are stored. Document text, paths,
names and file contents are never written to the feedback database.
"""
from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path


CORRECTION_CATEGORIES = {
    "typography", "colors", "spacing", "tables", "rtl", "layout", "other"
}


def default_feedback_path():
    return Path.home() / "Documents" / "WordAIFormatter" / "format_feedback.json"


def _read_store(path=None):
    target = Path(path) if path else default_feedback_path()
    if not target.exists():
        return {"version": 1, "profiles": {}}
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return {"version": 1, "profiles": {}}
    if not isinstance(data, dict) or not isinstance(data.get("profiles"), dict):
        return {"version": 1, "profiles": {}}
    data.setdefault("version", 1)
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
        # Smoothed acceptance rate prevents one early click from dominating.
        rate = (accepted + 1.0) / (total + 2.0)
        adjustment = max(-0.10, min(0.10, (rate - 0.5) * 0.20))
    ratings_total = max(0, int(item.get("ratings_total", 0) or 0))
    ratings_count = max(0, int(item.get("ratings_count", 0) or 0))
    return {
        "profile_name": profile_name,
        "accepted": accepted,
        "rejected": rejected,
        "feedback_count": total,
        "average_rating": round(ratings_total / ratings_count, 2) if ratings_count else None,
        "corrections": dict(item.get("corrections", {})) if isinstance(item.get("corrections", {}), dict) else {},
        "recommendation_adjustment": round(adjustment, 4),
        "enough_feedback": total >= 3,
    }


def record_format_feedback(
    profile_name,
    accepted,
    rating=None,
    corrections=None,
    feedback_path=None,
):
    """Record an explicit user decision for one formatting profile.

    accepted must be a real bool. Rating is optional (1..5). Correction tags are
    a fixed allowlist; arbitrary user text and document metadata are not stored.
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

    store = _read_store(feedback_path)
    item = store["profiles"].setdefault(profile_name, {
        "accepted": 0, "rejected": 0, "ratings_total": 0,
        "ratings_count": 0, "corrections": {},
    })
    item["accepted" if accepted else "rejected"] = int(
        item.get("accepted" if accepted else "rejected", 0)
    ) + 1
    if rating is not None:
        item["ratings_total"] = int(item.get("ratings_total", 0)) + rating
        item["ratings_count"] = int(item.get("ratings_count", 0)) + 1
    correction_counts = item.setdefault("corrections", {})
    for category in sorted(categories):
        correction_counts[category] = int(correction_counts.get(category, 0)) + 1
    item["last_feedback_utc"] = datetime.now(timezone.utc).isoformat()
    _write_store(store, feedback_path)
    return get_profile_feedback_summary(profile_name, feedback_path)


def feedback_path_for_display(feedback_path=None):
    """Expose the local database location for settings/help screens."""
    return str(Path(feedback_path) if feedback_path else default_feedback_path())
