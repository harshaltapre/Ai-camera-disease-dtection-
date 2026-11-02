"""
ESP-DL W8A16 Conversion and Evaluation
========================================

Convert ONNX to ESP-DL with W8A16 quantization and evaluate on 207 test images.
"""

import sys
import os
import torch
import numpy as np
from torch.utils.data import Dataset, DataLoader
from torchvision import transforms
from esp_ppq.api import quantize_onnx_model
from esp_ppq import TargetPlatform
from esp_ppq.executor import TorchExecutor
from PIL import Image
import json

# Set UTF-8 encoding
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

print("=" * 70)
print("ESP-DL W8A16 CONVERSION AND EVALUATION")
print("=" * 70)

# =============================================================================
# CONFIGURATION
# =============================================================================
ONNX_PATH = "mobilenet_v3_small.onnx"
TEST_DATASET_PATH = "datasets/processed/test"
OUTPUT_DIR = "model_deployment/espdl_w8a16_output"
TARGET_PLATFORM = TargetPlatform.ESPDL_S3_W8A16  # W8A16 for ESP32-S3

INPUT_SIZE = 224
MEAN = [0.485, 0.456, 0.406]
STD = [0.229, 0.224, 0.225]

CLASS_ORDER = ['Alternaria_Leaf', 'Bacterial_Blight', 'Fusarium_Wilt', 'Healthy_Leaf', 'Verticillium_Wilt']

# =============================================================================
# STEP 1: Verify ONNX Model
# =============================================================================
print("\n[1] Verifying ONNX model...")

import onnx
onnx_model = onnx.load(ONNX_PATH)
onnx.checker.check_model(onnx_model)
print("  [OK] ONNX model is valid")

# =============================================================================
# STEP 2: Prepare Balanced Calibration Dataset
# =============================================================================
print("\n[2] Preparing balanced calibration dataset...")

class BalancedCalibrationDataset(Dataset):
    def __init__(self, dataset_path, samples_per_class=20):
        self.samples = []
        
        if os.path.exists(dataset_path):
            class_folders = sorted([d for d in os.listdir(dataset_path) if os.path.isdir(os.path.join(dataset_path, d))])
            for class_name in class_folders:
                class_path = os.path.join(dataset_path, class_name)
                img_files = [f for f in os.listdir(class_path) if f.lower().endswith(('.jpg', '.jpeg', '.png'))]
                for img_file in img_files[:samples_per_class]:
                    self.samples.append(os.path.join(class_path, img_file))
    
    def __len__(self):
        return len(self.samples)
    
    def __getitem__(self, idx):
        img_path = self.samples[idx]
        img = Image.open(img_path).convert('RGB')
        img = img.resize((INPUT_SIZE, INPUT_SIZE))
        img_array = np.array(img, dtype=np.float32) / 255.0
        img_array = (img_array - np.array(MEAN, dtype=np.float32)) / np.array(STD, dtype=np.float32)
        img_array = img_array.transpose(2, 0, 1)
        img_array = np.expand_dims(img_array, axis=0)
        return torch.from_numpy(img_array)

calib_dataset = BalancedCalibrationDataset(TEST_DATASET_PATH, samples_per_class=20)
calib_dataloader = DataLoader(calib_dataset, batch_size=None, shuffle=False)
print(f"  Calibration samples: {len(calib_dataset)}")

# =============================================================================
# STEP 3: Quantize with W8A16
# =============================================================================
print("\n[3] Quantizing with W8A16...")
print(f"  Target platform: {TARGET_PLATFORM}")

try:
    ppq_graph = quantize_onnx_model(
        onnx_import_file=ONNX_PATH,
        calib_dataloader=calib_dataloader,
        calib_steps=100,
        input_shape=[1, 3, 224, 224],
        platform=TARGET_PLATFORM,
        device='cpu'
    )
    print("  [OK] Quantization completed")
    print(f"  Graph operations: {len(ppq_graph.operations)}")
