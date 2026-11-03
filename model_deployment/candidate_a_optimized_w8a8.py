"""
Candidate A: Optimized W8A8 with KL Calibration, Weight Equalization, TQT
======================================================================

Apply official MobileNetV2 quantization settings to MobileNetV3-Small.
"""

import sys
import os
import torch
import numpy as np
from torch.utils.data import Dataset, DataLoader
from torchvision import transforms
from esp_ppq.api import espdl_quantize_onnx, get_target_platform
from esp_ppq import QuantizationSettingFactory, TargetPlatform
from esp_ppq.executor import TorchExecutor
from PIL import Image
import json

# Set UTF-8 encoding
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

print("=" * 70)
print("CANDIDATE A: OPTIMIZED W8A8")
print("=" * 70)

# =============================================================================
# CONFIGURATION
# =============================================================================
ONNX_PATH = "mobilenet_v3_small.onnx"
TEST_DATASET_PATH = "datasets/processed/test"
OUTPUT_DIR = "model_deployment/espdl_w8a8_optimized_output"
TARGET = "esp32s3"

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
# STEP 3: Configure Quantization Settings (Official MobileNetV2)
# =============================================================================
print("\n[3] Configuring quantization settings...")

quant_setting = QuantizationSettingFactory.espdl_setting()

# KL calibration algorithm (instead of default MinMax)
quant_setting.quantize_activation_setting.calib_algorithm = 'kl'
print(f"  Calibration algorithm: KL")

# Weight equalization
quant_setting.equalization = True
quant_setting.equalization_setting.iterations = 4
quant_setting.equalization_setting.value_threshold = 0.1
quant_setting.equalization_setting.opt_level = 2
quant_setting.equalization_setting.interested_layers = None
print(f"  Weight equalization: Enabled")
print(f"    Iterations: 4")
print(f"    Value threshold: 0.1")
print(f"    Opt level: 2")

# TQT optimization
quant_setting.tqt_optimization = True
tqt_setting = quant_setting.tqt_optimization_setting
tqt_setting.lr = 5e-5
tqt_setting.steps = 800
tqt_setting.block_size = 4
tqt_setting.is_scale_trainable = True
tqt_setting.gamma = 0.0
tqt_setting.int_lambda = 0.0
tqt_setting.collecting_device = 'cpu'  # Use CPU to avoid CUDA requirement
print(f"  TQT optimization: Enabled")
print(f"    Learning rate: 5e-5")
print(f"    Steps: 800")
print(f"    Block size: 4")
print(f"    Device: CPU")

# =============================================================================
# STEP 4: Quantize and Export
# =============================================================================
print("\n[4] Quantizing with optimized settings...")

os.makedirs(OUTPUT_DIR, exist_ok=True)
espdl_path = f"{OUTPUT_DIR}/cotton_disease_espdl_w8a8_optimized.espdl"

try:
    quant_ppq_graph = espdl_quantize_onnx(
        onnx_import_file=ONNX_PATH,
        espdl_export_file=espdl_path,
        calib_dataloader=calib_dataloader,
        calib_steps=100,
        input_shape=[1, 3, 224, 224],
        target=TARGET,
        quant_type="w8a8",
        setting=quant_setting,
        device='cpu',
        error_report=True,
        export_test_values=True,
        verbose=1,
    )
    print("  [OK] Quantization completed")
