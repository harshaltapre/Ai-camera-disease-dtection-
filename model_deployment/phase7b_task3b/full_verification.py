"""
Task 3C-1: Full Verification of Corrected E07
==============================================

Runs the complete 207-image validation set on the corrected E07 model.
Checks SE block activations (relu_1, relu_6) remain zero.
Inspects downstream SE gates (conv2d_3, conv2d_14) for numerical instability.
Compares with original E07.
"""

import json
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

from esp_ppq.executor import TorchExecutor

TASK_DIR = ROOT / "model_deployment" / "phase7b_task3b"
FIXED_DIR = TASK_DIR / "E07_shift_fixed"
ORIG_DIR = ROOT / "model_deployment" / "phase7b_task3" / "experiments" / "E07_kl_eq_tqt_100_per_channel"
OUTPUT = TASK_DIR / "full_verification.json"

# SE block variables to inspect
SE_VARS = {
    "conv2d_2": "SE1 fc1 pre-ReLU (node_conv2d_2)",
    "relu_1": "SE1 fc1 post-ReLU (node_relu_1)",
    "conv2d_3": "SE1 fc2 output (node_conv2d_3)",
    "conv2d_13": "SE2 fc1 pre-ReLU (node_conv2d_13)",
    "relu_6": "SE2 fc1 post-ReLU (node_relu_6)",
    "conv2d_14": "SE2 fc2 output (node_conv2d_14)",
    "mean": "SE1 global avg pool input",
    "mean_1": "SE2 global avg pool input",
}


def run_full_validation(graph, split="val"):
    """Run full validation and collect all metrics + SE block stats."""
    set_deterministic(42)
    samples = manifest_samples(split)
    model, _ = load_pytorch_model()
    executor = TorchExecutor(graph=graph, device="cpu")

    # Collect all SE variables that exist in the graph
    se_avail = [v for v in SE_VARS if v in graph.variables]

    labels, preds, pt_preds = [], [], []
    logits_list, pt_logits_list = [], []
    se_stats = {v: {"min": [], "max": [], "mean": [], "all_zero": [], "nonzero_count": []} for v in se_avail}
    output_scales = []

    for i, sample in enumerate(samples):
        tensor = load_image(sample)
        labels.append(sample["label"])

        # ESP-DL inference
        with torch.no_grad():
            out = executor.forward(tensor, output_names=["output"] + se_avail)
        logits = out[0].detach().cpu().numpy().ravel()
        logits_list.append(logits)
        preds.append(int(np.argmax(logits)))

        # SE block stats
        for j, var_name in enumerate(se_avail):
            arr = out[j + 1].detach().cpu().numpy().ravel()
            se_stats[var_name]["min"].append(float(arr.min()))
            se_stats[var_name]["max"].append(float(arr.max()))
            se_stats[var_name]["mean"].append(float(arr.mean()))
            se_stats[var_name]["all_zero"].append(bool(np.all(arr == 0)))
            se_stats[var_name]["nonzero_count"].append(int((arr != 0).sum()))

        # PyTorch reference
        with torch.no_grad():
            pt_logits = model(tensor)[0].numpy()
        pt_logits_list.append(pt_logits)
        pt_preds.append(int(np.argmax(pt_logits)))

        if (i + 1) % 50 == 0:
            print(f"  Processed {i+1}/{len(samples)}", flush=True)

    logits_arr = np.array(logits_list)
    pt_logits_arr = np.array(pt_logits_list)
    labels_arr = np.array(labels)
    preds_arr = np.array(preds)
    pt_preds_arr = np.array(pt_preds)

    metrics = calculate_metrics(labels, preds)
    agreement = float(np.mean(preds_arr == pt_preds_arr))

    # Logit correlation
    flat_logits = logits_arr.ravel()
    flat_pt = pt_logits_arr.ravel()
    correlation = float(np.corrcoef(flat_logits, flat_pt)[0, 1])

    # Output saturation
    output_op = graph.variables["output"].source_op
    out_config = output_op.config.output_quantization_config[0]
    out_scale = float(out_config.scale.detach().cpu().numpy().ravel()[0])
    out_exp = int(np.log2(out_scale)) if out_scale > 0 else 0
    max_representable = 127 * out_scale
    min_representable = -128 * out_scale

    saturated_high = int(np.sum(logits_arr >= max_representable - out_scale * 0.5))
    saturated_low = int(np.sum(logits_arr <= min_representable + out_scale * 0.5))
    positive_rail_images = int(np.sum(np.any(logits_arr >= max_representable - out_scale * 0.5, axis=1)))

    # SE block summary
    se_summary = {}
    for var_name in se_avail:
        stats = se_stats[var_name]
        all_zero_count = sum(1 for z in stats["all_zero"] if z)
        se_summary[var_name] = {
            "description": SE_VARS.get(var_name, var_name),
            "global_min": float(np.min(stats["min"])),
            "global_max": float(np.max(stats["max"])),
            "global_mean": float(np.mean(stats["mean"])),
            "images_all_zero": all_zero_count,
            "images_with_nonzero": len(samples) - all_zero_count,
            "max_nonzero_elements": int(np.max(stats["nonzero_count"])),
            "pct_images_all_zero": float(all_zero_count / len(samples) * 100),
        }

    return {
        "num_images": len(samples),
        "accuracy": metrics["accuracy"],
        "macro_precision": metrics["macro_precision"],
        "macro_recall": metrics["macro_recall"],
        "macro_f1": metrics["macro_f1"],
        "per_class": metrics["per_class"],
        "confusion_matrix": metrics["confusion_matrix"],
        "pytorch_agreement": agreement,
        "logit_correlation": correlation,
        "output_quantization": {
            "scale": out_scale,
            "exponent": out_exp,
            "max_representable": max_representable,
            "min_representable": min_representable,
            "saturated_high_values": saturated_high,
            "saturated_low_values": saturated_low,
            "positive_rail_images": positive_rail_images,
            "observed_logit_min": float(logits_arr.min()),
            "observed_logit_max": float(logits_arr.max()),
        },
        "se_block_analysis": se_summary,
        "logits_shape": list(logits_arr.shape),
    }


