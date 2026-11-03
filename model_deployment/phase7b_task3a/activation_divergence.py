"""
Task 3A: Layerwise Activation Divergence Diagnostic
====================================================
Compares intermediate activations across:
  - PyTorch (float32 reference, via hooks)
  - fp32 ONNX graph (TorchExecutor, no quantization)
  - E01 per-tensor KL+eq+TQT (100 calib)
  - E03 per-tensor MinMax+eq+TQT (300 calib)
  - E07 per-channel KL+eq+TQT (100 calib)

Uses 5 class-balanced validation images (one per class).
Identifies the earliest layer where each quantized graph diverges
significantly from the float reference.
"""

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
    load_image,
    load_pytorch_model,
    manifest_samples,
    restore_graph_links,
)

from esp_ppq.api.interface import load_onnx_graph
from esp_ppq.executor import TorchExecutor

TASK_DIR = ROOT / "model_deployment" / "phase7b_task3a"
OUTPUT = TASK_DIR / "activation_divergence.json"

GRAPH_PICKLES = {
    "E01_kl_eq_tqt_100_per_tensor": ROOT / "model_deployment" / "phase7b_task3" / "experiments" / "E01_kl_eq_tqt_100" / "graph.pkl",
    "E03_minmax_eq_tqt_300_per_tensor": ROOT / "model_deployment" / "phase7b_task3" / "experiments" / "E03_minmax_eq_tqt_300" / "graph.pkl",
    "E07_kl_eq_tqt_100_per_channel": ROOT / "model_deployment" / "phase7b_task3" / "experiments" / "E07_kl_eq_tqt_100_per_channel" / "graph.pkl",
}

# Layers to inspect (ONNX variable names proven to match PPQ names)
# Ordered by graph position; covers first conv, each block boundary,
# SE blocks, classifier, and final output
INSPECT_VARS = [
    "getitem",           # node_Conv_506 output: first Conv (stem)
    "getitem_1",         # node_Conv_507 output: first pointwise
    "getitem_9",         # mid-network feature
    "getitem_17",        # later feature
    "getitem_25",        # later feature
    "getitem_33",        # later feature
    "getitem_41",        # later feature
    "getitem_49",        # later feature
    "getitem_57",        # later feature
    "getitem_65",        # later feature
    "getitem_73",        # later feature
    "getitem_81",        # later feature
    "getitem_89",        # later feature
    "getitem_97",        # near-final feature
    "getitem_99",        # node_Conv_572 output: final conv before SE
    "hardswish_17",      # n0_18 HardSwish after final conv
    "mean_9",            # node_mean_9 ReduceMean: SE global avg pool
    "view",              # node_Reshape_575: flatten
    "linear",            # node_linear Gemm: classifier layer 1 (576->1024)
    "hardswish_18",      # n0_19 HardSwish: classifier activation
    "output",            # node_linear_1 Gemm: classifier layer 2 (1024->5)
]

# PyTorch module name -> ONNX variable name mapping for hook capture
# Built from the ONNX initializer names (features.X.Y.weight -> getitem_N)
PYTORCH_HOOK_MODULES = {
    "features.0.0": "getitem",        # stem Conv2d
    "features.0.2": "getitem_1",      # after first HardSwish (Conv output before activation)
    "classifier.0": "linear",         # Linear 576->1024
    "classifier.3": "output",         # Linear 1024->5
}


def get_validation_images():
    """One image per class from validation split, deterministic order."""
    samples = []
    for class_idx in range(NUM_CLASSES):
        class_samples = [s for s in manifest_samples("val") if s["label"] == class_idx]
        samples.append(class_samples[0])
    return samples


def capture_pytorch_activations(model, tensor):
    """Capture activations at named modules using forward hooks."""
    activations = {}
    handles = []

    def make_hook(name):
        def hook_fn(module, input, output):
            if isinstance(output, torch.Tensor):
                activations[name] = output.detach().cpu().numpy()
            elif isinstance(output, tuple):
                activations[name] = output[0].detach().cpu().numpy()
        return hook_fn

    for module_name, var_name in PYTORCH_HOOK_MODULES.items():
        parts = module_name.split(".")
        module = model
        for part in parts:
            module = getattr(module, part) if not part.isdigit() else module[int(part)]
        handles.append(module.register_forward_hook(make_hook(var_name)))

    with torch.no_grad():
        model(tensor)

    for h in handles:
        h.remove()
    return activations


