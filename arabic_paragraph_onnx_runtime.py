"""Runtime adapter for the quantized contextual Arabic paragraph-role ONNX model."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path

FEATURES_PER_CONTEXT = 192
INPUT_FEATURES = FEATURES_PER_CONTEXT * 3


def _vector(text_features, previous_features, following_features):
    import numpy as np
    values = np.zeros((1, INPUT_FEATURES), dtype=np.float32)
    for segment, fingerprints in enumerate((text_features, previous_features, following_features)):
        for fingerprint in fingerprints or []:
            digest = hashlib.sha256(str(fingerprint).encode("utf-8")).digest()
            index = int.from_bytes(digest[:4], "big") % FEATURES_PER_CONTEXT
            values[0, segment * FEATURES_PER_CONTEXT + index] += 1.0 if digest[4] & 1 else -1.0
    norm = float(np.linalg.norm(values)) or 1.0
    return values / norm


class ArabicParagraphONNX:
    def __init__(self, model_path):
        import onnxruntime as ort
        self.model_path = Path(model_path)
        metadata_path = self.model_path.with_suffix(".labels.json")
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        if metadata.get("input_features") != INPUT_FEATURES or metadata.get("context_order") != ["target", "previous", "following"]:
            raise ValueError("إصدار خصائص نموذج ONNX غير متوافق.")
        self.labels = metadata["labels"]
        self.session = ort.InferenceSession(str(self.model_path), providers=["CPUExecutionProvider"])
        self.input_name = self.session.get_inputs()[0].name

    def predict_features(self, text_features, previous_features=None, following_features=None):
        """Predict from pre-hashed features; useful for private held-out evaluation."""
        values = _vector(text_features, previous_features or [], following_features or [])
        probabilities = self.session.run(None, {self.input_name: values})[0][0]
        best = int(probabilities.argmax())
        return {
            "role": self.labels[best],
            "confidence": round(float(probabilities[best]), 4),
            "probabilities": {label: round(float(probabilities[i]), 4) for i, label in enumerate(self.labels)},
            "source": "onnx_int8",
        }

    def predict(self, text, previous="", following=""):
        from structure_understanding import _hashed_features
        return self.predict_features(
            _hashed_features(text), _hashed_features(previous), _hashed_features(following)
        )
