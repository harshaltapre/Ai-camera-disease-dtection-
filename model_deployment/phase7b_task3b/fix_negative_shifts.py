"""
Task 3B: Fix Negative Requantize Shifts in E07
===============================================

Root cause: SE block fc1 layers (node_conv2d_2, node_conv2d_13) produce
all-negative pre-ReLU outputs across all validation images. After ReLU,
the output is all zeros. The KL observer assigns exponent -27 to represent
these zeros, violating the ESP-DL constraint:

    output_exponent - input_exponent - weight_exponent >= 0

Since the post-ReLU output is always zero, adjusting the output exponent
has zero functional impact. The minimal fix raises the output exponent
to satisfy the constraint:

    output_exponent >= input_exponent + max(weight_exponent)

For node_conv2d_2:  required >= -5 + (-12) = -17, current = -27
For node_conv2d_13: required >= -5 + (-6)  = -11, current = -27

This script:
1. Loads the E07 graph pickle
2. Adjusts output exponents for the two violating operations
3. Re-exports to .espdl
4. Verifies the fix resolves all negative shifts
5. Evaluates validation accuracy to confirm no degradation
"""

import math
import os
import pickle
import sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "phase7b_task3"))
from common import (
    NUM_CLASSES,
    ONNX,
    ROOT,
    calculate_metrics,
    load_image,
    load_pytorch_model,
    manifest_samples,
    restore_graph_links,
    set_deterministic,
)

from esp_ppq import TargetPlatform
from esp_ppq.executor import TorchExecutor
import esp_ppq.lib as PFL

TASK_DIR = ROOT / "model_deployment" / "phase7b_task3b"
E07_DIR = ROOT / "model_deployment" / "phase7b_task3" / "experiments" / "E07_kl_eq_tqt_100_per_channel"
E07_GRAPH = E07_DIR / "graph.pkl"
E07_ESPDL = E07_DIR / "candidate.espdl"

OUTPUT_DIR = TASK_DIR / "E07_shift_fixed"
OUTPUT_ESPDL = OUTPUT_DIR / "candidate.espdl"
OUTPUT_GRAPH = OUTPUT_DIR / "graph.pkl"
OUTPUT_REPORT = OUTPUT_DIR / "fix_report.json"

# Operations to fix (PPQ graph names)
# The Conv output config is OVERLAPPED; the actual scale is controlled by
# the fused Conv+ReLU output config on node_relu_1 / node_relu_6.
FIX_OPS = ["node_conv2d_2", "node_conv2d_13"]
# Map from Conv op name to the ReLU op that dominates its output config
FIX_DOMINATORS = {
    "node_conv2d_2": "node_relu_1",
    "node_conv2d_13": "node_relu_6",
}


def compute_required_exponent(op):
    """Compute minimum output exponent to satisfy shift >= 0 for all channels."""
    config = op.config
    in0_config = config.input_quantization_config[0]  # activation
    in1_config = config.input_quantization_config[1]  # weight

    in0_scale = float(in0_config.scale.detach().cpu().numpy().ravel()[0])
    in1_scales = in1_config.scale.detach().cpu().numpy().ravel()

    in0_exp = math.log2(in0_scale) if in0_scale > 0 else 0
    in1_exps = np.log2(np.maximum(in1_scales, 1e-30))

    # Required: out_exp >= in0_exp + in1_exp[i] for all i
    # So: out_exp >= in0_exp + max(in1_exps)
    max_in1_exp = float(in1_exps.max())
    required_exp = in0_exp + max_in1_exp

    # Round up to nearest integer (exponents are integers in ESP-DL)
    required_exp_int = math.ceil(required_exp)

    return {
        "in0_exponent": in0_exp,
        "in1_exponents": [float(e) for e in in1_exps],
        "max_in1_exponent": max_in1_exp,
        "required_output_exponent": required_exp_int,
        "required_output_scale": float(2 ** required_exp_int),
    }


