"""Train and export the contextual Arabic paragraph-role model to quantized ONNX.

Input: hashed target + previous + following paragraph features from the local
paragraph_role_feedback.json file. Raw paragraph text is never required.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import random
import re

FEATURES_PER_CONTEXT = 192
INPUT_FEATURES = FEATURES_PER_CONTEXT * 3
HIDDEN = (96, 48)
MIN_PER_ROLE = 2
ROLES = (
    "title", "heading", "paragraph", "bullet_item", "numbered_item",
    "list_item", "implicit_list_item", "table_candidate",
    "table_row_candidate", "caption", "quote",
)


def _feature_vector(example):
    values = [0.0] * INPUT_FEATURES
    for segment, key in enumerate(("features", "previous_features", "following_features")):
        for fingerprint in example.get(key, []) or []:
            digest = hashlib.sha256(str(fingerprint).encode("utf-8")).digest()
            index = int.from_bytes(digest[:4], "big") % FEATURES_PER_CONTEXT
            sign = 1.0 if digest[4] & 1 else -1.0
            values[segment * FEATURES_PER_CONTEXT + index] += sign
    norm = math.sqrt(sum(value * value for value in values)) or 1.0
    return [value / norm for value in values]


def _softmax(values):
    peak = max(values)
    exps = [math.exp(max(-30.0, min(0.0, value - peak))) for value in values]
    total = sum(exps) or 1.0
    return [value / total for value in exps]


def train(examples, epochs=180, seed=37):
    import numpy as np

    grouped = {role: [] for role in ROLES}
    for item in examples:
        role = item.get("role")
        if role in grouped and item.get("features"):
            grouped[role].append(_feature_vector(item))
    labels = [role for role in ROLES if len(grouped[role]) >= MIN_PER_ROLE]
    if len(labels) < 2:
        counts = {role: len(rows) for role, rows in grouped.items() if rows}
        raise ValueError(
            "يلزم تصحيح فقرتين على الأقل لكل فئة، وفئتين مختلفتين على الأقل. "
            "الأعداد الحالية: " + json.dumps(counts, ensure_ascii=False)
        )

    rng = random.Random(seed)
    x, y = [], []
    for class_index, role in enumerate(labels):
        rows = list(grouped[role])
        rng.shuffle(rows)
        for row in rows:
            x.append(row)
            y.append(class_index)
    order = list(range(len(x)))
    rng.shuffle(order)
    X = np.asarray([x[i] for i in order], dtype=np.float32)
    Y = np.asarray([y[i] for i in order], dtype=np.int64)

    dims = (INPUT_FEATURES,) + HIDDEN + (len(labels),)
    layers = []
    for fan_in, fan_out in zip(dims, dims[1:]):
        scale = math.sqrt(2.0 / (fan_in + fan_out))
        layers.append({
            "w": np.asarray([[rng.uniform(-scale, scale) for _ in range(fan_in)]
                             for _ in range(fan_out)], dtype=np.float32),
            "b": np.zeros(fan_out, dtype=np.float32),
        })

    lr = 0.025
    for _ in range(max(1, epochs)):
        for index in range(len(X)):
            activations = [X[index]]
            current = X[index]
            for li, layer in enumerate(layers):
                z = layer["w"] @ current + layer["b"]
                current = _softmax(z) if li == len(layers) - 1 else np.tanh(np.clip(z, -10, 10))
                activations.append(current)
            delta = np.asarray(activations[-1], dtype=np.float32).copy()
            delta[Y[index]] -= 1.0
            for li in range(len(layers) - 1, -1, -1):
                layer = layers[li]
                prev = activations[li]
                dz = delta if li == len(layers) - 1 else delta * (1.0 - activations[li + 1] ** 2)
                previous_delta = layer["w"].T @ dz
                layer["w"] -= lr * np.outer(dz, prev)
                layer["b"] -= lr * dz
                delta = previous_delta

    return labels, layers, len(X)


def export_onnx(labels, layers, output_path):
    import numpy as np
    import onnx
    from onnx import TensorProto, helper, numpy_helper
    from onnxruntime.quantization import QuantType, quantize_dynamic

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    float_path = output_path.with_name(output_path.stem + ".float.onnx")
    nodes, initializers = [], []
    previous = "context_features"
    for index, layer in enumerate(layers):
        w_name, b_name = f"W{index}", f"B{index}"
        matmul, add = f"matmul_{index}", f"add_{index}"
        initializers.append(numpy_helper.from_array(layer["w"].T.copy(), name=w_name))
        initializers.append(numpy_helper.from_array(layer["b"].copy(), name=b_name))
        nodes.append(helper.make_node("MatMul", [previous, w_name], [matmul]))
        nodes.append(helper.make_node("Add", [matmul, b_name], [add]))
        result = f"hidden_{index}" if index < len(layers) - 1 else "role_probabilities"
        if index < len(layers) - 1:
            nodes.append(helper.make_node("Tanh", [add], [result]))
        else:
            nodes.append(helper.make_node("Softmax", [add], [result], axis=1))
        previous = result

    graph = helper.make_graph(
        nodes, "Arabic_Contextual_Paragraph_Roles",
        [helper.make_tensor_value_info("context_features", TensorProto.FLOAT, [None, INPUT_FEATURES])],
        [helper.make_tensor_value_info("role_probabilities", TensorProto.FLOAT, [None, len(labels)])],
        initializer=initializers,
    )
    model = helper.make_model(graph, opset_imports=[helper.make_opsetid("", 13)])
    model.ir_version = min(model.ir_version, 9)
    onnx.checker.check_model(model)
    onnx.save(model, str(float_path))
    quantize_dynamic(
        model_input=str(float_path), model_output=str(output_path),
        weight_type=QuantType.QInt8, op_types_to_quantize=["MatMul"],
    )
    quantized = onnx.load(str(output_path))
    onnx.checker.check_model(quantized)
    float_path.unlink(missing_ok=True)
    metadata = {
        "model": output_path.name, "labels": labels,
        "input_features": INPUT_FEATURES,
        "context_order": ["target", "previous", "following"],
        "feature_version": 1, "quantization": "dynamic-int8",
    }
    output_path.with_suffix(".labels.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return output_path.stat().st_size


def main():
    parser = argparse.ArgumentParser(description="Train contextual Arabic paragraph ONNX model")
    parser.add_argument("--feedback", default=str(Path.home() / "Documents" / "WordAIFormatter" / "paragraph_role_feedback.json"))
    parser.add_argument("--output", default="models/model_quantized.onnx")
    parser.add_argument("--epochs", type=int, default=180)
    args = parser.parse_args()

    source = Path(args.feedback)
    if not source.is_file():
        raise SystemExit("لم يُعثر على ملف التصحيحات المحلي: " + str(source))
    payload = json.loads(source.read_text(encoding="utf-8"))
    examples = payload.get("examples", [])
    labels, layers, count = train(examples, epochs=args.epochs)
    size = export_onnx(labels, layers, args.output)
    print("تم إنشاء النموذج:", args.output)
    print("عدد أمثلة التدريب:", count)
    print("الفئات:", "، ".join(labels))
    print("الحجم بالميجابايت:", round(size / (1024 * 1024), 3))
    print("ملف الفئات:", str(Path(args.output).with_suffix(".labels.json")))


if __name__ == "__main__":
    main()
