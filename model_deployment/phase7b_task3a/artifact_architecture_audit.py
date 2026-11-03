import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import onnx
import torch
from onnx import numpy_helper

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "phase7b_task3"))
from common import (
    CHECKPOINT,
    CLASS_MAPPING,
    NUM_CLASSES,
    ONNX,
    ROOT,
    load_pytorch_model,
    manifest_samples,
    restore_graph_links,
)

TASK_DIR = ROOT / "model_deployment" / "phase7b_task3a"
OUTPUT = TASK_DIR / "artifact_architecture_audit.json"

BODY_RE = re.compile(r"^\s*%(\S+) = (\w+)\[.*?\]\((.*)\)\s*$")
TENSOR_RE = re.compile(r"^\s*%(\S+)\[(\w+),\s*([^\]]+)\](?:,\s*exponents:\s*\[([^\]]+)\])?\s*$")

ARTIFACTS = [
    ("pytorch_checkpoint_root", CHECKPOINT),
    ("pytorch_checkpoint_training_outputs", ROOT / "model_training" / "outputs" / "mobilenet_v3_small_best.pt"),
    ("onnx_source", ONNX),
    ("current_default_espdl", ROOT / "model_deployment" / "espdl_output" / "cotton_disease_espdl.espdl"),
    ("earlier_optimized_espdl", ROOT / "model_deployment" / "baseline_w8a8_optimized" / "cotton_disease_espdl_w8a8_optimized.espdl"),
    ("earlier_optimized_output_copy", ROOT / "model_deployment" / "espdl_w8a8_optimized_output" / "cotton_disease_espdl_w8a8_optimized.espdl"),
    ("earlier_mixed_precision_attempt", ROOT / "model_deployment" / "espdl_w8a8_fixed_output" / "cotton_disease_espdl_w8a8_fixed.espdl"),
    ("task3_temp_baseline_surrogate", ROOT / "model_deployment" / "phase7b_task3" / "temp_baseline.espdl"),
    ("task3a_temp_investigation", TASK_DIR / "temp_investigation.espdl"),
    ("investigation_minmax_candidate", ROOT / "model_deployment" / "investigation_tmp" / "alg_minmax.espdl"),
    ("investigation_percentile_candidate", ROOT / "model_deployment" / "investigation_tmp" / "alg_percentile.espdl"),
    ("investigation_kl_candidate", ROOT / "model_deployment" / "investigation_tmp" / "alg_kl.espdl"),
    ("investigation_default_candidate", ROOT / "model_deployment" / "investigation_tmp" / "alg_default.espdl"),
    ("E01_kl_eq_tqt_100", ROOT / "model_deployment" / "phase7b_task3" / "experiments" / "E01_kl_eq_tqt_100" / "candidate.espdl"),
    ("E02_kl_eq_tqt_300", ROOT / "model_deployment" / "phase7b_task3" / "experiments" / "E02_kl_eq_tqt_300" / "candidate.espdl"),
    ("E03_minmax_eq_tqt_300", ROOT / "model_deployment" / "phase7b_task3" / "experiments" / "E03_minmax_eq_tqt_300" / "candidate.espdl"),
    ("E07_kl_eq_tqt_100_per_channel", ROOT / "model_deployment" / "phase7b_task3" / "experiments" / "E07_kl_eq_tqt_100_per_channel" / "candidate.espdl"),
    ("E08_kl100_output_recal", ROOT / "model_deployment" / "phase7b_task3" / "experiments" / "E08_kl100_post_tqt_output_recal" / "candidate.espdl"),
    ("firmware_kernel_patch", ROOT / "firmware" / "esp32" / "espdl_inference" / "patches" / "esp-dl-3.3.14-s3-negative-mac-shift.patch"),
]

INFO_FILES = {
    "current_default_espdl": ROOT / "model_deployment" / "espdl_output" / "cotton_disease_espdl.info",
    "earlier_optimized_espdl": ROOT / "model_deployment" / "baseline_w8a8_optimized" / "cotton_disease_espdl_w8a8_optimized.info",
    "task3_temp_baseline_surrogate": ROOT / "model_deployment" / "phase7b_task3" / "temp_baseline.info",
    "investigation_minmax_candidate": ROOT / "model_deployment" / "investigation_tmp" / "alg_minmax.info",
    "investigation_percentile_candidate": ROOT / "model_deployment" / "investigation_tmp" / "alg_percentile.info",
    "E01_kl_eq_tqt_100": ROOT / "model_deployment" / "phase7b_task3" / "experiments" / "E01_kl_eq_tqt_100" / "candidate.info",
    "E03_minmax_eq_tqt_300": ROOT / "model_deployment" / "phase7b_task3" / "experiments" / "E03_minmax_eq_tqt_300" / "candidate.info",
    "E07_kl_eq_tqt_100_per_channel": ROOT / "model_deployment" / "phase7b_task3" / "experiments" / "E07_kl_eq_tqt_100_per_channel" / "candidate.info",
}

