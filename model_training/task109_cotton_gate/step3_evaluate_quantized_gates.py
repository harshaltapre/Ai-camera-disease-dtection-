"""
Task 109 - Step 3: Quantized INT8 Evaluation of Binary vs Three-Class Cotton Gates
- Evaluates the ACTUAL ESP-PPQ INT8 quantized graph (EspdlS3Quantizer + TorchExecutor),
  matching ESP32-S3 INT8 arithmetic, NOT just FP32 ONNX.
- Tunes operating threshold ONLY on val_manifest.csv.
- Evaluates ONCE on untouched test_manifest.csv + external_cotton_manifest.csv.
- Computes 95% Wilson confidence intervals, per-crop/per-category FAR, and confusion matrices.
"""

import os
import csv
import json
import math
import time
import random
from collections import defaultdict
import numpy as np
from PIL import Image

import torch
from torchvision import transforms
from esp_ppq.api import espdl_quantize_onnx
from esp_ppq import QuantizationSettingFactory
from esp_ppq.executor import TorchExecutor

BASE_DIR = r"d:\Student Projects\Plant_Disease_Identifier -loacal"
WORK_DIR = os.path.join(BASE_DIR, "model_training", "task109_cotton_gate")
MANIFEST_DIR = os.path.join(WORK_DIR, "manifests")
MODELS_DIR = os.path.join(WORK_DIR, "models")

MEAN = [0.485, 0.456, 0.406]
STD = [0.229, 0.224, 0.225]

eval_tf = transforms.Compose([
    transforms.Resize((224, 224), interpolation=transforms.InterpolationMode.BILINEAR),
    transforms.ToTensor(),
    transforms.Normalize(MEAN, STD),
])

def wilson_ci(k, n, z=1.96):
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    denom = 1.0 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    half = (z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n)) / denom
    return (max(0.0, center - half), min(1.0, center + half))