def run_graph_executor(graph, tensors, output_names):
    """Run TorchExecutor and collect intermediate activations."""
    executor = TorchExecutor(graph=graph, device="cpu")
    results = []
    for tensor in tensors:
        with torch.no_grad():
            outputs = executor.forward(tensor, output_names=output_names)
        row = {}
        for name, val in zip(output_names, outputs):
            arr = val.detach().cpu().numpy()
            row[name] = arr
        results.append(row)
    return results


def tensor_stats(arr):
    """Compute summary statistics for a tensor."""
    flat = arr.ravel().astype(np.float64)
    return {
        "shape": list(arr.shape),
        "min": float(flat.min()),
        "max": float(flat.max()),
        "mean": float(flat.mean()),
        "std": float(flat.std()),
        "absmax": float(np.abs(flat).max()),
        "unique_count": int(len(np.unique(flat))),
        "pct_at_min": float((flat == flat.min()).mean() * 100),
        "pct_at_max": float((flat == flat.max()).mean() * 100),
    }


def divergence_score(ref_arr, quant_arr):
    """Compute divergence metrics between reference and quantized tensors."""
    ref = ref_arr.ravel().astype(np.float64)
    quant = quant_arr.ravel().astype(np.float64)
    if ref.shape != quant.shape:
        return {"shape_mismatch": True, "ref_shape": list(ref_arr.shape), "quant_shape": list(quant_arr.shape)}
    abs_diff = np.abs(ref - quant)
    ref_absmax = float(np.abs(ref).max()) if np.abs(ref).max() > 0 else 1.0
    return {
        "shape_mismatch": False,
        "max_abs_diff": float(abs_diff.max()),
        "mean_abs_diff": float(abs_diff.mean()),
        "relative_max_diff": float(abs_diff.max() / ref_absmax),
        "cosine_similarity": float(np.dot(ref, quant) / (np.linalg.norm(ref) * np.linalg.norm(quant) + 1e-12)),
        "ref_absmax": ref_absmax,
        "quant_absmax": float(np.abs(quant).max()),
    }


def get_quantization_info(graph, var_name):
    """Extract quantization config for a variable in the PPQ graph."""
    if var_name not in graph.variables:
        return None
    var = graph.variables[var_name]
    source_op = var.source_op
    if source_op is None or not hasattr(source_op, "config"):
        return None
    config = source_op.config
    # Find output config index for this variable
    for i, out_var in enumerate(source_op.outputs):
        if out_var.name == var_name and i < len(config.output_quantization_config):
            qconfig = config.output_quantization_config[i]
            scale = qconfig.scale.detach().cpu().numpy()
            return {
                "scale_shape": list(scale.shape),
                "scale_min": float(scale.min()),
                "scale_max": float(scale.max()),
                "per_channel": bool(scale.size > 1),
                "zero_point": float(qconfig.zero_point) if hasattr(qconfig, "zero_point") else 0.0,
                "policy": {k: bool(getattr(qconfig.policy, k, False)) for k in
                           ["PER_TENSOR", "PER_CHANNEL", "SYMMETRICAL", "ASYMMETRICAL", "POWER_OF_2", "FLOAT"]},
            }
    return None


def find_earliest_divergence(ref_results, quant_results, var_names, threshold=0.1):
    """Find the first variable where relative divergence exceeds threshold."""
    for var_name in var_names:
        if var_name not in ref_results or var_name not in quant_results:
            continue
        ref = ref_results[var_name]
        quant = quant_results[var_name]
        if ref.shape != quant.shape:
            return var_name, "shape_mismatch"
        div = divergence_score(ref, quant)
        if div.get("relative_max_diff", 0) > threshold or div.get("cosine_similarity", 1.0) < 0.95:
            return var_name, div
    return None, None