JSON_FILES = {
    "current_default_espdl": ROOT / "model_deployment" / "espdl_output" / "cotton_disease_espdl.json",
    "earlier_optimized_espdl": ROOT / "model_deployment" / "baseline_w8a8_optimized" / "cotton_disease_espdl_w8a8_optimized.json",
    "task3_temp_baseline_surrogate": ROOT / "model_deployment" / "phase7b_task3" / "temp_baseline.json",
    "investigation_minmax_candidate": ROOT / "model_deployment" / "investigation_tmp" / "alg_minmax.json",
    "investigation_percentile_candidate": ROOT / "model_deployment" / "investigation_tmp" / "alg_percentile.json",
    "E01_kl_eq_tqt_100": ROOT / "model_deployment" / "phase7b_task3" / "experiments" / "E01_kl_eq_tqt_100" / "candidate.json",
    "E03_minmax_eq_tqt_300": ROOT / "model_deployment" / "phase7b_task3" / "experiments" / "E03_minmax_eq_tqt_300" / "candidate.json",
    "E07_kl_eq_tqt_100_per_channel": ROOT / "model_deployment" / "phase7b_task3" / "experiments" / "E07_kl_eq_tqt_100_per_channel" / "candidate.json",
}

GRAPH_PICKLES = {
    "E01_kl_eq_tqt_100": ROOT / "model_deployment" / "phase7b_task3" / "experiments" / "E01_kl_eq_tqt_100" / "graph.pkl",
    "E03_minmax_eq_tqt_300": ROOT / "model_deployment" / "phase7b_task3" / "experiments" / "E03_minmax_eq_tqt_300" / "graph.pkl",
    "E07_kl_eq_tqt_100_per_channel": ROOT / "model_deployment" / "phase7b_task3" / "experiments" / "E07_kl_eq_tqt_100_per_channel" / "graph.pkl",
}


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_info(path):
    tensors = {}
    body = []
    op_types = Counter()
    in_body = False
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            stripped = line.strip()
            if stripped == ") {":
                in_body = True
                continue
            if in_body:
                if stripped == "}":
                    in_body = False
                    continue
                match = BODY_RE.match(line)
                if match:
                    output_name, op_type, inputs = match.groups()
                    input_names = tuple(item.strip().lstrip("%") for item in inputs.split(",") if item.strip())
                    body.append((op_type, input_names, output_name))
                    op_types[op_type] += 1
                continue
            match = TENSOR_RE.match(line)
            if match:
                name, dtype, shape, exponent = match.groups()
                tensors[name] = {
                    "dtype": dtype,
                    "shape": [item.strip() for item in shape.split(",")],
                    "exponent": None if exponent is None else int(exponent.strip()),
                }
    body_repr = json.dumps(body, separators=(",", ":"))
    return {
        "path": str(path),
        "input": tensors.get("input"),
        "output": tensors.get("output"),
        "declared_tensors": len(tensors),
        "operations": len(body),
        "op_types": dict(sorted(op_types.items())),
        "body_sha256": hashlib.sha256(body_repr.encode("utf-8")).hexdigest(),
        "first_body_ops": body[:6],
        "last_body_ops": body[-6:],
        "classifier_weight_shape": tensors.get("classifier.3.weight"),
        "classifier_bias_shape": tensors.get("classifier.3.bias"),
    }


def parse_json_metadata(path):
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    per_tensor = per_channel = activated = passive = 0
    output_config = None
    classifier_weight_config = None
    for op_name, configs in data.get("configs", {}).items():
        for tensor_name, config in configs.items():
            policy = config.get("policy", {})
            if policy.get("PER_CHANNEL"):
                per_channel += 1
            elif policy.get("PER_TENSOR"):
                per_tensor += 1
            state = config.get("state")
            if state == "ACTIVATED":
                activated += 1
            elif state == "PASSIVE":
                passive += 1
            if op_name == "node_linear_1" and tensor_name == "output":
                output_config = config
            if tensor_name == "classifier.3.weight":
                classifier_weight_config = config
    dispatchings = data.get("dispatchings", {})
    return {
        "path": str(path),
        "top_level_keys": sorted(data.keys()),
        "config_operations": len(data.get("configs", {})),
        "per_tensor_configs": per_tensor,
        "per_channel_configs": per_channel,
        "activated_configs": activated,
        "passive_configs": passive,
        "dispatch_platforms": dict(Counter(dispatchings.values())),
        "output_config": output_config,
        "classifier_weight_config": classifier_weight_config,
    }


