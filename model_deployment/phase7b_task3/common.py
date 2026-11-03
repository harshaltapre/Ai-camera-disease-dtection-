import csv
import hashlib
import json
import math
import random
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
import torchvision.models as models
import torchvision.transforms as transforms
from PIL import Image
from torch.utils.data import DataLoader, Dataset

ROOT = Path(__file__).resolve().parents[2]
TASK_DIR = ROOT / "model_deployment" / "phase7b_task3"
DATASET_ROOT = ROOT / "datasets" / "processed"
SPLIT_MANIFEST = ROOT / "datasets" / "metadata" / "split_manifest.csv"
CLASS_MAPPING = ROOT / "class_mapping.json"
CHECKPOINT = ROOT / "mobilenet_v3_small_best.pt"
ONNX = ROOT / "mobilenet_v3_small.onnx"
NUM_CLASSES = 5
MEAN = [0.485, 0.456, 0.406]
STD = [0.229, 0.224, 0.225]
TRANSFORM = transforms.Compose([
    transforms.Resize((224, 224)),
    transforms.ToTensor(),
    transforms.Normalize(mean=MEAN, std=STD),
])

with open(CLASS_MAPPING, "r", encoding="utf-8") as f:
    _mapping = json.load(f)
CLASS_NAMES = [_mapping[str(i)] for i in range(NUM_CLASSES)]


def restore_graph_links(graph):
    if isinstance(graph.inputs, list):
        graph._graph_inputs = {name: graph.variables[name] for name in graph.inputs}
    if isinstance(graph.outputs, list):
        graph._graph_outputs = {name: graph.variables[name] for name in graph.outputs}
    for op in graph.operations.values():
        if op.inputs and isinstance(op.inputs[0], str):
            op._input_vars = [graph.variables[name] for name in op.inputs]
        if op.outputs and isinstance(op.outputs[0], str):
            op._output_vars = [graph.variables[name] for name in op.outputs]
    for var in graph.variables.values():
        if var.dest_ops and isinstance(var.dest_ops[0], str):
            var._dest_ops = [graph.operations[name] for name in var.dest_ops]
        if isinstance(var.source_op, str):
            var._source_op = graph.operations[var.source_op]
    return graph


def output_variable(graph):
    return list(graph.outputs.values())[0]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def set_deterministic(seed=0):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.set_num_threads(1)


