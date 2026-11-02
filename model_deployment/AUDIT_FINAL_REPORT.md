# Cotton Disease Model Deployment - Final Audit Report

**Date:** 2026-11-02
**Status:** Audit Complete, Deployment Path Clarified

## Executive Summary

**Completed:**
- ✅ Model artifacts verified (PyTorch, ONNX, TFLite)
- ✅ Baseline accuracy established: 93.72% (PyTorch/ONNX)
- ✅ ONNX model preserves trained weights
- ✅ TFLite Micro runtime functional (simple model test)
- ✅ ESP32 crash cause identified: asymmetric weights

**Blocked:**
- ❌ Current INT8 TFLite model has asymmetric weights (91/166 tensors)
- ❌ TensorFlow installation broken (Python 3.13 compatibility)
- ❌ ESP-PPQ installation blocked (requires Python 3.11-3.12)

**Root Cause:** TFLite Micro requires symmetric quantization (zero_point == 0 for weights). TensorFlow's default converter produces asymmetric weights.

---

## 1. Model Verification Results

### PyTorch Checkpoint
```
File: mobilenet_v3_small_best.pt
Size: 18,531,011 bytes (17.67 MB)
Val Accuracy: 95.6522%
Epoch: 23
Status: ✅ Valid
```

### ONNX Model
```
File: mobilenet_v3_small.onnx
Size: 354 KB
Test Accuracy: 93.72%
Macro F1: 0.9312
Status: ✅ Preserves trained weights
```

### TFLite Models
```
FP32 Model: 5.91 MB (valid structure)
INT8 Model: 1.63 MB (valid structure, asymmetric weights)
```

---

## 2. Baseline Accuracy (207 Test Images)

| Metric | PyTorch | ONNX |
|--------|---------|------|
| Accuracy | 93.72% | 93.72% |
| Macro F1 | 0.9312 | 0.9312 |

**Confusion Matrix (identical for both):**
```
          Pred
        A   B   F   H   V
    A  24   0   0   0   2
    B   0  28   2   0   3
Act F   0   0  50   0   1
    H   0   0   1  49   0
    V   3   1   0   0  43
```

Classes: A=Alternaria_Leaf, B=Bacterial_Blight, F=Fusarium_Wilt, H=Healthy_Leaf, V=Verticillium_Wilt

---

## 3. ESP32 Crash Diagnosis

### Crash Details
- **Firmware:** test_inference.ino
- **Crash PC:** 0x420318ad
- **Function:** `interpreter->AllocateTensors()`
- **Model:** cotton_disease_int8.tflite (1.63 MB)
- **Arena Sizes Tested:** 256 KB, 512 KB (both crashed)

### Confirmed Root Cause
**Asymmetric Weight Quantization**

Evidence:
1. Previous Colab analysis identified 91/166 tensors with non-zero zero_point
2. TFLite Micro requires symmetric weights (zero_point == 0)
3. Assertion failure in `fully_connected_common.cc`: `TFLITE_DCHECK(filter->params.zero_point == 0)`
4. Simple model (FullyConnected, Relu, Softmax) with symmetric weights executed successfully

### Why Crash Changed Address
Different arena sizes trigger different allocation paths, but the root cause (asymmetric weights) remains the same.

---

## 4. ESP-DL Feasibility Assessment

### ONNX Operator Audit
```
Total Operators: 122
Unique Types: 9

Conv: 52
HardSwish: 19
Relu: 14
ReduceMean: 10
HardSigmoid: 9
Mul: 9
Add: 6
Gemm: 2
Reshape: 1
```

### ESP-DL Compatibility
- **Operator Support:** ✅ All operators appear supported
- **Quantization:** Symmetric with power-of-two scaling
- **Format:** .espdl (not .tflite)
- **Converter:** ESP-PPQ

### Installation Blocker
```
ERROR: Package 'esp-ppq' requires a different Python: 3.13.14 not in '<3.13,>=3.11'
```

ESP-PPQ requires Python 3.11-3.12. Current environment is Python 3.13.14.

---

## 5. Recommended Deployment Path

### Primary Recommendation: Fix TFLite Quantization

**Why:**
- TFLite Micro runtime is proven functional
- Arduino firmware ecosystem maintained
- No ESP-IDF migration required
- Simpler deployment pipeline

**How:**
1. Create Python 3.11/3.12 environment
2. Install TensorFlow 2.15 (compatible with ONNX conversion)
3. Convert ONNX → TFLite with symmetric quantization
4. Evaluate accuracy on 207 test images
5. Test on ESP32-S3 if accuracy >= 90%

