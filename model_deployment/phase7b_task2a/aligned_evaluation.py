"""
Phase 7B Task 2A: Dataset Alignment and ESP-DL Evaluation
=========================================================

Fix dataset label mismatch and establish reliable PyTorch vs ESP-DL comparison.
Uses the exact same dataset loading logic as Task 1 to ensure consistency.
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
from typing import List, Tuple

# =============================================================================
# Configuration
# =============================================================================
CHECKPOINT_PATH = "mobilenet_v3_small_best.pt"
ONNX_PATH = "mobilenet_v3_small.onnx"
CLASS_MAPPING_PATH = "class_mapping.json"
DATASET_ROOT = "datasets/processed"
SPLIT_MANIFEST = "datasets/metadata/split_manifest.csv"
OUTPUT_REPORT = "model_deployment/phase7b_task2a/aligned_evaluation.json"

NUM_CLASSES = 5
INPUT_SIZE = 224
MEAN = [0.485, 0.456, 0.406]
STD = [0.229, 0.224, 0.225]

print("=" * 70)
print("PHASE 7B TASK 2A: DATASET ALIGNMENT AND ESP-DL EVALUATION")
print("=" * 70)

# =============================================================================
# Step 1: Load Class Mapping
# =============================================================================
print("\n[1] Loading class mapping...")

with open(CLASS_MAPPING_PATH, 'r') as f:
    class_mapping = json.load(f)
class_names = [class_mapping[str(i)] for i in range(NUM_CLASSES)]
print(f"  Classes: {class_names}")
print(f"  Mapping: {class_mapping}")

# =============================================================================
# Step 2: Load PyTorch Model
# =============================================================================
print("\n[2] Loading PyTorch model...")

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

print(f"  [OK] PyTorch model loaded (epoch {checkpoint['epoch']}, val_acc {checkpoint['val_acc']:.4f})")

# =============================================================================
# Step 3: Create Authoritative Dataset Class (EXACT COPY OF TASK 1)
# =============================================================================
print("\n[3] Creating authoritative dataset class...")

# Read CSV manually (no pandas dependency)
split_data = []
with open(SPLIT_MANIFEST, 'r') as f:
    reader = csv.DictReader(f)
    for row in reader:
        split_data.append(row)
print(f"  Loaded split manifest: {len(split_data)} entries")

class SplitDataset(Dataset):
    """EXACT COPY from Task 1 to ensure identical behavior"""
    def __init__(self, split_name, data_root, transform=None):
        self.data_root = Path(data_root)
        self.transform = transform
        self.samples = []

        # Filter manifest by split
        filtered_data = [row for row in split_data if row['split'] == split_name]
        print(f"  Loading {split_name} split: {len(filtered_data)} images")

        for row in filtered_data:
            class_name = row['class_name']
            label = int(row['label'])
            filename = row['filename']
            img_path = self.data_root / split_name / class_name / filename
            if img_path.exists():
                self.samples.append((img_path, label))
            else:
                print(f"  [WARNING] Image not found: {img_path}")

        print(f"  Successfully loaded {len(self.samples)} images for {split_name}")

    def __len__(self):
        return len(self.samples)

    def __getitem__(self, idx):
        img_path, label = self.samples[idx]
        image = Image.open(img_path).convert('RGB')
        if self.transform:
            image = self.transform(image)
        return image, label

transform = transforms.Compose([
    transforms.Resize((INPUT_SIZE, INPUT_SIZE)),
    transforms.ToTensor(),
    transforms.Normalize(mean=MEAN, std=STD)
])

# =============================================================================
# Step 4: Load Test Dataset (held-out)
# =============================================================================
print("\n[4] Loading held-out test dataset...")

test_dataset = SplitDataset('test', DATASET_ROOT, transform=transform)
test_loader = DataLoader(test_dataset, batch_size=1, shuffle=False)

print(f"  [OK] Loaded {len(test_dataset)} test images")

# =============================================================================
# Step 5: Reproduce PyTorch Baseline (must match Task 1: 93.72%)
# =============================================================================
print("\n[5] Reproducing PyTorch baseline...")

all_logits = []
all_labels = []
all_predictions = []

with torch.no_grad():
    for images, labels in test_loader:
        outputs = model(images)
        logits = outputs[0].cpu().numpy()
        predictions = int(np.argmax(logits))

        all_logits.append(logits)
        all_labels.append(labels.item())
        all_predictions.append(predictions)

all_logits = np.array(all_logits)
all_labels = np.array(all_labels)
all_predictions = np.array(all_predictions)

# Manual metric calculation (no sklearn dependency)
def calculate_metrics(labels, predictions, num_classes):
    accuracy = np.mean(labels == predictions)
    
    # Confusion matrix
    conf_matrix = np.zeros((num_classes, num_classes), dtype=int)
    for t, p in zip(labels, predictions):
        conf_matrix[t, p] += 1
    
    # Per-class precision, recall, F1
    precision = []
    recall = []
    f1 = []
    for i in range(num_classes):
        tp = conf_matrix[i, i]
        fp = conf_matrix[:, i].sum() - tp
        fn = conf_matrix[i, :].sum() - tp
        
        prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        rec = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1_score = 2 * prec * rec / (prec + rec) if (prec + rec) > 0 else 0.0
        
        precision.append(prec)
        recall.append(rec)
        f1.append(f1_score)
    
    macro_precision = np.mean(precision)
    macro_recall = np.mean(recall)
    macro_f1 = np.mean(f1)
    
    return accuracy, macro_precision, macro_recall, macro_f1, conf_matrix

accuracy, precision, recall, f1, conf_matrix = calculate_metrics(all_labels, all_predictions, NUM_CLASSES)

print(f"  Accuracy: {accuracy:.4f} (expected: 0.9372)")
print(f"  Macro F1: {f1:.4f} (expected: 0.9312)")

# Verify against Task 1
if abs(accuracy - 0.9372) > 0.01:
    print(f"  [ERROR] PyTorch accuracy mismatch! Got {accuracy:.4f}, expected 0.9372")
    print(f"  Stopping - dataset issue not resolved")
    sys.exit(1)
else:
    print(f"  [OK] PyTorch baseline reproduced successfully")

# =============================================================================
# Step 6: Quantize ONNX with PPQ
# =============================================================================
print("\n[6] Quantizing ONNX with PPQ (simulating ESP-DL)...")

onnx_model = onnx.load(ONNX_PATH)
onnx.checker.check_model(onnx_model)

# Calibration dataset (use TRAIN split, NOT test) - only return images for PPQ
class CalibDataset(Dataset):
    def __init__(self, split_name, data_root, transform=None):
        self.data_root = Path(data_root)
        self.transform = transform
        self.samples = []

        filtered_data = [row for row in split_data if row['split'] == split_name]
        for row in filtered_data:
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

calib_dataset = CalibDataset('train', DATASET_ROOT, transform=transform)
calib_loader = DataLoader(calib_dataset, batch_size=1, shuffle=False)

print(f"  Calibration dataset: {len(calib_dataset)} images from TRAIN split")

# Use KL calibration (matching current deployed model)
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
output_var = None
for var_name, var in ppq_graph.variables.items():
    if 'output' in var_name.lower():
        output_var = var
        print(f"  Output variable: {var_name}")
        if hasattr(var, 'scale'):
            print(f"  Output scale: {var.scale}")
        if hasattr(var, 'zero_point'):
            print(f"  Output zero point: {var.zero_point}")
        break

# =============================================================================
# Step 7: Evaluate ESP-DL Model
# =============================================================================
print("\n[7] Evaluating ESP-DL model...")

executor = TorchExecutor(graph=ppq_graph, device='cpu')

espdl_logits_int8 = []
espdl_logits_float = []
espdl_preds = []

with torch.no_grad():
    for images, _ in test_loader:
        # ESP-DL inference
        espdl_output = executor.forward(images, output_names=['output'])
        espdl_int8 = espdl_output[0].cpu().numpy()
        espdl_pred = int(np.argmax(espdl_int8))

        # Dequantize ESP-DL output
        if output_var and hasattr(output_var, 'scale'):
            scale = output_var.scale
            zero_point = getattr(output_var, 'zero_point', 0.0)
            espdl_float = (espdl_int8.astype(np.float32) - zero_point) * scale
        else:
            espdl_float = espdl_int8.astype(np.float32)

        espdl_logits_int8.append(espdl_int8)
        espdl_logits_float.append(espdl_float)
        espdl_preds.append(espdl_pred)

        if (len(espdl_preds) % 50) == 0:
            print(f"  Processed {len(espdl_preds)}/{len(test_dataset)}")

espdl_logits_int8 = np.array(espdl_logits_int8)
espdl_logits_float = np.array(espdl_logits_float)
espdl_preds = np.array(espdl_preds)

print(f"  [OK] ESP-DL evaluation completed")

# =============================================================================
# Step 8: Analyze Output Saturation
# =============================================================================
print("\n[8] Analyzing output saturation...")

# PyTorch range
pt_min = float(np.min(all_logits))
pt_max = float(np.max(all_logits))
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

# Distinct output values
distinct_values = len(np.unique(espdl_logits_int8))
print(f"  Distinct INT8 values: {distinct_values}")

# ESP-DL dequantized range
espdl_float_min = float(np.min(espdl_logits_float))
espdl_float_max = float(np.max(espdl_logits_float))
print(f"  ESP-DL dequantized range: [{espdl_float_min:.3f}, {espdl_float_max:.3f}]")

# =============================================================================
# Step 9: Calculate ESP-DL Metrics
# =============================================================================
print("\n[9] Calculating ESP-DL metrics...")

espdl_accuracy, espdl_precision, espdl_recall, espdl_f1, espdl_conf_matrix = calculate_metrics(all_labels, espdl_preds, NUM_CLASSES)

print(f"  ESP-DL Accuracy: {espdl_accuracy:.4f}")
print(f"  ESP-DL Macro F1: {espdl_f1:.4f}")

# Prediction agreement
agreement = np.mean(all_predictions == espdl_preds)
print(f"  Prediction agreement: {agreement:.4f} ({agreement*100:.2f}%)")

# =============================================================================
# Step 10: Generate Report
# =============================================================================
print("\n[10] Generating aligned evaluation report...")

report = {
    'dataset_alignment': {
        'pytorch_accuracy_reproduced': int(abs(accuracy - 0.9372) < 0.01),
        'pytorch_accuracy': float(accuracy),
        'expected_pytorch_accuracy': 0.9372,
        'test_images': len(test_dataset),
        'split': 'test (held-out)'
    },
    'pytorch_metrics': {
        'accuracy': float(accuracy),
        'macro_precision': float(precision),
        'macro_recall': float(recall),
        'macro_f1': float(f1),
        'confusion_matrix': conf_matrix.tolist()
    },
    'espdl_metrics': {
        'accuracy': float(espdl_accuracy),
        'macro_precision': float(espdl_precision),
        'macro_recall': float(espdl_recall),
        'macro_f1': float(espdl_f1),
        'confusion_matrix': espdl_conf_matrix.tolist()
    },
    'comparison': {
        'accuracy_difference': float(accuracy - espdl_accuracy),
        'prediction_agreement': float(agreement)
    },
    'output_saturation': {
        'pytorch_range': {'min': pt_min, 'max': pt_max},
        'espdl_int8_range': {'min': espdl_int8_min, 'max': espdl_int8_max},
        'espdl_dequantized_range': {'min': espdl_float_min, 'max': espdl_float_max},
        'clipped_neg128': int(clipped_neg128),
        'clipped_pos127': int(clipped_pos127),
        'total_clipped': int(clipped_neg128 + clipped_pos127),
        'total_values': int(total_values),
        'clipping_percentage': float(clipped_pct),
        'distinct_int8_values': int(distinct_values)
    },
    'quantization_config': {
        'scale': float(output_var.scale) if output_var and hasattr(output_var, 'scale') else None,
        'zero_point': float(getattr(output_var, 'zero_point', 0.0)) if output_var else None
    },
    'calibration': {
        'dataset': 'train',
        'samples': len(calib_dataset),
        'algorithm': 'kl'
    }
}

with open(OUTPUT_REPORT, 'w') as f:
    json.dump(report, f, indent=2)

print(f"  [OK] Report saved: {OUTPUT_REPORT}")

# =============================================================================
# Summary
# =============================================================================
print("\n" + "=" * 70)
print("ALIGNED EVALUATION COMPLETE")
print("=" * 70)
print(f"\nPyTorch Accuracy: {accuracy:.4f} (baseline: 0.9372)")
print(f"ESP-DL Accuracy: {espdl_accuracy:.4f}")
print(f"Accuracy Difference: {accuracy - espdl_accuracy:.4f}")
print(f"Prediction Agreement: {agreement:.4f}")
print(f"\nOutput Clipping: {clipped_pct:.2f}%")
print(f"Distinct INT8 Values: {distinct_values}")

if clipped_pct > 50:
    print(f"\n[CONCLUSION] Severe output clipping detected.")
elif clipped_pct > 10:
    print(f"\n[CONCLUSION] Moderate output clipping detected.")
else:
    print(f"\n[CONCLUSION] Minimal or no clipping detected.")
