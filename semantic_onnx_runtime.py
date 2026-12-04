"""CPU-only runtime for the compact Arabic semantic ONNX classifier."""
import math


def predict_arabic_document(text, model_path, labels, filename="", feature_version=1):
    try:
        import numpy as np
        import onnxruntime as ort
        from semantic_learning import _keyword_scores, normalize_arabic, text_vector
        session = ort.InferenceSession(str(model_path), providers=["CPUExecutionProvider"])
        values = np.asarray([text_vector(text, version=feature_version)], dtype=np.float32)
        output = session.run(None, {session.get_inputs()[0].name: values})[0][0]
        model_probs = [float(value) for value in output]
        lexical = _keyword_scores(text, filename)
        raw = [lexical.get(label, 0.0) for label in labels]
        peak = max(raw) if raw else 0.0
        if peak:
            exps = [math.exp(max(-30.0, min(0.0, (value-peak)*0.85))) for value in raw]
            total = sum(exps) or 1.0
            lexical_probs = [value/total for value in exps]
        else:
            lexical_probs = [1.0/max(1, len(labels))] * len(labels)
        combined = [0.78*m + 0.22*k for m, k in zip(model_probs, lexical_probs)]
        order = sorted(range(len(combined)), key=lambda i: combined[i], reverse=True)
        best = order[0]
        margin = combined[best] - (combined[order[1]] if len(order) > 1 else 0.0)
        normalized = normalize_arabic(text)
        from semantic_learning import KEYWORDS
        evidence = [term for term in KEYWORDS.get(labels[best], ())
                    if normalize_arabic(term) in normalized]
        confidence = combined[best]
        if not evidence and lexical[labels[best]] == 0:
            confidence *= 0.82
        return {
            "document_type": labels[best],
            "confidence": round(confidence, 4),
            "margin": round(margin, 4),
            "needs_review": confidence < 0.58 or margin < 0.12,
            "evidence": evidence[:8],
            "model_confidence": round(model_probs[best], 4),
        }
    except Exception:
        return None
