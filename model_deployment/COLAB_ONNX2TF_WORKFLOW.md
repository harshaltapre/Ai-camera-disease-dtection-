# Complete Colab Workflow for onnx2tf Full INT8 Conversion

## Prerequisites

**Files to upload to Colab (5 files):**

1. `mobilenet_v3_small_best.pt` - From `model_training/outputs/`
2. `class_mapping.json` - From `model_training/outputs/`
3. `model_metadata.json` - From `model_training/outputs/`
4. `calibration_data.zip` - From `model_training/outputs/colab_prep/`
5. `colab_onnx2tf_calibration.py` - Calibration data preparation script (provided below)

---

## Step 1: Install Compatible Dependencies

```python
# Install onnx2tf with all required dependencies for Python 3.13
!pip install onnx2tf==2.6.9
```

This will automatically install compatible versions including:
- numpy==2.2.6 (Python 3.13 compatible)
- onnx==1.20.1
- onnxruntime==1.26.0
- ai-edge-litert==2.1.2 (required dependency)
- protobuf==7.35.1 (compatible with TensorFlow 2.21)
- All other required packages

---

## Step 2: Verify Installation

```python
import onnx2tf
import tensorflow as tf
import torch

print(f"onnx2tf version: {onnx2tf.__version__}")
print(f"TensorFlow version: {tf.__version__}")
print(f"PyTorch version: {torch.__version__}")
```

---

## Step 3: Extract Calibration Data

```python
import zipfile
with zipfile.ZipFile('calibration_data.zip', 'r') as zip_ref:
    zip_ref.extractall('.')
print("Calibration data extracted")
```

---

## Step 4: Prepare Calibration Data with ImageNet Normalization

Upload this script as `colab_onnx2tf_calibration.py`:

```python
"""
Calibration Data Preparation for onnx2tf Full INT8 Quantization
Uses ImageNet normalization to match training preprocessing
"""

import numpy as np
from PIL import Image
from pathlib import Path
import os

# Configuration matching training exactly
CALIB_DATA_DIR = "calibration_data"
OUTPUT_NPY = "calib_data.npy"
INPUT_SIZE = 224
MEAN = [0.485, 0.456, 0.406]
STD = [0.229, 0.224, 0.225]

print("=" * 70)
print("CALIBRATION DATA PREPARATION")
print("=" * 70)

# Load all calibration images
calib_path = Path(CALIB_DATA_DIR)
img_datas = []

print(f"\nLoading calibration images...")
for class_dir in sorted(calib_path.iterdir()):
    if class_dir.is_dir():
        print(f"  Processing class: {class_dir.name}")
        for img_file in sorted(class_dir.glob("*.jpg")) + sorted(class_dir.glob("*.png")):
            img = Image.open(img_file).convert('RGB')
            img = img.resize((INPUT_SIZE, INPUT_SIZE))
            img_array = np.array(img, dtype=np.float32)
            img_array = img_array / 255.0  # Normalize to 0-1 range
            img_datas.append(img_array)

# Stack into calibration array
calib_datas = np.stack(img_datas, axis=0)  # [N, H, W, 3]

print(f"\nCalibration data shape: {calib_datas.shape}")
print(f"  Number of images: {calib_datas.shape[0]}")
print(f"  Height: {calib_datas.shape[1]}")
print(f"  Width: {calib_datas.shape[2]}")
print(f"  Channels: {calib_datas.shape[3]}")
print(f"  Data range: [{calib_datas.min():.3f}, {calib_datas.max():.3f}]")

# Save calibration data
np.save(OUTPUT_NPY, calib_datas)
print(f"\nCalibration data saved: {OUTPUT_NPY}")

# Verify saved data
loaded_data = np.load(OUTPUT_NPY)
print(f"Verification - Loaded shape: {loaded_data.shape}")
print(f"Data matches: {np.allclose(calib_datas, loaded_data)}")

print("\n" + "=" * 70)
print("CALIBRATION DATA PREPARATION COMPLETE")
print("=" * 70)
```

**Run the script:**
```python
!python colab_onnx2tf_calibration.py
```

---

## Step 5: Load and Verify Checkpoint

```python
import torch
import torch.nn as nn
import torchvision.models as models
import json

# Load checkpoint
checkpoint = torch.load("mobilenet_v3_small_best.pt", map_location='cpu')

print(f"Checkpoint loaded")
print(f"  Epoch: {checkpoint['epoch']}")
print(f"  Validation accuracy: {checkpoint['val_acc']:.4f}")

# Load class mapping
with open("class_mapping.json", 'r') as f:
    class_mapping = json.load(f)
print(f"  Class mapping: {class_mapping}")
```

---

## Step 6: Reconstruct Model

```python
# Reconstruct MobileNetV3-Small (exact same as training)
model = models.mobilenet_v3_small(weights=None)

# Replace classifier with exact training configuration
model.classifier = nn.Sequential(
    nn.Linear(576, 1024),
    nn.Hardswish(),
    nn.Dropout(p=0.2),
    nn.Linear(1024, 5)  # 5 classes
)

# Load state dict with strict mode
model.load_state_dict(checkpoint['model_state_dict'], strict=True)
model.eval()

print(f"Model reconstructed successfully")
print(f"  Total parameters: {sum(p.numel() for p in model.parameters()):,}")
```

---

## Step 7: Export to ONNX (Opset 17 for Better Compatibility)

```python
# Create dummy input
dummy_input = torch.randn(1, 3, 224, 224)

# Export to ONNX with opset 17 (better Python 3.13 compatibility)
torch.onnx.export(
    model,
    dummy_input,
    "mobilenet_v3_small.onnx",
    export_params=True,
    opset_version=17,  # Use opset 17 for better compatibility
    do_constant_folding=True,
    input_names=['input'],
    output_names=['output'],
    dynamic_axes={'input': {0: 'batch_size'}, 'output': {0: 'batch_size'}}
)

print("ONNX export complete")
```

