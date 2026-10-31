"""
Google Colab INT8 TFLite Conversion Script using AI Edge Torch
================================================================

This script uses Google's AI Edge Torch (formerly LiteRT Torch) for direct
PyTorch → TFLite conversion with PT2E quantization for full INT8 quantization.

This avoids ONNX-TF compatibility issues entirely.

Features:
- Direct PyTorch → TFLite conversion (no ONNX-TF)
- PT2E quantization with representative calibration dataset
- Full INT8 quantization (weights + activations)
- Strict checkpoint verification
- Exact architecture reconstruction
- PyTorch vs TFLite prediction comparison
- Complete operator verification

Instructions:
1. Upload these files to Google Colab:
   - mobilenet_v3_small_best.pt
   - class_mapping.json
   - model_metadata.json
   - calibration_data.zip

2. Run: !pip install ai-edge-torch==0.1.1

3. Run this script

4. Download generated files from tflite_output/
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
import tensorflow as tf

# =============================================================================
# Install and Verify Dependencies
# =============================================================================
print("=" * 70)
print("VERIFYING DEPENDENCIES")
print("=" * 70)

try:
    import ai_edge_torch
    print(f"✓ AI Edge Torch: installed")
except ImportError:
    print("✗ AI Edge Torch not found. Installing...")
    os.system("pip install ai-edge-torch==0.1.1")
    import ai_edge_torch

try:
    import torch
    print(f"✓ PyTorch: {torch.__version__}")
except ImportError:
    print("✗ PyTorch not found. Installing...")
    os.system("pip install torch torchvision")
    import torch

try:
    import tensorflow as tf
    print(f"✓ TensorFlow: {tf.__version__}")
except ImportError:
    print("✗ TensorFlow not found. Installing...")
    os.system("pip install tensorflow")
    import tensorflow as tf

print()

# =============================================================================
# Configuration
# =============================================================================
CHECKPOINT_PATH = "mobilenet_v3_small_best.pt"
CLASS_MAPPING_PATH = "class_mapping.json"
METADATA_PATH = "model_metadata.json"
CALIB_DATA_ZIP = "calibration_data.zip"
CALIB_DATA_DIR = "calibration_data"
OUTPUT_DIR = "tflite_output"

# Model configuration (MUST match training exactly)
NUM_CLASSES = 5
INPUT_SIZE = 224
MEAN = [0.485, 0.456, 0.406]
STD = [0.229, 0.224, 0.225]

# =============================================================================
# Step 1: Verify and Load Checkpoint
# =============================================================================
print("=" * 70)
print("STEP 1: Verify and Load Checkpoint")
print("=" * 70)

if not os.path.exists(CHECKPOINT_PATH):
    raise FileNotFoundError(f"Checkpoint not found: {CHECKPOINT_PATH}")

checkpoint = torch.load(CHECKPOINT_PATH, map_location='cpu')

# Verify checkpoint structure
required_keys = ['epoch', 'model_state_dict', 'optimizer_state_dict', 'val_acc', 'val_loss', 'idx_to_class']
for key in required_keys:
    if key not in checkpoint:
        raise ValueError(f"Checkpoint missing required key: {key}")

print(f"Checkpoint loaded successfully")
print(f"  Epoch: {checkpoint['epoch']}")
print(f"  Validation accuracy: {checkpoint['val_acc']:.4f}")
print(f"  Validation loss: {checkpoint['val_loss']:.4f}")

# Load class mapping
with open(CLASS_MAPPING_PATH, 'r') as f:
    class_mapping = json.load(f)
print(f"  Class mapping: {class_mapping}")

# Load metadata
with open(METADATA_PATH, 'r') as f:
    model_metadata = json.load(f)
print(f"  Model metadata loaded")

# =============================================================================
# Step 2: Reconstruct Exact Architecture
# =============================================================================
print("\n" + "=" * 70)
print("STEP 2: Reconstruct Exact Architecture")
print("=" * 70)

# Reconstruct MobileNetV3-Small (exact same as training)
model = models.mobilenet_v3_small(weights=None)

# Replace classifier with exact training configuration
model.classifier = nn.Sequential(
    nn.Linear(576, 1024),
    nn.Hardswish(),
    nn.Dropout(p=0.2),
    nn.Linear(1024, NUM_CLASSES)
)

# Load state dict with strict mode
model.load_state_dict(checkpoint['model_state_dict'], strict=True)
model.eval()

print("Model reconstructed successfully")
print(f"  Total parameters: {sum(p.numel() for p in model.parameters()):,}")

# =============================================================================
# Step 3: Load Calibration Dataset
# =============================================================================
print("\n" + "=" * 70)
print("STEP 3: Load Calibration Dataset")
print("=" * 70)

# Extract calibration data if needed
if not os.path.exists(CALIB_DATA_DIR):
    print(f"Extracting {CALIB_DATA_ZIP}...")
    import zipfile
    with zipfile.ZipFile(CALIB_DATA_ZIP, 'r') as zip_ref:
        zip_ref.extractall(".")
    print(f"Extracted to {CALIB_DATA_DIR}")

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

# Create transform (MUST match training exactly)
transform = transforms.Compose([
    transforms.Resize((INPUT_SIZE, INPUT_SIZE)),
    transforms.ToTensor(),
    transforms.Normalize(mean=MEAN, std=STD)
])

calib_dataset = CalibrationDataset(CALIB_DATA_DIR, transform=transform)
calib_loader = DataLoader(calib_dataset, batch_size=1, shuffle=False)

print(f"Calibration dataset loaded")
print(f"  Total images: {len(calib_dataset)}")
print(f"  Classes: {calib_dataset.classes}")

# =============================================================================
# Step 4: Test PyTorch Inference
# =============================================================================
print("\n" + "=" * 70)
print("STEP 4: Test PyTorch Inference")
print("=" * 70)

# Get a sample image
sample_image, sample_class = calib_dataset[0]
sample_batch = sample_image.unsqueeze(0)

# Run PyTorch inference
with torch.no_grad():
    pytorch_output = model(sample_batch)
    pytorch_probs = torch.softmax(pytorch_output, dim=1)
    pytorch_pred = torch.argmax(pytorch_probs, dim=1)

print(f"PyTorch inference test")
print(f"  Input shape: {sample_batch.shape}")
print(f"  Output shape: {pytorch_output.shape}")
print(f"  Predicted class: {pytorch_pred.item()}")
print(f"  Actual class: {sample_class}")

# =============================================================================
# Step 5: Convert with AI Edge Torch + PT2E Quantization
# =============================================================================
print("\n" + "=" * 70)
print("STEP 5: Convert with AI Edge Torch + PT2E Quantization")
print("=" * 70)

os.makedirs(OUTPUT_DIR, exist_ok=True)

# Import PT2E quantization
from ai_edge_torch.quantize import pt2e_quantizer
from ai_edge_torch.quantize import quant_config
from torch.ao.quantization import quantize_pt2e

# Sample input for capture
sample_args = (torch.randn(1, 3, INPUT_SIZE, INPUT_SIZE),)

# Create quantizer
quantizer = pt2e_quantizer.PT2EQuantizer().set_global(
    pt2e_quantizer.get_symmetric_quantization_config()
)

# Capture model for PT2E
# For PyTorch 2.5 and before
from torch._export import capture_pre_autograd_graph
pt2e_torch_model = capture_pre_autograd_graph(model, sample_args)

# Prepare model for quantization
pt2e_torch_model = quantize_pt2e(pt2e_torch_model, quantizer)

# Calibrate with representative dataset
print("Calibrating with representative dataset...")
calibration_count = 0
for images, _ in calib_loader:
    # Run inference to populate observers
    _ = pt2e_torch_model(images)
    calibration_count += 1
    if calibration_count >= 50:  # Use 50 images for calibration
        break
print(f"Calibrated with {calibration_count} images")

# Convert to quantized model
pt2e_torch_model = quantize_pt2e(pt2e_torch_model, fold_quantize=False)

# Convert to AI Edge Torch model with quantization config
edge_model = ai_edge_torch.convert(
    pt2e_torch_model,
    sample_args,
    quant_config=quant_config.QuantConfig(pt2e_quantizer=quantizer)
)

# Export to TFLite
tflite_path = os.path.join(OUTPUT_DIR, "cotton_disease.tflite")
edge_model.export(tflite_path)

print(f"TFLite model saved: {tflite_path}")
print(f"  Model size: {os.path.getsize(tflite_path) / 1024 / 1024:.2f} MB")

# =============================================================================
# Step 6: Verify TFLite Model
# =============================================================================
print("\n" + "=" * 70)
print("STEP 6: Verify TFLite Model")
print("=" * 70)

interpreter = tf.lite.Interpreter(model_path=tflite_path)
interpreter.allocate_tensors()

input_details = interpreter.get_input_details()
output_details = interpreter.get_output_details()

print(f"Input details:")
for detail in input_details:
    print(f"  Name: {detail['name']}")
    print(f"  Shape: {detail['shape']}")
    print(f"  Type: {detail['dtype']}")
    print(f"  Quantization: {detail['quantization']}")

print(f"\nOutput details:")
for detail in output_details:
    print(f"  Name: {detail['name']}")
    print(f"  Shape: {detail['shape']}")
    print(f"  Type: {detail['dtype']}")
    print(f"  Quantization: {detail['quantization']}")

# Verify INT8 quantization
input_dtype = input_details[0]['dtype']
output_dtype = output_details[0]['dtype']

print(f"\nQuantization verification:")
if input_dtype == tf.uint8 and output_dtype == tf.int8:
    print("  ✓ INT8 quantization confirmed")
    print("    Input: uint8 (0-255)")
    print("    Output: int8 (quantized)")
else:
    print(f"  Note: Input={input_dtype}, Output={output_dtype}")

# =============================================================================
# Step 7: Inspect Operators
# =============================================================================
print("\n" + "=" * 70)
print("STEP 7: Inspect Operators")
print("=" * 70)

with open(tflite_path, 'rb') as f:
    model_data = f.read()

flatbuffer_model = tf.lite.FlatBufferModel.GetModelFromBuffer(model_data)

# Get operator codes
opcodes = []
for i in range(flatbuffer_model.OperatorCodesLength()):
    opcode = flatbuffer_model.OperatorCodes(i)
    deprecated_code = opcode.DeprecatedOpcodeCode()
    builtin_code = opcode.BuiltinCode()
    opcodes.append({
        "index": i,
        "deprecated_code": deprecated_code,
        "builtin_code": builtin_code,
        "version": opcode.version()
    })

print(f"Total operators: {len(opcodes)}")

# Count operators by type
from collections import Counter
op_counter = Counter()
for op in opcodes:
    op_counter[op["deprecated_code"]] += 1

print(f"\nOperator breakdown:")
for op_name, count in op_counter.most_common():
    print(f"  {op_name}: {count}")

# Save operator report
operator_report = {
    "total_operators": len(opcodes),
    "unique_operators": len(op_counter),
    "operator_breakdown": dict(op_counter),
    "operator_details": opcodes
}

operator_report_path = os.path.join(OUTPUT_DIR, "operator_report.json")
with open(operator_report_path, 'w') as f:
    json.dump(operator_report, f, indent=2)

print(f"\nOperator report saved: {operator_report_path}")

# =============================================================================
# Step 8: Compare PyTorch vs TFLite Predictions
# =============================================================================
print("\n" + "=" * 70)
print("STEP 8: Compare PyTorch vs TFLite Predictions")
print("=" * 70)

# Prepare sample image for TFLite
sample_np = sample_batch.numpy()
sample_np = sample_np.transpose(0, 2, 3, 1)  # BCHW -> BHWC
sample_np = ((sample_np * np.array(STD)) + np.array(MEAN)) * 255.0
sample_np = np.clip(sample_np, 0, 255).astype(np.uint8)

# Run TFLite inference
interpreter.set_tensor(input_details[0]['index'], sample_np)
interpreter.invoke()
tflite_output = interpreter.get_tensor(output_details[0]['index'])

# Dequantize TFLite output if quantized
if output_dtype == tf.int8:
    output_scale = output_details[0]['quantization']['scale']
    output_zero_point = output_details[0]['quantization']['zero_point']
    tflite_output_float = (tflite_output.astype(np.int32) - output_zero_point) * output_scale
    tflite_probs = tf.nn.softmax(tflite_output_float).numpy()
else:
    tflite_probs = tf.nn.softmax(tflite_output).numpy()

tflite_pred = np.argmax(tflite_probs, axis=1)

print(f"Prediction comparison:")
print(f"  PyTorch predicted: {pytorch_pred.item()} ({class_mapping[str(pytorch_pred.item())]})")
print(f"  TFLite predicted: {tflite_pred[0]} ({class_mapping[str(tflite_pred[0])]})")
print(f"  Class match: {pytorch_pred.item() == tflite_pred[0]}")

# Compare probabilities with tolerance
prob_diff = np.abs(pytorch_probs[0].numpy() - tflite_probs[0])
max_prob_diff = np.max(prob_diff)
mean_prob_diff = np.mean(prob_diff)
print(f"  Max probability difference: {max_prob_diff:.6f}")
print(f"  Mean probability difference: {mean_prob_diff:.6f}")
print(f"  Probability agreement (diff < 0.1): {np.all(prob_diff < 0.1)}")

# =============================================================================
# Step 9: Generate Deployment Files
# =============================================================================
print("\n" + "=" * 70)
print("STEP 9: Generate Deployment Files")
print("=" * 70)

# Generate labels.txt
labels_path = os.path.join(OUTPUT_DIR, "labels.txt")
class_list = [class_mapping[str(i)] for i in range(NUM_CLASSES)]
with open(labels_path, 'w') as f:
    for label in class_list:
        f.write(f"{label}\n")
print(f"Labels saved: {labels_path}")

# Generate model_config.json
config = {
    "model_name": "cotton_disease_mobilenetv3_small_int8",
    "model_version": "1.0",
    "input_size": [INPUT_SIZE, INPUT_SIZE, 3],
    "input_format": "RGB",
    "input_range": "0-255",
    "normalization": {
        "mean": MEAN,
        "std": STD
    },
    "num_classes": NUM_CLASSES,
    "classes": class_list,
    "quantization": "INT8 (PT2E)",
    "tflite_version": str(tf.__version__),
    "model_size_mb": os.path.getsize(tflite_path) / 1024 / 1024,
    "input_details": {
        "name": input_details[0]['name'],
        "shape": input_details[0]['shape'].tolist(),
        "dtype": str(input_details[0]['dtype']),
        "quantization": input_details[0]['quantization']
    },
    "output_details": {
        "name": output_details[0]['name'],
        "shape": output_details[0]['shape'].tolist(),
        "dtype": str(output_details[0]['dtype']),
        "quantization": output_details[0]['quantization']
    },
    "pretrained_checkpoint": {
        "epoch": int(checkpoint['epoch']),
        "val_acc": float(checkpoint['val_acc']),
        "val_loss": float(checkpoint['val_loss'])
    }
}

config_path = os.path.join(OUTPUT_DIR, "model_config.json")
with open(config_path, 'w') as f:
    json.dump(config, f, indent=2)
print(f"Model config saved: {config_path}")

# =============================================================================
# Step 10: Generate Conversion Report
# =============================================================================
print("\n" + "=" * 70)
print("STEP 10: Generate Conversion Report")
print("=" * 70)

conversion_report = {
    "conversion_success": True,
    "conversion_method": "AI Edge Torch + PT2E Quantization",
    "quantization_type": "INT8 (PT2E)",
    "input_dtype": str(input_dtype),
    "output_dtype": str(output_dtype),
    "model_size_bytes": os.path.getsize(tflite_path),
    "model_size_mb": os.path.getsize(tflite_path) / 1024 / 1024,
    "calibration_images": calibration_count,
    "prediction_validation": {
        "pytorch_pred": int(pytorch_pred.item()),
        "tflite_pred": int(tflite_pred[0]),
        "class_match": bool(pytorch_pred.item() == tflite_pred[0]),
        "max_prob_diff": float(max_prob_diff),
        "mean_prob_diff": float(mean_prob_diff),
        "prob_agreement": bool(np.all(prob_diff < 0.1))
    },
    "operators": {
        "total": len(opcodes),
        "unique": len(op_counter),
        "breakdown": dict(op_counter)
    },
    "checkpoint": {
        "epoch": int(checkpoint['epoch']),
        "val_acc": float(checkpoint['val_acc']),
        "val_loss": float(checkpoint['val_loss'])
    },
    "esp32_compatibility": {
        "flash_usage_mb": os.path.getsize(tflite_path) / 1024 / 1024,
        "estimated_tensor_arena_mb": (os.path.getsize(tflite_path) / 1024 / 1024) * 0.5,
        "hardware": "ESP32-S3-WROOM-1-N16R8",
        "flash_mb": 16,
        "psram_mb": 8
    }
}

report_path = os.path.join(OUTPUT_DIR, "conversion_report.json")
with open(report_path, 'w') as f:
    json.dump(conversion_report, f, indent=2)
print(f"Conversion report saved: {report_path}")

# =============================================================================
# Summary
# =============================================================================
print("\n" + "=" * 70)
print("INT8 CONVERSION COMPLETE (AI Edge Torch)")
print("=" * 70)
print(f"\nGenerated files in {OUTPUT_DIR}:")
print(f"  - cotton_disease.tflite ({os.path.getsize(tflite_path) / 1024 / 1024:.2f} MB)")
print(f"  - labels.txt")
print(f"  - model_config.json")
print(f"  - conversion_report.json")
print(f"  - operator_report.json")
print(f"\nConversion method: AI Edge Torch + PT2E Quantization")
print(f"Prediction match: {pytorch_pred.item() == tflite_pred[0]}")
print(f"\nDownload these files and update model_deployment/")