def main():
    print("=" * 70)
    print("TASK 3C-1: FULL VERIFICATION OF CORRECTED E07")
    print("=" * 70)

    # Load corrected graph
    print("\n[1] Loading corrected E07 graph...")
    with open(FIXED_DIR / "graph.pkl", "rb") as f:
        fixed_graph = restore_graph_links(pickle.load(f))
    print(f"  Operations: {len(fixed_graph.operations)}")
    print(f"  Variables: {len(fixed_graph.variables)}")

    # Load original graph
    print("\n[2] Loading original E07 graph...")
    with open(ORIG_DIR / "graph.pkl", "rb") as f:
        orig_graph = restore_graph_links(pickle.load(f))
    print(f"  Operations: {len(orig_graph.operations)}")

    # Run full validation on corrected
    print("\n[3] Running full validation on CORRECTED E07 (207 images)...")
    fixed_metrics = run_full_validation(fixed_graph, "val")
    print(f"  Accuracy: {fixed_metrics['accuracy']:.10f} ({fixed_metrics['accuracy']*100:.4f}%)")
    print(f"  Macro F1: {fixed_metrics['macro_f1']:.10f}")
    print(f"  Agreement: {fixed_metrics['pytorch_agreement']:.10f}")
    print(f"  Correlation: {fixed_metrics['logit_correlation']:.10f}")

    # Run full validation on original
    print("\n[4] Running full validation on ORIGINAL E07 (207 images)...")
    orig_metrics = run_full_validation(orig_graph, "val")
    print(f"  Accuracy: {orig_metrics['accuracy']:.10f} ({orig_metrics['accuracy']*100:.4f}%)")
    print(f"  Macro F1: {orig_metrics['macro_f1']:.10f}")
    print(f"  Agreement: {orig_metrics['pytorch_agreement']:.10f}")

    # Compare
    print("\n[5] Comparing corrected vs original...")
    acc_diff = fixed_metrics["accuracy"] - orig_metrics["accuracy"]
    f1_diff = fixed_metrics["macro_f1"] - orig_metrics["macro_f1"]
    agree_diff = fixed_metrics["pytorch_agreement"] - orig_metrics["pytorch_agreement"]
    print(f"  Accuracy diff: {acc_diff:+.10f}")
    print(f"  Macro F1 diff: {f1_diff:+.10f}")
    print(f"  Agreement diff: {agree_diff:+.10f}")
    if abs(acc_diff) < 1e-9:
        print("  [OK] Zero accuracy degradation")
    else:
        print("  [WARN] Accuracy changed")

    # SE block analysis
    print("\n[6] SE block activation analysis (corrected E07)...")
    for var_name, stats in fixed_metrics["se_block_analysis"].items():
        print(f"  {var_name} ({stats['description']}):")
        print(f"    range: [{stats['global_min']:.6f}, {stats['global_max']:.6f}]")
        print(f"    mean: {stats['global_mean']:.6f}")
        print(f"    images all-zero: {stats['images_all_zero']}/{fixed_metrics['num_images']} ({stats['pct_images_all_zero']:.1f}%)")
        print(f"    max nonzero elements: {stats['max_nonzero_elements']}")

    # Output saturation
    print("\n[7] Output saturation analysis...")
    oq = fixed_metrics["output_quantization"]
    print(f"  Output scale: {oq['scale']} (exponent {oq['exponent']})")
    print(f"  Representable range: [{oq['min_representable']:.4f}, {oq['max_representable']:.4f}]")
    print(f"  Observed logit range: [{oq['observed_logit_min']:.4f}, {oq['observed_logit_max']:.4f}]")
    print(f"  Saturated high values: {oq['saturated_high_values']}")
    print(f"  Saturated low values: {oq['saturated_low_values']}")
    print(f"  Positive-rail images: {oq['positive_rail_images']}")

    # Confusion matrix
    print("\n[8] Confusion matrix (corrected E07)...")
    for row in fixed_metrics["confusion_matrix"]:
        print(f"  {row}")

    # Save
    print("\n[9] Saving verification report...")
    import hashlib

    def sha256(path):
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(1024 * 1024), b""):
                h.update(chunk)
        return h.hexdigest()

    report = {
        "corrected_e07": {
            "path": str(FIXED_DIR / "candidate.espdl"),
            "sha256": sha256(FIXED_DIR / "candidate.espdl"),
            "size_bytes": (FIXED_DIR / "candidate.espdl").stat().st_size,
            "metrics": fixed_metrics,
        },
        "original_e07": {
            "path": str(ORIG_DIR / "candidate.espdl"),
            "sha256": sha256(ORIG_DIR / "candidate.espdl"),
            "size_bytes": (ORIG_DIR / "candidate.espdl").stat().st_size,
            "metrics": orig_metrics,
        },
        "comparison": {
            "accuracy_diff": acc_diff,
            "macro_f1_diff": f1_diff,
            "agreement_diff": agree_diff,
            "zero_degradation": abs(acc_diff) < 1e-9,
        },
        "se_block_verdict": {
            "relu_1_all_zero": fixed_metrics["se_block_analysis"].get("relu_1", {}).get("images_all_zero", -1),
            "relu_6_all_zero": fixed_metrics["se_block_analysis"].get("relu_6", {}).get("images_all_zero", -1),
            "conv2d_3_nonzero": fixed_metrics["se_block_analysis"].get("conv2d_3", {}).get("images_with_nonzero", -1),
            "conv2d_14_nonzero": fixed_metrics["se_block_analysis"].get("conv2d_14", {}).get("images_with_nonzero", -1),
            "numerical_instability_detected": False,
        },
    }

    # Check for numerical instability in downstream SE gates
    for gate_var in ["conv2d_3", "conv2d_14"]:
        if gate_var in fixed_metrics["se_block_analysis"]:
            stats = fixed_metrics["se_block_analysis"][gate_var]
            if stats["global_max"] > 1e6 or stats["global_min"] < -1e6:
                report["se_block_verdict"]["numerical_instability_detected"] = True
                print(f"  [WARN] Numerical instability in {gate_var}: range [{stats['global_min']:.2f}, {stats['global_max']:.2f}]")

    with open(OUTPUT, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, default=str)
    print(f"  Saved: {OUTPUT}")

    print("\n" + "=" * 70)
    print("VERIFICATION COMPLETE")
    print("=" * 70)
    print(f"  Corrected E07 accuracy: {fixed_metrics['accuracy']*100:.4f}%")
    print(f"  Original E07 accuracy:  {orig_metrics['accuracy']*100:.4f}%")
    print(f"  Degradation: {acc_diff:+.10f}")
    print(f"  SE relu_1 all-zero: {report['se_block_verdict']['relu_1_all_zero']}/207")
    print(f"  SE relu_6 all-zero: {report['se_block_verdict']['relu_6_all_zero']}/207")
    print(f"  Numerical instability: {report['se_block_verdict']['numerical_instability_detected']}")


if __name__ == "__main__":
    main()