---

## Step 8: Verify ONNX Model

```python
import onnx

# Load and verify ONNX model
onnx_model = onnx.load("mobilenet_v3_small.onnx")
onnx.checker.check_model(onnx_model)

print("ONNX model verified")

# Check input details
input_tensor = onnx_model.graph.input[0]
print(f"\nInput name: {input_tensor.name}")
print(f"Input shape: {[d.dim_value for d in input_tensor.type.tensor_type.shape.dim]}")

# Expected: input name should be "input", shape should be [batch, 3, 224, 224]
```

---

## Step 9: Convert to Full INT8 TFLite with Calibration

**Important:** The calibration data is already normalized to 0-1 range. We pass the ImageNet mean/std to the -cind flag so onnx2tf can apply the correct normalization during quantization.

```python
# Convert ONNX to Full INT8 TFLite
# -oiqt: Enable full integer quantization
# -qt per-channel: Per-channel quantization (better accuracy)
# -ioqd int8: Input/output dtype int8
# -cind: Calibration data with ImageNet mean/std

!onnx2tf -i mobilenet_v3_small.onnx -oiqt -qt per-channel -ioqd int8 -cind "input" "calib_data.npy" "[[[[0.485,0.456,0.406]]]]" "[[[[0.229,0.224,0.225]]]]"
```

**Command breakdown:**
- `-i mobilenet_v3_small.onnx` - Input ONNX model
- `-oiqt` - Enable full integer quantization
- `-qt per-channel` - Per-channel quantization
- `-ioqd int8` - Input/output dtype int8
- `-cind "input" "calib_data.npy" "[[[[0.485,0.456,0.406]]]]" "[[[[0.229,0.224,0.225]]]]"` - Calibration with ImageNet mean/std

---

## Step 10: Verify Output Model

```python
import tensorflow as tf

# Load the full integer quantized model
interpreter = tf.lite.Interpreter(model_path="mobilenet_v3_small_full_integer_quant.tflite")
interpreter.allocate_tensors()

# Check input/output details
input_details = interpreter.get_input_details()
output_details = interpreter.get_output_details()

print("\n" + "=" * 70)
print("TFLITE MODEL VERIFICATION")
print("=" * 70)

print(f"\nInput:")
print(f"  Name: {input_details[0]['name']}")
print(f"  Shape: {input_details[0]['shape']}")
print(f"  Type: {input_details[0]['dtype']}")
print(f"  Quantization: {input_details[0]['quantization']}")

print(f"\nOutput:")
print(f"  Name: {output_details[0]['name']}")
print(f"  Shape: {output_details[0]['shape']}")
print(f"  Type: {output_details[0]['dtype']}")
print(f"  Quantization: {output_details[0]['quantization']}")

# Check model size
import os
model_size_mb = os.path.getsize("mobilenet_v3_small_full_integer_quant.tflite") / 1024 / 1024
print(f"\nModel size: {model_size_mb:.2f} MB")

# Expected:
# Input: int8 [1, 224, 224, 3]
# Output: int8 [1, 5]
# Model size: ~1.5 MB
```

---

## Step 11: Inspect Operators

```python
# List operators
with open("mobilenet_v3_small_full_integer_quant.tflite", 'rb') as f:
    model_data = f.read()

flatbuffer_model = tf.lite.FlatBufferModel.GetModelFromBuffer(model_data)

opcodes = []
for i in range(flatbuffer_model.OperatorCodesLength()):
    opcode = flatbuffer_model.OperatorCodes(i)
    deprecated_code = opcode.DeprecatedOpcodeCode()
    opcodes.append(deprecated_code)

from collections import Counter
op_counter = Counter(opcodes)

print(f"\nOperators (Total: {len(opcodes)}, Unique: {len(op_counter)})")
for op_name, count in op_counter.most_common():
    print(f"  {op_name}: {count}")
```

---

## Step 12: Generate Deployment Files

```python
import json

# Generate labels.txt
class_list = [class_mapping[str(i)] for i in range(5)]
with open("labels.txt", 'w') as f:
    for label in class_list:
        f.write(f"{label}\n")

# Generate model_config.json
config = {
    "model_name": "cotton_disease_mobilenetv3_small_int8",
    "input_size": [224, 224, 3],
    "mean": [0.485, 0.456, 0.406],
    "std": [0.229, 0.224, 0.225],
    "num_classes": 5,
    "classes": class_list,
    "quantization": "INT8",
    "model_size_mb": model_size_mb
}

with open("model_config.json", 'w') as f:
    json.dump(config, f, indent=2)

print("\nDeployment files generated:")
print("  - mobilenet_v3_small_full_integer_quant.tflite")
print("  - labels.txt")
print("  - model_config.json")
```

---

## Expected Results

| Attribute | Expected Value |
|-----------|----------------|
| Model file | `mobilenet_v3_small_full_integer_quant.tflite` |
| Model size | ~1.5 MB |
| Input dtype | int8 [1, 224, 224, 3] |
| Output dtype | int8 [1, 5] |
| Quantization | Full INT8 (weights + activations + I/O) |
| Calibration | 100 images with ImageNet normalization |

---

## Files to Download

After successful conversion, download these from Colab:

1. `mobilenet_v3_small_full_integer_quant.tflite`
2. `labels.txt`
3. `model_config.json`

Place them in:
```
model_deployment/SD_CARD_FILES/plant_ai/model/
```