def main():
    print("=" * 70)
    print("TASK 3A: LAYERWISE ACTIVATION DIVERGENCE DIAGNOSTIC")
    print("=" * 70)

    # Load validation images
    print("\n[1] Loading validation images...")
    val_samples = get_validation_images()
    tensors = [load_image(s) for s in val_samples]
    print(f"  Loaded {len(tensors)} images (one per class)")
    for s in val_samples:
        print(f"    {s['filename']} -> class {s['label']} ({s['class_name']})")

    # PyTorch reference
    print("\n[2] Capturing PyTorch reference activations...")
    model, ckpt_info = load_pytorch_model()
    pytorch_results = []
    for tensor in tensors:
        acts = capture_pytorch_activations(model, tensor)
        pytorch_results.append(acts)
    print(f"  Captured {len(PYTORCH_HOOK_MODULES)} module outputs per image")

    # fp32 ONNX graph (no quantization)
    print("\n[3] Running fp32 ONNX graph (no quantization)...")
    fp32_graph = load_onnx_graph(str(ONNX))
    # Determine which INSPECT_VARS actually exist in the graph
    available_vars = [v for v in INSPECT_VARS if v in fp32_graph.variables]
    print(f"  Available inspection variables: {len(available_vars)}/{len(INSPECT_VARS)}")
    fp32_results = run_graph_executor(fp32_graph, tensors, available_vars)
    print(f"  [OK] fp32 ONNX inference complete")

    # Quantized graphs
    quant_graphs = {}
    quant_results = {}
    for name, pkl_path in GRAPH_PICKLES.items():
        print(f"\n[4] Loading {name}...")
        if not pkl_path.exists():
            print(f"  [SKIP] {pkl_path} not found")
            continue
        with open(pkl_path, "rb") as f:
            graph = restore_graph_links(pickle.load(f))
        quant_graphs[name] = graph
        avail = [v for v in INSPECT_VARS if v in graph.variables]
        print(f"  Running inference on {len(tensors)} images, {len(avail)} variables...")
        quant_results[name] = run_graph_executor(graph, tensors, avail)
        print(f"  [OK] {name} inference complete")

    # Build comparison report
    print("\n[5] Building divergence report...")
    report = {
        "class_mapping": {str(i): s["class_name"] for i, s in enumerate(val_samples)},
        "validation_images": [{"filename": s["filename"], "label": s["label"], "class_name": s["class_name"]} for s in val_samples],
        "inspected_variables": available_vars,
        "pytorch_hook_modules": PYTORCH_HOOK_MODULES,
        "fp32_reference_stats": {},
        "quantized_graphs": {},
        "earliest_divergence": {},
        "pytorch_vs_fp32_comparison": {},
    }

    # fp32 stats per variable per image
    for var_name in available_vars:
        report["fp32_reference_stats"][var_name] = []
        for i, row in enumerate(fp32_results):
            if var_name in row:
                report["fp32_reference_stats"][var_name].append({
                    "image": val_samples[i]["filename"],
                    "stats": tensor_stats(row[var_name]),
                })

    # PyTorch vs fp32 ONNX comparison
    for var_name, pt_name in PYTORCH_HOOK_MODULES.items():
        if var_name not in available_vars:
            continue
        comparisons = []
        for i, (pt_row, fp32_row) in enumerate(zip(pytorch_results, fp32_results)):
            if pt_name in pt_row and var_name in fp32_row:
                pt_arr = pt_row[pt_name]
                fp32_arr = fp32_row[var_name]
                # PyTorch may have different shape (NCHW vs NHWC); flatten for comparison
                div = divergence_score(pt_arr, fp32_arr) if pt_arr.shape == fp32_arr.shape else {
                    "shape_mismatch": True,
                    "pytorch_shape": list(pt_arr.shape),
                    "fp32_shape": list(fp32_arr.shape),
                }
                comparisons.append({"image": val_samples[i]["filename"], "divergence": div})
        report["pytorch_vs_fp32_comparison"][var_name] = comparisons

    # Quantized graph analysis
    for graph_name, graph in quant_graphs.items():
        graph_report = {
            "variables": {},
            "quantization_configs": {},
            "earliest_significant_divergence": None,
            "output_comparison": {},
        }
        avail = [v for v in INSPECT_VARS if v in graph.variables]
        for var_name in avail:
            # Quantization config
            qinfo = get_quantization_info(graph, var_name)
            if qinfo:
                graph_report["quantization_configs"][var_name] = qinfo
            # Stats and divergence vs fp32
            var_entries = []
            for i, (fp32_row, quant_row) in enumerate(zip(fp32_results, quant_results[graph_name])):
                if var_name in fp32_row and var_name in quant_row:
                    fp32_arr = fp32_row[var_name]
                    quant_arr = quant_row[var_name]
                    div = divergence_score(fp32_arr, quant_arr)
                    var_entries.append({
                        "image": val_samples[i]["filename"],
                        "fp32_stats": tensor_stats(fp32_arr),
                        "quant_stats": tensor_stats(quant_arr),
                        "divergence": div,
                    })
            graph_report["variables"][var_name] = var_entries

        # Find earliest significant divergence
        for var_name in avail:
            entries = graph_report["variables"].get(var_name, [])
            for entry in entries:
                div = entry["divergence"]
                if div.get("shape_mismatch"):
                    graph_report["earliest_significant_divergence"] = {
                        "variable": var_name,
                        "reason": "shape_mismatch",
                        "image": entry["image"],
                    }
                    break
                if div.get("relative_max_diff", 0) > 0.15 or div.get("cosine_similarity", 1.0) < 0.90:
                    graph_report["earliest_significant_divergence"] = {
                        "variable": var_name,
                        "reason": "numerical_divergence",
                        "image": entry["image"],
                        "divergence": div,
                    }
                    break
            if graph_report["earliest_significant_divergence"]:
                break

        # Output layer detailed comparison
        if "output" in avail:
            output_entries = []
            for i, (fp32_row, quant_row) in enumerate(zip(fp32_results, quant_results[graph_name])):
                if "output" in fp32_row and "output" in quant_row:
                    fp32_out = fp32_row["output"].ravel()
                    quant_out = quant_row["output"].ravel()
                    fp32_pred = int(np.argmax(fp32_out))
                    quant_pred = int(np.argmax(quant_out))
                    output_entries.append({
                        "image": val_samples[i]["filename"],
                        "true_label": val_samples[i]["label"],
                        "fp32_logits": [float(v) for v in fp32_out],
                        "quant_logits": [float(v) for v in quant_out],
                        "fp32_prediction": fp32_pred,
                        "quant_prediction": quant_pred,
                        "prediction_match": fp32_pred == quant_pred,
                        "max_abs_diff": float(np.abs(fp32_out - quant_out).max()),
                    })
            graph_report["output_comparison"] = output_entries

        report["quantized_graphs"][graph_name] = graph_report

    # Save
    with open(OUTPUT, "w", encoding="utf-8") as f:
        import json
        json.dump(report, f, indent=2, default=str)
    print(f"\n[6] Saved: {OUTPUT}")

    # Print summary
    print("\n" + "=" * 70)
    print("SUMMARY")
    print("=" * 70)
    for graph_name, graph_report in report["quantized_graphs"].items():
        ed = graph_report.get("earliest_significant_divergence")
        if ed:
            print(f"\n  {graph_name}:")
            print(f"    Earliest divergence: {ed['variable']} ({ed['reason']})")
            if "divergence" in ed:
                d = ed["divergence"]
                print(f"    relative_max_diff={d.get('relative_max_diff', 'N/A'):.4f}")
                print(f"    cosine_similarity={d.get('cosine_similarity', 'N/A'):.4f}")
        else:
            print(f"\n  {graph_name}: No significant divergence detected")
        # Output accuracy
        oc = graph_report.get("output_comparison", [])
        if oc:
            matches = sum(1 for e in oc if e["prediction_match"])
            print(f"    Output prediction match: {matches}/{len(oc)}")
            for e in oc:
                status = "OK" if e["prediction_match"] else "MISMATCH"
                print(f"      {e['image']}: true={e['true_label']} fp32={e['fp32_prediction']} quant={e['quant_prediction']} [{status}]")

    print("\nDone.")


if __name__ == "__main__":
    main()
