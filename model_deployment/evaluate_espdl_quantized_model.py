"""
ESP-PPQ Quantized Model Evaluation
==================================

Evaluate the quantized model using PPQ's TorchExecutor on all 207 test images.
Compare with ONNX baseline (94.20% accuracy, 0.9366 macro F1).
"""

import sys
import os
import torch
import numpy as np
import onnx
import onnxruntime as ort
from PIL import Image
from torch.utils.data import Dataset, DataLoader
from torchvision import transforms
from esp_ppq.api import quantize_onnx_model
from esp_ppq import TargetPlatform
from esp_ppq.executor import TorchExecutor
import json

# Set UTF-8 encoding for Windows console
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

print("=" * 70)
print("ESP-PPQ QUANTIZED MODEL EVALUATION")
print("=" * 70)

# =============================================================================
# CONFIGURATION
# =============================================================================
ONNX_PATH = "mobilenet_v3_small.onnx"
TEST_DATASET_PATH = "datasets/processed/test"
OUTPUT_DIR = "model_training/outputs"
TARGET_PLATFORM = TargetPlatform.ESPDL_S3_INT8
QUANTIZATION_CONFIG = "W8A8"

INPUT_SIZE = 224
MEAN = [0.485, 0.456, 0.406]
STD = [0.229, 0.224, 0.225]

CLASS_ORDER = ['Alternaria_Leaf', 'Bacterial_Blight', 'Fusarium_Wilt', 'Healthy_Leaf', 'Verticillium_Wilt']

# =============================================================================
# STEP 1: Verify ONNX Model
# =============================================================================
print("\n[1] Verifying ONNX model...")

if not os.path.exists(ONNX_PATH):
    print(f"  [ERROR] ONNX model not found: {ONNX_PATH}")
    sys.exit(1)

onnx_model = onnx.load(ONNX_PATH)
onnx.checker.check_model(onnx_model)
print("  [OK] ONNX model is valid")

# =============================================================================
# STEP 2: Prepare Calibration Dataset
# =============================================================================
print("\n[2] Preparing calibration dataset...")

class CalibrationDataset(Dataset):
    def __init__(self, dataset_path, num_samples=100):
        self.dataset_path = dataset_path
        self.samples = []
        
        if os.path.exists(dataset_path):
            class_folders = sorted([d for d in os.listdir(dataset_path) if os.path.isdir(os.path.join(dataset_path, d))])
            for class_name in class_folders:
                class_path = os.path.join(dataset_path, class_name)
                img_files = [f for f in os.listdir(class_path) if f.lower().endswith(('.jpg', '.jpeg', '.png'))]
                for img_file in img_files:
                    self.samples.append(os.path.join(class_path, img_file))
                    if len(self.samples) >= num_samples:
                        break
                if len(self.samples) >= num_samples:
                    break
        
        while len(self.samples) < num_samples:
            self.samples.append('random')
    
    def __len__(self):
        return len(self.samples)
    
    def __getitem__(self, idx):
        if self.samples[idx] == 'random':
            return torch.randn(1, 3, 224, 224)
        
        img_path = self.samples[idx]
        img = Image.open(img_path).convert('RGB')
        img = img.resize((INPUT_SIZE, INPUT_SIZE))
        img_array = np.array(img, dtype=np.float32) / 255.0
        img_array = (img_array - np.array(MEAN, dtype=np.float32)) / np.array(STD, dtype=np.float32)
        img_array = img_array.transpose(2, 0, 1)
        img_array = np.expand_dims(img_array, axis=0)
        return torch.from_numpy(img_array)

calib_dataset = CalibrationDataset(TEST_DATASET_PATH, num_samples=100)
calib_dataloader = DataLoader(calib_dataset, batch_size=None, shuffle=False)
print(f"  Calibration samples: {len(calib_dataset)}")

# =============================================================================
# STEP 3: Quantize Model with PPQ
# =============================================================================
print("\n[3] Quantizing model with PPQ...")
print(f"  Target platform: {TARGET_PLATFORM}")
print(f"  Quantization: {QUANTIZATION_CONFIG}")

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
# STEP 4: Prepare Test Dataset
# =============================================================================
print("\n[4] Preparing test dataset...")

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

# Count per class
class_counts = {}
for label in test_dataset.labels:
    class_name = CLASS_ORDER[label]
    class_counts[class_name] = class_counts.get(class_name, 0) + 1
