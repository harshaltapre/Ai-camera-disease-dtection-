"""
Task 109 - Step 2: Train & INT8-Quantize Binary vs Three-Class Cotton Gate Candidates
- Candidate A (Binary): Cotton_Leaf vs Everything_Else
- Candidate B (3-Class): Cotton_Leaf vs Non_Cotton_Leaf vs Non_Leaf_Object
- Uses ONLY train_manifest.csv for training & INT8 calibration, and val_manifest.csv for checkpoint selection.
- Leaves independent_test and external_cotton_heldout 100% untouched.
"""

import os
import csv
import time
import json
import random
import numpy as np
from PIL import Image

import torch
import torch.nn as nn
from torch.utils.data import Dataset, DataLoader
from torchvision import transforms, models

import onnx
from esp_ppq.api import espdl_quantize_onnx
from esp_ppq import QuantizationSettingFactory
from esp_ppq.executor import TorchExecutor

BASE_DIR = r"d:\Student Projects\Plant_Disease_Identifier -loacal"
WORK_DIR = os.path.join(BASE_DIR, "model_training", "task109_cotton_gate")
MANIFEST_DIR = os.path.join(WORK_DIR, "manifests")
MODELS_DIR = os.path.join(WORK_DIR, "models")
os.makedirs(MODELS_DIR, exist_ok=True)

SEED = 109
random.seed(SEED)
np.random.seed(SEED)
torch.manual_seed(SEED)

MEAN = [0.485, 0.456, 0.406]
STD = [0.229, 0.224, 0.225]

