import sys
import json
import math
from pathlib import Path
import numpy as np
import torch
from PIL import Image, ImageFilter

ROOT = Path(r"d:\Student Projects\Plant_Disease_Identifier -loacal")
sys.path.insert(0, str(ROOT / "model_deployment" / "phase7b_task3"))
import common as c

from esp_ppq.executor import TorchExecutor

# 1. Load FP32 PyTorch Model
pytorch_model, pt_info = c.load_pytorch_model()
pytorch_model.eval()

# 2. Load E01 model graph
import pickle
e01_pkl = ROOT / "model_deployment" / "phase7b_task3" / "experiments" / "E01_kl_eq_tqt_100" / "graph.pkl"
g_e01 = c.restore_graph_links(pickle.load(open(e01_pkl, "rb")))
ex_e01 = TorchExecutor(graph=g_e01, device="cpu")

# 3. Load T1_tqt_eq508 model graph
t1_json_path = ROOT / "model_deployment" / "phase7h_task82" / "sweep" / "T1_tqt_eq508.json"
t1_data = json.load(open(t1_json_path, "r"))

# We also build an executor for T1 directly to run perturbation tests
sys.path.insert(0, str(ROOT / "model_deployment" / "phase7h_task82"))
import task82_lib as L
import sweep
g_t1, _ = L.quantize(dict(sweep.CONFIGS["T1_tqt_eq508"]), ROOT / "model_deployment" / "phase7h_task82" / "eval_tmp")
ex_t1 = TorchExecutor(graph=g_t1, device="cpu")

val_samples = c.manifest_samples("val")
healthy_samples = [s for s in val_samples if s["label"] == 3]

def perturb_image(img_path, blur=True, awb=True):
    img = Image.open(img_path).convert("RGB")
    if blur:
        img = img.filter(ImageFilter.GaussianBlur(radius=1.0))
    arr = np.array(img, dtype=np.float32)
    if awb:
        # warm indoor AWB perturbation: R*1.08, G*1.02, B*0.88
        arr[:, :, 0] = np.clip(arr[:, :, 0] * 1.08, 0, 255)
        arr[:, :, 1] = np.clip(arr[:, :, 1] * 1.02, 0, 255)
        arr[:, :, 2] = np.clip(arr[:, :, 2] * 0.88, 0, 255)
    img_perturbed = Image.fromarray(arr.astype(np.uint8))
    tensor = c.TRANSFORM(img_perturbed).unsqueeze(0)
    return tensor

# Run perturbation test on Healthy_Leaf (50 images)
results_pert = {"fp32": 0, "e01": 0, "t1": 0}
for s in healthy_samples:
    x_pert = perturb_image(s["path"], blur=True, awb=True)
    with torch.no_grad():
        out_fp32 = pytorch_model(x_pert)[0].numpy()
        pred_fp32 = int(np.argmax(out_fp32))
        if pred_fp32 == 3: results_pert["fp32"] += 1
        
        out_e01 = ex_e01.forward(x_pert, output_names=["output"])[0].numpy().ravel()
        pred_e01 = int(np.argmax(out_e01))
        if pred_e01 == 3: results_pert["e01"] += 1
        
        out_t1 = ex_t1.forward(x_pert, output_names=["output"])[0].numpy().ravel()
        pred_t1 = int(np.argmax(out_t1))
        if pred_t1 == 3: results_pert["t1"] += 1

print("Healthy_Leaf Perturbation Results (out of 50):", results_pert)

# Export T1 candidate espdl for binary verification
export_dir = ROOT / "model_deployment" / "phase7h_task82" / "artifacts"
export_dir.mkdir(parents=True, exist_ok=True)
t1_espdl_path = export_dir / "candidate_tqt_t1.espdl"
L.export(g_t1, t1_espdl_path)
t1_sha256 = c.sha256(t1_espdl_path)
t1_size = t1_espdl_path.stat().st_size
print(f"Exported T1 ESP-DL model: {t1_espdl_path} ({t1_size} bytes, sha256={t1_sha256})")

audit_t1 = L.audit(g_t1)
with open(export_dir / "t1_audit_full.json", "w") as f:
    json.dump(audit_t1, f, indent=2)

metrics_t1, _ = c.evaluate_graph(g_t1, "val", c.pytorch_reference("val"))
with open(export_dir / "t1_metrics.json", "w") as f:
    json.dump(metrics_t1, f, indent=2)

print("T1 Evaluation Complete.")
