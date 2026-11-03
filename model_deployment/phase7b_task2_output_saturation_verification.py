"""
Phase 7B Task 2: Output Saturation Verification
==============================================

Compare PyTorch and ESP-DL (PPQ) outputs on identical inputs to verify:
- Output clipping percentage
- Prediction agreement
- Whether saturation occurs in quantization or only on hardware

Uses PPQ TorchExecutor to simulate ESP-DL behavior on PC.
"""

import torch
import torch.nn as nn
import torchvision.models as models
import torchvision.transforms as transforms
from torch.utils.data import DataLoader, Dataset
from PIL import Image
import numpy as np
import json
from pathlib import Path
import sys
import csv
import onnx
from esp_ppq.api import quantize_onnx_model
from esp_ppq import TargetPlatform, QuantizationSettingFactory
from esp_ppq.executor import TorchExecutor

# =============================================================================
# Configuration
# =============================================================================
CHECKPOINT_PATH = "mobilenet_v3_small_best.pt"
ONNX_PATH = "mobilenet_v3_small.onnx"
CLASS_MAPPING_PATH = "class_mapping.json"
DATASET_ROOT = "datasets/processed"
SPLIT_MANIFEST = "datasets/metadata/split_manifest.csv"
OUTPUT_REPORT = "model_deployment/phase7b_output_saturation_verification.json"

NUM_CLASSES = 5
INPUT_SIZE = 224
MEAN = [0.485, 0.456, 0.406]
STD = [0.229, 0.224, 0.225]

print("=" * 70)
print("PHASE 7B TASK 2: OUTPUT SATURATION VERIFICATION")
print("=" * 70)

# =============================================================================
# Step 1: Load PyTorch Model
# =============================================================================
print("\n[1] Loading PyTorch model...")

checkpoint = torch.load(CHECKPOINT_PATH, map_location='cpu')
model = models.mobilenet_v3_small(weights=None)
model.classifier = nn.Sequential(
    nn.Linear(576, 1024),
    nn.Hardswish(),
    nn.Dropout(p=0.2),
    nn.Linear(1024, NUM_CLASSES)
)
model.load_state_dict(checkpoint['model_state_dict'], strict=True)
model.eval()

with open(CLASS_MAPPING_PATH, 'r') as f:
    class_mapping = json.load(f)
class_names = [class_mapping[str(i)] for i in range(NUM_CLASSES)]

print(f"  [OK] PyTorch model loaded")

# =============================================================================
# Step 2: Load/Quantize ONNX with PPQ (simulating ESP-DL)
# =============================================================================
print("\n[2] Quantizing ONNX with PPQ (simulating ESP-DL)...")

if not Path(ONNX_PATH).exists():
    print(f"  [ERROR] ONNX model not found: {ONNX_PATH}")
    sys.exit(1)

onnx_model = onnx.load(ONNX_PATH)
onnx.checker.check_model(onnx_model)

# Create calibration dataset (use train split, NOT test)
class CalibrationDataset(Dataset):
    def __init__(self, split_name, data_root, transform=None, max_samples=300):
        self.data_root = Path(data_root)
        self.transform = transform
        self.samples = []

        with open(SPLIT_MANIFEST, 'r') as f:
            reader = csv.DictReader(f)
            for row in reader:
                if row['split'] != split_name:
                    continue
                if len(self.samples) >= max_samples:
                    break
                class_name = row['class_name']
                filename = row['filename']
                img_path = self.data_root / split_name / class_name / filename
                if img_path.exists():
                    self.samples.append(img_path)

    def __len__(self):
        return len(self.samples)

    def __getitem__(self, idx):
        img = Image.open(self.samples[idx]).convert('RGB')
        if self.transform:
            img = self.transform(img)
        return img

transform = transforms.Compose([
    transforms.Resize((INPUT_SIZE, INPUT_SIZE)),
    transforms.ToTensor(),
    transforms.Normalize(mean=MEAN, std=STD)
])

# Use TRAIN split for calibration (strict: do not use test set)
calib_dataset = CalibrationDataset('train', DATASET_ROOT, transform=transform, max_samples=300)
calib_loader = DataLoader(calib_dataset, batch_size=1, shuffle=False)

print(f"  Calibration dataset: {len(calib_dataset)} images from TRAIN split")

# Quantize with KL calibration (matching current deployed model)
setting = QuantizationSettingFactory.espdl_setting()
setting.quantize_activation_setting.calib_algorithm = 'kl'