class GateDataset(Dataset):
    def __init__(self, manifest_csv, mode="binary", transform=None):
        self.samples = []
        self.mode = mode
        self.transform = transform
        with open(manifest_csv, "r", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                if mode == "binary":
                    lbl = 0 if row["binary_label"] == "Cotton_Leaf" else 1
                else:
                    if row["three_class_label"] == "Cotton_Leaf":
                        lbl = 0
                    elif row["three_class_label"] == "Non_Cotton_Leaf":
                        lbl = 1
                    else:
                        lbl = 2
                self.samples.append((row["path"], lbl))

    def __len__(self):
        return len(self.samples)

    def __getitem__(self, idx):
        p, lbl = self.samples[idx]
        with Image.open(p) as img:
            img = img.convert("RGB")
            if self.transform:
                img = self.transform(img)
        return img, lbl


def get_transforms():
    train_tf = transforms.Compose([
        transforms.RandomResizedCrop(224, scale=(0.55, 1.0), ratio=(0.85, 1.15), interpolation=transforms.InterpolationMode.BILINEAR),
        transforms.RandomHorizontalFlip(),
        transforms.RandomVerticalFlip(),
        transforms.ColorJitter(brightness=0.15, contrast=0.15, saturation=0.10, hue=0.04),
        transforms.ToTensor(),
        transforms.Normalize(MEAN, STD),
    ])
    eval_tf = transforms.Compose([
        transforms.Resize((224, 224), interpolation=transforms.InterpolationMode.BILINEAR),
        transforms.ToTensor(),
        transforms.Normalize(MEAN, STD),
    ])
    return train_tf, eval_tf


def train_candidate(mode, epochs=6, batch_size=32, lr=4e-4):
    num_classes = 2 if mode == "binary" else 3
    print(f"\n============================================================")
    print(f"TRAINING CANDIDATE: {mode.upper()} ({num_classes} classes)")
    print(f"============================================================")

    train_tf, eval_tf = get_transforms()
    train_ds = GateDataset(os.path.join(MANIFEST_DIR, "train_manifest.csv"), mode=mode, transform=train_tf)
    val_ds = GateDataset(os.path.join(MANIFEST_DIR, "val_manifest.csv"), mode=mode, transform=eval_tf)

    # Compute inverse-frequency class weights
    counts = [0] * num_classes
    for _, lbl in train_ds.samples:
        counts[lbl] += 1
    total = sum(counts)
    weights = torch.tensor([total / (num_classes * c) for c in counts], dtype=torch.float32)
    print(f"Train class counts: {counts}, weights: {[round(w, 3) for w in weights.tolist()]}")

    train_loader = DataLoader(train_ds, batch_size=batch_size, shuffle=True, num_workers=0)
    val_loader = DataLoader(val_ds, batch_size=batch_size, shuffle=False, num_workers=0)

    model = models.mobilenet_v2(weights=models.MobileNet_V2_Weights.IMAGENET1K_V1)
    in_feats = model.classifier[1].in_features
    model.classifier[1] = nn.Linear(in_feats, num_classes)

    criterion = nn.CrossEntropyLoss(weight=weights)
    optimizer = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=epochs)

    best_score = -1.0
    best_pt = os.path.join(MODELS_DIR, f"gate_{mode}_best.pt")

    for ep in range(1, epochs + 1):
        t0 = time.time()
        model.train()
        tr_loss = 0.0
        for x, y in train_loader:
            optimizer.zero_grad()
            out = model(x)
            loss = criterion(out, y)
            loss.backward()
            optimizer.step()
            tr_loss += loss.item() * x.size(0)
        scheduler.step()
        tr_loss /= len(train_ds)

        # Evaluate on threshold_val
        model.eval()
        cotton_tp, cotton_fn = 0, 0
        neg_fp, neg_tn = 0, 0
        with torch.no_grad():
            for x, y in val_loader:
                preds = model(x).argmax(dim=1)
                for p, t in zip(preds.tolist(), y.tolist()):
                    if t == 0:
                        if p == 0: cotton_tp += 1
                        else: cotton_fn += 1
                    else:
                        if p == 0: neg_fp += 1
                        else: neg_tn += 1

        c_rec = cotton_tp / max(1, cotton_tp + cotton_fn)
        neg_far = neg_fp / max(1, neg_fp + neg_tn)
        score = c_rec - 1.5 * neg_far
        dt = time.time() - t0
        print(f"  Epoch {ep}/{epochs} ({dt:.1f}s) | loss={tr_loss:.4f} | val CottonRecall={c_rec*100:.2f}% | val NegFAR={neg_far*100:.2f}%")

        if score > best_score:
            best_score = score
            torch.save(model.state_dict(), best_pt)

    # Export best to ONNX
    model.load_state_dict(torch.load(best_pt, map_location="cpu"))
    model.eval()
    onnx_path = os.path.join(MODELS_DIR, f"gate_{mode}.onnx")
    dummy = torch.randn(1, 3, 224, 224)
    torch.onnx.export(
        model, dummy, onnx_path,
        opset_version=13,
        input_names=["input"],
        output_names=["output"],
        do_constant_folding=True,
        dynamo=False,
    )
    print(f"Exported FP32 ONNX: {onnx_path} ({os.path.getsize(onnx_path):,} bytes)")

    # Quantize to INT8 .espdl using ONLY train_manifest calibration samples
    calib_ds = GateDataset(os.path.join(MANIFEST_DIR, "train_manifest.csv"), mode=mode, transform=eval_tf)
    calib_indices = list(range(len(calib_ds)))
    random.Random(SEED).shuffle(calib_indices)
    calib_indices = calib_indices[:128]
    calib_tensors = [calib_ds[i][0].unsqueeze(0) for i in calib_indices]

    quant_setting = QuantizationSettingFactory.espdl_setting()
    quant_setting.quantize_activation_setting.calib_algorithm = "kl"
    quant_setting.equalization = True
    quant_setting.equalization_setting.iterations = 4
    quant_setting.equalization_setting.value_threshold = 0.1
    quant_setting.equalization_setting.opt_level = 2
    quant_setting.equalization_setting.interested_layers = None

    espdl_path = os.path.join(MODELS_DIR, f"gate_{mode}_int8.espdl")
    print(f"Quantizing {mode} to INT8 ESP-DL ({espdl_path}) with 128 train calibration samples...")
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
        skip_export=False,
        export_test_values=False,
    )
    print(f"Exported INT8 ESP-DL: {espdl_path} ({os.path.getsize(espdl_path):,} bytes)")
    return onnx_path, espdl_path


if __name__ == "__main__":
    train_candidate("binary", epochs=4)
    train_candidate("three_class", epochs=4)