def fix_output_exponent(graph, op_name, new_exponent):
    """Set the output exponent for an operation via its dominator config."""
    op = graph.operations[op_name]
    config = op.config
    out_config = config.output_quantization_config[0]

    # The Conv output config is OVERLAPPED; modify the dominator instead
    dominator_name = FIX_DOMINATORS.get(op_name)
    if dominator_name and out_config.state.name == "OVERLAPPED":
        target_op = graph.operations[dominator_name]
        target_config = target_op.config.output_quantization_config[0]
        old_scale = float(target_config.scale.detach().cpu().numpy().ravel()[0])
        old_exponent = math.log2(old_scale) if old_scale > 0 else 0
        new_scale = float(2 ** new_exponent)
        target_config._scale = torch.tensor(new_scale, dtype=torch.float32)
        return {
            "old_exponent": old_exponent,
            "old_scale": old_scale,
            "new_exponent": new_exponent,
            "new_scale": new_scale,
            "modified_via": dominator_name,
        }

    old_scale = float(out_config.scale.detach().cpu().numpy().ravel()[0])
    old_exponent = math.log2(old_scale) if old_scale > 0 else 0
    new_scale = float(2 ** new_exponent)
    out_config._scale = torch.tensor(new_scale, dtype=torch.float32)
    return {
        "old_exponent": old_exponent,
        "old_scale": old_scale,
        "new_exponent": new_exponent,
        "new_scale": new_scale,
        "modified_via": op_name,
    }


def check_shift_violations(graph):
    """Check all operations for negative requantize shift violations."""
    violations = []
    for op_name, op in graph.operations.items():
        if op.type not in {"Conv", "Gemm"}:
            continue
        if not hasattr(op, "config"):
            continue
        config = op.config
        if len(config.input_quantization_config) < 2:
            continue
        if len(config.output_quantization_config) < 1:
            continue

        in0_scale = config.input_quantization_config[0].scale.detach().cpu().numpy().ravel()
        in1_scales = config.input_quantization_config[1].scale.detach().cpu().numpy().ravel()
        out_scale = config.output_quantization_config[0].scale.detach().cpu().numpy().ravel()

        in0_exp = np.log2(np.maximum(in0_scale, 1e-30))
        in1_exps = np.log2(np.maximum(in1_scales, 1e-30))
        out_exp = np.log2(np.maximum(out_scale, 1e-30))

        # Broadcast for per-channel
        if in1_exps.size > 1 and out_exp.size == 1:
            shifts = out_exp[0] - in0_exp[0] - in1_exps
        elif in1_exps.size == 1 and out_exp.size > 1:
            shifts = out_exp - in0_exp[0] - in1_exps[0]
        else:
            shifts = out_exp - in0_exp - in1_exps

        neg_mask = shifts < 0
        if neg_mask.any():
            violations.append({
                "operation": op_name,
                "type": op.type,
                "negative_channels": int(neg_mask.sum()),
                "total_channels": int(shifts.size),
                "min_shift": float(shifts.min()),
                "max_shift": float(shifts.max()),
                "shifts": [float(s) for s in shifts],
            })

    return violations


def evaluate_validation(graph, num_images=None):
    """Evaluate the fixed graph on validation set."""
    set_deterministic(42)

    val_samples = manifest_samples("val")
    if num_images:
        val_samples = val_samples[:num_images]

    # Load PyTorch reference
    model, _ = load_pytorch_model()

    executor = TorchExecutor(graph=graph, device="cpu")

    labels = []
    preds = []
    pt_preds = []
    logits_list = []

    for sample in val_samples:
        tensor = load_image(sample)
        labels.append(sample["label"])

        # ESP-DL inference
        with torch.no_grad():
            output = executor.forward(tensor, output_names=["output"])
        logits = output[0].detach().cpu().numpy().ravel()
        logits_list.append(logits)
        preds.append(int(np.argmax(logits)))

        # PyTorch reference
        with torch.no_grad():
            pt_logits = model(tensor)[0].numpy()
        pt_preds.append(int(np.argmax(pt_logits)))

    metrics = calculate_metrics(labels, preds)
    agreement = float(np.mean(np.array(preds) == np.array(pt_preds)))

    return {
        "num_images": len(val_samples),
        "accuracy": metrics["accuracy"],
        "macro_precision": metrics["macro_precision"],
        "macro_recall": metrics["macro_recall"],
        "macro_f1": metrics["macro_f1"],
        "per_class": metrics["per_class"],
        "confusion": metrics["confusion_matrix"],
        "pytorch_agreement": agreement,
        "logits_array": np.array(logits_list),
    }


