"""Evaluate a trained paragraph-role ONNX model on a separate held-out set.

Evaluation data uses the same hashed-feature schema as local feedback. The
report contains metrics and role labels only, never source paragraph text.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from collections import Counter

from train_paragraph_onnx import ROLES


def evaluate_examples(examples, predictor, *, minimum_per_role=3,
                      include_synthetic=False):
    valid = []
    skipped = Counter()
    for item in examples if isinstance(examples, list) else []:
        if not isinstance(item, dict):
            skipped["invalid_record"] += 1
            continue
        role = item.get("role")
        features = item.get("features")
        if role not in ROLES or not isinstance(features, list) or not features:
            skipped["invalid_label_or_features"] += 1
            continue
        if item.get("synthetic") is True and not include_synthetic:
            skipped["synthetic_excluded"] += 1
            continue
        valid.append(item)

    support = Counter(item["role"] for item in valid)
    labels = [role for role in ROLES if support[role] > 0]
    predictions = []
    actual = []
    for item in valid:
        output = predictor.predict_features(
            item["features"],
            item.get("previous_features", []),
            item.get("following_features", []),
        )
        predictions.append(output.get("role"))
        actual.append(item["role"])

    correct = sum(a == p for a, p in zip(actual, predictions))
    accuracy = correct / len(actual) if actual else 0.0
    per_role = {}
    f1_values = []
    confusion = {role: {pred: 0 for pred in labels} for role in labels}
    for role in labels:
        tp = sum(a == role and p == role for a, p in zip(actual, predictions))
        fp = sum(a != role and p == role for a, p in zip(actual, predictions))
        fn = sum(a == role and p != role for a, p in zip(actual, predictions))
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        f1_values.append(f1)
        per_role[role] = {
            "support": support[role],
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1": round(f1, 4),
        }
    for a, p in zip(actual, predictions):
        if p in confusion.get(a, {}):
            confusion[a][p] += 1

    under_sampled = [role for role in labels if support[role] < minimum_per_role]
    return {
        "examples_evaluated": len(valid),
        "accuracy": round(accuracy, 4),
        "macro_f1": round(sum(f1_values) / len(f1_values), 4) if f1_values else 0.0,
        "role_support": {role: support[role] for role in labels},
        "per_role": per_role,
        "confusion_matrix": confusion,
        "skipped": dict(skipped),
        "minimum_per_role": minimum_per_role,
        "under_sampled_roles": under_sampled,
        "evaluation_ready": bool(valid) and not under_sampled,
        "warning": (
            "العينة صغيرة؛ لا تعتمد النتائج للحكم على جودة النموذج."
            if not valid or under_sampled else
            "هذه نتيجة على مجموعة الاختبار المقدمة فقط؛ افصل ملفات الاختبار عن التدريب حسب المستند الأصلي."
        ),
        "privacy": "لا يتضمن التقرير نصوص الفقرات أو بصماتها.",
    }


def main():
    parser = argparse.ArgumentParser(description="تقييم نموذج أدوار الفقرات دون كشف النصوص")
    parser.add_argument("--dataset", required=True, help="JSON يحتوي examples للاختبار المنفصل")
    parser.add_argument("--model", default="models/model_quantized.onnx")
    parser.add_argument("--minimum-per-role", type=int, default=3)
    parser.add_argument("--include-synthetic", action="store_true")
    parser.add_argument("--output", default="paragraph_model_evaluation.json")
    args = parser.parse_args()

    payload = json.loads(Path(args.dataset).read_text(encoding="utf-8"))
    if not isinstance(payload, dict) or not isinstance(payload.get("examples"), list):
        raise SystemExit("صيغة الاختبار غير صحيحة: المتوقع كائن JSON يحتوي examples.")
    from arabic_paragraph_onnx_runtime import ArabicParagraphONNX
    predictor = ArabicParagraphONNX(args.model)
    report = evaluate_examples(
        payload["examples"], predictor,
        minimum_per_role=max(1, args.minimum_per_role),
        include_synthetic=args.include_synthetic,
    )
    Path(args.output).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if not report["evaluation_ready"]:
        raise SystemExit("الاختبار غير كافٍ بعد؛ أضف أمثلة اختبار مستقلة لكل فئة.")


if __name__ == "__main__":
    main()
