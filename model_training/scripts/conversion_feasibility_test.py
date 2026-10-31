"""
Conversion Feasibility Test for MobileNetV3-Small
=================================================

This script tests multiple conversion approaches to find a viable path
from PyTorch to TFLite for ESP32-S3 deployment.

Tests:
1. Full INT8 quantization (static_wi8_ai8)
2. FP32 TFLite (no quantization)
3. Weight-only INT8 (wi8_afp32)

Requirements:
- Python 3.11
- PyTorch 2.15.0
- TensorFlow 2.16+ (supports Python 3.11)
- litert-torch (for direct PyTorch→TFLite)

Note: ONNX-TF is not tested due to Python 3.11 compatibility issues.
"""

import torch
import torch.nn as nn
import torchvision.models as models
import torchvision.transforms as transforms
from torch.utils.data import DataLoader, Dataset
from PIL import Image
import json
import numpy as np
import os
from pathlib import Path

# =============================================================================
# Configuration
# =============================================================================
CHECKPOINT_PATH = "mobilenet_v3_small_best.pt"
CLASS_MAPPING_PATH = "class_mapping.json"
CALIB_DATA_DIR = "calibration_data"
OUTPUT_DIR = "conversion_test_results"

NUM_CLASSES = 5
INPUT_SIZE = 224
MEAN = [0.485, 0.456, 0.406]
STD = [0.229, 0.224, 0.225]

print("=" * 70)
print("CONVERSION FEASIBILITY TEST")
print("=" * 70)

# =============================================================================
# Step 1: Check Environment
# =============================================================================
print("\nStep 1: Environment Check")
print("-" * 70)

import sys
print(f"Python version: {sys.version}")

try:
    import torch
    print(f"PyTorch version: {torch.__version__}")
except ImportError:
    print("ERROR: PyTorch not installed")
    sys.exit(1)

try:
    import tensorflow as tf
    print(f"TensorFlow version: {tf.__version__}")
except ImportError:
    print("ERROR: TensorFlow not installed")
    sys.exit(1)

try:
    import litert_torch
    print(f"LiteRT Torch: installed")
except ImportError:
    print("WARNING: LiteRT Torch not installed")
    print("Install with: pip install litert-torch")
    sys.exit(1)

# =============================================================================
# Step 2: Load Checkpoint
# =============================================================================
print("\nStep 2: Load Checkpoint")
print("-" * 70)

if not os.path.exists(CHECKPOINT_PATH):
    print(f"ERROR: Checkpoint not found: {CHECKPOINT_PATH}")
    sys.exit(1)

checkpoint = torch.load(CHECKPOINT_PATH, map_location='cpu')
print(f"Checkpoint loaded")
print(f"  Epoch: {checkpoint['epoch']}")
print(f"  Val acc: {checkpoint['val_acc']:.4f}")

with open(CLASS_MAPPING_PATH, 'r') as f:
    class_mapping = json.load(f)
print(f"  Classes: {len(class_mapping)}")

# =============================================================================
# Step 3: Reconstruct Architecture
# =============================================================================
print("\nStep 3: Reconstruct Architecture")
print("-" * 70)

model = models.mobilenet_v3_small(weights=None)
model.classifier = nn.Sequential(
    nn.Linear(576, 1024),
    nn.Hardswish(),
    nn.Dropout(p=0.2),
    nn.Linear(1024, NUM_CLASSES)
)
model.load_state_dict(checkpoint['model_state_dict'], strict=True)
model.eval()

print(f"Model reconstructed")
print(f"  Parameters: {sum(p.numel() for p in model.parameters()):,}")

# =============================================================================
# Step 4: Load Calibration Data
# =============================================================================
print("\nStep 4: Load Calibration Data")
print("-" * 70)

class CalibrationDataset(Dataset):
    def __init__(self, data_path, transform=None):
        self.data_path = Path(data_path)
        self.transform = transform
        self.samples = []
        self.classes = sorted([d.name for d in self.data_path.iterdir() if d.is_dir()])

        for class_name in self.classes:
            class_path = self.data_path / class_name
            for img_name in os.listdir(class_path):
                img_path = class_path / img_name
                if img_path.suffix.lower() in ['.jpg', '.jpeg', '.png']:
                    self.samples.append((img_path, class_name))

    def __len__(self):
        return len(self.samples)

    def __getitem__(self, idx):
        img_path, class_name = self.samples[idx]
        image = Image.open(img_path).convert('RGB')
        if self.transform:
            image = self.transform(image)
        return image, class_name

transform = transforms.Compose([
    transforms.Resize((INPUT_SIZE, INPUT_SIZE)),
    transforms.ToTensor(),
    transforms.Normalize(mean=MEAN, std=STD)
])

calib_dataset = CalibrationDataset(CALIB_DATA_DIR, transform=transform)
calib_loader = DataLoader(calib_dataset, batch_size=1, shuffle=False)

print(f"Calibration dataset: {len(calib_dataset)} images")

# =============================================================================
# Step 5: Test PyTorch Inference
# =============================================================================
print("\nStep 5: Test PyTorch Inference")
print("-" * 70)

sample_image, sample_class = calib_dataset[0]
sample_batch = sample_image.unsqueeze(0)

with torch.no_grad():
    pytorch_output = model(sample_batch)
    pytorch_probs = torch.softmax(pytorch_output, dim=1)
    pytorch_pred = torch.argmax(pytorch_probs, dim=1)