def main():
    print("=" * 70)
    print("TASK 3B: FIX NEGATIVE REQUANTIZE SHIFTS IN E07")
    print("=" * 70)

    os.makedirs(OUTPUT_DIR, exist_ok=True)

    # Step 1: Load E07 graph
    print("\n[1] Loading E07 graph...")
    with open(E07_GRAPH, "rb") as f:
        graph = restore_graph_links(pickle.load(f))
    print(f"  Operations: {len(graph.operations)}")
    print(f"  Variables: {len(graph.variables)}")

    # Step 2: Check initial violations
    print("\n[2] Checking initial shift violations...")
    initial_violations = check_shift_violations(graph)
    print(f"  Violations found: {len(initial_violations)}")
    for v in initial_violations:
        print(f"    {v['operation']}: {v['negative_channels']}/{v['total_channels']} channels, min_shift={v['min_shift']:.0f}")

    # Step 3: Compute required exponents
    print("\n[3] Computing required output exponents...")
    fixes = {}
    for op_name in FIX_OPS:
        if op_name not in graph.operations:
            print(f"  [SKIP] {op_name} not found in graph")
            continue
        op = graph.operations[op_name]
        required = compute_required_exponent(op)
        fixes[op_name] = required
        print(f"  {op_name}:")
        print(f"    input[0] exponent: {required['in0_exponent']:.0f}")
        print(f"    max input[1] exponent: {required['max_in1_exponent']:.0f}")
        print(f"    required output exponent: {required['required_output_exponent']}")
        print(f"    required output scale: {required['required_output_scale']:.6f}")

    # Step 4: Apply fixes
    print("\n[4] Applying output exponent fixes...")
    applied_fixes = {}
    for op_name, required in fixes.items():
        new_exp = required["required_output_exponent"]
        result = fix_output_exponent(graph, op_name, new_exp)
        applied_fixes[op_name] = result
        print(f"  {op_name}: exponent {result['old_exponent']:.0f} -> {result['new_exponent']}")
        print(f"    scale {result['old_scale']:.10f} -> {result['new_scale']:.10f}")

    # Step 5: Verify fix
    print("\n[5] Verifying shift violations after fix...")
    fixed_violations = check_shift_violations(graph)
    print(f"  Violations remaining: {len(fixed_violations)}")
    for v in fixed_violations:
        print(f"    {v['operation']}: {v['negative_channels']}/{v['total_channels']} channels, min_shift={v['min_shift']:.0f}")

    # Step 6: Save fixed graph
    print("\n[6] Saving fixed graph...")
    with open(OUTPUT_GRAPH, "wb") as f:
        pickle.dump(graph, f)
    print(f"  Saved: {OUTPUT_GRAPH}")

    # Step 7: Export to .espdl
    print("\n[7] Exporting to .espdl...")
    from esp_ppq.api.espdl_interface import generate_test_value
    val_samples = manifest_samples("val")
    sample_tensor = load_image(val_samples[0])
    values = generate_test_value(graph, "cpu", sample_tensor, output_names=None)
    exporter = PFL.Exporter(platform=TargetPlatform.ESPDL_S3_INT8)
    exporter.export(
        file_path=str(OUTPUT_ESPDL),
        graph=graph,
        values_for_test=values,
        export_config=True,
    )
    print(f"  Saved: {OUTPUT_ESPDL}")
    if OUTPUT_ESPDL.exists():
        print(f"  Size: {OUTPUT_ESPDL.stat().st_size:,} bytes")

    # Step 8: Evaluate validation accuracy
    print("\n[8] Evaluating validation accuracy...")
    metrics = evaluate_validation(graph)
    print(f"  Accuracy: {metrics['accuracy']:.4f} ({metrics['accuracy']*100:.2f}%)")
    print(f"  Macro F1: {metrics['macro_f1']:.4f}")
    print(f"  PyTorch agreement: {metrics['pytorch_agreement']:.4f} ({metrics['pytorch_agreement']*100:.2f}%)")
    print(f"  Confusion matrix:")
    for row in metrics["confusion"]:
        print(f"    {row}")

    # Step 9: Compare with original E07
    print("\n[9] Comparing with original E07...")
    e07_metrics_path = E07_DIR / "validation_metrics.json"
    if e07_metrics_path.exists():
        import json
        with open(e07_metrics_path, "r", encoding="utf-8") as f:
            e07_metrics = json.load(f)
        print(f"  Original E07 accuracy: {e07_metrics.get('accuracy', 'N/A')}")
        print(f"  Fixed E07 accuracy:    {metrics['accuracy']:.10f}")
        if isinstance(e07_metrics.get('accuracy'), (int, float)):
            diff = metrics['accuracy'] - e07_metrics['accuracy']
            print(f"  Difference: {diff:+.10f}")
            if abs(diff) < 1e-6:
                print("  [OK] No accuracy degradation")
            else:
                print("  [WARN] Accuracy changed")

    # Step 10: Save report
    print("\n[10] Saving fix report...")
    import hashlib
    import json

    def sha256(path):
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(1024 * 1024), b""):
                h.update(chunk)
        return h.hexdigest()

    report = {
        "source": {
            "e07_graph": str(E07_GRAPH),
            "e07_espdl": str(E07_ESPDL),
            "e07_espdl_sha256": sha256(E07_ESPDL) if E07_ESPDL.exists() else None,
        },
        "output": {
            "fixed_graph": str(OUTPUT_GRAPH),
            "fixed_espdl": str(OUTPUT_ESPDL),
            "fixed_espdl_sha256": sha256(OUTPUT_ESPDL) if OUTPUT_ESPDL.exists() else None,
            "fixed_espdl_size": OUTPUT_ESPDL.stat().st_size if OUTPUT_ESPDL.exists() else None,
        },
        "root_cause": {
            "description": "SE block fc1 layers produce all-negative pre-ReLU outputs. After ReLU, output is all zeros. KL observer assigns exponent -27, violating shift constraint.",
            "affected_operations": FIX_OPS,
            "pre_relu_output_sign": "all_negative (20/20 validation images)",
            "post_relu_output": "all_zeros",
            "functional_impact_of_fix": "none (zeros remain zeros regardless of scale)",
        },
        "fixes_applied": applied_fixes,
        "required_exponents": fixes,
        "initial_violations": initial_violations,
        "fixed_violations": fixed_violations,
        "validation_metrics": {
            "accuracy": metrics["accuracy"],
            "macro_precision": metrics["macro_precision"],
            "macro_recall": metrics["macro_recall"],
            "macro_f1": metrics["macro_f1"],
            "pytorch_agreement": metrics["pytorch_agreement"],
            "confusion": metrics["confusion"],
            "per_class": metrics["per_class"],
        },
    }

    with open(OUTPUT_REPORT, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, default=str)
    print(f"  Saved: {OUTPUT_REPORT}")

    print("\n" + "=" * 70)
    print("FIX COMPLETE")
    print("=" * 70)
    print(f"  Violations before: {len(initial_violations)}")
    print(f"  Violations after:  {len(fixed_violations)}")
    print(f"  Accuracy: {metrics['accuracy']*100:.2f}%")
    print(f"  Output: {OUTPUT_ESPDL}")


if __name__ == "__main__":
    main()
