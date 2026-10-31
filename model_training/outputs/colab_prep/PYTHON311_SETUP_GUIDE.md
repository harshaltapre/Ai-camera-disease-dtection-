# Python 3.11 Conversion Environment Setup Guide

## Objective

Create a clean Python 3.11 environment to test multiple TFLite conversion approaches for the trained MobileNetV3-Small model.

**Why Python 3.11?**
- TensorFlow 2.12+ supports Python 3.11
- ONNX-TF compatibility issues resolved in newer TensorFlow versions
- LiteRT Torch supports Python 3.11

---

## Option A: Local Python 3.11 Environment (Recommended)

### Step 1: Install Python 3.11

1. Download Python 3.11 from [python.org](https://www.python.org/downloads/)
2. Install with option: "Add Python 3.11 to PATH"
3. Verify installation:
```bash
python3.11 --version
```

### Step 2: Create Virtual Environment

```bash
cd "D:\Student Projects\Plant_Disease_Identifier -loacal"
python3.11 -m venv conversion_env
```

### Step 3: Activate Environment

**Windows (Command Prompt):**
```bash
conversion_env\Scripts\activate
```

**Windows (PowerShell):**
```bash
conversion_env\Scripts\Activate.ps1
```

### Step 4: Install Dependencies

```bash
pip install torch==2.15.0 torchvision==0.29.2
pip install tensorflow==2.16.1
pip install litert-torch
pip install pillow numpy
```

### Step 5: Copy Files for Testing

Copy these files to the project root:
- `model_training/outputs/colab_prep/mobilenet_v3_small_best.pt`
- `model_training/outputs/colab_prep/class_mapping.json`
- `model_training/outputs/colab_prep/calibration_data.zip`

Extract calibration data:
```bash
python -m zipfile -e calibration_data.zip .
```

### Step 6: Run Feasibility Test

```bash
python model_training/scripts/conversion_feasibility_test.py
```

---

## Option B: Google Colab with Python 3.11 (Alternative)

Colab's default Python is 3.13. To use Python 3.11:

### Step 1: Create New Colab Notebook

1. Open [Google Colab](https://colab.research.google.com/)
2. Click "New Notebook"

### Step 2: Change Runtime to Python 3.11

**Note:** Colab doesn't natively support Python version selection. Use Option A (local environment) instead.

---

## Option C: Conda Environment (Alternative)

If you have Anaconda or Miniconda:

```bash
conda create -n conversion python=3.11
conda activate conversion
pip install torch==2.15.0 torchvision==0.29.2
pip install tensorflow==2.16.1
pip install litert-torch
pip install pillow numpy
```

---

## What the Test Will Do

The `conversion_feasibility_test.py` script will:

1. **Check environment** - Verify Python, PyTorch, TensorFlow, LiteRT Torch versions
2. **Load checkpoint** - Load trained MobileNetV3-Small with strict verification
3. **Test PyTorch inference** - Verify model works before conversion
4. **Test conversion approaches:**
   - **FP32 TFLite** (no quantization) - Baseline compatibility test
   - **Dynamic INT8** (wi8_afp32) - Weight-only quantization
   - **Static INT8** (wi8_ai8) - Skipped (known accuracy degradation for MobileNetV3-Small)
5. **Verify successful conversions:**
   - Model size
   - Input/output tensor shapes and dtypes
   - Operator count
6. **Generate results JSON** - Detailed comparison of all approaches

---

## Expected Output

The script will print:

```
CONVERSION FEASIBILITY TEST
======================================================================

Step 1: Environment Check
----------------------------------------------------------------------
Python version: 3.11.x
PyTorch version: 2.15.0
TensorFlow version: 2.16.1
LiteRT Torch: installed

Step 2: Load Checkpoint
----------------------------------------------------------------------
Checkpoint loaded
  Epoch: 23
  Val acc: 0.9565
  Classes: 5

Step 3: Reconstruct Architecture
----------------------------------------------------------------------
Model reconstructed
  Parameters: 1,522,981

Step 4: Load Calibration Data
----------------------------------------------------------------------
Calibration dataset: 100 images

Step 5: Test PyTorch Inference
----------------------------------------------------------------------
PyTorch prediction: X (ClassName)
  Confidence: 0.XXXX

Step 6: Test Conversion Approaches
----------------------------------------------------------------------

Test 1: FP32 TFLite (no quantization)
  SUCCESS: X.XX MB

Test 2: Dynamic INT8 (wi8_afp32)
  SUCCESS: X.XX MB

Test 3: Static INT8 (wi8_ai8) - requires calibration
  NOTE: LiteRT Torch static INT8 for MobileNetV3-Small is experimental
  Skipping static INT8 test (known accuracy degradation for MobileNetV3-Small)

Step 7: Verify Successful Conversions
----------------------------------------------------------------------

fp32:
  Path: conversion_test_results/mobilenet_fp32.tflite
  Size: X.XX MB
  Input: [1, 224, 224, 3], dtype: <class 'numpy.float32'>
  Output: [1, 5], dtype: <class 'numpy.float32'>
  Operators: XX

dynamic_int8:
  Path: conversion_test_results/mobilenet_dynamic_int8.tflite
  Size: X.XX MB
  Input: [1, 224, 224, 3], dtype: <class 'numpy.float32'>
  Output: [1, 5], dtype: <class 'numpy.float32'>
  Operators: XX

Step 8: Save Results
----------------------------------------------------------------------
Results saved: conversion_test_results/conversion_test_results.json

======================================================================
TEST SUMMARY
======================================================================
✓ fp32: X.XX MB
✓ dynamic_int8: X.XX MB
○ static_int8: Known accuracy degradation for MobileNetV3-Small
```

---

## After the Test

### Review Results

Open `conversion_test_results/conversion_test_results.json` to see detailed results.

### What to Check

1. **FP32 TFLite:**
   - Model size (expected ~5-6 MB)
   - Input: [1, 224, 224, 3] float32
   - Output: [1, 5] float32
   - Operator count (for TFLM compatibility check)

2. **Dynamic INT8:**
   - Model size (expected ~1.5-2 MB)
   - Input/Output dtypes (may still be float32 for activations)
   - Operator count

### Next Steps After Test

1. **If FP32 works:**
   - Test on ESP32-S3 TFLM runtime
   - Measure actual tensor arena size
   - Verify operator compatibility
   - Check if 8 MB PSRAM is sufficient

2. **If Dynamic INT8 works:**
   - Test on ESP32-S3 TFLM runtime
   - Check if mixed precision (INT8 weights, FP32 activations) is supported
   - Compare memory usage vs FP32

3. **If both fail:**
   - Consider MobileNetV3-Large retraining (has working static INT8)
   - Or investigate alternative architectures

---

## Hardware Memory Considerations

**ESP32-S3-WROOM-1-N16R8:**
- Flash: 16 MB (model storage)
- PSRAM: 8 MB (runtime memory)

**Expected Model Sizes:**
- FP32 TFLite: ~5-6 MB (fits in flash)
- Dynamic INT8: ~1.5-2 MB (fits in flash)
- Static INT8: ~1.5 MB (fits in flash)

**Expected Tensor Arena:**
- FP32: ~5-6 MB (may exceed 8 MB PSRAM)
- Dynamic INT8: ~2-3 MB (should fit in 8 MB PSRAM)
- Static INT8: ~2-3 MB (should fit in 8 MB PSRAM)

---

## Troubleshooting

### Python 3.11 Not Found

**Solution:** Download from python.org and add to PATH

### TensorFlow Installation Fails

**Solution:** Try specific version:
```bash
pip install tensorflow==2.15.0
```

### LiteRT Torch Installation Fails

**Solution:** Use nightly build:
```bash
pip install --pre litert-torch-nightly
```

### PyTorch Version Mismatch

**Error:** "PyTorch version not supported"

**Solution:** Install exact version:
```bash
pip install torch==2.15.0 torchvision==0.29.2
```

---

## Current Status

- ✅ Trained MobileNetV3-Small checkpoint preserved (93.72% test accuracy)
- ✅ Feasibility test script created
- ⏳ Python 3.11 environment setup (pending)
- ⏳ Conversion testing (pending)
- ⏳ TFLM compatibility verification (pending)
- ⏳ ESP32-S3 hardware testing (pending)

**Do not retrain the model** until conversion feasibility is established.