ppq_graph = quantize_onnx_model(
    onnx_import_file=ONNX_PATH,
    calib_dataloader=calib_loader,
    calib_steps=len(calib_dataset),
    input_shape=[1, 3, INPUT_SIZE, INPUT_SIZE],
    platform=TargetPlatform.ESPDL_S3_INT8,
    setting=setting,
    device='cpu'
)

print(f"  [OK] PPQ quantization completed")
print(f"  Operations: {len(ppq_graph.operations)}")

# Extract output quantization parameters
# In PPQ, we need to find the output variable
output_var = None
for var_name, var in ppq_graph.variables.items():
    if 'output' in var_name.lower():
        output_var = var
        print(f"  Output variable: {var_name}")
        if hasattr(var, 'quantization_config'):
            qc = var.quantization_config
            print(f"  Output scale: {qc.scale}")
            print(f"  Output zero point: {qc.zero_point}")
        break

# =============================================================================
# Step 3: Load Test Dataset
# =============================================================================
print("\n[3] Loading test dataset...")

class TestDataset(Dataset):
    def __init__(self, split_name, data_root, transform=None):
        self.data_root = Path(data_root)
        self.transform = transform
        self.samples = []
        self.labels = []

        with open(SPLIT_MANIFEST, 'r') as f:
            reader = csv.DictReader(f)
            for row in reader:
                if row['split'] != split_name:
                    continue
                class_name = row['class_name']
                label = int(row['label'])
                filename = row['filename']
                img_path = self.data_root / split_name / class_name / filename
                if img_path.exists():
                    self.samples.append(img_path)
                    self.labels.append(label)

    def __len__(self):
        return len(self.samples)

    def __getitem__(self, idx):
        img = Image.open(self.samples[idx]).convert('RGB')
        if self.transform:
            img = self.transform(img)
        return img, self.labels[idx]

test_dataset = TestDataset('test', DATASET_ROOT, transform=transform)
test_loader = DataLoader(test_dataset, batch_size=1, shuffle=False)

print(f"  [OK] Loaded {len(test_dataset)} test images")

# =============================================================================
# Step 4: Run Comparison
# =============================================================================
print("\n[4] Running PyTorch vs ESP-DL comparison...")

executor = TorchExecutor(graph=ppq_graph, device='cpu')

pytorch_logits = []
espdl_logits_int8 = []
espdl_logits_float = []
labels = []
pytorch_preds = []
espdl_preds = []

with torch.no_grad():
    for img, label in test_loader:
        # PyTorch inference
        pt_output = model(img)
        pt_logit = pt_output[0].cpu().numpy()
        pt_pred = int(np.argmax(pt_logit))

        # ESP-DL (PPQ) inference
        espdl_output = executor.forward(img, output_names=['output'])
        espdl_int8 = espdl_output[0].cpu().numpy()  # INT8 quantized
        espdl_pred = int(np.argmax(espdl_int8))

        # Dequantize ESP-DL output (if scale/zero_point available)
        if output_var and hasattr(output_var, 'quantization_config'):
            scale = output_var.quantization_config.scale
            zero_point = output_var.quantization_config.zero_point
            espdl_float = (espdl_int8.astype(np.float32) - zero_point) * scale
        else:
            espdl_float = espdl_int8.astype(np.float32)

        pytorch_logits.append(pt_logit)
        espdl_logits_int8.append(espdl_int8)
        espdl_logits_float.append(espdl_float)
        labels.append(label)
        pytorch_preds.append(pt_pred)
        espdl_preds.append(espdl_pred)

        if (len(pytorch_logits) % 50) == 0:
            print(f"  Processed {len(pytorch_logits)}/{len(test_dataset)}")

pytorch_logits = np.array(pytorch_logits)
espdl_logits_int8 = np.array(espdl_logits_int8)
espdl_logits_float = np.array(espdl_logits_float)
labels = np.array(labels)
pytorch_preds = np.array(pytorch_preds)
espdl_preds = np.array(espdl_preds)

print(f"  [OK] Comparison completed")

# =============================================================================
# Step 5: Analyze Output Saturation
# =============================================================================
print("\n[5] Analyzing output saturation...")

# PyTorch range
pt_min = float(np.min(pytorch_logits))
pt_max = float(np.max(pytorch_logits))
print(f"  PyTorch range: [{pt_min:.3f}, {pt_max:.3f}]")

