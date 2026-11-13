"""
Task 109 - Step 3B: Evaluate Quantized Domain-Robust INT8 Gate
Evaluates:
  - Validation set (tune T_cotton)
  - Independent test set (N=2,633)
  - External held-out cotton (SAR_CLD_2024, N=507)
Using true TorchExecutor INT8 quantized simulation.
"""

import os
import csv
import json
import time
import math
import hashlib
import numpy as np
from PIL import Image

import torch
from torchvision import transforms

from esp_ppq.api import espdl_quantize_onnx
from esp_ppq import QuantizationSettingFactory
from esp_ppq.executor import TorchExecutor

BASE_DIR = r"d:\Student Projects\Plant_Disease_Identifier -loacal"
OUT_DIR = os.path.join(BASE_DIR, "model_training", "task109_cotton_gate")
MANIFEST_DIR = os.path.join(OUT_DIR, "manifests")
MODELS_DIR = os.path.join(OUT_DIR, "models")

MEAN = [0.485, 0.456, 0.406]
STD  = [0.229, 0.224, 0.225]

eval_tf = transforms.Compose([
    transforms.Resize((224, 224), interpolation=transforms.InterpolationMode.BILINEAR),
    transforms.ToTensor(),
    transforms.Normalize(MEAN, STD),
])

def wilson_score_interval(successes, total, confidence=0.95):
    if total == 0:
        return (0.0, 0.0)
    z = 1.95996  # 95% CI
    p = successes / total
    denom = 1.0 + (z**2) / total
    center = (p + (z**2) / (2.0 * total)) / denom
    margin = (z * math.sqrt((p * (1.0 - p) / total) + ((z**2) / (4.0 * total**2)))) / denom
    lower = max(0.0, center - margin)
    upper = min(1.0, center + margin)
    return (round(lower * 100, 2), round(upper * 100, 2))


def get_quantized_executor(onnx_path, espdl_path):
    train_manifest = os.path.join(MANIFEST_DIR, "train_manifest.csv")
    calib_tensors = []
    with open(train_manifest, "r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
        cotton_rows = [r for r in rows if r["binary_label"] == "Cotton_Leaf"][:32]
        neg_rows = [r for r in rows if r["binary_label"] != "Cotton_Leaf"][:32]
        for r in cotton_rows + neg_rows:
            with Image.open(r["path"]) as img:
                calib_tensors.append(eval_tf(img.convert("RGB")).unsqueeze(0))

    quant_setting = QuantizationSettingFactory.espdl_setting()
    quant_setting.quantize_activation_setting.calib_algorithm = "kl"
    quant_setting.equalization = True
    quant_setting.equalization_setting.iterations = 4
    quant_setting.equalization_setting.value_threshold = 0.1
    quant_setting.equalization_setting.opt_level = 2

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
        skip_export=True,
        export_test_values=False,
    )
    executor = TorchExecutor(graph=graph, device="cpu")
    return executor


def run_inference(executor, rows, desc="Evaluating", batch_size=32):
    logits_all = []
    t0 = time.time()
    n_total = len(rows)
    for i in range(0, n_total, batch_size):
        batch = rows[i:i + batch_size]
        xs = []
        for r in batch:
            with Image.open(r["path"]) as img:
                xs.append(eval_tf(img.convert("RGB")))
        x_tensor = torch.stack(xs, dim=0)
        for j in range(x_tensor.size(0)):
            out = executor.forward(x_tensor[j:j+1])[0]
            logits_all.append(out.squeeze(0).detach().cpu().numpy())
        if (i + batch_size) % 320 == 0 or (i + len(batch)) == n_total:
            elapsed = time.time() - t0
            print(f"  [{desc}] Processed {len(logits_all)}/{n_total} samples ({elapsed:.1f}s)")
    dt = time.time() - t0
    logits_arr = np.array(logits_all, dtype=np.float32)
    exps = np.exp(logits_arr - np.max(logits_arr, axis=1, keepdims=True))
    probs = exps / np.sum(exps, axis=1, keepdims=True)
    return logits_arr, probs, dt


