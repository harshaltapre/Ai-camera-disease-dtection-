# Complete onnx2tf Full INT8 Conversion Workflow (Corrected)

## Critical Fix

**The error "unrecognized arguments: int8" was caused by using `-ioqd` instead of `-iqd`.**

**Correct flags:**
- `-iqd` : Input quant dtype (int8, uint8, or float32)
- `-oqd` : Output quant dtype (int8, uint8, or float32)

---

## Files to Upload to Colab (6 files)

1. `mobilenet_v3_small_best.pt` - From `model_training/outputs/`
2. `class_mapping.json` - From `model_training/outputs/`
3. `model_metadata.json` - From `model_training/outputs/`
4. `calibration_data.zip` - From `model_training/outputs/colab_prep/`
5. `colab_onnx2tf_calibration.py` - From `model_training/scripts/`
6. `verify_tflite_model.py` - From `model_training/scripts/` (new verification script)

---

## Complete Execution Sequence

### Cell 1: Install onnx2tf with all dependencies
```python
!pip install onnx2tf==2.6.9
```

### Cell 2: Verify installation
```python
import onnx2tf
import tensorflow as tf
import torch
print(f"onnx2tf version: {onnx2tf.__version__}")
print(f"TensorFlow version: {tf.__version__}")
print(f"PyTorch version: {torch.__version__}")
```

### Cell 3: Extract calibration data
```python
import zipfile
with zipfile.ZipFile('calibration_data.zip', 'r') as zip_ref:
    zip_ref.extractall('.')
print("Calibration data extracted")
```

### Cell 4: Prepare calibration data
```python
!python colab_onnx2tf_calibration.py
```

Expected output:
```
Calibration data shape: (100, 224, 224, 3)
Number of images: 100
Data range: [0.000, 1.000]
Calibration data saved: calib_data.npy
```

### Cell 5: Load checkpoint
```python
import torch
import torch.nn as nn
import torchvision.models as models
import json

checkpoint = torch.load("mobilenet_v3_small_best.pt", map_location='cpu')
print(f"Checkpoint loaded - Epoch: {checkpoint['epoch']}, Val Acc: {checkpoint['val_acc']:.4f}")

with open("class_mapping.json", 'r') as f:
    class_mapping = json.load(f)
print(f"Class mapping: {class_mapping}")
```

### Cell 6: Reconstruct model
```python
model = models.mobilenet_v3_small(weights=None)
model.classifier = nn.Sequential(
    nn.Linear(576, 1024),
    nn.Hardswish(),
    nn.Dropout(p=0.2),
    nn.Linear(1024, 5)
)
model.load_state_dict(checkpoint['model_state_dict'], strict=True)
model.eval()
print(f"Model reconstructed - Parameters: {sum(p.numel() for p in model.parameters()):,}")
```

### Cell 7: Export to ONNX (opset 17)
```python
dummy_input = torch.randn(1, 3, 224, 224)
torch.onnx.export(
    model, dummy_input, "mobilenet_v3_small.onnx",
    export_params=True, opset_version=17,
    do_constant_folding=True,
    input_names=['input'], output_names=['output'],
    dynamic_axes={'input': {0: 'batch_size'}, 'output': {0: 'batch_size'}}
)
print("ONNX export complete")
```

### Cell 8: Verify ONNX model
```python
import onnx
onnx_model = onnx.load("mobilenet_v3_small.onnx")
onnx.checker.check_model(onnx_model)
input_tensor = onnx_model.graph.input[0]
print(f"Input name: {input_tensor.name}")
print(f"Input shape: {[d.dim_value for d in input_tensor.type.tensor_type.shape.dim]}")
print(f"Input dtype: {input_tensor.type.tensor_type.elem_type}")
```

Expected:
```
Input name: input
Input shape: [0, 3, 224, 224]  # 0 = dynamic batch
Input dtype: 1  # ONNX TENSOR_FLOAT32
```

### Cell 9: Convert to Full INT8 TFLite (CORRECTED COMMAND)
```python
!onnx2tf -i mobilenet_v3_small.onnx -oiqt -qt per-channel -iqd int8 -oqd int8 -cind "input" "calib_data.npy" "[[[[0.485,0.456,0.406]]]]" "[[[[0.229,0.224,0.225]]]]"
```

