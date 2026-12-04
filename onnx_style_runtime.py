"""Optional ONNX Runtime inference for trained style profiles."""
from __future__ import annotations
from pathlib import Path

def refine_style_sample(sample, model_path):
    try:
        import numpy as np
        import onnxruntime as ort
        from neural_style import sample_to_vector, vector_to_profile
    except ImportError:
        return None
    path = Path(model_path)
    if not path.is_file():
        return None
    try:
        session = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])
        vector = np.asarray([sample_to_vector(sample)], dtype=np.float32)
        output = session.run(None, {session.get_inputs()[0].name: vector})[0][0].tolist()
        return vector_to_profile(output)
    except Exception:
        return None