def load_graph_signature(path):
    import pickle

    with open(path, "rb") as f:
        graph = restore_graph_links(pickle.load(f))
    body = []
    for op in graph.operations.values():
        body.append((
            op.name,
            op.type,
            tuple(var.name for var in op.inputs),
            tuple(var.name for var in op.outputs),
        ))
    body_repr = json.dumps(body, separators=(",", ":"))
    per_channel = 0
    for op in graph.operations.values():
        if op.type not in {"Conv", "Gemm"} or not hasattr(op, "config"):
            continue
        weight_config = op.config.input_quantization_config[1]
        if int(weight_config.scale.detach().cpu().numpy().ravel().size) > 1:
            per_channel += 1
    output_op = graph.variables["output"].source_op
    output_config = output_op.config.output_quantization_config[0]
    return {
        "path": str(path),
        "operations": len(graph.operations),
        "variables": len(graph.variables),
        "inputs": list(graph.inputs),
        "outputs": list(graph.outputs),
        "signature_sha256": hashlib.sha256(body_repr.encode("utf-8")).hexdigest(),
        "first_ops": body[:6],
        "last_ops": body[-6:],
        "per_channel_weight_operations": per_channel,
        "output_scale": float(output_config.scale),
        "output_policy": {key: bool(getattr(output_config.policy, key, False)) for key in
                          ["PER_TENSOR", "PER_CHANNEL", "SYMMETRICAL", "POWER_OF_2"]},
    }


def compare_pytorch_onnx():
    model, checkpoint_info = load_pytorch_model()
    state = model.state_dict()
    onnx_model = onnx.load(str(ONNX))
    initializers = {init.name: numpy_helper.to_array(init) for init in onnx_model.graph.initializer}
    compared = []
    missing = []
    mismatches = []
    for name, tensor in state.items():
        source = tensor.detach().cpu().numpy()
        target = initializers.get(name)
        if target is None and name.endswith(".bias"):
            target = initializers.get(name.replace(".bias", ".weight_bias"))
        if target is None:
            missing.append(name)
            continue
        target = target.reshape(source.shape)
        max_diff = float(np.abs(source.astype(np.float64) - target.astype(np.float64)).max())
        exact = bool(np.array_equal(source, target))
        compared.append({"parameter": name, "shape": list(source.shape), "max_abs_difference": max_diff, "exact": exact})
        if not exact:
            mismatches.append(name)
    onnx_op_types = Counter(node.op_type for node in onnx_model.graph.node)
    depthwise = 0
    pointwise = 0
    grouped = []
    for node in onnx_model.graph.node:
        if node.op_type != "Conv":
            continue
        attrs = {attr.name: attr for attr in node.attribute}
        group = int(attrs["group"].i) if "group" in attrs else 1
        weight = initializers.get(node.input[1])
        if weight is None:
            continue
        out_channels = int(weight.shape[0])
        if group == out_channels > 1:
            depthwise += 1
            grouped.append({"node": node.name, "group": group, "weight_shape": list(weight.shape), "kind": "depthwise"})
        elif group > 1:
            grouped.append({"node": node.name, "group": group, "weight_shape": list(weight.shape), "kind": "grouped"})
        elif weight.shape[2:] == (1, 1):
            pointwise += 1
    pytorch_depthwise = sum(
        1 for module in model.modules()
        if isinstance(module, torch.nn.Conv2d) and module.groups > 1 and module.groups == module.out_channels
    )
    hardswish_modules = sum(1 for module in model.modules() if isinstance(module, torch.nn.Hardswish))
    hardsigmoid_modules = sum(1 for module in model.modules() if isinstance(module, torch.nn.Hardsigmoid))
    batchnorm_modules = sum(1 for module in model.modules() if isinstance(module, (torch.nn.BatchNorm1d, torch.nn.BatchNorm2d)))
    classifier = {
        "classifier.0.weight": list(state["classifier.0.weight"].shape),
        "classifier.0.bias": list(state["classifier.0.bias"].shape),
        "classifier.3.weight": list(state["classifier.3.weight"].shape),
        "classifier.3.bias": list(state["classifier.3.bias"].shape),
    }
    return {
        "checkpoint": checkpoint_info,
        "onnx_opset": onnx_model.opset_import[0].version,
        "onnx_input": {
            "name": onnx_model.graph.input[0].name,
            "shape": [dim.dim_param or dim.dim_value for dim in onnx_model.graph.input[0].type.tensor_type.shape.dim],
        },
        "onnx_output": {
            "name": onnx_model.graph.output[0].name,
            "shape": [dim.dim_param or dim.dim_value for dim in onnx_model.graph.output[0].type.tensor_type.shape.dim],
        },
        "onnx_nodes": len(onnx_model.graph.node),
        "onnx_initializers": len(onnx_model.graph.initializer),
        "onnx_op_types": dict(sorted(onnx_op_types.items())),
        "pytorch_parameters": int(sum(p.numel() for p in model.parameters())),
        "pytorch_depthwise_conv2d": pytorch_depthwise,
        "pytorch_hardswish_modules": hardswish_modules,
        "pytorch_hardsigmoid_modules": hardsigmoid_modules,
        "pytorch_batchnorm_modules": batchnorm_modules,
        "onnx_depthwise_conv": depthwise,
        "onnx_pointwise_conv": pointwise,
        "onnx_grouped_or_depthwise_details": grouped,
        "classifier_shapes": classifier,
        "state_parameters_compared": len(compared),
        "state_parameters_missing_from_onnx": missing,
        "state_parameters_not_exact": mismatches,
        "max_parameter_abs_difference": max((item["max_abs_difference"] for item in compared), default=None),
        "all_parameters_exact": not mismatches and not missing,
    }