def select_threshold_on_val(val_rows, val_probs):
    best_T = 0.50
    best_score = -999.0
    is_cotton = np.array([1 if r["binary_label"] == "Cotton_Leaf" else 0 for r in val_rows])
    is_nc = np.array([1 if r["three_class_label"] == "Non_Cotton_Leaf" else 0 for r in val_rows])
    is_nl = np.array([1 if r["three_class_label"] == "Non_Leaf_Object" else 0 for r in val_rows])

    p_cotton = val_probs[:, 0]
    for T in np.linspace(0.20, 0.85, 66):
        pred_cotton = (p_cotton >= T).astype(int)
        c_rec = np.sum(pred_cotton & is_cotton) / max(1, np.sum(is_cotton))
        nc_far = np.sum(pred_cotton & is_nc) / max(1, np.sum(is_nc))
        nl_far = np.sum(pred_cotton & is_nl) / max(1, np.sum(is_nl))
        penalty = max(0.0, nc_far - 0.04) * 6.0 + max(0.0, nl_far - 0.04) * 6.0
        score = c_rec - penalty - 0.5 * (nc_far + nl_far)
        if score > best_score:
            best_score = score
            best_T = float(T)
    return round(best_T, 3)


def main():
    onnx_path = os.path.join(MODELS_DIR, "gate_binary_robust.onnx")
    espdl_path = os.path.join(MODELS_DIR, "gate_binary_robust_int8.espdl")

    if not os.path.exists(onnx_path):
        print(f"Error: {onnx_path} does not exist. Run step2b first.")
        return

    print("Loading quantized INT8 executor...")
    executor = get_quantized_executor(onnx_path, espdl_path)

    # 1. Validation
    with open(os.path.join(MANIFEST_DIR, "val_manifest.csv"), "r", encoding="utf-8") as f:
        val_rows = list(csv.DictReader(f))
    _, val_probs, _ = run_inference(executor, val_rows, desc="Validation")
    tuned_T = select_threshold_on_val(val_rows, val_probs)
    print(f"Tuned T_cotton on validation set: {tuned_T:.3f}")

    # 2. Independent Test Set
    with open(os.path.join(MANIFEST_DIR, "test_manifest.csv"), "r", encoding="utf-8") as f:
        test_rows = list(csv.DictReader(f))
    _, test_probs, t_test = run_inference(executor, test_rows, desc="Independent Test")
    p_test_cotton = test_probs[:, 0]
    pred_cotton = (p_test_cotton >= tuned_T)

    test_cotton = [r for i, r in enumerate(test_rows) if r["binary_label"] == "Cotton_Leaf"]
    test_nc = [r for i, r in enumerate(test_rows) if r["three_class_label"] == "Non_Cotton_Leaf"]
    test_nl = [r for i, r in enumerate(test_rows) if r["three_class_label"] == "Non_Leaf_Object"]

    cotton_hits = sum(1 for i, r in enumerate(test_rows) if r["binary_label"] == "Cotton_Leaf" and pred_cotton[i])
    nc_hits = sum(1 for i, r in enumerate(test_rows) if r["three_class_label"] == "Non_Cotton_Leaf" and pred_cotton[i])
    nl_hits = sum(1 for i, r in enumerate(test_rows) if r["three_class_label"] == "Non_Leaf_Object" and pred_cotton[i])

    cotton_recall = cotton_hits / max(1, len(test_cotton))
    nc_far = nc_hits / max(1, len(test_nc))
    nl_far = nl_hits / max(1, len(test_nl))
    total_pos_preds = cotton_hits + nc_hits + nl_hits
    precision = cotton_hits / max(1, total_pos_preds)

    # 3. External Cotton (SAR_CLD_2024)
    with open(os.path.join(MANIFEST_DIR, "external_cotton_manifest.csv"), "r", encoding="utf-8") as f:
        ext_rows = list(csv.DictReader(f))
    _, ext_probs, _ = run_inference(executor, ext_rows, desc="External Cotton")
    p_ext_cotton = ext_probs[:, 0]
    pred_ext = (p_ext_cotton >= tuned_T)
    ext_hits = sum(1 for i in range(len(ext_rows)) if pred_ext[i])
    ext_recall = ext_hits / max(1, len(ext_rows))

    ext_bb = [r for i, r in enumerate(ext_rows) if r["sub_category"] == "bacterial_blight"]
    ext_bb_hits = sum(1 for i, r in enumerate(ext_rows) if r["sub_category"] == "bacterial_blight" and pred_ext[i])
    ext_hl = [r for i, r in enumerate(ext_rows) if r["sub_category"] == "healthy_leaf"]
    ext_hl_hits = sum(1 for i, r in enumerate(ext_rows) if r["sub_category"] == "healthy_leaf" and pred_ext[i])

    # Wilson intervals
    c_ci = wilson_score_interval(cotton_hits, len(test_cotton))
    nc_ci = wilson_score_interval(nc_hits, len(test_nc))
    nl_ci = wilson_score_interval(nl_hits, len(test_nl))
    ext_ci = wilson_score_interval(ext_hits, len(ext_rows))

    # SHA256 of espdl
    h = hashlib.sha256()
    with open(espdl_path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    espdl_hash = h.hexdigest()
    espdl_size = os.path.getsize(espdl_path)

    res = {
        "model": "mobilenet_v2_domain_robust_binary_int8",
        "espdl_path": espdl_path,
        "espdl_size": espdl_size,
        "espdl_sha256": espdl_hash,
        "tuned_T": tuned_T,
        "independent_test": {
            "total": len(test_rows),
            "cotton_recall": round(cotton_recall * 100, 2),
            "cotton_ci": c_ci,
            "cotton_hits": f"{cotton_hits}/{len(test_cotton)}",
            "non_cotton_far": round(nc_far * 100, 2),
            "non_cotton_ci": nc_ci,
            "non_cotton_hits": f"{nc_hits}/{len(test_nc)}",
            "non_leaf_far": round(nl_far * 100, 2),
            "non_leaf_ci": nl_ci,
            "non_leaf_hits": f"{nl_hits}/{len(test_nl)}",
            "precision": round(precision * 100, 2)
        },
        "external_cotton": {
            "total": len(ext_rows),
            "recall": round(ext_recall * 100, 2),
            "recall_ci": ext_ci,
            "hits": f"{ext_hits}/{len(ext_rows)}",
            "bacterial_blight_recall": round(ext_bb_hits / len(ext_bb) * 100, 2),
            "bacterial_blight_hits": f"{ext_bb_hits}/{len(ext_bb)}",
            "healthy_leaf_recall": round(ext_hl_hits / len(ext_hl) * 100, 2),
            "healthy_leaf_hits": f"{ext_hl_hits}/{len(ext_hl)}"
        }
    }

    out_json = os.path.join(OUT_DIR, "evaluation_robust_int8.json")
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(res, f, indent=2)

    print("\n============================================================")
    print("STEP 3B EVALUATION RESULTS: DOMAIN-ROBUST INT8 GATE")
    print("============================================================")
    print(f"Model: {espdl_path} ({espdl_size} bytes, SHA-256: {espdl_hash})")
    print(f"Tuned Threshold T_cotton: {tuned_T:.3f}")
    print(f"\n--- INDEPENDENT TEST SET (N={len(test_rows)}) ---")
    print(f"Cotton Recall     : {cotton_recall*100:.2f}% ({cotton_hits}/{len(test_cotton)}) [95% CI: {c_ci[0]}%, {c_ci[1]}%]")
    print(f"Non-Cotton FAR    : {nc_far*100:.2f}% ({nc_hits}/{len(test_nc)}) [95% CI: {nc_ci[0]}%, {nc_ci[1]}%]")
    print(f"Non-Leaf FAR      : {nl_far*100:.2f}% ({nl_hits}/{len(test_nl)}) [95% CI: {nl_ci[0]}%, {nl_ci[1]}%]")
    print(f"Cotton Precision  : {precision*100:.2f}%")
    print(f"\n--- EXTERNAL COTTON HELD-OUT (SAR_CLD_2024, N={len(ext_rows)}) ---")
    print(f"Overall Recall    : {ext_recall*100:.2f}% ({ext_hits}/{len(ext_rows)}) [95% CI: {ext_ci[0]}%, {ext_ci[1]}%]")
    print(f"Bacterial Blight  : {ext_bb_hits/len(ext_bb)*100:.2f}% ({ext_bb_hits}/{len(ext_bb)})")
    print(f"Healthy Leaf      : {ext_hl_hits/len(ext_hl)*100:.2f}% ({ext_hl_hits}/{len(ext_hl)})")
    print(f"Saved results to {out_json}")

if __name__ == "__main__":
    main()