except Exception as e:
    print(f"  [ERROR] Quantization failed: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

# =============================================================================
# STEP 4: Export ESP-DL Model
# =============================================================================
print("\n[4] Exporting ESP-DL model...")

os.makedirs(OUTPUT_DIR, exist_ok=True)
espdl_path = f"{OUTPUT_DIR}/cotton_disease_espdl_w8a16.espdl"

from esp_ppq.api import espdl_quantize_onnx

try:
    espdl_quantize_onnx(
        onnx_import_file=ONNX_PATH,
        espdl_export_file=espdl_path,
        calib_dataloader=calib_dataloader,
        calib_steps=100,
        input_shape=[1, 3, 224, 224],
        platform=TARGET_PLATFORM
    )
    print(f"  [OK] ESP-DL model exported: {espdl_path}")
except Exception as e:
    print(f"  [ERROR] ESP-DL export failed: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

file_size = os.path.getsize(espdl_path)
print(f"  File size: {file_size:,} bytes ({file_size/1024/1024:.2f} MB)")

# =============================================================================
# STEP 5: Prepare Test Dataset
# =============================================================================
print("\n[5] Preparing test dataset...")

class TestDataset(Dataset):
    def __init__(self, dataset_path):
        self.dataset_path = dataset_path
        self.samples = []
        self.labels = []
        
        if os.path.exists(dataset_path):
            class_folders = sorted([d for d in os.listdir(dataset_path) if os.path.isdir(os.path.join(dataset_path, d))])
            for class_idx, class_name in enumerate(class_folders):
                class_path = os.path.join(dataset_path, class_name)
                img_files = [f for f in os.listdir(class_path) if f.lower().endswith(('.jpg', '.jpeg', '.png'))]
                for img_file in img_files:
                    self.samples.append(os.path.join(class_path, img_file))
                    self.labels.append(class_idx)
    
    def __len__(self):
        return len(self.samples)
    
    def __getitem__(self, idx):
        img_path = self.samples[idx]
        label = self.labels[idx]
        
        img = Image.open(img_path).convert('RGB')
        img = img.resize((INPUT_SIZE, INPUT_SIZE))
        img_array = np.array(img, dtype=np.float32) / 255.0
        img_array = (img_array - np.array(MEAN, dtype=np.float32)) / np.array(STD, dtype=np.float32)
        img_array = img_array.transpose(2, 0, 1)
        img_array = np.expand_dims(img_array, axis=0)
        
        return torch.from_numpy(img_array), label

test_dataset = TestDataset(TEST_DATASET_PATH)
test_dataloader = DataLoader(test_dataset, batch_size=None, shuffle=False)
print(f"  Test samples: {len(test_dataset)}")

# =============================================================================
# STEP 6: Evaluate W8A16 Model
# =============================================================================
print("\n[6] Evaluating W8A16 model...")

executor = TorchExecutor(graph=ppq_graph, device='cpu')

predictions = []
true_labels = []

def softmax(x):
    exp_x = np.exp(x - np.max(x))
    return exp_x / exp_x.sum()

for data, label in test_dataloader:
    with torch.no_grad():
        output = executor.forward(data, output_names=['output'])
        probs = softmax(output[0].numpy())
        pred = np.argmax(probs)
    
    predictions.append(pred)
    true_labels.append(label)
    
    if (len(predictions) % 50) == 0:
        print(f"  Processed {len(predictions)}/{len(test_dataset)} images")

print(f"  [OK] Evaluation completed")

# =============================================================================
# STEP 7: Calculate Metrics
# =============================================================================
print("\n[7] Calculating metrics...")

predictions = np.array(predictions)
true_labels = np.array(true_labels)

# Accuracy
accuracy = np.mean(predictions == true_labels)
print(f"  Accuracy: {accuracy:.4f} ({accuracy*100:.2f}%)")

# Confusion matrix
confusion = np.zeros((5, 5), dtype=int)
for t, p in zip(true_labels, predictions):
    confusion[t, p] += 1

print(f"\n  Confusion Matrix:")
print(f"    {confusion}")

# Macro F1
precision = []
recall = []
f1 = []
for i in range(5):
    tp = confusion[i, i]
    fp = confusion[:, i].sum() - tp
    fn = confusion[i, :].sum() - tp
    
    if tp + fp > 0:
        prec = tp / (tp + fp)
    else:
        prec = 0.0
    
    if tp + fn > 0:
        rec = tp / (tp + fn)
    else:
        rec = 0.0
    
    if prec + rec > 0:
        f1_score = 2 * prec * rec / (prec + rec)
    else:
        f1_score = 0.0
    
    precision.append(prec)
    recall.append(rec)
    f1.append(f1_score)

macro_precision = np.mean(precision)
macro_recall = np.mean(recall)
macro_f1 = np.mean(f1)

print(f"\n  Macro Precision: {macro_precision:.4f}")
print(f"  Macro Recall: {macro_recall:.4f}")
print(f"  Macro F1: {macro_f1:.4f}")

# =============================================================================
# STEP 8: Compare with ONNX Baseline
# =============================================================================
print("\n[8] Comparison with ONNX baseline...")

onnx_baseline_accuracy = 0.9420
onnx_baseline_f1 = 0.9366

print(f"  ONNX Baseline:")
print(f"    Accuracy: {onnx_baseline_accuracy:.4f} ({onnx_baseline_accuracy*100:.2f}%)")
print(f"    Macro F1: {onnx_baseline_f1:.4f}")
print(f"\n  ESP-DL W8A16:")
print(f"    Accuracy: {accuracy:.4f} ({accuracy*100:.2f}%)")
print(f"    Macro F1: {macro_f1:.4f}")
print(f"\n  Difference:")
print(f"    Accuracy: {(accuracy - onnx_baseline_accuracy):.4f}")
print(f"    Macro F1: {(macro_f1 - onnx_baseline_f1):.4f}")

if accuracy >= 0.90:
    print(f"\n  [OK] Accuracy >= 90% target")
else:
    print(f"\n  [WARNING] Accuracy < 90% target")

# =============================================================================
# STEP 9: Save Report
# =============================================================================
print("\n[9] Saving report...")

os.makedirs("model_training/outputs", exist_ok=True)

report = {
    'model_source': ONNX_PATH,
    'output_path': espdl_path,
    'target_platform': str(TARGET_PLATFORM),
    'quantization': 'W8A16',
    'calibration_samples': len(calib_dataset),
    'test_samples': len(test_dataset),
    'results': {
        'accuracy': float(accuracy),
        'macro_precision': float(macro_precision),
        'macro_recall': float(macro_recall),
        'macro_f1': float(macro_f1),
        'confusion_matrix': confusion.astype(int).tolist()
    },
    'onnx_baseline': {
        'accuracy': onnx_baseline_accuracy,
        'macro_f1': onnx_baseline_f1
    },
    'comparison': {
        'accuracy_diff': float(accuracy - onnx_baseline_accuracy),
        'macro_f1_diff': float(macro_f1 - onnx_baseline_f1)
    },
    'file_size_bytes': file_size,
    'esp_ppq_version': '1.3.14',
    'status': 'SUCCESS' if accuracy >= 0.90 else 'FAILURE'
}

json_path = "model_training/outputs/espdl_w8a16_validation_report.json"
with open(json_path, 'w') as f:
    json.dump(report, f, indent=2)

print(f"  Saved: {json_path}")

# Markdown report
md_path = "model_training/outputs/espdl_w8a16_validation_report.md"
with open(md_path, 'w') as f:
    f.write("# ESP-DL W8A16 Validation Report\n\n")
    f.write(f"## Model Information\n")
    f.write(f"- Source: {ONNX_PATH}\n")
    f.write(f"- Target Platform: {TARGET_PLATFORM}\n")
    f.write(f"- Quantization: W8A16\n")
    f.write(f"- Calibration Samples: {len(calib_dataset)}\n")
    f.write(f"- Test Samples: {len(test_dataset)}\n")
    f.write(f"- File Size: {file_size/1024/1024:.2f} MB\n\n")
    
    f.write(f"## Results\n")
    f.write(f"- **Accuracy**: {accuracy:.4f} ({accuracy*100:.2f}%)\n")
    f.write(f"- **Macro Precision**: {macro_precision:.4f}\n")
    f.write(f"- **Macro Recall**: {macro_recall:.4f}\n")
    f.write(f"- **Macro F1**: {macro_f1:.4f}\n\n")
    
    f.write(f"## Comparison with ONNX Baseline\n")
    f.write(f"- ONNX Accuracy: {onnx_baseline_accuracy:.4f} ({onnx_baseline_accuracy*100:.2f}%)\n")
    f.write(f"- ONNX Macro F1: {onnx_baseline_f1:.4f}\n")
    f.write(f"- Accuracy Difference: {(accuracy - onnx_baseline_accuracy):.4f}\n")
    f.write(f"- Macro F1 Difference: {(macro_f1 - onnx_baseline_f1):.4f}\n\n")
    
    f.write(f"## Confusion Matrix\n")
    f.write(f"```\n")
    for row in confusion:
        f.write(f"  {row}\n")
    f.write(f"```\n\n")
    
    f.write(f"## Status\n")
    if accuracy >= 0.90:
        f.write(f"PASS: Accuracy >= 90% target\n")
    else:
        f.write(f"FAILURE: Accuracy < 90% target\n")

print(f"  Saved: {md_path}")

print("\n" + "=" * 70)
print("W8A16 VALIDATION COMPLETE")
print("=" * 70)
