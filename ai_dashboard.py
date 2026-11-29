"""Read-only dashboard metrics for offline formatting models."""
from __future__ import annotations


def build_dashboard_summary(library):
    profiles = []
    total_examples = 0
    trained_profiles = 0
    for name, profile in sorted((library or {}).items()):
        if not isinstance(profile, dict):
            continue
        example_count = int(profile.get("sample_count", len(profile.get("samples", []))) or 0)
        tiny = profile.get("tiny_format_ai_training") or {}
        semantic = profile.get("semantic_training") or {}
        ready = bool(tiny.get("available") and profile.get("tiny_format_ai"))
        trained_profiles += int(ready)
        accuracy = semantic.get("validation_accuracy")
        profiles.append({
            "name": str(profile.get("label") or name),
            "example_count": example_count,
            "status": "مدربة وجاهزة" if ready else str(tiny.get("reason") or "تحتاج 4 نماذج صالحة على الأقل"),
            "neural_samples": int(tiny.get("sample_count", 0) or 0),
            "loss": tiny.get("loss", "غير متاح"),
            "semantic_accuracy": f"{float(accuracy) * 100:.1f}%" if isinstance(accuracy, (int, float)) else "غير متاحة",
            "trained_at": profile.get("trained_at", "غير مسجل (تدريب سابق)"),
        })
        total_examples += example_count
    return {
        "profile_count": len(profiles),
        "total_examples": total_examples,
        "trained_profiles": trained_profiles,
        "profiles": profiles,
    }