def final_reference_comparison(image_count=5):
    import onnxruntime as ort
    from PIL import Image
    from torchvision import transforms

    from common import TRANSFORM, load_image

    model, _ = load_pytorch_model()
    session = ort.InferenceSession(str(ONNX), providers=["CPUExecutionProvider"])
    samples = []
    for class_idx in range(NUM_CLASSES):
        class_samples = [s for s in manifest_samples("val") if s["label"] == class_idx]
        samples.append(class_samples[0])
    rows = []
    for sample in samples:
        tensor = load_image(sample)
        with torch.no_grad():
            pytorch_logits = model(tensor)[0].numpy()
        onnx_logits = session.run(["output"], {"input": tensor.numpy()})[0][0]
        rows.append({
            "filename": sample["filename"],
            "true_label": sample["label"],
            "pytorch_logits": [float(v) for v in pytorch_logits],
            "onnx_logits": [float(v) for v in onnx_logits],
            "max_abs_difference": float(np.abs(pytorch_logits - onnx_logits).max()),
            "pytorch_prediction": int(np.argmax(pytorch_logits)),
            "onnx_prediction": int(np.argmax(onnx_logits)),
            "prediction_match": bool(np.argmax(pytorch_logits) == np.argmax(onnx_logits)),
        })
    return rows


def main():
    result = {
        "class_mapping": json.loads(CLASS_MAPPING.read_text(encoding="utf-8")),
        "artifacts": [],
        "info_metadata": {},
        "json_metadata": {},
        "graph_signatures": {},
        "pytorch_onnx_architecture": compare_pytorch_onnx(),
        "final_reference_comparison": final_reference_comparison(),
    }
    for name, path in ARTIFACTS:
        entry = {"name": name, "path": str(path), "exists": path.exists()}
        if path.exists():
            entry["size_bytes"] = path.stat().st_size
            entry["sha256"] = sha256(path)
        result["artifacts"].append(entry)
    for name, path in INFO_FILES.items():
        result["info_metadata"][name] = parse_info(path) if path.exists() else {"exists": False}
    for name, path in JSON_FILES.items():
        result["json_metadata"][name] = parse_json_metadata(path) if path.exists() else {"exists": False}
    for name, path in GRAPH_PICKLES.items():
        result["graph_signatures"][name] = load_graph_signature(path) if path.exists() else {"exists": False}

    with open(OUTPUT, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
    print(json.dumps({
        "output": str(OUTPUT),
        "artifacts": len(result["artifacts"]),
        "all_parameters_exact": result["pytorch_onnx_architecture"]["all_parameters_exact"],
        "final_match": all(row["prediction_match"] for row in result["final_reference_comparison"]),
    }, indent=2))


if __name__ == "__main__":
    main()
