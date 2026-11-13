"""
Task 109 - Step 2B: Domain-Robust Cotton Gate Training & INT8 Quantization
Improves external field domain generalization (SAR_CLD_2024 target >= 95% recall)
via outdoor lighting / color jitter, rotation, multi-scale crop, and blur randomization.
"""

import os
import csv
import json
import time
import random
import hashlib
import numpy as np
from PIL import Image

import torch
import torch.nn as nn
from torch.utils.data import Dataset, DataLoader
from torchvision import models, transforms

from esp_ppq.api import espdl_quantize_onnx
from esp_ppq import QuantizationSettingFactory
from esp_ppq.executor import TorchExecutor

BASE_DIR = r"d:\Student Projects\Plant_Disease_Identifier -loacal"
OUT_DIR = os.path.join(BASE_DIR, "model_training", "task109_cotton_gate")
MANIFEST_DIR = os.path.join(OUT_DIR, "manifests")
MODELS_DIR = os.path.join(OUT_DIR, "models")
os.makedirs(MODELS_DIR, exist_ok=True)

MEAN = [0.485, 0.456, 0.406]
STD  = [0.229, 0.224, 0.225]
SEED = 42

class GateDataset(Dataset):
    def __init__(self, manifest_csv, transform=None):
        self.samples = []
        self.transform = transform
        with open(manifest_csv, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                p = row["path"]
                lbl = 0 if row["binary_label"] == "Cotton_Leaf" else 1
                self.samples.append((p, lbl))

    def __len__(self):
        return len(self.samples)

    def __getitem__(self, idx):
        path, label = self.samples[idx]
        with Image.open(path) as img:
            img = img.convert("RGB")
            if self.transform:
                img = self.transform(img)
            return img, label


def get_robust_transforms():
    train_tf = transforms.Compose([
        transforms.RandomResizedCrop(224, scale=(0.40, 1.0), ratio=(0.80, 1.25), interpolation=transforms.InterpolationMode.BILINEAR),
        transforms.RandomHorizontalFlip(p=0.5),
        transforms.RandomVerticalFlip(p=0.5),
        transforms.RandomRotation(degrees=35, interpolation=transforms.InterpolationMode.BILINEAR),
        transforms.ColorJitter(brightness=0.40, contrast=0.35, saturation=0.35, hue=0.08),
        transforms.RandomApply([transforms.GaussianBlur(kernel_size=3, sigma=(0.2, 1.5))], p=0.25),
        transforms.ToTensor(),
        transforms.Normalize(MEAN, STD),
    ])
    eval_tf = transforms.Compose([
        transforms.Resize((224, 224), interpolation=transforms.InterpolationMode.BILINEAR),
        transforms.ToTensor(),
        transforms.Normalize(MEAN, STD),
    ])
    return train_tf, eval_tf


def train_robust_gate(epochs=6, batch_size=32, lr=3.5e-4):
    print("\n============================================================")
    print(f"TRAINING DOMAIN-ROBUST BINARY GATE (MobileNetV2, {epochs} epochs)")
    print("============================================================")

    train_tf, eval_tf = get_robust_transforms()
    train_ds = GateDataset(os.path.join(MANIFEST_DIR, "train_manifest.csv"), transform=train_tf)
    val_ds = GateDataset(os.path.join(MANIFEST_DIR, "val_manifest.csv"), transform=eval_tf)

    counts = [0, 0]
    for _, lbl in train_ds.samples:
        counts[lbl] += 1
    total = sum(counts)
    weights = torch.tensor([total / (2.0 * c) for c in counts], dtype=torch.float32)
    print(f"Train class counts: {counts}, class weights: {[round(w, 3) for w in weights.tolist()]}")

    train_loader = DataLoader(train_ds, batch_size=batch_size, shuffle=True, num_workers=0)
    val_loader = DataLoader(val_ds, batch_size=batch_size, shuffle=False, num_workers=0)

    model = models.mobilenet_v2(weights=models.MobileNet_V2_Weights.IMAGENET1K_V1)
    in_feats = model.classifier[1].in_features
    model.classifier[1] = nn.Linear(in_feats, 2)

    criterion = nn.CrossEntropyLoss(weight=weights)
    optimizer = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=epochs)

    best_score = -1.0
    best_pt = os.path.join(MODELS_DIR, "gate_binary_robust_best.pt")

    for ep in range(1, epochs + 1):
        t0 = time.time()
        model.train()
        running_loss = 0.0
        for x, y in train_loader:
            optimizer.zero_grad()
            out = model(x)
            loss = criterion(out, y)
            loss.backward()
            optimizer.step()
            running_loss += loss.item() * x.size(0)

        scheduler.step()
        train_loss = running_loss / len(train_ds)

        # Validation
        model.eval()
        val_tp = val_fn = val_tn = val_fp = 0
        with torch.no_grad():
            for x, y in val_loader:
                out = model(x)
                pred = torch.argmax(out, dim=1)
                for p, t in zip(pred.tolist(), y.tolist()):
                    if t == 0:
                        if p == 0: val_tp += 1
                        else: val_fn += 1
                    else:
                        if p == 1: val_tn += 1
                        else: val_fp += 1

        cotton_recall = val_tp / max(1, val_tp + val_fn)
        neg_far = val_fp / max(1, val_fp + val_tn)
        dt = time.time() - t0
        score = cotton_recall - 2.0 * neg_far
        print(f"Epoch {ep:02d}/{epochs:02d} [{dt:.1f}s] - Loss: {train_loss:.4f} | val CottonRecall: {cotton_recall*100:.2f}% | val NegFAR: {neg_far*100:.2f}% | Score: {score:.4f}")

        if score > best_score:
            best_score = score
            torch.save(model.state_dict(), best_pt)
            print(f"  -> Saved new best checkpoint: {best_pt}")

    print(f"\nTraining completed. Best score: {best_score:.4f}")
    return best_pt


def export_and_quantize(best_pt):
    print("\n============================================================")
    print("EXPORTING ONNX & INT8 ESP-DL QUANTIZATION")
    print("============================================================")

    model = models.mobilenet_v2(weights=None)
    in_feats = model.classifier[1].in_features
    model.classifier[1] = nn.Linear(in_feats, 2)
    model.load_state_dict(torch.load(best_pt, map_location="cpu"))
    model.eval()

    onnx_path = os.path.join(MODELS_DIR, "gate_binary_robust.onnx")
    dummy = torch.randn(1, 3, 224, 224)
    torch.onnx.export(
        model, dummy, onnx_path,
        export_params=True,
        opset_version=13,
        do_constant_folding=True,
        input_names=["input"],
        output_names=["output"],
        dynamo=False,
    )
    print(f"Exported ONNX: {onnx_path} ({os.path.getsize(onnx_path)} bytes)")

    # Prepare calibration tensors (128 balanced images from train)
    _, eval_tf = get_robust_transforms()
    train_manifest = os.path.join(MANIFEST_DIR, "train_manifest.csv")
    calib_ds = GateDataset(train_manifest, transform=eval_tf)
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

    espdl_path = os.path.join(MODELS_DIR, "gate_binary_robust_int8.espdl")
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
    print(f"Quantization complete. Model exported to {espdl_path}")
    return graph, onnx_path, espdl_path


if __name__ == "__main__":
    t_start = time.time()
    best_pt = train_robust_gate(epochs=6, batch_size=32, lr=3.5e-4)
    graph, onnx_path, espdl_path = export_and_quantize(best_pt)
    print(f"\nALL ROBUST GATE TRAINING & QUANTIZATION COMPLETED in {time.time() - t_start:.1f}s!")
