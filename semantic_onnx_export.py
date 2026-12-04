"""Export the tiny Arabic semantic classifier to dynamic INT8 ONNX."""
from pathlib import Path
import re

def export_semantic_onnx(payload, output_path):
    if not payload or not payload.get("available") or not payload.get("model"):
        raise ValueError("لا يوجد مصنف لغوي مدرّب قابل للتصدير.")
    try:
        import numpy as np
        import onnx
        from onnx import helper, TensorProto, numpy_helper
        from onnxruntime.quantization import quantize_dynamic, QuantType
    except ImportError as exc:
        raise RuntimeError("ثبّت متطلبات ONNX الاختيارية أولاً.") from exc

    layers = payload["model"]["layers"]
    labels = list(payload["labels"])
    nodes, initializers = [], []
    previous = "input"
    for index, layer in enumerate(layers):
        weights = np.asarray(layer["w"], dtype=np.float32).T
        bias = np.asarray(layer["b"], dtype=np.float32)
        w_name, b_name = f"W{index}", f"B{index}"
        mat_name, add_name = f"mat{index}", f"add{index}"
        initializers.extend([numpy_helper.from_array(weights, w_name),
                             numpy_helper.from_array(bias, b_name)])
        nodes.append(helper.make_node("MatMul", [previous, w_name], [mat_name]))
        nodes.append(helper.make_node("Add", [mat_name, b_name], [add_name]))
        current = f"layer{index}"
        if index < len(layers) - 1:
            nodes.append(helper.make_node("Tanh", [add_name], [current]))
        else:
            nodes.append(helper.make_node("Softmax", [add_name], [current], axis=1))
        previous = current

    graph = helper.make_graph(nodes, "ArabicTinySemanticClassifier",
        [helper.make_tensor_value_info("input", TensorProto.FLOAT, [1, 192])],
        [helper.make_tensor_value_info(previous, TensorProto.FLOAT, [1, len(labels)])],
        initializer=initializers)
    model = helper.make_model(graph, opset_imports=[helper.make_opsetid("", 17)])
    model.ir_version = 9
    onnx.checker.check_model(model)
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.with_name(target.stem + "_fp32.onnx")
    onnx.save(model, str(temp))
    quantize_dynamic(str(temp), str(target), weight_type=QuantType.QInt8,
                     op_types_to_quantize=["MatMul"])
    temp.unlink(missing_ok=True)
    onnx.checker.check_model(onnx.load(str(target)))
    return {"available": True, "format": "ONNX", "quantization": "dynamic INT8",
            "input_features": 192, "labels": labels, "size_bytes": target.stat().st_size}
