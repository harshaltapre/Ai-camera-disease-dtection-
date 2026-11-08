"""Task #72 shared helpers.

PC-only. Reads the retained Task #67 artifacts and never writes to them: the production
.espdl, the frozen graph pickle and the Task #67 CSVs are opened read-only, and all work
happens on a copy of the pickle inside phase7e_task72/.

Everything measured here goes through ESP-PPQ's TorchExecutor, which is floating-point
fake-quant simulation of the integer graph -- NOT the ESP-DL integer kernels. No number
produced by these scripts is hardware parity evidence.
"""
import ast
import hashlib
import shutil
import sys
from pathlib import Path

import numpy as np
import torch

ROOT = Path(r"D:\Student Projects\Plant_Disease_Identifier -loacal")
for p in (ROOT / "model_deployment" / "phase7b_task3",
          ROOT / "model_deployment" / "phase7d_task67"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from common import CLASS_NAMES, DATASET_ROOT, NUM_CLASSES, load_image  # noqa: E402
from common import restore_graph_links  # noqa: E402

WORK = ROOT / "model_deployment" / "phase7e_task72"
SOURCE_GRAPH = ROOT / "model_deployment" / "phase7d_task67" / "phase1" / "graph_full.pkl"
GRAPH_COPY = WORK / "artifacts" / "graph_full.task67.copy.pkl"
PRODUCTION_ESPDL = (ROOT / "model_deployment" / "espdl_w8a8_optimized_output"
                    / "cotton_disease_espdl_w8a8_optimized.espdl")
CHECKPOINT = ROOT / "mobilenet_v3_small_best.pt"
VAL_CSV = (ROOT / "model_deployment" / "phase7d_task67" / "phase1_eval"
           / "held_out_val_predictions.csv")
OUTPUT_EXPONENT = -6
OUTPUT_SCALE = 2.0 ** OUTPUT_EXPONENT
QUANT_MIN, QUANT_MAX = -128, 127


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def preserve_snapshot():
    """Copy the frozen graph and hash every artifact the task must not disturb."""
    WORK.mkdir(parents=True, exist_ok=True)
    (WORK / "artifacts").mkdir(parents=True, exist_ok=True)
    if not GRAPH_COPY.exists():
        shutil.copy2(SOURCE_GRAPH, GRAPH_COPY)
    return {
        "source_graph": {
            "path": str(SOURCE_GRAPH),
            "sha256": sha256_file(SOURCE_GRAPH),
            "bytes": SOURCE_GRAPH.stat().st_size,
        },
        "graph_copy_used": {
            "path": str(GRAPH_COPY),
            "sha256": sha256_file(GRAPH_COPY),
        },
        "production_model_untouched": {
            "path": str(PRODUCTION_ESPDL),
            "sha256": sha256_file(PRODUCTION_ESPDL),
            "expected_sha256": "a9e8ea141e300f4aa79cdebe36f9d275b6ba030740cb5d2790d1e24d777c9840",
            "bytes": PRODUCTION_ESPDL.stat().st_size,
        },
        "checkpoint": {"path": str(CHECKPOINT), "sha256": sha256_file(CHECKPOINT)},
        "task67_val_csv": {"path": str(VAL_CSV), "sha256": sha256_file(VAL_CSV)},
    }


def load_rows():
    """The exact 185 held-out images, in the exact order Task #67 recorded them."""
    import csv
    with VAL_CSV.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    for row in rows:
        row["int8_recorded"] = [int(v) for v in ast.literal_eval(row["int8_output"])]
        row["true_label"] = int(row["true_label"])
        row["image"] = DATASET_ROOT / row["filename"]
    return rows


def load_graph():
    """A fresh graph object per variant, so state mutation cannot leak between runs."""
    import pickle
    with open(GRAPH_COPY, "rb") as handle:
        return restore_graph_links(pickle.load(handle))


def output_tensor_evidence(graph):
    """Describe the tensor immediately before final output quantization."""
    from esp_ppq import QuantableOperation
    from esp_ppq.core import QuantizationStates

    out_var = list(graph.outputs.values())[0]
    op = out_var.source_op
    cfg = op.config.output_quantization_config[0]

    def describe(tc):
        if torch.is_tensor(tc.scale):
            scale = np.asarray(tc.scale.detach().cpu().numpy(), dtype=np.float64).ravel()
        else:
            scale = np.array([float(tc.scale)])
        if tc.offset is None:
            zp = np.zeros(1)
        elif torch.is_tensor(tc.offset):
            zp = np.asarray(tc.offset.detach().cpu().numpy(), dtype=np.float64).ravel()
        else:
            zp = np.array([float(tc.offset)])
        state_name = next((n for n, v in QuantizationStates.__members__.items()
                           if v == tc.state), str(tc.state))
        return {
            "state": f"{tc.state} ({state_name})",
            "state_is_activated_by_executor": bool(QuantizationStates.is_activated(tc.state)),
            "scale_values": [float(s) for s in scale[:8]],
            "scale_is_power_of_two": [bool((s > 0) and (np.log2(s) % 1 == 0)) for s in scale[:8]],
            "exponent": [int(round(float(np.log2(s)))) for s in scale[:8]],
            "offset_zero_point": [float(z) for z in zp[:8]],
            "exponent_bits": tc.exponent_bits,
            "mantissa_bits": tc.mantissa_bits,
            "num_of_bits": tc.num_of_bits,
            "quant_min": tc.quant_min,
            "quant_max": tc.quant_max,
            "rounding": str(tc.rounding),
            "policy": str(tc.policy),
            "channel_axis": tc.channel_axis,
            "visibility": str(tc.visibility),
            "detail": str(tc.detail),
        }

    return {
        "graph_output_var_name": out_var.name,
        "final_op_name": op.name,
        "final_op_type": op.type,
        "final_op_platform": str(op.platform),
        "final_op_is_quantable": isinstance(op, QuantableOperation),
        "final_op_input_vars": [
            {"name": v.name, "is_parameter": bool(v.is_parameter),
             "shape": None if v.shape is None else list(v.shape)}
            for v in op.inputs
        ],
        "n_input_configs": len(op.config.input_quantization_config),
        "n_output_configs": len(op.config.output_quantization_config),
        "output_quantization_config": describe(cfg),
        "input_quantization_configs": [describe(c) for c in op.config.input_quantization_config],
        "graph_input_var": {"name": list(graph.inputs.values())[0].name},
    }


def graph_input_evidence(graph):
    """The input-side TQC: what the device feeds the graph as int8, and its clamp window."""
    in_var = list(graph.inputs.values())[0]
    first_op = in_var.dest_ops[0]
    idx = first_op.inputs.index(in_var)
    tc = first_op.config.input_quantization_config[idx]
    scale = (float(np.asarray(tc.scale.detach().cpu().numpy()).ravel()[0])
             if torch.is_tensor(tc.scale) else float(tc.scale))
    return {
        "graph_input_var": in_var.name,
        "first_op": f"{first_op.name} ({first_op.type})",
        "input_scale": scale,
        "input_exponent": int(round(float(np.log2(scale)))),
        "quant_min": tc.quant_min,
        "quant_max": tc.quant_max,
        "rounding": str(tc.rounding),
    }


def make_capture_hook(operation):
    """PPQ hands the hook BOTH the pre-quant and post-quant outputs
    (executor/torch.py:586-588, where `outputs=fp_outputs` and `quant_outputs=outputs`).
    Returning the post-quant list keeps the graph behaving exactly as the deployed model
    behaves, while the pre-clamp values are recorded on the side."""
    from esp_ppq.executor import QuantOPRuntimeHook

    class _Hook(QuantOPRuntimeHook):
        def __init__(self, op):
            super().__init__(op)
            self.records = []

        def pre_forward_hook(self, inputs, quant_inputs, quant_configs):
            return inputs

        def post_forward_hook(self, outputs, quant_outputs, quant_configs):
            self.records.append((
                np.asarray(outputs[0].detach().cpu().numpy(), dtype=np.float64).ravel(),
                np.asarray(quant_outputs[0].detach().cpu().numpy(), dtype=np.float64).ravel(),
            ))
            return quant_outputs

    return _Hook(operation)


def metrics(labels, predictions):
    labels = np.asarray(labels, dtype=np.int64)
    predictions = np.asarray(predictions, dtype=np.int64)
    confusion = np.zeros((NUM_CLASSES, NUM_CLASSES), dtype=np.int64)
    for truth, pred in zip(labels, predictions):
        confusion[truth, pred] += 1
    per_class = []
    for index, name in enumerate(CLASS_NAMES):
        tp = int(confusion[index, index])
        fp = int(confusion[:, index].sum() - tp)
        fn = int(confusion[index, :].sum() - tp)
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = (2 * precision * recall / (precision + recall)) if precision + recall else 0.0
        per_class.append({"class": name, "precision": precision, "recall": recall,
                          "f1": f1, "support": int(confusion[index, :].sum())})
    return {
        "samples": int(labels.size),
        "correct": int((labels == predictions).sum()),
        "accuracy": float(np.mean(labels == predictions)),
        "macro_precision": float(np.mean([c["precision"] for c in per_class])),
        "macro_recall": float(np.mean([c["recall"] for c in per_class])),
        "macro_f1": float(np.mean([c["f1"] for c in per_class])),
        "confusion_matrix": confusion.tolist(),
        "per_class": per_class,
    }


def argmax_low_first(values):
    return int(np.argmax(values))


def quantize_deployed(float_values, scale=OUTPUT_SCALE):
    """The deployed final output step: round-half-up, clamp to [-128, 127]."""
    return np.clip(np.floor(np.asarray(float_values) / scale + 0.5),
                   QUANT_MIN, QUANT_MAX).astype(np.int64)


def quantize_no_clamp(float_values, scale=OUTPUT_SCALE):
    """Rounding kept, final clamp removed -- variant 4 of the task brief."""
    return np.floor(np.asarray(float_values) / scale + 0.5)