print(f"  Class distribution: {class_counts}")

# =============================================================================
# STEP 5: Evaluate Quantized Model
# =============================================================================
print("\n[5] Evaluating quantized model with TorchExecutor...")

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
# STEP 6: Calculate Metrics
# =============================================================================
print("\n[6] Calculating metrics...")

predictions = np.array(predictions)
true_labels = np.array(true_labels)

# Accuracy
accuracy = np.mean(predictions == true_labels)
print(f"  Accuracy: {accuracy:.4f} ({accuracy*100:.2f}%)")

# Per-class metrics
class_metrics = {}
for i, class_name in enumerate(CLASS_ORDER):
    class_mask = (true_labels == i)
    if class_mask.sum() > 0:
        class_pred = predictions[class_mask]
        class_true = true_labels[class_mask]
        class_acc = np.mean(class_pred == class_true)
        class_metrics[class_name] = {
            'count': class_mask.sum(),
            'accuracy': class_acc
        }
        print(f"  {class_name}: {class_acc:.4f} ({class_acc*100:.2f}%)")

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
# STEP 7: Compare with ONNX Baseline
# =============================================================================
print("\n[7] Comparison with ONNX baseline...")

onnx_baseline_accuracy = 0.9420
onnx_baseline_f1 = 0.9366

print(f"  ONNX Baseline:")
print(f"    Accuracy: {onnx_baseline_accuracy:.4f} ({onnx_baseline_accuracy*100:.2f}%)")
print(f"    Macro F1: {onnx_baseline_f1:.4f}")
print(f"\n  ESP-PPQ Quantized:")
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
# STEP 8: Save Report
# =============================================================================
print("\n[8] Saving report...")

os.makedirs(OUTPUT_DIR, exist_ok=True)

report = {
    'model_source': ONNX_PATH,
    'target_platform': str(TARGET_PLATFORM),
    'quantization_config': QUANTIZATION_CONFIG,
    'calibration_samples': len(calib_dataset),
    'test_samples': len(test_dataset),
    'test_class_distribution': class_counts,
    'results': {
        'accuracy': float(accuracy),
        'macro_precision': float(macro_precision),
        'macro_recall': float(macro_recall),
        'macro_f1': float(macro_f1),
        'confusion_matrix': confusion.astype(int).tolist()
    },
    'per_class_metrics': {k: {'count': int(v['count']), 'accuracy': float(v['accuracy'])} for k, v in class_metrics.items()},
    'onnx_baseline': {
        'accuracy': onnx_baseline_accuracy,
        'macro_f1': onnx_baseline_f1
    },
    'comparison': {
        'accuracy_diff': float(accuracy - onnx_baseline_accuracy),
        'macro_f1_diff': float(macro_f1 - onnx_baseline_f1)
    },
    'esp_ppq_version': '1.3.14',
    'status': 'FAILURE' if accuracy < 0.90 else 'SUCCESS'
}

json_path = f"{OUTPUT_DIR}/espdl_pc_validation_report.json"
with open(json_path, 'w') as f:
    json.dump(report, f, indent=2)

print(f"  Saved: {json_path}")

# Markdown report
md_path = f"{OUTPUT_DIR}/espdl_pc_validation_report.md"
with open(md_path, 'w') as f:
    f.write("# ESP-DL PC-Side Validation Report\n\n")
    f.write(f"## Model Information\n")
    f.write(f"- Source: {ONNX_PATH}\n")
    f.write(f"- Target Platform: {TARGET_PLATFORM}\n")
    f.write(f"- Quantization: {QUANTIZATION_CONFIG}\n")
    f.write(f"- Calibration Samples: {len(calib_dataset)}\n")
    f.write(f"- Test Samples: {len(test_dataset)}\n\n")
    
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
    
    f.write(f"## Per-Class Metrics\n")
    for class_name, metrics in class_metrics.items():
        f.write(f"- {class_name}: {metrics['accuracy']:.4f} ({metrics['accuracy']*100:.2f}%) [{metrics['count']} samples]\n")
    
    f.write(f"\n## Status\n")
    if accuracy >= 0.90:
        f.write(f"PASS: Accuracy >= 90% target\n")
    else:
        f.write(f"WARNING: Accuracy < 90% target\n")

print(f"  Saved: {md_path}")

print("\n" + "=" * 70)
print("EVALUATION COMPLETE")
print("=" * 70)
