"""Tiny offline denoising autoencoder for HTML-derived document design features.

Pure Python implementation: no PyTorch/TensorFlow download, CPU-only, low RAM.
The model learns a compact representation of supported visual style tokens.
"""
from __future__ import annotations

import math
import random

VERSION = 1
FEATURES = 45
HIDDEN = (32, 16, 8, 16, 32)
MIN_SAMPLES = 4


def _rgb(value, fallback):
    if isinstance(value, (list, tuple)) and len(value) >= 3:
        return [max(0, min(255, int(x))) / 255.0 for x in value[:3]]
    raw = str(value or "").strip().lstrip("#")
    if len(raw) == 6:
        try:
            return [int(raw[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
        except ValueError:
            pass
    return [x / 255.0 for x in fallback]


def _font_bucket(name):
    # Stable across Python runs; built-in hash() is intentionally avoided.
    value = sum((i + 1) * ord(ch) for i, ch in enumerate(str(name or "Arial").lower()))
    result = [0.0] * 8
    result[value % 8] = 1.0
    return result


def sample_to_vector(sample):
    """Map supported HTML/DOCX style metadata to a normalized fixed vector."""
    out = [
        float(sample.get("font_size", 11)) / 36.0,
        float(sample.get("title_size", 18)) / 48.0,
        float(sample.get("heading_size", 14)) / 36.0,
        float(sample.get("space_after", 6)) / 24.0,
        float(sample.get("line_spacing", 1.15)) / 2.5,
        float(sample.get("margin", 2)) / 5.0,
        float(sample.get("table_font_size", 10)) / 24.0,
    ]
    out += _rgb(sample.get("accent"), (31, 78, 121))
    out += _rgb(sample.get("body_color"), (38, 50, 56))
    out += _rgb(sample.get("title_color", sample.get("accent")), (31, 78, 121))
    out += _rgb(sample.get("heading_color", sample.get("accent")), (31, 78, 121))
    out += _rgb(sample.get("table_fill"), (220, 234, 245))
    out += _rgb(sample.get("table_border"), (198, 210, 220))
    for key, default in (("title_align", "center"), ("heading_align", "right"),
                         ("paragraph_align", "right")):
        options = ("right", "center", "left", "justify")
        choice = str(sample.get(key, default)).lower()
        out += [1.0 if choice == option else 0.0 for option in options]
    out += _font_bucket(sample.get("font_name", "Arial"))
    if len(out) != FEATURES:
        raise ValueError("Internal style feature vector size mismatch.")
    return [max(-1.0, min(1.0, float(x))) for x in out]


def _tanh(x):
    return math.tanh(max(-12.0, min(12.0, x)))


def _init_model(seed=17):
    rng = random.Random(seed)
    sizes = (FEATURES,) + HIDDEN + (FEATURES,)
    layers = []
    for fan_in, fan_out in zip(sizes, sizes[1:]):
        scale = math.sqrt(2.0 / (fan_in + fan_out))
        layers.append({
            "w": [[rng.uniform(-scale, scale) for _ in range(fan_in)]
                  for _ in range(fan_out)],
            "b": [0.0] * fan_out,
        })
    return {"version": VERSION, "features": FEATURES, "hidden": list(HIDDEN),
            "layers": layers}


def _forward(model, values):
    activations = [values]
    current = values
    for layer in model["layers"]:
        nxt = [_tanh(sum(w * x for w, x in zip(row, current)) + bias)
               for row, bias in zip(layer["w"], layer["b"])]
        activations.append(nxt)
        current = nxt
    return current, activations


def encode(model, values):
    current = values
    for layer in model["layers"][:3]:
        current = [_tanh(sum(w * x for w, x in zip(row, current)) + bias)
                   for row, bias in zip(layer["w"], layer["b"])]
    return current


def reconstruct(model, values):
    return _forward(model, values)[0]


def train_neural_style(samples, epochs=25, seed=17):
    """Train a compact denoising autoencoder from parsed style samples."""
    usable = [s for s in samples if isinstance(s, dict)]
    if len(usable) < MIN_SAMPLES:
        return {
            "available": False,
            "reason": "يلزم 4 نماذج HTML صالحة على الأقل لبدء تدريب الشبكة.",
            "sample_count": len(usable),
            "model": None,
            "neural_profile": None,
        }

    vectors = [sample_to_vector(s) for s in usable]
    model = _init_model(seed)
    rng = random.Random(seed + 101)
    learning_rate = 0.012
    final_loss = 0.0

    for epoch in range(max(1, int(epochs))):
        order = list(range(len(vectors)))
        rng.shuffle(order)
        total_loss = 0.0
        for index in order:
            target = vectors[index]
            noisy = [max(-1.0, min(1.0, x + rng.uniform(-0.08, 0.08))) for x in target]
            prediction, activations = _forward(model, noisy)
            delta = [2.0 * (p - y) / FEATURES for p, y in zip(prediction, target)]
            total_loss += sum((p - y) ** 2 for p, y in zip(prediction, target)) / FEATURES

            for layer_index in range(len(model["layers"]) - 1, -1, -1):
                layer = model["layers"][layer_index]
                previous = activations[layer_index]
                current = activations[layer_index + 1]
                delta_z = [d * (1.0 - a * a) for d, a in zip(delta, current)]
                previous_delta = [
                    sum(layer["w"][j][i] * delta_z[j] for j in range(len(delta_z)))
                    for i in range(len(previous))
                ]
                for j, row in enumerate(layer["w"]):
                    for i in range(len(row)):
                        row[i] -= learning_rate * delta_z[j] * previous[i]
                    layer["b"][j] -= learning_rate * delta_z[j]
                delta = previous_delta
        final_loss = total_loss / len(vectors)

    decoded = [reconstruct(model, vector) for vector in vectors]
    prototype = [sum(row[i] for row in decoded) / len(decoded) for i in range(FEATURES)]
    return {
        "available": True,
        "algorithm": "deep_denoising_autoencoder",
        "version": VERSION,
        "sample_count": len(vectors),
        "epochs": max(1, int(epochs)),
        "loss": round(final_loss, 7),
        "model": model,
        "neural_profile": vector_to_profile(prototype),
    }


def vector_to_profile(vector):
    """Decode the continuous/choice fields used by the Word formatter."""
    def color(offset):
        # Inputs are normalized to [0, 1], not [-1, 1].
        return [max(0, min(255, int(round(vector[offset + i] * 255.0))))
                for i in range(3)]

    def alignment(offset, default):
        values = vector[offset:offset + 4]
        return ("right", "center", "left", "justify")[max(range(4), key=lambda i: values[i])] if values else default

    return {
        "font_size": round(max(8, min(24, vector[0] * 36)), 2),
        "title_size": round(max(12, min(36, vector[1] * 48)), 2),
        "heading_size": round(max(10, min(28, vector[2] * 36)), 2),
        "space_after": round(max(0, min(18, vector[3] * 24)), 2),
        "line_spacing": round(max(0.9, min(2.0, vector[4] * 2.5)), 2),
        "margin": round(max(1, min(3.5, vector[5] * 5)), 2),
        "table_font_size": round(max(8, min(16, vector[6] * 24)), 2),
        "accent": color(7),
        "body_color": color(10),
        "title_color": color(13),
        "heading_color": color(16),
        "table_fill": "%02X%02X%02X" % tuple(color(19)),
        "table_border": "%02X%02X%02X" % tuple(color(22)),
        "title_align": alignment(25, "center"),
        "heading_align": alignment(29, "right"),
        "paragraph_align": alignment(33, "right"),
    }


def model_summary(payload):
    if not payload or not payload.get("available"):
        return {"available": False, "sample_count": (payload or {}).get("sample_count", 0)}
    return {key: payload.get(key) for key in ("available", "algorithm", "sample_count", "epochs", "loss")}
