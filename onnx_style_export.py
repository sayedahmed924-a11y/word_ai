"""Export a trained Word-AI style autoencoder as a quantized ONNX model."""
from __future__ import annotations
import re
from pathlib import Path

def export_quantized_model(neural_model, output_path):
    try:
        import numpy as np
        import onnx
        from onnx import TensorProto, helper, numpy_helper
        from onnxruntime.quantization import QuantType, quantize_dynamic
    except ImportError as exc:
        raise RuntimeError("ثبّت متطلبات ONNX من requirements-onnx.txt أولاً.") from exc

    if not isinstance(neural_model, dict) or not neural_model.get("layers"):
        raise ValueError("لا توجد أوزان شبكة عصبية مدرّبة قابلة للتصدير.")
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    float_path = output_path.with_name(output_path.stem + ".float.onnx")
    nodes, initializers = [], []
    previous = "style_features"
    for index, layer in enumerate(neural_model["layers"]):
        weights = np.asarray(layer["w"], dtype=np.float32)
        bias = np.asarray(layer["b"], dtype=np.float32)
        if weights.ndim != 2 or bias.ndim != 1 or weights.shape[0] != bias.shape[0]:
            raise ValueError("بنية أوزان النموذج غير صالحة.")
        weight_name, bias_name = f"W{index}", f"B{index}"
        matmul_name, add_name = f"matmul_{index}", f"add_{index}"
        initializers.append(numpy_helper.from_array(weights.T.copy(), name=weight_name))
        initializers.append(numpy_helper.from_array(bias, name=bias_name))
        nodes.append(helper.make_node("MatMul", [previous, weight_name], [matmul_name]))
        nodes.append(helper.make_node("Add", [matmul_name, bias_name], [add_name]))
        output_name = f"layer_{index}"
        nodes.append(helper.make_node("Tanh", [add_name], [output_name]))
        previous = output_name

    graph = helper.make_graph(
        nodes, "WordAI_Style_Autoencoder",
        [helper.make_tensor_value_info("style_features", TensorProto.FLOAT, [None, 45])],
        [helper.make_tensor_value_info(previous, TensorProto.FLOAT, [None, 45])],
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
    try:
        float_path.unlink()
    except OSError:
        pass
    return {
        "path": str(output_path),
        "size_bytes": output_path.stat().st_size,
        "format": "ONNX",
        "quantization": "dynamic-int8",
        "input_features": 45,
        "output_features": 45,
    }

def safe_model_name(name):
    value = re.sub(r"[^A-Za-z0-9_-]+", "_", str(name)).strip("_")
    return value[:64] or "word_ai_style"
