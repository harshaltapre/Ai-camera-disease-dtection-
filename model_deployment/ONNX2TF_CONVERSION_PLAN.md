# onnx2tf Full INT8 Conversion Plan

## Problem Summary

**Current Colab environment:** Python 3.13, TensorFlow 2.21.0, PyTorch 2.11.0

**Blockers:**
- LiteRT tools (ai-edge-torch, litert-torch) don't support Python 3.13
- ONNX-TF 1.10.0 is unmaintained and incompatible with modern versions
- onnx2tf 2.6.9 installed but had dependency conflicts with ai-edge-litert

**Solution:** Use onnx2tf with minimal dependencies, avoiding conflicting packages.

---

## onnx2tf Full INT8 Quantization

### Key Flags

| Flag | Purpose | Value |
|------|---------|-------|
| `-oiqt` | Enable full integer quantization | `True` |
| `-qt` | Quantization type | `per-channel` or `per-tensor` |
| `-ioqd` | Input/output dtype | `int8` (for full INT8) |
| `-cind` | Calibration data path | `.npy` file with mean/std |

### Output Files

When `-oiqt` is enabled, onnx2tf generates:
- `model_integer_quant.tflite` - Weights INT8, I/O float32
- `model_full_integer_quant.tflite` - **Full INT8 (weights + I/O)** ← Target
- `model_integer_quant_with_int16_act.tflite` - INT8 weights, INT16 activations
- `model_full_integer_quant_with_int16_act.tflite` - Full INT16

**We want:** `model_full_integer_quant.tflite`

---

## Clean Installation Plan

### Step 1: Uninstall Conflicting Packages

```python
# Uninstall packages that may cause conflicts
!pip uninstall -y ai-edge-torch litert-torch ai-edge-litert ai-edge-quantizer
```

### Step 2: Install onnx2tf with Minimal Dependencies

```python
# Install onnx2tf without optional TensorFlow dependencies
# to avoid version conflicts
!pip install onnx2tf==2.6.9 --no-deps
!pip install numpy==1.26.4
!pip install onnx==1.20.1
!pip install onnxruntime==1.24.3
!pip install opencv-python==4.11.0.86
!pip install onnxsim-prebuilt==0.4.39.post2
!pip install onnxoptimizer==0.4.2
!pip install onnxscript==0.6.2
!pip install sne4onnx==2.0.1
!pip install sng4onnx==2.0.1
!pip install psutil==5.9.5
!pip install protobuf==4.25.5
!pip install h5py==3.12.1
!pip install ml_dtypes==0.5.1
!pip install flatbuffers==25.12.19
!pip install tqdm==4.67.1
```

### Step 3: Verify Installation

```python
import onnx2tf
print(f"onnx2tf version: {onnx2tf.__version__}")
```

---

## Conversion Commands

### Prerequisites

**Files needed in Colab:**
1. `mobilenet_v3_small_best.pt` - PyTorch checkpoint
2. `class_mapping.json` - Class mapping
3. `model_metadata.json` - Model metadata
4. `calibration_data.zip` - 100 calibration images
5. `colab_onnx2tf_int8_conversion.py` - Calibration data prep script

### Step 1: Export PyTorch to ONNX

```python
import torch
import torch.nn as nn
import torchvision.models as models
import json

# Load checkpoint
checkpoint = torch.load("mobilenet_v3_small_best.pt", map_location='cpu')

# Reconstruct model
model = models.mobilenet_v3_small(weights=None)
model.classifier = nn.Sequential(
    nn.Linear(576, 1024),
    nn.Hardswish(),
    nn.Dropout(p=0.2),
    nn.Linear(1024, 5)
)
model.load_state_dict(checkpoint['model_state_dict'], strict=True)
model.eval()

# Export to ONNX
dummy_input = torch.randn(1, 3, 224, 224)
torch.onnx.export(
    model,
    dummy_input,
    "mobilenet_v3_small.onnx",
    export_params=True,
    opset_version=14,
    do_constant_folding=True,
    input_names=['input'],
    output_names=['output'],
    dynamic_axes={'input': {0: 'batch_size'}, 'output': {0: 'batch_size'}}
)

print("ONNX export complete")
```

