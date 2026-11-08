"""Task #67 Phase 1 (PC side): evaluate the reconstructed W8A8 PPQ graph.

The reconstruction was verified byte-identical to the production model in every
weight, bias and LUT initialiser, so this evaluation runs the same quantised
network the device runs -- but through ESP-PPQ's TorchExecutor, which is floating
point fake-quant simulation, NOT the ESP-DL integer kernels. Every number here is
therefore "PPQ PC evaluation", never "ESP-DL hardware parity".

Two held-out questions have to be answered before any metric means anything:
  * the production pipeline calibrated on datasets/processed/test, so the test split
    cannot be treated as unseen; it is reported separately and flagged;
  * duplicate images cross split boundaries, so the leak-free pool is computed here
    from SHA-256 of file bytes rather than inherited from earlier notes.
"""

import csv
import json
import pickle
import sys
from pathlib import Path

import numpy as np
import torch

ROOT = Path(r"D:\Student Projects\Plant_Disease_Identifier -loacal")
sys.path.insert(0, str(ROOT / "model_deployment" / "phase7b_task3"))
sys.path.insert(0, str(ROOT / "model_deployment" / "phase7d_task67"))

from common import (  # noqa: E402
    CLASS_NAMES,
    DATASET_ROOT,
    NUM_CLASSES,
    manifest_samples,
    restore_graph_links,
)
from firmware_preprocess import fnv1a_int8, sha256_bytes  # noqa: E402

from esp_ppq.executor import TorchExecutor  # noqa: E402

WORK = ROOT / "model_deployment" / "phase7d_task67"
GRAPH = WORK / "phase1" / "graph_full.pkl"
PRODUCTION_ESPDL = ROOT / "model_deployment" / "espdl_w8a8_optimized_output" / "cotton_disease_espdl_w8a8_optimized.espdl"
OUT = WORK / "phase1_eval"
INPUT_EXPONENT = -6
OUTPUT_EXPONENT = -6

# Images that a calibration-capable script fed to espdl_quantize_onnx from val.
VAL_CALIBRATION_IMAGES = ["val_00065.jpg"]


def file_hashes(split):
    base = DATASET_ROOT / split
    out = {}
    for path in sorted(base.rglob("*")):
        if path.is_file() and path.suffix.lower() in {".jpg", ".jpeg", ".png"}:
            key = path.relative_to(DATASET_ROOT).as_posix()
            out[key] = sha256_bytes(path.read_bytes())
    return out