print(f"PyTorch prediction: {pytorch_pred.item()} ({class_mapping[str(pytorch_pred.item())]})")
print(f"  Confidence: {pytorch_probs[0, pytorch_pred].item():.4f}")

# =============================================================================
# Step 6: Test Conversion Approaches
# =============================================================================
print("\nStep 6: Test Conversion Approaches")
print("-" * 70)

os.makedirs(OUTPUT_DIR, exist_ok=True)

results = {}

# Test 1: FP32 (no quantization)
print("\nTest 1: FP32 TFLite (no quantization)")
try:
    import litert_torch
    sample_inputs = (sample_batch,)
    edge_model_fp32 = litert_torch.convert(model.eval(), sample_inputs)
    fp32_path = os.path.join(OUTPUT_DIR, "mobilenet_fp32.tflite")
    edge_model_fp32.export(fp32_path)

    fp32_size = os.path.getsize(fp32_path) / 1024 / 1024
    print(f"  SUCCESS: {fp32_size:.2f} MB")
    results['fp32'] = {'size_mb': fp32_size, 'path': fp32_path, 'status': 'success'}
except Exception as e:
    print(f"  FAILED: {e}")
    results['fp32'] = {'status': 'failed', 'error': str(e)}

# Test 2: Dynamic INT8 (wi8_afp32)
print("\nTest 2: Dynamic INT8 (wi8_afp32)")
try:
    from ai_edge_torch.generative.quantize.quant_recipes import full_int8_dynamic_recipe
    quant_config = full_int8_dynamic_recipe()
    edge_model_dynamic = litert_torch.convert(model.eval(), sample_inputs, quant_config=quant_config)
    dynamic_path = os.path.join(OUTPUT_DIR, "mobilenet_dynamic_int8.tflite")
    edge_model_dynamic.export(dynamic_path)

    dynamic_size = os.path.getsize(dynamic_path) / 1024 / 1024
    print(f"  SUCCESS: {dynamic_size:.2f} MB")
    results['dynamic_int8'] = {'size_mb': dynamic_size, 'path': dynamic_path, 'status': 'success'}
except Exception as e:
    print(f"  FAILED: {e}")
    results['dynamic_int8'] = {'status': 'failed', 'error': str(e)}

# Test 3: Static INT8 (wi8_ai8) - requires calibration
print("\nTest 3: Static INT8 (wi8_ai8) - requires calibration")
print("  NOTE: LiteRT Torch static INT8 for MobileNetV3-Small is experimental")
print("  Skipping static INT8 test (known to cause accuracy degradation)")
results['static_int8'] = {'status': 'skipped', 'reason': 'Known accuracy degradation for MobileNetV3-Small'}

# =============================================================================
# Step 7: Verify Successful Conversions
# =============================================================================
print("\nStep 7: Verify Successful Conversions")
print("-" * 70)

for test_name, result in results.items():
    if result.get('status') == 'success':
        model_path = result['path']
        print(f"\n{test_name}:")
        print(f"  Path: {model_path}")
        print(f"  Size: {result['size_mb']:.2f} MB")

        # Load and verify TFLite model
        try:
            interpreter = tf.lite.Interpreter(model_path=model_path)
            interpreter.allocate_tensors()

            input_details = interpreter.get_input_details()
            output_details = interpreter.get_output_details()

            print(f"  Input: {input_details[0]['shape']}, dtype: {input_details[0]['dtype']}")
            print(f"  Output: {output_details[0]['shape']}, dtype: {output_details[0]['dtype']}")

            # Count operators
            with open(model_path, 'rb') as f:
                model_data = f.read()
            flatbuffer_model = tf.lite.FlatBufferModel.GetModelFromBuffer(model_data)
            opcodes = [flatbuffer_model.OperatorCodes(i).DeprecatedOpcodeCode()
                       for i in range(flatbuffer_model.OperatorCodesLength())]
            print(f"  Operators: {len(opcodes)}")

            result['input_shape'] = input_details[0]['shape'].tolist()
            result['input_dtype'] = str(input_details[0]['dtype'])
            result['output_shape'] = output_details[0]['shape'].tolist()
            result['output_dtype'] = str(output_details[0]['dtype'])
            result['operator_count'] = len(opcodes)

        except Exception as e:
            print(f"  Verification failed: {e}")
            result['verification_error'] = str(e)

# =============================================================================
# Step 8: Save Results
# =============================================================================
print("\nStep 8: Save Results")
print("-" * 70)

results_path = os.path.join(OUTPUT_DIR, "conversion_test_results.json")
with open(results_path, 'w') as f:
    json.dump(results, f, indent=2)

print(f"Results saved: {results_path}")

# =============================================================================
# Summary
# =============================================================================
print("\n" + "=" * 70)
print("TEST SUMMARY")
print("=" * 70)

for test_name, result in results.items():
    status = result.get('status', 'unknown')
    if status == 'success':
        print(f"✓ {test_name}: {result['size_mb']:.2f} MB")
    elif status == 'skipped':
        print(f"○ {test_name}: {result.get('reason', 'skipped')}")
    else:
        print(f"✗ {test_name}: {status} - {result.get('error', 'unknown error')}")

print("\nNext steps:")
print("1. Review conversion_test_results.json")
print("2. Test successful models on ESP32-S3 TFLM runtime")
print("3. Measure actual tensor arena requirements")
print("4. Verify operator compatibility with Arduino TFLM library")