**Command breakdown:**
- `-i mobilenet_v3_small.onnx` - Input ONNX model
- `-oiqt` - Enable full integer quantization
- `-qt per-channel` - Per-channel quantization
- `-iqd int8` - **Input quant dtype int8** (was wrong: -ioqd)
- `-oqd int8` - Output quant dtype int8
- `-cind "input" "calib_data.npy" "[[[[0.485,0.456,0.406]]]]" "[[[[0.229,0.224,0.225]]]]"` - Calibration with ImageNet mean/std

**Expected output files:**
- `mobilenet_v3_small_float32.tflite` - FP32 baseline
- `mobilenet_v3_small_integer_quant.tflite` - Weights INT8, I/O float32
- `mobilenet_v3_small_full_integer_quant.tflite` - **Full INT8 (target)**

### Cell 10: Verify TFLite model
```python
import os
interpreter = tf.lite.Interpreter(model_path="mobilenet_v3_small_full_integer_quant.tflite")
interpreter.allocate_tensors()
input_details = interpreter.get_input_details()
output_details = interpreter.get_output_details()
print(f"Input: {input_details[0]['dtype']} {input_details[0]['shape']}")
print(f"Output: {output_details[0]['dtype']} {output_details[0]['shape']}")
print(f"Model size: {os.path.getsize('mobilenet_v3_small_full_integer_quant.tflite') / 1024 / 1024:.2f} MB")
```

**Expected:**
```
Input: <dtype: 'int8'> [1, 224, 224, 3]
Output: <dtype: 'int8'> [1, 5]
Model size: ~1.5 MB (not 5.91 MB)
```

### Cell 11: Run complete verification
```python
!python verify_tflite_model.py
```

This will generate:
- `verification_reports/decoded_operator_report.json`
- `verification_reports/actual_operator_report.json`

### Cell 12: Inspect operators
```python
import json
with open('verification_reports/decoded_operator_report.json', 'r') as f:
    report = json.load(f)

print(f"Total operators: {report['operators']['total_operators']}")
print(f"Unique operators: {report['operators']['unique_operators']}")
print(f"\nOperator breakdown:")
for op_name, count in report['operators']['operator_breakdown'].items():
    print(f"  {op_name}: {count}")
```

### Cell 13: Compare with previous FP32 operators
```python
previous_operators = {
    "CONV_2D": 41,
    "HARD_SWISH": 19,
    "MUL": 18,
    "DEPTHWISE_CONV_2D": 11,
    "MEAN": 10,
    "ADD": 6,
    "PAD": 5,
    "FULLY_CONNECTED": 2,
    "TRANSPOSE": 1
}

print("Previous FP32 operator counts:")
for op, count in previous_operators.items():
    print(f"  {op}: {count}")

print("\nNew INT8 operator counts:")
for op_name, count in report['operators']['operator_breakdown'].items():
    print(f"  {op_name}: {count}")
```

---

## Expected Results

| Attribute | Expected Value |
|-----------|----------------|
| Model file | `mobilenet_v3_small_full_integer_quant.tflite` |
| Model size | ~1.5 MB (not 5.91 MB) |
| Input dtype | int8 [1, 224, 224, 3] |
| Output dtype | int8 [1, 5] |
| Quantization | Full INT8 |
| Operators | Same 9 types as FP32 |
| HARD_SWISH | Present (19 occurrences) |
| TRANSPOSE | Present (1 occurrence) |
| FULLY_CONNECTED | Present (2 occurrences, version 5) |

---

## Critical Verification Points

1. **Model size must be ~1.5 MB** (not 5.91 MB FP32)
2. **Input/Output must be int8** (not float32)
3. **Operators must match FP32 version** (9 unique types)
4. **HARD_SWISH must be present** (TFLM supports it)
5. **TRANSPOSE must be present** (TFLM supports it)
6. **FULLY_CONNECTED version 5** (check TFLM compatibility)

---

## If Conversion Fails

If the command still fails, check:
1. ONNX input name matches `-cind` argument (should be "input")
2. Calibration data file exists and has shape [100, 224, 224, 3]
3. ONNX model input dtype is float32 (required for INT8 quantization)

---

## Next Steps After Successful Conversion

1. Download `mobilenet_v3_small_full_integer_quant.tflite`
2. Review `verification_reports/decoded_operator_report.json`
3. Compare operators with TFLM library documentation
4. Estimate tensor arena for ESP32-S3 (8 MB PSRAM)
5. Only then proceed to Arduino firmware integration
