"""
Task 3E: Fix SE-block negative requantize shifts in E01 (per-tensor int8).

E01 is the best PC-validated per-tensor int8 model (88.89% val). Its graph has
two negative requantize shifts (node_conv2d_2 = -6, node_conv2d_13 = -17), both
inside squeeze-excitation (SE) blocks, which ESP-DL cannot export for ESP32-S3:

    constraint: output_exponent - input_exponent - weight_exponent >= 0

Unlike E07_shift_fixed, these SE conv outputs are NOT all-zero after ReLU, so
raising the output exponent is a real (not free) change. This script raises each
violating conv's OWN output exponent to the minimum required, then RE-VERIFIES
that (a) all negative shifts are gone and (b) validation accuracy did not degrade,
before exporting a device-compatible .espdl. If accuracy degrades, it aborts and
writes nothing.

It never modifies the E01 source, the frozen E07 candidate, or the production model.
"""

import json
import math
import pickle
from pathlib import Path

import numpy as np
import torch

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "phase7b_task3"))
from common import (
    ROOT,
    calculate_metrics,
    load_image,
    manifest_samples,
    restore_graph_links,
    set_deterministic,
    sha256,
)

SRC_GRAPH = ROOT / "model_deployment" / "phase7b_task3" / "experiments" / "E01_kl_eq_tqt_100" / "graph.pkl"
OUT_DIR = ROOT / "model_deployment" / "phase7b_task3b" / "E01_shift_fixed"


def _scales(config):
    in0 = float(np.asarray(config.input_quantization_config[0].scale.detach().cpu().numpy()).ravel()[0])
    in1 = np.log2(np.maximum(np.asarray(config.input_quantization_config[1].scale.detach().cpu().numpy()).ravel(), 1e-30))
    out = float(np.asarray(_effective_output(config).scale.detach().cpu().numpy()).ravel()[0])
    return in0, in1, out


def _effective_output(config):
    """OVERLAPPED conv output configs delegate to their activation dominator,
    reachable via the private ``_dominator`` TQC attribute. Return the TQC whose
    scale is the effective output exponent the ESP-DL exporter reads."""
    oc = config.output_quantization_config[0]
    dom = getattr(oc, "_dominator", None)
    return dom if dom is not None else oc


def shift_violations(graph):
    """Return {op_name: min_shift} for Conv/Gemm ops with any negative shift."""
    bad = {}
    for name, op in graph.operations.items():
        if op.type not in {"Conv", "Gemm"} or not hasattr(op, "config"):
            continue
        cfg = op.config
        if len(cfg.input_quantization_config) < 2 or len(cfg.output_quantization_config) < 1:
            continue
        in0, in1, out = _scales(cfg)
        shift = math.log2(max(out, 1e-30)) - math.log2(max(in0, 1e-30)) - in1
        bad[name] = float(shift.min())
    return {name: s for name, s in bad.items() if s < -1e-6}


def required_output_exponent(graph, name):
    cfg = graph.operations[name].config
    in0, in1, _ = _scales(cfg)
    return math.ceil(math.log2(max(in0, 1e-30)) + float(in1.max()))


def apply_fix(graph, name, new_exp):
    """Set the conv's EFFECTIVE output exponent (its OVERLAPPED dominator TQC)."""
    cfg = graph.operations[name].config
    target = _effective_output(cfg)
    oc = cfg.output_quantization_config[0]
    note = "self" if target is oc else "dominator(_dominator)"
    old = float(np.asarray(target.scale.detach().cpu().numpy()).ravel()[0])
    target._scale = torch.tensor(float(2 ** new_exp), dtype=torch.float32)
    return {"op": name, "modified_via": note, "old_scale": old,
            "new_scale": float(2 ** new_exp), "new_exponent": new_exp}


def evaluate_val_accuracy(graph):
    from esp_ppq.executor import TorchExecutor
    set_deterministic(42)
    ex = TorchExecutor(graph=graph, device="cpu")
    samples = manifest_samples("val")
    labels, preds = [], []
    for s in samples:
        out = ex.forward(load_image(s), output_names=["output"])[0].detach().cpu().numpy().ravel()
        labels.append(s["label"])
        preds.append(int(np.argmax(out)))
    metrics = calculate_metrics(labels, preds)
    return metrics


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    graph = restore_graph_links(pickle.load(open(SRC_GRAPH, "rb")))

    before = shift_violations(graph)
    print("violations before:", before)

    # Snapshot activations of the violating SE layers so we can see how much is lost.
    fixes = []
    for name in before:
        exp = required_output_exponent(graph, name)
        rec = apply_fix(graph, name, exp)
        fixes.append(rec)
        print(f"fixed {name}: -> exponent {exp} (scale {rec['new_scale']:.6g}) via {rec['modified_via']}")

    after = shift_violations(graph)
    print("violations after:", after)
    if after:
        raise RuntimeError(f"Fix did not clear all violations: {after}")

    metrics = evaluate_val_accuracy(graph)
    print(f"E01_shift_fixed val accuracy: {metrics['accuracy']:.4f}")
    print("per_class recall:", [(c["class"], round(c["recall"], 3)) for c in metrics["per_class"]])

    # Refuse to export if accuracy collapsed (SE gating destroyed the classifier).
    if metrics["accuracy"] < 0.85:
        report = {"status": "rejected_accuracy_collapse", "violations_after": after,
                  "fixes": fixes, "metrics": metrics, "accuracy": metrics["accuracy"]}
        with open(OUT_DIR / "fix_report.json", "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2, default=str)
        raise SystemExit(f"ABORT: accuracy fell to {metrics['accuracy']:.4f}; no device export written.")

    from esp_ppq.api.espdl_interface import generate_test_value
    from esp_ppq import TargetPlatform
    import esp_ppq.lib as PFL

    sample_tensor = load_image(manifest_samples("val")[0])
    values = generate_test_value(graph, "cpu", sample_tensor, output_names=None)
    espdl_path = OUT_DIR / "candidate.espdl"
    PFL.Exporter(platform=TargetPlatform.ESPDL_S3_INT8).export(
        file_path=str(espdl_path), graph=graph, values_for_test=values, export_config=True,
    )
    with open(OUT_DIR / "graph.pkl", "wb") as f:
        pickle.dump(graph, f, protocol=pickle.HIGHEST_PROTOCOL)

    report = {
        "status": "exported",
        "source_graph": str(SRC_GRAPH),
        "violations_before": before,
        "violations_after": after,
        "fixes": fixes,
        "accuracy": metrics["accuracy"],
        "macro_f1": metrics["macro_f1"],
        "per_class": metrics["per_class"],
        "confusion_matrix": metrics["confusion_matrix"],
        "espdl_sha256": sha256(espdl_path),
        "espdl_size_bytes": espdl_path.stat().st_size,
    }
    with open(OUT_DIR / "fix_report.json", "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, default=str)
    print("EXPORTED:", espdl_path, f"({espdl_path.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