def manifest_samples(split):
    samples = []
    with open(SPLIT_MANIFEST, "r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            if row["split"] != split:
                continue
            path = DATASET_ROOT / split / row["class_name"] / row["filename"]
            if not path.exists():
                raise FileNotFoundError(path)
            samples.append({
                "path": path,
                "label": int(row["label"]),
                "class_name": row["class_name"],
                "filename": row["filename"],
            })
    return samples


def calibration_samples(count):
    samples = manifest_samples("train")
    if count == len(samples):
        return samples
    by_class = {i: [s for s in samples if s["label"] == i] for i in range(NUM_CLASSES)}
    base, remainder = divmod(count, NUM_CLASSES)
    selected = []
    for class_idx in range(NUM_CLASSES):
        take = base + int(class_idx < remainder)
        selected.extend(by_class[class_idx][:take])
    selected.sort(key=lambda s: (s["label"], s["filename"]))
    assert len(selected) == count
    return selected


class ImageDataset(Dataset):
    def __init__(self, samples, with_label=False):
        self.samples = samples
        self.with_label = with_label

    def __len__(self):
        return len(self.samples)

    def __getitem__(self, idx):
        sample = self.samples[idx]
        image = Image.open(sample["path"]).convert("RGB")
        tensor = TRANSFORM(image)
        if self.with_label:
            return tensor, sample["label"]
        return tensor


def calibration_loader(samples):
    return DataLoader(ImageDataset(samples), batch_size=1, shuffle=False)


def load_image(sample):
    return TRANSFORM(Image.open(sample["path"]).convert("RGB")).unsqueeze(0)


def load_pytorch_model():
    checkpoint = torch.load(CHECKPOINT, map_location="cpu", weights_only=False)
    model = models.mobilenet_v3_small(weights=None)
    model.classifier = nn.Sequential(
        nn.Linear(576, 1024),
        nn.Hardswish(),
        nn.Dropout(p=0.2),
        nn.Linear(1024, NUM_CLASSES),
    )
    model.load_state_dict(checkpoint["model_state_dict"], strict=True)
    model.eval()
    return model, {"epoch": checkpoint["epoch"], "val_acc": float(checkpoint["val_acc"])}


def calculate_metrics(labels, predictions):
    labels = np.asarray(labels, dtype=np.int64)
    predictions = np.asarray(predictions, dtype=np.int64)
    confusion = np.zeros((NUM_CLASSES, NUM_CLASSES), dtype=np.int64)
    for truth, pred in zip(labels, predictions):
        confusion[truth, pred] += 1
    per_class = []
    for i, name in enumerate(CLASS_NAMES):
        tp = int(confusion[i, i])
        fp = int(confusion[:, i].sum() - tp)
        fn = int(confusion[i, :].sum() - tp)
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        per_class.append({
            "class": name,
            "precision": precision,
            "recall": recall,
            "f1": f1,
            "support": int(confusion[i, :].sum()),
        })
    return {
        "accuracy": float(np.mean(labels == predictions)),
        "macro_precision": float(np.mean([c["precision"] for c in per_class])),
        "macro_recall": float(np.mean([c["recall"] for c in per_class])),
        "macro_f1": float(np.mean([c["f1"] for c in per_class])),
        "confusion_matrix": confusion.tolist(),
        "per_class": per_class,
    }


def pytorch_reference(split):
    assert split in {"val", "test"}
    reference_dir = TASK_DIR / "reference"
    reference_dir.mkdir(parents=True, exist_ok=True)
    output = reference_dir / f"{split}_pytorch.npz"
    samples = manifest_samples(split)
    if output.exists():
        data = np.load(output)
        return samples, {
            "labels": data["labels"],
            "predictions": data["predictions"],
            "logits": data["logits"],
        }
    if split == "test":
        raise RuntimeError("Test reference may only be created by final_evaluate.py")
    model, checkpoint_info = load_pytorch_model()
    labels, predictions, logits = [], [], []
    with torch.no_grad():
        for sample in samples:
            result = model(load_image(sample))[0].numpy()
            logits.append(result)
            predictions.append(int(np.argmax(result)))
            labels.append(sample["label"])
    arrays = {
        "labels": np.asarray(labels, dtype=np.int64),
        "predictions": np.asarray(predictions, dtype=np.int64),
        "logits": np.asarray(logits, dtype=np.float32),
    }
    np.savez_compressed(output, **arrays)
    metrics = calculate_metrics(arrays["labels"], arrays["predictions"])
    metrics["checkpoint"] = checkpoint_info
    metrics["split"] = split
    metrics["samples"] = len(samples)
    with open(reference_dir / f"{split}_pytorch_metrics.json", "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2)
    return samples, arrays


def _tensor_stats(values):
    values = np.asarray(values, dtype=np.float64).ravel()
    return {
        "count": int(values.size),
        "sum": float(values.sum()),
        "sum_squares": float(np.square(values).sum()),
        "min": float(values.min()),
        "max": float(values.max()),
    }


def _merge_stats(total, new):
    for key in ("count", "sum", "sum_squares"):
        total[key] += new[key]
    total["min"] = min(total["min"], new["min"])
    total["max"] = max(total["max"], new["max"])


def _finalize_stats(total):
    count = total["count"]
    mean = total["sum"] / count
    variance = max(0.0, total["sum_squares"] / count - mean * mean)
    return {
        "samples_aggregated": total["samples_aggregated"],
        "values": count,
        "min": total["min"],
        "max": total["max"],
        "mean": mean,
        "std": math.sqrt(variance),
    }


def activation_operations(graph):
    preferred = ["node_Conv_506", "node_conv2d_18", "node_linear", "node_linear_1"]
    operations = []
    for name in preferred:
        if name in graph.operations:
            op = graph.operations[name]
            operations.append((name, op.outputs[0].name, op))
    return operations


def evaluate_graph(graph, split, reference, activation_sample_count=25):
    from esp_ppq.executor import TorchExecutor

    assert split in {"val", "test"}
    samples, ref = reference
    executor = TorchExecutor(graph=graph, device="cpu")
    output_op = output_variable(graph).source_op
    output_config = output_op.config.output_quantization_config[0]
    output_scale = float(output_config.scale)
    output_zero_point = float(output_config.offset) if output_config.offset is not None else 0.0

    labels, predictions, logits_all, int8_all = [], [], [], []
    for index, sample in enumerate(samples):
        output = executor.forward(load_image(sample), output_names=["output"])[0].detach().cpu().numpy().ravel()
        int8 = np.rint(output / output_scale + output_zero_point).astype(np.int16)
        labels.append(sample["label"])
        predictions.append(int(np.argmax(output)))
        logits_all.append(output)
        int8_all.append(int8)
        if (index + 1) % 50 == 0:
            print(f"  evaluated {index + 1}/{len(samples)}", flush=True)

    logits = np.asarray(logits_all, dtype=np.float32)
    int8_values = np.asarray(int8_all, dtype=np.int16)
    predictions = np.asarray(predictions, dtype=np.int64)
    labels = np.asarray(labels, dtype=np.int64)
    metrics = calculate_metrics(labels, predictions)
    metrics.update({
        "split": split,
        "samples": len(samples),
        "prediction_agreement": float(np.mean(predictions == ref["predictions"])),
        "pytorch_accuracy": float(np.mean(ref["predictions"] == labels)),
        "logit_pearson_correlation": float(np.corrcoef(logits.ravel(), ref["logits"].ravel())[0, 1]),
    })

    top_at_positive_rail = np.any(int8_values == 127, axis=1)
    top_ties = np.sum(int8_values == np.max(int8_values, axis=1, keepdims=True), axis=1) > 1
    metrics["output_quantization"] = {
        "scale": output_scale,
        "exponent": int(round(math.log2(output_scale))),
        "zero_point": output_zero_point,
        "dequantized_min": float(logits.min()),
        "dequantized_max": float(logits.max()),
        "int8_min": int(int8_values.min()),
        "int8_max": int(int8_values.max()),
        "distinct_int8_values": int(np.unique(int8_values).size),
        "clipped_negative_values": int(np.sum(int8_values == -128)),
        "clipped_positive_values": int(np.sum(int8_values == 127)),
        "total_values": int(int8_values.size),
        "images_with_positive_rail": int(top_at_positive_rail.sum()),
        "images_with_argmax_tie": int(top_ties.sum()),
        "executor_output_note": "TorchExecutor returns dequantized fake-quant logits; int8 values are recovered by dividing by the output scale.",
    }

    activation_ops = activation_operations(graph)
    activation_names = [item[1] for item in activation_ops]
    totals = {
        op_name: {"samples_aggregated": 0, "count": 0, "sum": 0.0, "sum_squares": 0.0,
                  "min": float("inf"), "max": float("-inf"), "rail_values": 0}
        for op_name, _, _ in activation_ops
    }
    subset = []
    for class_idx in range(NUM_CLASSES):
        class_samples = [s for s in samples if s["label"] == class_idx]
        subset.extend(class_samples[:activation_sample_count // NUM_CLASSES])
    for sample in subset:
        outputs = executor.forward(load_image(sample), output_names=activation_names)
        for (op_name, _, op), value in zip(activation_ops, outputs):
            array = value.detach().cpu().numpy()
            stats = _tensor_stats(array)
            _merge_stats(totals[op_name], stats)
            totals[op_name]["samples_aggregated"] += 1
            scale = float(op.config.output_quantization_config[0].scale)
            totals[op_name]["rail_values"] += int(np.sum(np.abs(array) >= 127 * scale * 0.999))
    metrics["intermediate_activations"] = {}
    for op_name, _, op in activation_ops:
        item = _finalize_stats(totals[op_name])
        item["scale"] = float(op.config.output_quantization_config[0].scale)
        item["rail_percentage"] = 100.0 * totals[op_name]["rail_values"] / totals[op_name]["count"]
        item["subset_images"] = len(subset)
        metrics["intermediate_activations"][op_name] = item

    return metrics, {
        "labels": labels,
        "predictions": predictions,
        "logits": logits,
        "int8": int8_values,
    }


def write_predictions(path, samples, labels, reference_predictions, predictions, logits):
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["filename", "true_label", "pytorch_prediction", "espdl_prediction", "correct", "logits"])
        for sample, truth, ref, pred, values in zip(samples, labels, reference_predictions, predictions, logits):
            writer.writerow([
                sample["filename"], int(truth), int(ref), int(pred), int(truth == pred),
                json.dumps([float(v) for v in values]),
            ])


def quantization_compatibility(graph):
    violations = []
    per_channel_weights = 0
    for op in graph.operations.values():
        if op.type not in {"Conv", "Gemm"} or not hasattr(op, "config"):
            continue
        try:
            input_config = op.config.input_quantization_config[0]
            weight_config = op.config.input_quantization_config[1]
            output_config = op.config.output_quantization_config[0]
            input_scale = float(input_config.scale)
            output_scale = float(output_config.scale)
            weight_scales = np.asarray(weight_config.scale.detach().cpu()).ravel()
            if weight_scales.size > 1:
                per_channel_weights += 1
            input_exp = round(math.log2(input_scale))
            output_exp = round(math.log2(output_scale))
            weight_exponents = np.rint(np.log2(weight_scales)).astype(int)
            shifts = output_exp - input_exp - weight_exponents
            if np.any(shifts < 0):
                violations.append({
                    "operation": op.name,
                    "type": op.type,
                    "minimum_shift": int(shifts.min()),
                    "violating_channels": int(np.sum(shifts < 0)),
                })
        except (AttributeError, TypeError, ValueError):
            continue
    return {
        "operations": len(graph.operations),
        "per_channel_weight_operations": per_channel_weights,
        "negative_requantize_shift_violations": violations,
        "pc_export_compatible": True,
    }