### Step 2: Prepare Calibration Data

```python
!python colab_onnx2tf_int8_conversion.py
```

This creates `calib_data.npy` in NHWC format, normalized to 0-1 range.

### Step 3: Convert ONNX to Full INT8 TFLite

```python
!onnx2tf -i mobilenet_v3_small.onnx -oiqt -qt per-channel -ioqd int8 -cind "input" "calib_data.npy" "[[[[0,0,0]]]]" "[[[[1,1,1]]]]"
```

**Command breakdown:**
- `-i mobilenet_v3_small.onnx` - Input ONNX model
- `-oiqt` - Enable full integer quantization
- `-qt per-channel` - Per-channel quantization (better accuracy)
- `-ioqd int8` - Input/output dtype int8
- `-cind "input" "calib_data.npy" "[[[[0,0,0]]]]" "[[[[1,1,1]]]]"` - Calibration data with mean=[0,0,0], std=[1,1,1] (data already normalized to 0-1)

### Step 4: Verify Output

The conversion will generate:
- `mobilenet_v3_small_full_integer_quant.tflite` ← **This is our target model**

---

## Expected Output

### Model Specifications

| Attribute | Expected Value |
|-----------|----------------|
| Model file | `mobilenet_v3_small_full_integer_quant.tflite` |
| Model size | ~1.5 MB (INT8) |
| Input dtype | int8 [1, 224, 224, 3] |
| Output dtype | int8 [1, 5] |
| Quantization | Full INT8 (weights + activations + I/O) |
| Calibration | 100 representative images |

---

## Verification Steps

After conversion, run:

```python
import tensorflow as tf

# Load model
interpreter = tf.lite.Interpreter(model_path="mobilenet_v3_small_full_integer_quant.tflite")
interpreter.allocate_tensors()

# Check input/output
input_details = interpreter.get_input_details()
output_details = interpreter.get_output_details()

print("Input:", input_details[0]['dtype'], input_details[0]['shape'])
print("Output:", output_details[0]['dtype'], output_details[0]['shape'])

# Should show:
# Input: int8 [1, 224, 224, 3]
# Output: int8 [1, 5]
```

---

## Dependency Rationale

### Why No TensorFlow Installation?

onnx2tf has optional TensorFlow dependencies. We avoid installing them to prevent conflicts with Colab's pre-installed TensorFlow 2.21.0.

onnx2tf's built-in quantization uses TensorFlow's converter internally but manages its own dependencies.

### Why Uninstall ai-edge Packages?

These packages have conflicting ai-edge-litert version requirements. Since we only need onnx2tf's ONNX → TFLite conversion, we don't need these additional packages.

---

## Next Steps

1. **Verify this plan** - Check if the installation commands look correct
2. **Run installation** - Execute the clean installation sequence
3. **Run conversion** - Execute the ONNX export and onnx2tf conversion
4. **Verify output** - Check that the model is full INT8
5. **Test predictions** - Compare with original PyTorch model

---

## Risks and Mitigations

| Risk | Mitigation |
|------|------------|
| onnx2tf fails to quantize | Try per-tensor quantization instead of per-channel |
| Calibration data format wrong | Verify .npy shape is [N, H, W, 3] with 0-1 range |
| Input name mismatch | Check ONNX input name with Netron or onnx.helper.printable_graph |
| Full INT8 not supported | Fall back to INT8 weights + FP32 activations (but prefer full INT8) |

---

## Conclusion

This plan uses onnx2tf with minimal dependencies to avoid version conflicts. The key is:
1. Uninstall conflicting ai-edge packages
2. Install onnx2tf with explicit versions
3. Use `-oiqt -ioqd int8` for full INT8 quantization
4. Provide calibration data in .npy format

**Target file:** `mobilenet_v3_small_full_integer_quant.tflite`
