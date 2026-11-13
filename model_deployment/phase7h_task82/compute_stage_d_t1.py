import sys
from pathlib import Path
import numpy as np
import torch
import json

ROOT = Path(r"d:\Student Projects\Plant_Disease_Identifier -loacal")
sys.path.insert(0, str(ROOT / "model_deployment" / "phase7b_task3"))
import common as c

sys.path.insert(0, str(ROOT / "model_deployment" / "phase7h_task82"))
import task82_lib as L
import sweep
from esp_ppq.executor import TorchExecutor

# 1. Load T1 model graph
g_t1, _ = L.quantize(dict(sweep.CONFIGS["T1_tqt_eq508"]), ROOT / "model_deployment" / "phase7h_task82" / "eval_tmp")
ex_t1 = TorchExecutor(graph=g_t1, device="cpu")

# Five Stage D test images exactly as configured in firmware
test_samples = [
    {"label": 0, "name": "Alternaria_Leaf",   "fn": "val_00031.jpg"},
    {"label": 1, "name": "Bacterial_Blight",  "fn": "val_01307.jpg"},
    {"label": 2, "name": "Fusarium_Wilt",     "fn": "val_00897.jpg"},
    {"label": 3, "name": "Healthy_Leaf",      "fn": "val_00794.jpg"},
    {"label": 4, "name": "Verticillium_Wilt", "fn": "val_00179.jpg"},
]

manifest = c.manifest_samples("val")
fn_to_sample = {s["filename"]: s for s in manifest}

print("=== CANDIDATE T1 PREDICTIONS ON STAGE D VALIDATION SAMPLES ===")
results = []
for item in test_samples:
    s = fn_to_sample[item["fn"]]
    img_tensor = c.load_image(s)
    # Output scale = 0.25 (exponent -2)
    raw_float = ex_t1.forward(img_tensor, output_names=["output"])[0].numpy().ravel()
    # INT8 = round(raw_float / 0.25)
    int8_logits = np.clip(np.rint(raw_float / 0.25), -128, 127).astype(np.int8)
    pred_idx = int(np.argmax(raw_float))
    pred_name = c.CLASS_NAMES[pred_idx]
    match = (pred_idx == item["label"])
    
    print(f"Sample: {item['fn']} ({item['name']}) -> Predicted: {pred_name} [{ 'PASS' if match else 'FAIL' }]")
    print(f"  Raw INT8 logits (exp=-2): {[int(x) for x in int8_logits]}")
    print(f"  Dequantized logits: {[round(float(x), 4) for x in raw_float]}")
    results.append({
        "filename": item["fn"],
        "true_label": item["label"],
        "true_class": item["name"],
        "pred_label": pred_idx,
        "pred_class": pred_name,
        "pass": match,
        "raw_int8": [int(x) for x in int8_logits],
        "dequant_logits": [round(float(x), 4) for x in raw_float],
    })

out_json = ROOT / "model_deployment" / "phase7h_task82" / "artifacts" / "stage_d_t1_pc_reference.json"
with open(out_json, "w") as f:
    json.dump(results, f, indent=2)
print("Saved Stage D PC reference to", out_json)
