"""Audit the local Arabic paragraph-role dataset before neural training.

The report contains counts and fingerprints only; it never exports paragraph text.
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

ROLES = (
    "title", "heading", "paragraph", "bullet_item", "numbered_item",
    "list_item", "implicit_list_item", "table_candidate",
    "table_row_candidate", "caption", "quote",
)


def audit_payload(payload: dict) -> dict:
    examples = payload.get("examples", []) if isinstance(payload, dict) else []
    counts = Counter()
    sources = Counter()
    seen = set()
    duplicates = 0
    invalid = 0
    synthetic = 0
    human = 0
    for item in examples:
        if not isinstance(item, dict):
            invalid += 1
            continue
        role = item.get("role")
        features = item.get("features")
        if role not in ROLES or not isinstance(features, list) or not features:
            invalid += 1
            continue
        counts[role] += 1
        if item.get("synthetic") is True:
            synthetic += 1
            sources["synthetic"] += 1
        else:
            human += 1
            sources["human_or_imported"] += 1
        signature = (role, tuple(map(str, features)),
                     tuple(map(str, item.get("previous_features", []) or [])),
                     tuple(map(str, item.get("following_features", []) or [])))
        if signature in seen:
            duplicates += 1
        seen.add(signature)

    ready_roles = [role for role, count in counts.items() if count >= 2]
    all_roles_present = all(counts.get(role, 0) >= 2 for role in ROLES)
    return {
        "total_examples": len(examples),
        "valid_examples": sum(counts.values()),
        "invalid_examples": invalid,
        "duplicate_examples": duplicates,
        "synthetic_examples": synthetic,
        "human_or_imported_examples": human,
        "role_counts": {role: counts.get(role, 0) for role in ROLES},
        "roles_with_at_least_two_examples": sorted(ready_roles),
        "roles_ready_count": len(ready_roles),
        "all_roles_have_minimum_examples": all_roles_present,
        "training_warning": (
            "البيانات البشرية/المستوردة غير كافية؛ النتائج ستكون أولية."
            if human < 30 else
            "توجد بيانات بشرية/مستوردة، لكن يلزم اختبار مستقل قبل اعتماد النموذج."
        ),
        "privacy": "التقرير لا يحتوي نصوص الفقرات؛ يعرض أعدادًا فقط.",
    }


def audit_file(path: str | Path) -> dict:
    source = Path(path)
    payload = json.loads(source.read_text(encoding="utf-8"))
    return audit_payload(payload)


def main():
    parser = argparse.ArgumentParser(description="فحص جودة بيانات تدريب Word AI")
    parser.add_argument("--input", default=str(
        Path.home() / "Documents" / "WordAIFormatter" / "paragraph_role_feedback.json"
    ))
    parser.add_argument("--output", default="training_dataset_audit.json")
    args = parser.parse_args()
    try:
        report = audit_file(args.input)
    except FileNotFoundError:
        raise SystemExit("لم يُعثر على ملف التصحيحات. شغّل التطبيق وأضف تصحيحات أولًا.")
    except (OSError, ValueError, TypeError) as exc:
        raise SystemExit("تعذر فحص ملف البيانات: " + str(exc))
    Path(args.output).write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print("حُفظ التقرير في:", args.output)


if __name__ == "__main__":
    main()