# ESP-DL INT8 range
espdl_int8_min = int(np.min(espdl_logits_int8))
espdl_int8_max = int(np.max(espdl_logits_int8))
print(f"  ESP-DL INT8 range: [{espdl_int8_min}, {espdl_int8_max}]")

# Clipping statistics
clipped_neg128 = np.sum(espdl_logits_int8 == -128)
clipped_pos127 = np.sum(espdl_logits_int8 == 127)
total_values = espdl_logits_int8.size
clipped_pct = 100 * (clipped_neg128 + clipped_pos127) / total_values

print(f"  Clipped to -128: {clipped_neg128} / {total_values} ({100 * clipped_neg128 / total_values:.2f}%)")
print(f"  Clipped to 127: {clipped_pos127} / {total_values} ({100 * clipped_pos127 / total_values:.2f}%)")
print(f"  Total clipped: {clipped_neg128 + clipped_pos127} / {total_values} ({clipped_pct:.2f}%)")

# ESP-DL dequantized range
espdl_float_min = float(np.min(espdl_logits_float))
espdl_float_max = float(np.max(espdl_logits_float))
print(f"  ESP-DL dequantized range: [{espdl_float_min:.3f}, {espdl_float_max:.3f}]")

# =============================================================================
# Step 6: Prediction Agreement
# =============================================================================
print("\n[6] Analyzing prediction agreement...")

agreement = np.mean(pytorch_preds == espdl_preds)
print(f"  Prediction agreement: {agreement:.4f} ({agreement*100:.2f}%)")

pt_accuracy = np.mean(pytorch_preds == labels)
espdl_accuracy = np.mean(espdl_preds == labels)
print(f"  PyTorch accuracy: {pt_accuracy:.4f}")
print(f"  ESP-DL accuracy: {espdl_accuracy:.4f}")
print(f"  Accuracy difference: {pt_accuracy - espdl_accuracy:.4f}")

# =============================================================================
# Step 7: Generate Report
# =============================================================================
print("\n[7] Generating saturation verification report...")

report = {
    'calibration': {
        'dataset': 'train',
        'samples': len(calib_dataset),
        'algorithm': 'kl'
    },
    'test_dataset': {
        'samples': len(test_dataset),
        'split': 'test (held-out)'
    },
    'output_range': {
        'pytorch': {'min': pt_min, 'max': pt_max},
        'espdl_int8': {'min': espdl_int8_min, 'max': espdl_int8_max},
        'espdl_dequantized': {'min': espdl_float_min, 'max': espdl_float_max}
    },
    'clipping': {
        'clipped_neg128': int(clipped_neg128),
        'clipped_pos127': int(clipped_pos127),
        'total_clipped': int(clipped_neg128 + clipped_pos127),
        'total_values': int(total_values),
        'clipping_percentage': float(clipped_pct)
    },
    'predictions': {
        'pytorch_accuracy': float(pt_accuracy),
        'espdl_accuracy': float(espdl_accuracy),
        'agreement': float(agreement),
        'accuracy_difference': float(pt_accuracy - espdl_accuracy)
    },
    'quantization_config': {
        'scale': float(output_var.scale) if output_var and hasattr(output_var, 'scale') else None,
        'zero_point': float(output_var.zero_point) if output_var and hasattr(output_var, 'zero_point') else None
    }
}

with open(OUTPUT_REPORT, 'w') as f:
    json.dump(report, f, indent=2)

print(f"  [OK] Report saved: {OUTPUT_REPORT}")

# =============================================================================
# Summary
# =============================================================================
print("\n" + "=" * 70)
print("SATURATION VERIFICATION COMPLETE")
print("=" * 70)
print(f"\nPyTorch range: [{pt_min:.3f}, {pt_max:.3f}]")
print(f"ESP-DL INT8 range: [{espdl_int8_min}, {espdl_int8_max}]")
print(f"Clipping: {clipped_pct:.2f}%")
print(f"\nPyTorch accuracy: {pt_accuracy:.4f}")
print(f"ESP-DL accuracy: {espdl_accuracy:.4f}")
print(f"Agreement: {agreement:.4f}")

if clipped_pct > 50:
    print(f"\n[CONCLUSION] Severe output clipping detected on PC-side PPQ.")
    print(f"  Saturation is in the quantization, not just hardware.")
elif clipped_pct > 10:
    print(f"\n[CONCLUSION] Moderate output clipping detected on PC-side PPQ.")
else:
    print(f"\n[CONCLUSION] Minimal clipping detected.")
