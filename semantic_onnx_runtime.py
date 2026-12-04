"""CPU-only runtime for the compact Arabic semantic ONNX classifier."""
def predict_arabic_document(text, model_path, labels):
    try:
        import numpy as np
        import onnxruntime as ort
        from semantic_learning import text_vector
        session = ort.InferenceSession(str(model_path), providers=["CPUExecutionProvider"])
        values = np.asarray([text_vector(text)], dtype=np.float32)
        output = session.run(None, {session.get_inputs()[0].name: values})[0][0]
        index = int(output.argmax())
        return {"document_type": labels[index], "confidence": round(float(output[index]), 4)}
    except Exception:
        return None
