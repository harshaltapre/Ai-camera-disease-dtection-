"""Task #72 step 4: the closest valid substitute for the weight/activation ablations.

The config-state ablations in task72_variants.py are invalid (see task72_diagnose_tensor_
storage.py): this graph's conv weights are stored in a folded/scaled domain, so switching a
config to FP32 hands the op out-of-domain numbers and accuracy falls below chance. Weight
quantisation loss therefore cannot be measured as an accuracy ablation here.

What CAN be measured without any assumption is the arithmetic error each quantised tensor
introduces: for every activated config, round to int8 with that config's own scale and
offset, and compare with the value the op would have used at full precision. That is the
precision budget of the deployed model, per tensor.
"""
import json
import sys
from pathlib import Path

import numpy as np
import torch
from esp_ppq import QuantableOperation
from esp_ppq.core import QuantizationStates

sys.path.insert(0, str(Path(__file__).resolve().parent))
from task72_common import WORK, load_graph  # noqa: E402

ART = WORK / "artifacts"
graph = load_graph()

buckets = {"weight": [], "bias": [], "activation": []}
rows = []
for op in graph.operations.values():
    if not isinstance(op, QuantableOperation):
        continue
    for i, var in enumerate(op.inputs):
        cfg = op.config.input_quantization_config[i]
        if cfg.state not in (QuantizationStates.ACTIVATED, QuantizationStates.PASSIVE):
            continue
        if var.value is None or cfg.scale is None:
            continue
        v = var.value.detach().cpu().numpy().astype(np.float64)
        scale = (float(np.asarray(cfg.scale.detach().cpu().numpy()).ravel()[0])
                 if torch.is_tensor(cfg.scale) and np.asarray(cfg.scale).size == 1
                 else np.asarray(cfg.scale.detach().cpu().numpy(), dtype=np.float64))
        # mirror the executor exactly (qfunction/linear.py:136-138):
        #   q = round(v/scale) + offset ; q = clamp(q, min, max) ; deq = (q - offset) * scale
        offset = (np.asarray(cfg.offset.detach().cpu().numpy(), dtype=np.float64)
                  if torch.is_tensor(cfg.offset) else np.array([float(cfg.offset or 0)]))
        qmin = cfg.quant_min if cfg.quant_min is not None else -128
        qmax = cfg.quant_max if cfg.quant_max is not None else 127
        code = np.round(v / scale) + offset
        clipped = (code > qmax) | (code < qmin)
        deq = (np.clip(code, qmin, qmax) - offset) * scale
        err = np.abs(v - deq)
        kind = ("weight" if var.is_parameter and not var.name.endswith("_bias")
                else "bias" if var.is_parameter else "activation")
        rel = float(err.max() / (np.abs(v).max() + 1e-12))
        buckets[kind].append({
            "tensor": var.name, "op": op.name, "op_type": op.type, "state": str(cfg.state),
            "shape": list(v.shape), "scale": float(np.ravel(scale)[0]),
            "scale_exponent": int(round(float(np.log2(abs(np.ravel(scale)[0]))))),
            "per_channel": bool(np.asarray(scale).size > 1),
            "max_abs_error": float(err.max()), "mean_abs_error": float(err.mean()),
            "half_lsb": float(np.ravel(scale)[0]) / 2.0,
            "max_error_over_tensor_max": rel,
            "values_clipped": int(clipped.sum()),
        })

summary = {}
for kind, entries in buckets.items():
    if not entries:
        continue
    rel = np.array([e["max_error_over_tensor_max"] for e in entries])
    summary[kind] = {
        "tensors": len(entries),
        "per_channel_count": sum(1 for e in entries if e["per_channel"]),
        "max_half_lsb": max(e["half_lsb"] for e in entries),
        "median_max_error_over_tensor_max": float(np.median(rel)),
        "worst_max_error_over_tensor_max": float(rel.max()),
        "tensors_with_clipped_values": sum(1 for e in entries if e["values_clipped"]),
        "total_clipped_values": sum(e["values_clipped"] for e in entries),
        "worst_tensor": max(entries, key=lambda e: e["max_error_over_tensor_max"])["tensor"],
    }
    print(f"[{kind}] {len(entries)} tensors, per-channel in "
          f"{summary[kind]['per_channel_count']}, "
          f"median worst-case error {summary[kind]['median_max_error_over_tensor_max']:.2%} "
          f"of tensor max, worst {summary[kind]['worst_max_error_over_tensor_max']:.2%} "
          f"({summary[kind]['worst_tensor']}), "
          f"clipped values {summary[kind]['total_clipped_values']} in "
          f"{summary[kind]['tensors_with_clipped_values']} tensors")

worst = sorted(buckets["weight"], key=lambda e: -e["max_error_over_tensor_max"])[:8]
print("\nworst 8 weight tensors by relative quantisation error:")
for e in worst:
    print(f"  {e['tensor']:<34} {str(e['shape']):<14} scale=2^{e['scale_exponent']:<4} "
          f"per_channel={e['per_channel']} max_err={e['max_abs_error']:.4f} "
          f"({e['max_error_over_tensor_max']:.2%} of max) clipped={e['values_clipped']}")

(ART / "per_tensor_quantisation_error.json").write_text(
    json.dumps({"summary": summary, "per_tensor": buckets}, indent=2), encoding="utf-8")
print(f"\nwrote {ART / 'per_tensor_quantisation_error.json'}")
