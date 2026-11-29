"""Very small offline neural regressor for predicting numeric Word formatting.

Architecture: 8 structural inputs -> 6 sigmoid neurons -> 7 style values.
Pure Python, deterministic training, tiny JSON weights, no external ML packages.
"""
from __future__ import annotations

import math
import random

VERSION = 1
INPUTS = (
    ("paragraph_count", 100),
    ("table_count", 10),
    ("list_count", 30),
    ("heading_count", 20),
    ("average_paragraph_length", 100),
    ("text_length", 10000),
    ("table_cell_count", 200),
    ("image_count", 20),
)
OUTPUTS = (
    ("font_size", 24), ("title_size", 36), ("heading_size", 28),
    ("space_after", 18), ("line_spacing", 2.0), ("margin", 3.5),
    ("table_font_size", 16),
)
HIDDEN = 6
MIN_SAMPLES = 4


def _sigmoid(value):
    value = max(-20.0, min(20.0, value))
    return 1.0 / (1.0 + math.exp(-value))


def _features(structure):
    return [
        min(1.0, math.log1p(max(0.0, float(structure.get(key, 0)))) /
            math.log1p(scale))
        for key, scale in INPUTS
    ]


def _targets(sample):
    values = []
    for key, scale in OUTPUTS:
        raw = float(sample.get(key, scale * 0.5))
        values.append(max(0.0, min(1.0, raw / scale)))
    return values


def _forward(model, values):
    hidden = [
        _sigmoid(sum(w * x for w, x in zip(row, values)) + bias)
        for row, bias in zip(model["w1"], model["b1"])
    ]
    output = [
        _sigmoid(sum(w * x for w, x in zip(row, hidden)) + bias)
        for row, bias in zip(model["w2"], model["b2"])
    ]
    return hidden, output


def train_tiny_format_ai(samples, epochs=160, seed=29):
    rows = [
        ( _features(s.get("structure", {})), _targets(s) )
        for s in samples
        if isinstance(s, dict) and isinstance(s.get("structure"), dict)
    ]
    if len(rows) < MIN_SAMPLES:
        return {
            "available": False, "algorithm": "tiny_mlp_8_6_7",
            "sample_count": len(rows), "model": None,
            "reason": "يلزم 4 نماذج منسقة على الأقل لتدريب مساعد التنسيق الصغير."
        }

    rng = random.Random(seed)
    model = {
        "version": VERSION,
        "input_keys": [x[0] for x in INPUTS],
        "output_keys": [x[0] for x in OUTPUTS],
        "w1": [[rng.uniform(-0.25, 0.25) for _ in INPUTS] for _ in range(HIDDEN)],
        "b1": [0.0] * HIDDEN,
        "w2": [[rng.uniform(-0.25, 0.25) for _ in range(HIDDEN)] for _ in OUTPUTS],
        "b2": [0.0] * len(OUTPUTS),
    }
    rate = 0.08
    loss = 0.0
    for _ in range(max(1, int(epochs))):
        order = list(range(len(rows)))
        rng.shuffle(order)
        total = 0.0
        for index in order:
            x, target = rows[index]
            hidden, output = _forward(model, x)
            total += sum((a-b)**2 for a,b in zip(output, target)) / len(target)
            delta_out = [(a-b) * a * (1-a) for a,b in zip(output, target)]
            delta_hidden = [
                sum(model["w2"][j][i] * delta_out[j] for j in range(len(OUTPUTS)))
                * hidden[i] * (1-hidden[i])
                for i in range(HIDDEN)
            ]
            for j in range(len(OUTPUTS)):
                for i in range(HIDDEN):
                    model["w2"][j][i] -= rate * delta_out[j] * hidden[i]
                model["b2"][j] -= rate * delta_out[j]
            for j in range(HIDDEN):
                for i in range(len(INPUTS)):
                    model["w1"][j][i] -= rate * delta_hidden[j] * x[i]
                model["b1"][j] -= rate * delta_hidden[j]
        loss = total / len(rows)

    return {
        "available": True, "algorithm": "tiny_mlp_8_6_7",
        "sample_count": len(rows), "epochs": max(1, int(epochs)),
        "loss": round(loss, 6), "model": model,
    }


def predict_tiny_format_ai(model, structure):
    if not isinstance(model, dict) or model.get("version") != VERSION:
        return None
    if len(model.get("w1", [])) != HIDDEN or len(model.get("w2", [])) != len(OUTPUTS):
        return None
    _, output = _forward(model, _features(structure or {}))
    return {
        key: round(max(0.0, min(scale, value * scale)), 2)
        for (key, scale), value in zip(OUTPUTS, output)
    }


def model_summary(training):
    if not isinstance(training, dict):
        return {"available": False}
    return {
        key: training.get(key)
        for key in ("available", "algorithm", "sample_count", "epochs", "loss", "reason")
        if key in training
    }