def load_manifest(filename):
    rows = []
    with open(os.path.join(MANIFEST_DIR, filename), "r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            rows.append(r)
    return rows

def load_quantized_executor(mode):
    onnx_path = os.path.join(MODELS_DIR, f"gate_{mode}.onnx")
    espdl_path = os.path.join(MODELS_DIR, f"gate_{mode}_int8.espdl")
    train_rows = load_manifest("train_manifest.csv")
    rng = random.Random(109)
    rng.shuffle(train_rows)
    calib_tensors = []
    for r in train_rows[:128]:
        with Image.open(r["path"]) as img:
            t = eval_tf(img.convert("RGB")).unsqueeze(0)
            calib_tensors.append(t)

    quant_setting = QuantizationSettingFactory.espdl_setting()
    quant_setting.quantize_activation_setting.calib_algorithm = "kl"
    quant_setting.equalization = True
    quant_setting.equalization_setting.iterations = 4
    quant_setting.equalization_setting.value_threshold = 0.1
    quant_setting.equalization_setting.opt_level = 2
    quant_setting.equalization_setting.interested_layers = None

    # Reconstruct the exact INT8 quantized graph in memory for TorchExecutor evaluation
    graph = espdl_quantize_onnx(
        onnx_import_file=onnx_path,
        espdl_export_file=espdl_path,
        calib_dataloader=calib_tensors,
        calib_steps=len(calib_tensors),
        input_shape=[1, 3, 224, 224],
        target="esp32s3",
        num_of_bits=8,
        setting=quant_setting,
        collate_fn=lambda x: x,
        device="cpu",
        error_report=False,
        skip_export=True,  # already exported in Step 2
        export_test_values=False,
    )
    executor = TorchExecutor(graph=graph, device="cpu")
    return executor, espdl_path

def run_inference_on_rows(executor, rows, batch_size=32):
    logits_all = []
    t0 = time.time()
    for i in range(0, len(rows), batch_size):
        batch = rows[i:i + batch_size]
        xs = []
        for r in batch:
            with Image.open(r["path"]) as img:
                xs.append(eval_tf(img.convert("RGB")))
        x_tensor = torch.stack(xs, dim=0)
        # Execute image-by-image if static batch=1, or batched
        for j in range(x_tensor.size(0)):
            out = executor.forward(x_tensor[j:j+1])[0]
            logits_all.append(out.squeeze(0).detach().cpu().numpy())
    dt = time.time() - t0
    logits_arr = np.array(logits_all, dtype=np.float32)
    # Softmax
    exps = np.exp(logits_arr - np.max(logits_arr, axis=1, keepdims=True))
    probs = exps / np.sum(exps, axis=1, keepdims=True)
    return logits_arr, probs, dt

def select_threshold_on_val(val_rows, val_probs):
    # Sweep cotton probability threshold T in [0.30 .. 0.90]
    best_T = 0.50
    best_score = -999.0
    is_cotton = np.array([1 if r["binary_label"] == "Cotton_Leaf" else 0 for r in val_rows])
    is_nc = np.array([1 if r["three_class_label"] == "Non_Cotton_Leaf" else 0 for r in val_rows])
    is_nl = np.array([1 if r["three_class_label"] == "Non_Leaf_Object" else 0 for r in val_rows])

    p_cotton = val_probs[:, 0]
    for T in np.linspace(0.30, 0.90, 61):
        pred_cotton = (p_cotton >= T).astype(int)
        c_rec = np.sum(pred_cotton & is_cotton) / max(1, np.sum(is_cotton))
        nc_far = np.sum(pred_cotton & is_nc) / max(1, np.sum(is_nc))
        nl_far = np.sum(pred_cotton & is_nl) / max(1, np.sum(is_nl))
        # Objective: maximize recall with heavy penalty if FAR > 5%
        penalty = max(0.0, nc_far - 0.04) * 5.0 + max(0.0, nl_far - 0.04) * 5.0
        score = c_rec - penalty - 0.5 * (nc_far + nl_far)
        if score > best_score:
            best_score = score
            best_T = float(T)
    return round(best_T, 3)

def evaluate_mode(mode):
    print(f"\n============================================================")
    print(f"EVALUATING QUANTIZED INT8 GATE: {mode.upper()}")
    print(f"============================================================")
    executor, espdl_path = load_quantized_executor(mode)
    espdl_size = os.path.getsize(espdl_path)

    val_rows = load_manifest("val_manifest.csv")
    test_rows = load_manifest("test_manifest.csv")
    ext_rows = load_manifest("external_cotton_manifest.csv")

    _, val_probs, _ = run_inference_on_rows(executor, val_rows)
    best_T = select_threshold_on_val(val_rows, val_probs)
    print(f"Threshold tuned on threshold_val (N={len(val_rows)}): T_cotton = {best_T:.3f}")

    # Evaluate untouched independent_test
    _, test_probs, dt_test = run_inference_on_rows(executor, test_rows)
    pred_cotton = (test_probs[:, 0] >= best_T).astype(int)
    pred_argmax = np.argmax(test_probs, axis=1)

    # Metrics by primary group
    groups = defaultdict(lambda: {"n": 0, "acc": 0, "rej": 0})
    subgroups = defaultdict(lambda: {"n": 0, "acc": 0, "rej": 0})
    cm_3x3 = np.zeros((3, 3), dtype=int) if mode == "three_class" else None

    for idx, r in enumerate(test_rows):
        gt3 = r["three_class_label"]
        sub = r["sub_category"]
        pc = int(pred_cotton[idx])
        groups[gt3]["n"] += 1
        groups[gt3]["acc" if pc == 1 else "rej"] += 1
        subgroups[(gt3, sub)]["n"] += 1
        subgroups[(gt3, sub)]["acc" if pc == 1 else "rej"] += 1

        if mode == "three_class":
            gt_i = 0 if gt3 == "Cotton_Leaf" else (1 if gt3 == "Non_Cotton_Leaf" else 2)
            pr_i = 0 if pc == 1 else (1 if test_probs[idx, 1] >= test_probs[idx, 2] else 2)
            cm_3x3[gt_i, pr_i] += 1

    c_n = groups["Cotton_Leaf"]["n"]
    c_acc = groups["Cotton_Leaf"]["acc"]
    c_ci = wilson_ci(c_acc, c_n)

    nc_n = groups["Non_Cotton_Leaf"]["n"]
    nc_far = groups["Non_Cotton_Leaf"]["acc"]
    nc_ci = wilson_ci(nc_far, nc_n)

    nl_n = groups["Non_Leaf_Object"]["n"]
    nl_far = groups["Non_Leaf_Object"]["acc"]
    nl_ci = wilson_ci(nl_far, nl_n)

    print(f"\n--- UNTOUCHED INDEPENDENT TEST SET (N={len(test_rows)}) ---")
    print(f"  Model Size (.espdl): {espdl_size:,} bytes ({espdl_size/1024:.1f} KB)")
    print(f"  Cotton Recall      : {c_acc}/{c_n} = {c_acc/c_n*100:.2f}% (95% CI: [{c_ci[0]*100:.2f}%, {c_ci[1]*100:.2f}%])")
    print(f"  Non-Cotton FAR     : {nc_far}/{nc_n} = {nc_far/nc_n*100:.2f}% (95% CI: [{nc_ci[0]*100:.2f}%, {nc_ci[1]*100:.2f}%])")
    print(f"  Non-Leaf FAR       : {nl_far}/{nl_n} = {nl_far/nl_n*100:.2f}% (95% CI: [{nl_ci[0]*100:.2f}%, {nl_ci[1]*100:.2f}%])")

    # Precision for Cotton_Leaf
    tp = c_acc
    fp = nc_far + nl_far
    c_prec = tp / max(1, tp + fp)
    print(f"  Cotton Precision   : {tp}/{tp+fp} = {c_prec*100:.2f}%")

    if cm_3x3 is not None:
        print("\n  3-Class Confusion Matrix (rows=GT [Cotton, NonCotton, NonLeaf], cols=Pred):")
        print(cm_3x3)

    print("\n  Per-Subcategory Breakdown:")
    for (gt3, sub), d in sorted(subgroups.items()):
        rate = d["acc"] / d["n"] * 100.0
        tag = "Recall" if gt3 == "Cotton_Leaf" else "FAR"
        print(f"    [{gt3:15s}] {sub:22s}: {d['acc']:3d}/{d['n']:3d} ({tag}={rate:5.1f}%)")

    # External Cotton (SAR_CLD_2024)
    _, ext_probs, _ = run_inference_on_rows(executor, ext_rows)
    ext_pred = (ext_probs[:, 0] >= best_T).astype(int)
    ext_acc = int(np.sum(ext_pred))
    ext_n = len(ext_rows)
    ext_ci = wilson_ci(ext_acc, ext_n)
    print(f"\n--- EXTERNAL COTTON HELD-OUT (SAR_CLD_2024, N={ext_n}) ---")
    print(f"  External Cotton Recall: {ext_acc}/{ext_n} = {ext_acc/ext_n*100:.2f}% (95% CI: [{ext_ci[0]*100:.2f}%, {ext_ci[1]*100:.2f}%])")

    ext_sub = defaultdict(lambda: {"n": 0, "acc": 0})
    for idx, r in enumerate(ext_rows):
        ext_sub[r["sub_category"]]["n"] += 1
        ext_sub[r["sub_category"]]["acc"] += int(ext_pred[idx])
    for sub, d in sorted(ext_sub.items()):
        print(f"    {sub:22s}: {d['acc']}/{d['n']} ({d['acc']/d['n']*100:.2f}%)")

    return {
        "mode": mode,
        "espdl_bytes": espdl_size,
        "threshold": best_T,
        "cotton_recall": c_acc / c_n,
        "cotton_ci": c_ci,
        "cotton_precision": c_prec,
        "non_cotton_far": nc_far / nc_n,
        "non_cotton_ci": nc_ci,
        "non_leaf_far": nl_far / nl_n,
        "non_leaf_ci": nl_ci,
        "external_cotton_recall": ext_acc / ext_n,
        "external_cotton_ci": ext_ci,
        "counts": {
            "cotton": [c_acc, c_n],
            "non_cotton": [nc_far, nc_n],
            "non_leaf": [nl_far, nl_n],
            "ext_cotton": [ext_acc, ext_n],
        }
    }

if __name__ == "__main__":
    res_bin = evaluate_mode("binary")
    res_3c = evaluate_mode("three_class")
    with open(os.path.join(WORK_DIR, "evaluation_results_int8.json"), "w") as f:
        json.dump({"binary": res_bin, "three_class": res_3c}, f, indent=2)
    print("\nSaved full INT8 evaluation results to evaluation_results_int8.json")