**Conversion Options:**
- Option A: TensorFlow converter with `quantizationAwareTraining` flag
- Option B: Use `tf.lite.Optimize.DEFAULT` with `supported_types=[tf.int8]`
- Option C: Export from PyTorch with symmetric quantization constraints

### Alternative: ESP-DL (If TFLite Fix Fails)

**If TFLite symmetric quantization cannot be achieved:**
1. Create Python 3.11 environment
2. Install ESP-PPQ from GitHub
3. Convert ONNX → .espdl with W8A8 quantization
4. Evaluate accuracy on 207 test images
5. Create ESP-IDF proof-of-concept firmware
6. Migrate production firmware if hardware test succeeds

**Trade-offs:**
- ✅ Optimized for ESP32-S3
- ✅ Designed for symmetric quantization
- ❌ Requires ESP-IDF migration
- ❌ Requires new firmware development

---

## 6. Environment Requirements

### For TFLite Fix
- Python 3.11 or 3.12
- TensorFlow 2.15 (or 2.16)
- onnx-tf
- Existing PyTorch checkpoint
- ONNX model (already generated)

### For ESP-DL
- Python 3.11 or 3.12
- ESP-PPQ from GitHub
- ESP-IDF 5.3+
- ESP-DL library
- ONNX model (already generated)

---

## 7. Next Steps (In Order)

### Step 1: Create Python 3.11 Environment
```bash
python -m venv venv_conversion
venv_conversion/Scripts/python --version  # Verify 3.11.x
```

### Step 2: Install Conversion Tools
```bash
venv_conversion/Scripts/pip install torch torchvision onnx onnxruntime
venv_conversion/Scripts/pip install tensorflow==2.15.0
venv_conversion/Scripts/pip install onnx-tf
```

### Step 3: Attempt Symmetric TFLite Conversion
Run conversion script with TensorFlow's quantization flags

### Step 4: Evaluate Accuracy
Run converted model on 207 test images, compare with 93.72% baseline

### Step 5: Hardware Test
If accuracy >= 90%, update test_inference.ino and test on ESP32-S3

### Step 6: Integrate (If Successful)
Add local inference to production camera_capture.ino

---

## 8. What Must NOT Be Done

- ❌ Do not modify production camera_capture.ino yet
- ❌ Do not delete original PyTorch checkpoint
- ❌ Do not retrain the model (unnecessary)
- ❌ Do not switch to random-weight models
- ❌ Do not migrate to ESP-IDF until TFLite fix is attempted
- ❌ Do not proceed to hardware until PC validation passes

---

## 9. Success Criteria

**Short-term (PC validation):**
- Converted model achieves >= 90% test accuracy
- Model has symmetric quantization (zero_point == 0 for weights)
- All operators supported by TFLite Micro

**Long-term (hardware):**
- ESP32-S3 loads model from SD card
- Inference completes without crash
- Prediction accuracy matches PC validation
- Inference time < 1 second
- Free heap > 100 KB

---

## 10. Current Blockers

1. **Python version:** Current is 3.13, need 3.11/3.12 for conversion tools
2. **TensorFlow installation:** Broken in 3.13 environment
3. **Symmetric quantization:** Need to enforce zero_point == 0 for weights

---

## 11. Conclusion

The project is **not back at zero**. The camera, SD card, Wi-Fi, and upload pipeline are working. The ML model is trained and accurate. The single blocker is quantization format incompatibility.

**Path forward is clear:**
1. Fix Python environment (3.11/3.12)
2. Generate symmetric INT8 TFLite
3. Validate accuracy
4. Test on hardware

**Estimated effort:** 2-4 hours to resolve quantization and hardware test.

---

## 12. Deliverables

**Generated in this audit:**
- `mobilenet_v3_small.onnx` (354 KB, verified accurate)
- `model_deployment/AUDIT_REPORT.md` (detailed findings)
- `model_deployment/AUDIT_FINAL_REPORT.md` (this summary)
- `model_deployment/evaluate_and_audit.py` (evaluation script)
- `model_deployment/export_onnx_from_checkpoint.py` (ONNX export)
- `model_deployment/convert_symmetric_tflite.py` (conversion template)

**Preserved:**
- Original PyTorch checkpoint (intact)
- Production camera_capture.ino (untouched)
- Existing TFLite models (not overwritten)
- Simple model diagnostic (working)
