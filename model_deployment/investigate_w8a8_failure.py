"""
ESP-DL W8A8 Failure Investigation
=================================

Investigate why the W8A8 quantized model predicts only class 2 (Fusarium_Wilt).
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

# Set UTF-8 encoding
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

print("=" * 70)
print("ESP-DL W8A8 FAILURE INVESTIGATION")
print("=" * 70)

# =============================================================================
# CONFIGURATION
# =============================================================================
ONNX_PATH = "mobilenet_v3_small.onnx"
TEST_DATASET_PATH = "datasets/processed/test"
TARGET_PLATFORM = TargetPlatform.ESPDL_S3_INT8

INPUT_SIZE = 224
MEAN = [0.485, 0.456, 0.406]
STD = [0.229, 0.224, 0.225]

CLASS_ORDER = ['Alternaria_Leaf', 'Bacterial_Blight', 'Fusarium_Wilt', 'Healthy_Leaf', 'Verticillium_Wilt']

# =============================================================================
# STEP 1: Verify Preprocessing
# =============================================================================
print("\n[1] Verifying preprocessing pipeline...")

# Load a single test image
test_img_path = None
if os.path.exists(TEST_DATASET_PATH):
    for class_name in os.listdir(TEST_DATASET_PATH):
        class_path = os.path.join(TEST_DATASET_PATH, class_name)
        if os.path.isdir(class_path):
            for f in os.listdir(class_path):
                if f.lower().endswith(('.jpg', '.jpeg', '.png')):
                    test_img_path = os.path.join(class_path, f)
                    print(f"  Test image: {test_img_path}")
                    print(f"  Class: {class_name}")
                    break
        if test_img_path:
            break

if not test_img_path:
    print("  [ERROR] No test image found")
    sys.exit(1)

# Apply preprocessing
img = Image.open(test_img_path).convert('RGB')
print(f"  Original size: {img.size}")
print(f"  Original mode: {img.mode}")

img = img.resize((INPUT_SIZE, INPUT_SIZE))
img_array = np.array(img, dtype=np.float32) / 255.0
print(f"  Array shape (HWC): {img_array.shape}")
print(f"  Array dtype: {img_array.dtype}")
print(f"  Value range: [{img_array.min():.4f}, {img_array.max():.4f}]")

img_array = (img_array - np.array(MEAN, dtype=np.float32)) / np.array(STD, dtype=np.float32)
print(f"  After normalization: mean={img_array.mean():.4f}, std={img_array.std():.4f}")

img_array = img_array.transpose(2, 0, 1)  # HWC to CHW
print(f"  After transpose (CHW): {img_array.shape}")

img_array = np.expand_dims(img_array, axis=0)  # Add batch dimension
print(f"  After batch expand (NCHW): {img_array.shape}")

# =============================================================================
# STEP 2: Test ONNX Runtime Baseline
# =============================================================================
print("\n[2] Testing ONNX Runtime baseline...")

onnx_session = ort.InferenceSession(ONNX_PATH)
onnx_input_name = onnx_session.get_inputs()[0].name
onnx_output_name = onnx_session.get_outputs()[0].name

print(f"  Input name: {onnx_input_name}")
print(f"  Output name: {onnx_output_name}")

onnx_output = onnx_session.run([onnx_output_name], {onnx_input_name: img_array.astype(np.float32)})
onnx_logits = onnx_output[0][0]
print(f"  Output shape: {onnx_logits.shape}")
print(f"  Output dtype: {onnx_logits.dtype}")
print(f"  Logits: {onnx_logits}")

def softmax(x):
    exp_x = np.exp(x - np.max(x))
    return exp_x / exp_x.sum()

onnx_probs = softmax(onnx_logits)
onnx_pred = np.argmax(onnx_probs)
print(f"  Probabilities: {onnx_probs}")
print(f"  Predicted class: {onnx_pred} ({CLASS_ORDER[onnx_pred]})")

# =============================================================================
# STEP 3: Check Calibration Coverage
# =============================================================================
print("\n[3] Checking calibration dataset coverage...")

if os.path.exists(TEST_DATASET_PATH):
    class_counts = {}
    for class_name in os.listdir(TEST_DATASET_PATH):
        class_path = os.path.join(TEST_DATASET_PATH, class_name)
        if os.path.isdir(class_path):
            count = len([f for f in os.listdir(class_path) if f.lower().endswith(('.jpg', '.jpeg', '.png'))])
            class_counts[class_name] = count
    
    print(f"  Available test images per class:")
    for class_name, count in class_counts.items():
        print(f"    {class_name}: {count}")
    
    print(f"\n  Recommendation: Use 20 images per class for balanced calibration")
    print(f"  Current available: minimum {min(class_counts.values())} images per class")

# =============================================================================
# STEP 4: Quantize with Balanced Calibration
# =============================================================================
print("\n[4] Creating balanced calibration dataset...")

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

balanced_calib_dataset = BalancedCalibrationDataset(TEST_DATASET_PATH, samples_per_class=20)
balanced_calib_dataloader = DataLoader(balanced_calib_dataset, batch_size=None, shuffle=False)
print(f"  Balanced calibration samples: {len(balanced_calib_dataset)}")

# Count per class in calibration
calib_class_counts = {}
for sample_path in balanced_calib_dataset.samples:
    class_name = os.path.basename(os.path.dirname(sample_path))
    calib_class_counts[class_name] = calib_class_counts.get(class_name, 0) + 1
print(f"  Calibration distribution: {calib_class_counts}")

# =============================================================================
# STEP 5: Quantize with Balanced Calibration
# =============================================================================
print("\n[5] Quantizing with balanced calibration...")

try:
    ppq_graph = quantize_onnx_model(
        onnx_import_file=ONNX_PATH,
        calib_dataloader=balanced_calib_dataloader,
        calib_steps=100,
        input_shape=[1, 3, 224, 224],
        platform=TARGET_PLATFORM,
        device='cpu'
    )
    print("  [OK] Quantization completed")
except Exception as e:
    print(f"  [ERROR] Quantization failed: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

# =============================================================================
# STEP 6: Inspect Baked Parameters
# =============================================================================
print("\n[6] Inspecting baked parameters...")

baked_vars = []
for var_name, var in ppq_graph.variables.items():
    if hasattr(var, 'is_parameter') and var.is_parameter:
        var_value = var.value
        if hasattr(var_value, 'dtype'):
            print(f"  Variable: {var_name}")
            print(f"    Shape: {var_value.shape}")
            print(f"    Dtype: {var_value.dtype}")
            print(f"    Value range: [{var_value.min():.4f}, {var_value.max():.4f}]")
            baked_vars.append(var_name)
            if len(baked_vars) >= 10:
                print(f"  ... ({len(ppq_graph.variables) - 10} more variables)")
                break

print(f"\n  Total variables: {len(ppq_graph.variables)}")
print(f"  Variables inspected: {len(baked_vars)}")

# =============================================================================
# STEP 7: Test Quantized Model with TorchExecutor
# =============================================================================
print("\n[7] Testing quantized model with TorchExecutor...")

executor = TorchExecutor(graph=ppq_graph, device='cpu')

test_input = torch.from_numpy(img_array)
print(f"  Input shape: {test_input.shape}")
print(f"  Input dtype: {test_input.dtype}")

with torch.no_grad():
    ppq_output = executor.forward(test_input, output_names=['output'])
    ppq_logits = ppq_output[0].numpy()[0]
    print(f"  Output shape: {ppq_logits.shape}")
    print(f"  Output dtype: {ppq_logits.dtype}")
    print(f"  Logits: {ppq_logits}")
    
    ppq_probs = softmax(ppq_logits)
    ppq_pred = np.argmax(ppq_probs)
    print(f"  Probabilities: {ppq_probs}")
    print(f"  Predicted class: {ppq_pred} ({CLASS_ORDER[ppq_pred]})")

# =============================================================================
# STEP 8: Compare ONNX vs PPQ
# =============================================================================
print("\n[8] Comparing ONNX vs PPQ outputs...")

print(f"  ONNX prediction: {onnx_pred} ({CLASS_ORDER[onnx_pred]})")
print(f"  PPQ prediction: {ppq_pred} ({CLASS_ORDER[ppq_pred]})")
print(f"  Logits difference: {np.abs(onnx_logits - ppq_logits).sum():.4f}")
print(f"  Probs difference: {np.abs(onnx_probs - ppq_probs).sum():.4f}")

if onnx_pred == ppq_pred:
    print(f"  [OK] Predictions match")
else:
    print(f"  [WARNING] Predictions differ")

# =============================================================================
# STEP 9: Check Quantization Config
# =============================================================================
print("\n[9] Checking quantization configuration...")

quant_configs = []
for op in ppq_graph.operations:
    if hasattr(op, 'config'):
        config = op.config
        quant_configs.append({
            'op_name': op.name,
            'op_type': op.type,
            'config': str(config)
        })

print(f"  Total operations: {len(ppq_graph.operations)}")
print(f"  Operations with config: {len(quant_configs)}")

for qc in quant_configs[:10]:
    print(f"  {qc['op_name']} ({qc['op_type']}): {qc['config'][:100]}...")

# =============================================================================
# STEP 10: Save Investigation Report
# =============================================================================
print("\n[10] Saving investigation report...")

os.makedirs("model_training/outputs", exist_ok=True)

report = {
    'investigation': 'W8A8 Class Collapse',
    'onnx_baseline': {
        'prediction': int(onnx_pred),
        'class': CLASS_ORDER[onnx_pred],
        'logits': onnx_logits.tolist(),
        'probs': onnx_probs.tolist()
    },
    'ppq_quantized': {
        'prediction': int(ppq_pred),
        'class': CLASS_ORDER[ppq_pred],
        'logits': ppq_logits.tolist(),
        'probs': ppq_probs.tolist()
    },
    'comparison': {
        'logits_diff': float(np.abs(onnx_logits - ppq_logits).sum()),
        'probs_diff': float(np.abs(onnx_probs - ppq_probs).sum()),
        'predictions_match': bool(onnx_pred == ppq_pred)
    },
    'calibration': {
        'total_samples': len(balanced_calib_dataset),
        'distribution': calib_class_counts
    },
    'quantization': {
        'platform': str(TARGET_PLATFORM),
        'total_ops': len(ppq_graph.operations),
        'total_vars': len(ppq_graph.variables),
        'baked_vars': int(54)
    }
}

report_path = "model_training/outputs/espdl_w8a8_investigation_report.json"
with open(report_path, 'w') as f:
    json.dump(report, f, indent=2)

print(f"  Saved: {report_path}")

print("\n" + "=" * 70)
print("INVESTIGATION COMPLETE")
print("=" * 70)