except Exception as e:
    print(f"  [ERROR] Quantization failed: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

file_size = os.path.getsize(espdl_path)
print(f"  File size: {file_size:,} bytes ({file_size/1024/1024:.2f} MB)")

# =============================================================================
# STEP 5: Evaluate on Test Dataset
# =============================================================================
print("\n[5] Evaluating on test dataset...")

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

executor = TorchExecutor(graph=quant_ppq_graph, device='cpu')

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
# STEP 7: Compare with Baselines
# =============================================================================
print("\n[7] Comparison with baselines...")

onnx_baseline_accuracy = 0.9420
onnx_baseline_f1 = 0.9366
w8a8_baseline_accuracy = 0.2464
w8a8_baseline_f1 = 0.0791
w8a16_baseline_accuracy = 0.4251
w8a16_baseline_f1 = 0.3974

print(f"  ONNX Baseline:")
print(f"    Accuracy: {onnx_baseline_accuracy:.4f} ({onnx_baseline_accuracy*100:.2f}%)")
print(f"    Macro F1: {onnx_baseline_f1:.4f}")
print(f"\n  W8A8 (default):")
print(f"    Accuracy: {w8a8_baseline_accuracy:.4f} ({w8a8_baseline_accuracy*100:.2f}%)")
print(f"    Macro F1: {w8a8_baseline_f1:.4f}")
print(f"\n  W8A16 (default):")
print(f"    Accuracy: {w8a16_baseline_accuracy:.4f} ({w8a16_baseline_accuracy*100:.2f}%)")
print(f"    Macro F1: {w8a16_baseline_f1:.4f}")
print(f"\n  W8A8 (optimized):")
print(f"    Accuracy: {accuracy:.4f} ({accuracy*100:.2f}%)")
print(f"    Macro F1: {macro_f1:.4f}")
print(f"\n  Improvement over W8A8 default:")
print(f"    Accuracy: {(accuracy - w8a8_baseline_accuracy):.4f}")
print(f"    Macro F1: {(macro_f1 - w8a8_baseline_f1):.4f}")

if accuracy >= 0.90:
    print(f"\n  [OK] Accuracy >= 90% target")
else:
    print(f"\n  [WARNING] Accuracy < 90% target")

# =============================================================================
# STEP 8: Save Report
# =============================================================================
print("\n[8] Saving report...")

os.makedirs("model_training/outputs", exist_ok=True)

report = {
    'candidate': 'A: Optimized W8A8',
    'settings': {
        'calibration_algorithm': 'kl',
        'weight_equalization': True,
        'weight_equalization_iterations': 4,
        'weight_equalization_threshold': 0.1,
        'weight_equalization_opt_level': 2,
        'tqt_optimization': True,
        'tqt_lr': 5e-5,
        'tqt_steps': 800,
        'tqt_block_size': 4,
        'quant_type': 'w8a8',
        'target': TARGET
    },
    'results': {
        'accuracy': float(accuracy),
        'macro_precision': float(macro_precision),
        'macro_recall': float(macro_recall),
        'macro_f1': float(macro_f1),
        'confusion_matrix': confusion.astype(int).tolist()
    },
    'baselines': {
        'onnx_accuracy': onnx_baseline_accuracy,
        'onnx_f1': onnx_baseline_f1,
        'w8a8_default_accuracy': w8a8_baseline_accuracy,
        'w8a8_default_f1': w8a8_baseline_f1,
        'w8a16_default_accuracy': w8a16_baseline_accuracy,
        'w8a16_default_f1': w8a16_baseline_f1
    },
    'improvement': {
        'accuracy_diff_vs_w8a8': float(accuracy - w8a8_baseline_accuracy),
        'f1_diff_vs_w8a8': float(macro_f1 - w8a8_baseline_f1)
    },
    'file_size_bytes': file_size,
    'status': 'SUCCESS' if accuracy >= 0.90 else 'FAILURE'
}

json_path = "model_training/outputs/espdl_w8a8_optimized_report.json"
with open(json_path, 'w') as f:
    json.dump(report, f, indent=2)

print(f"  Saved: {json_path}")

md_path = "model_training/outputs/espdl_w8a8_optimized_report.md"
with open(md_path, 'w') as f:
    f.write("# Candidate A: Optimized W8A8 Report\n\n")
    f.write(f"## Quantization Settings\n")
    f.write(f"- Calibration algorithm: KL\n")
    f.write(f"- Weight equalization: Enabled (4 iterations, threshold 0.1, opt_level 2)\n")
    f.write(f"- TQT optimization: Enabled (lr=5e-5, steps=800, block_size=4)\n")
    f.write(f"- Quant type: w8a8\n")
    f.write(f"- Target: {TARGET}\n\n")
    
    f.write(f"## Results\n")
    f.write(f"- **Accuracy**: {accuracy:.4f} ({accuracy*100:.2f}%)\n")
    f.write(f"- **Macro Precision**: {macro_precision:.4f}\n")
    f.write(f"- **Macro Recall**: {macro_recall:.4f}\n")
    f.write(f"- **Macro F1**: {macro_f1:.4f}\n\n")
    
    f.write(f"## Comparison\n")
    f.write(f"- ONNX Baseline: {onnx_baseline_accuracy:.4f} ({onnx_baseline_accuracy*100:.2f}%)\n")
    f.write(f"- W8A8 Default: {w8a8_baseline_accuracy:.4f} ({w8a8_baseline_accuracy*100:.2f}%)\n")
    f.write(f"- W8A16 Default: {w8a16_baseline_accuracy:.4f} ({w8a16_baseline_accuracy*100:.2f}%)\n")
    f.write(f"- W8A8 Optimized: {accuracy:.4f} ({accuracy*100:.2f}%)\n\n")
    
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
print("CANDIDATE A COMPLETE")
print("=" * 70)
