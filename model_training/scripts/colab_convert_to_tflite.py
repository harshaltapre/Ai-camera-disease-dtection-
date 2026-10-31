"""
Google Colab TFLite Conversion Script (Improved)
================================================

This script converts the trained PyTorch MobileNetV3-Small model to TFLite
format with full INT8 quantization for ESP32-S3 deployment.

Features:
- Strict checkpoint verification
- Exact architecture reconstruction
- Representative calibration dataset (100 images)
- PyTorch vs TFLite prediction comparison
- Complete operator verification
- Detailed model metadata

Instructions:
1. Upload these files to Google Colab:
   - mobilenet_v3_small_best.pt
   - class_mapping.json
   - model_metadata.json
   - calibration_data.zip

2. Run this script in Colab

3. Download the generated files:
   - cotton_disease.tflite
   - labels.txt
   - model_config.json
"""

import torch
import torch.nn as nn
import torchvision.models as models
import torchvision.transforms as transforms
from torch.utils.data import DataLoader, Dataset
from PIL import Image
import json
import numpy as np
import tensorflow as tf
import os
from pathlib import Path

# =============================================================================
# Dependency Versions
# =============================================================================
# This script requires specific versions for compatibility:
# - torch: 2.15.0+ (to match training environment)
# - onnx: 1.16.0+ (for PyTorch → ONNX export)
# - onnx-tf: 1.10.0+ (for ONNX → TensorFlow conversion)
# - tensorflow: 2.15.0+ (for TFLite conversion)
#
# Google Colab typically has recent versions pre-installed.
# If installation fails, try specific versions:
# !pip install torch==2.15.0 torchvision==0.29.2
# !pip install onnx==1.16.0 onnx-tf==1.10.0
# !pip install tensorflow==2.15.0

# =============================================================================
# Install and Verify Dependencies
# =============================================================================
print("=" * 70)
print("VERIFYING DEPENDENCIES")
print("=" * 70)

try:
    import torch
    print(f"✓ PyTorch: {torch.__version__}")
except ImportError:
    print("✗ PyTorch not found. Installing...")
    os.system("pip install torch torchvision")
    import torch

try:
    import onnx
    print(f"✓ ONNX: {onnx.__version__}")
except ImportError:
    print("✗ ONNX not found. Installing...")
    os.system("pip install onnx")
    import onnx

try:
    from onnx_tf.backend import prepare
    print(f"✓ onnx-tf: installed")
except ImportError:
    print("✗ onnx-tf not found. Installing...")
    os.system("pip install onnx-tf")
    from onnx_tf.backend import prepare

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
# Step 2: Verify and Load Checkpoint
# =============================================================================
print("=" * 70)
print("STEP 2: Verify and Load Checkpoint")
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
print(f"  Model state dict keys: {len(checkpoint['model_state_dict'])}")

# Load class mapping
with open(CLASS_MAPPING_PATH, 'r') as f:
    class_mapping = json.load(f)
print(f"  Class mapping: {class_mapping}")

# Load metadata
with open(METADATA_PATH, 'r') as f:
    model_metadata = json.load(f)
print(f"  Model metadata loaded")

# =============================================================================
# Step 3: Reconstruct Exact Architecture
# =============================================================================
print("\n" + "=" * 70)
print("STEP 3: Reconstruct Exact Architecture")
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
print(f"  Trainable parameters: {sum(p.numel() for p in model.parameters() if p.requires_grad):,}")

# Verify architecture structure
print(f"  Classifier structure: {model.classifier}")

# =============================================================================
# Step 4: Load Calibration Dataset
# =============================================================================
print("\n" + "=" * 70)
print("STEP 4: Load Calibration Dataset")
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
# Step 5: Test PyTorch Inference
# =============================================================================
print("\n" + "=" * 70)
print("STEP 5: Test PyTorch Inference")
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
print(f"  Output dtype: {pytorch_output.dtype}")
print(f"  Predicted class: {pytorch_pred.item()}")
print(f"  Prediction confidence: {pytorch_probs[0, pytorch_pred].item():.4f}")
print(f"  Actual class: {sample_class}")

# =============================================================================
# Step 6: Export to ONNX
# =============================================================================
print("\n" + "=" * 70)
print("STEP 6: Export to ONNX")
print("=" * 70)

os.makedirs(OUTPUT_DIR, exist_ok=True)

onnx_path = os.path.join(OUTPUT_DIR, "model.onnx")
dummy_input = torch.randn(1, 3, INPUT_SIZE, INPUT_SIZE)

torch.onnx.export(
    model,
    dummy_input,
    onnx_path,
    export_params=True,
    opset_version=14,
    do_constant_folding=True,
    input_names=['input'],
    output_names=['output'],
    dynamic_axes={'input': {0: 'batch_size'}, 'output': {0: 'batch_size'}}
)

# Verify ONNX
import onnx
onnx_model = onnx.load(onnx_path)
onnx.checker.check_model(onnx_model)

print(f"ONNX model exported: {onnx_path}")
print(f"  Model size: {os.path.getsize(onnx_path) / 1024 / 1024:.2f} MB")

# =============================================================================
# Step 7: Convert ONNX to TensorFlow
# =============================================================================
print("\n" + "=" * 70)
print("STEP 7: Convert ONNX to TensorFlow")
print("=" * 70)

try:
    from onnx_tf.backend import prepare
except ImportError:
    print("Installing onnx-tf...")
    os.system("pip install onnx-tf")
    from onnx_tf.backend import prepare

tf_rep = prepare(onnx_model)
tf_model_path = os.path.join(OUTPUT_DIR, "tf_model")
tf_rep.export_graph(tf_model_path)

print(f"TensorFlow model saved: {tf_model_path}")