def calibration_pool():
    """Reproduce candidate_a's selector: os.listdir order, first 20 per class."""
    import os
    base = DATASET_ROOT / "test"
    selected = []
    for class_name in sorted([d for d in os.listdir(base) if (base / d).is_dir()]):
        class_path = base / class_name
        files = [f for f in os.listdir(class_path)
                 if f.lower().endswith((".jpg", ".jpeg", ".png"))][:20]
        for name in files:
            selected.append(f"test/{class_name}/{name}")
    return selected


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
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        per_class.append({"class": name, "precision": precision, "recall": recall,
                          "f1": f1, "support": int(confusion[index, :].sum())})
    return {
        "samples": int(labels.size),
        "accuracy": float(np.mean(labels == predictions)),
        "macro_precision": float(np.mean([c["precision"] for c in per_class])),
        "macro_recall": float(np.mean([c["recall"] for c in per_class])),
        "macro_f1": float(np.mean([c["f1"] for c in per_class])),
        "confusion_matrix": confusion.tolist(),
        "per_class": per_class,
    }


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with open(GRAPH, "rb") as handle:
        graph = restore_graph_links(pickle.load(handle))

    executor = TorchExecutor(graph=graph, device="cpu")
    data = PRODUCTION_ESPDL.read_bytes()
    out_var = list(graph.outputs.values())[0]
    out_cfg = out_var.source_op.config.output_quantization_config[0]
    output_scale = float(np.asarray(out_cfg.scale.detach().cpu()).ravel()[0])
    in_var = list(graph.inputs.values())[0]
    in_cfg = in_var.dest_ops[0].config.input_quantization_config[0]
    input_scale = float(np.asarray(in_cfg.scale.detach().cpu()).ravel()[0])
    print(f"reconstructed graph: input scale={input_scale} (2^{round(np.log2(input_scale))}), "
          f"output scale={output_scale} (2^{round(np.log2(output_scale))})", flush=True)

    executor = TorchExecutor(graph=graph, device="cpu")

    def run(sample):
        from common import load_image
        with torch.no_grad():
            logits = executor.forward(load_image(sample), output_names=["output"])[0]
        logits = np.asarray(logits.detach().cpu().numpy(), dtype=np.float32).ravel()
        # round-half-up, the convention the firmware LUT uses for the input side
        int8 = np.clip(np.floor(logits / output_scale + 0.5), -128, 127).astype(np.int8)
        return logits, int8

    # ---------------- leakage audit, recomputed from file bytes ----------------
    print("\n[1] recomputing content-hash leakage across splits", flush=True)
    hashes = {split: file_hashes(split) for split in ("train", "val", "test")}
    dup = {}
    val_hashes = {}
    for key, value in hashes["val"].items():
        val_hashes.setdefault(value, []).append(key)
    excluded = {
        "val_identical_to_test": [],
        "val_identical_to_train": [],
        "val_duplicated_inside_val": [],
        "val_used_by_a_calibration_run": [],
    }
    for key, value in sorted(hashes["val"].items()):
        if value in set(hashes["test"].values()):
            excluded["val_identical_to_test"].append(key)
        elif value in set(hashes["train"].values()):
            excluded["val_identical_to_train"].append(key)
        elif len(val_hashes[value]) > 1:
            # keep the first by filename, drop the later copies
            if key != sorted(val_hashes[value])[0]:
                excluded["val_duplicated_inside_val"].append(key)
        elif Path(key).name in VAL_CALIBRATION_IMAGES:
            excluded["val_used_by_a_calibration_run"].append(key)
    for reason, items in excluded.items():
        print(f"  {reason}: {len(items)} {items[:6]}", flush=True)

    blocked = {item for values in excluded.values() for item in values}
    blocked.update(calibration_pool())
    val_samples = [s for s in manifest_samples("val")
                   if f"val/{s['class_name']}/{s['filename']}" not in blocked]
    test_samples = manifest_samples("test")
    print(f"\n  held-out val pool: {len(val_samples)} of {len(manifest_samples('val'))} "
          f"(also excludes the {len(calibration_pool())} calibration images themselves)", flush=True)

    report = {
        "task": "Task #67 Phase 1: PPQ PC evaluation of the reconstructed W8A8 graph",
        "label": "PPQ PC fake-quant evaluation -- NOT ESP-DL hardware parity",
        "model_reference": {
            "production_espdl": str(PRODUCTION_ESPDL),
            "production_sha256": sha256_bytes(data),
            "reconstruction_verified": "142/142 initialiser tensors byte-identical, "
                                       "113/113 per-tensor exponents identical "
                                       "(phase1/espdl_tensor_diff.json)",
            "executor": "esp_ppq.executor.TorchExecutor (float fake-quant)",
            "input_exponent": INPUT_EXPONENT,
            "output_exponent": OUTPUT_EXPONENT,
            "output_int8_rounding": "floor(logits/scale + 0.5), clamp [-128,127]",
        },
        "leakage_audit": {
            "method": "sha256 of file bytes, recomputed in this run",
            "excluded": {k: sorted(v) for k, v in excluded.items()},
            "counts": {k: len(v) for k, v in excluded.items()},
            "calibration_pool_size": len(calibration_pool()),
            "held_out_val_pool": len(val_samples),
        },
    }

    def evaluate(name, samples, split):
        print(f"\n[2] evaluating {name}: {len(samples)} images", flush=True)
        rows = []
        for index, sample in enumerate(samples):
            logits, int8 = run(sample)
            rows.append({
                "filename": f"{split}/{sample['class_name']}/{sample['filename']}",
                "true_label": sample["label"],
                "true_class": CLASS_NAMES[sample["label"]],
                "logits": [round(float(v), 5) for v in logits],
                "int8_output": int8.tolist(),
                "predicted_class": int(np.argmax(int8)),
                "predicted_class_float_argmax": int(np.argmax(logits)),
                "correct": bool(int(np.argmax(int8)) == sample["label"]),
                "int8_argmax_tied": bool(np.count_nonzero(int8 == int8.max()) > 1),
                "at_positive_rail": bool(np.any(int8 == 127)),
                "at_negative_rail": bool(np.any(int8 == -128)),
            })
            if (index + 1) % 50 == 0:
                print(f"    {index + 1}/{len(samples)}", flush=True)
        summary = metrics([r["true_label"] for r in rows], [r["predicted_class"] for r in rows])
        summary["argmax_disagreement_float_vs_int8"] = sum(
            1 for r in rows if r["predicted_class"] != r["predicted_class_float_argmax"])
        summary["images_with_int8_argmax_tie"] = sum(1 for r in rows if r["int8_argmax_tied"])
        summary["images_at_positive_rail"] = sum(1 for r in rows if r["at_positive_rail"])
        summary["images_at_negative_rail"] = sum(1 for r in rows if r["at_negative_rail"])
        report[name] = summary
        with open(OUT / f"{name}_predictions.csv", "w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        print(f"    accuracy={summary['accuracy']:.4f} macro_f1={summary['macro_f1']:.4f} "
              f"int8 ties={summary['images_with_int8_argmax_tie']}", flush=True)
        return summary

    evaluate("held_out_val", val_samples, "val")
    evaluate("test_calibration_contaminated", test_samples, "test")

    report["test_split_caveat"] = (
        "The production export calibrated on datasets/processed/test (first 20 files per "
        "class in os.listdir order); every test image was therefore seen during "
        "calibration. Its metrics are reported for reproducibility only and are not an "
        "estimate of generalisation.")

    (OUT / "phase1_pc_evaluation.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"\n  wrote {OUT / 'phase1_pc_evaluation.json'}", flush=True)


if __name__ == "__main__":
    main()