# =============================================================================
# Step 8: Convert to INT8 TFLite
# =============================================================================
print("\n" + "=" * 70)
print("STEP 8: Convert to INT8 TFLite")
print("=" * 70)

# Representative dataset for quantization
def representative_dataset():
    for images, _ in calib_loader:
        # Convert PyTorch [B, C, H, W] to TensorFlow [B, H, W, C]
        # Denormalize to 0-255 range for uint8 input
        images_np = images.numpy()
        images_np = images_np.transpose(0, 2, 3, 1)  # BCHW -> BHWC
        images_np = ((images_np * np.array(STD)) + np.array(MEAN)) * 255.0
        images_np = np.clip(images_np, 0, 255).astype(np.uint8)
        yield [images_np]

# Convert
converter = tf.lite.TFLiteConverter.from_saved_model(tf_model_path)
converter.optimizations = [tf.lite.Optimize.DEFAULT]
converter.representative_dataset = representative_dataset
converter.target_spec.supported_ops = [tf.lite.OpsSet.TFLITE_BUILTINS_INT8]
converter.inference_input_type = tf.uint8
converter.inference_output_type = tf.int8

tflite_model = converter.convert()

tflite_path = os.path.join(OUTPUT_DIR, "cotton_disease.tflite")
with open(tflite_path, 'wb') as f:
    f.write(tflite_model)

print(f"TFLite model saved: {tflite_path}")
print(f"  Model size: {len(tflite_model) / 1024 / 1024:.2f} MB")

# =============================================================================
# Step 9: Verify TFLite Model
# =============================================================================
print("\n" + "=" * 70)
print("STEP 9: Verify TFLite Model")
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

# List operators
print(f"\nOperators:")
with open(tflite_path, 'rb') as f:
    model_data = f.read()
flatbuffer_model = tf.lite.FlatBufferModel.GetModelFromBuffer(model_data)
opcodes = [flatbuffer_model.OperatorCodes(i).DeprecatedOpcodeCode()
           for i in range(flatbuffer_model.OperatorCodesLength())]
print(f"  Total operators: {len(opcodes)}")
for i, opcode in enumerate(opcodes):
    print(f"  {i}: {opcode}")

# =============================================================================
# Step 10: Compare PyTorch vs TFLite Predictions
# =============================================================================
print("\n" + "=" * 70)
print("STEP 10: Compare PyTorch vs TFLite Predictions")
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

# Dequantize TFLite output
output_scale = output_details[0]['quantization']['scale']
output_zero_point = output_details[0]['quantization']['zero_point']
tflite_output_float = (tflite_output.astype(np.int32) - output_zero_point) * output_scale
tflite_probs = tf.nn.softmax(tflite_output_float).numpy()
tflite_pred = np.argmax(tflite_probs, axis=1)

print(f"Prediction comparison:")
print(f"  PyTorch predicted: {pytorch_pred.item()} ({class_mapping[str(pytorch_pred.item())]})")
print(f"  TFLite predicted: {tflite_pred[0]} ({class_mapping[str(tflite_pred[0])]})")
print(f"  Class match: {pytorch_pred.item() == tflite_pred[0]}")

# Compare probabilities with tolerance (INT8 quantization causes some numerical differences)
prob_diff = np.abs(pytorch_probs[0].numpy() - tflite_probs[0])
max_prob_diff = np.max(prob_diff)
print(f"  Max probability difference: {max_prob_diff:.4f}")
print(f"  Probability agreement (diff < 0.1): {np.all(prob_diff < 0.1)}")

print(f"\nPyTorch probabilities:")
for i, prob in enumerate(pytorch_probs[0]):
    print(f"  {class_mapping[str(i)]}: {prob:.4f}")

print(f"\nTFLite probabilities (INT8 quantized):")
for i, prob in enumerate(tflite_probs[0]):
    print(f"  {class_mapping[str(i)]}: {prob:.4f} (diff: {prob_diff[i]:.4f})")

# Final verdict
prediction_match = (pytorch_pred.item() == tflite_pred[0]) and np.all(prob_diff < 0.1)
print(f"\nPrediction comparison verdict: {'PASS' if prediction_match else 'FAIL'}")
if not prediction_match:
    print("  WARNING: TFLite predictions differ significantly from PyTorch")
    print("  This may indicate quantization issues or conversion problems")

# =============================================================================
# Step 11: Generate Deployment Files
# =============================================================================
print("\n" + "=" * 70)
print("STEP 11: Generate Deployment Files")
print("=" * 70)

# Generate labels.txt (sorted by index)
labels_path = os.path.join(OUTPUT_DIR, "labels.txt")
class_list = [class_mapping[str(i)] for i in range(NUM_CLASSES)]
with open(labels_path, 'w') as f:
    for label in class_list:
        f.write(f"{label}\n")
print(f"Labels saved: {labels_path}")

# Generate model_config.json
config = {
    "model_name": "cotton_disease_mobilenetv3_small",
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
    "quantization": "INT8",
    "tflite_version": str(tf.__version__),
    "model_size_mb": len(tflite_model) / 1024 / 1024,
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
# Summary
# =============================================================================
print("\n" + "=" * 70)
print("CONVERSION COMPLETE")
print("=" * 70)
print(f"\nGenerated files in {OUTPUT_DIR}:")
print(f"  - cotton_disease.tflite ({len(tflite_model) / 1024 / 1024:.2f} MB)")
print(f"  - labels.txt")
print(f"  - model_config.json")
print(f"\nDownload these files and place in:")
print(f"  model_deployment/SD_CARD_FILES/plant_ai/model/")
print(f"\nPrediction match (PyTorch vs TFLite): {pytorch_pred.item() == tflite_pred[0]}")
