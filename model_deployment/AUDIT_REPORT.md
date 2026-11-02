# Model Deployment Audit Report

**Date:** 2026-11-02
**Objective:** Verify model artifacts and establish deployment path

## 1. Model Artifact Audit

### PyTorch Checkpoint
- **File:** `mobilenet_v3_small_best.pt`
- **Size:** 18,531,011 bytes (17.67 MB)
- **Status:** ✅ Valid
- **Validation Accuracy:** 95.6522%
- **Epoch:** 23
- **Keys:** epoch, model_state_dict, optimizer_state_dict, val_acc, val_loss, idx_to_class

### ONNX Model
- **File:** `mobilenet_v3_small.onnx`
- **Size:** 354 KB
- **Status:** ✅ Exported from PyTorch checkpoint
- **Export:** Successful with warnings (opset version upgraded to 18)

### TFLite Models
- **FP32 Model:** `model_deployment/cotton_disease_deployment/cotton_disease.tflite`
  - Size: 6,195,700 bytes (5.91 MB)
  - Valid FlatBuffer structure

- **INT8 Model:** `model_deployment/cotton_disease_deployment_int8/cotton_disease_int8.tflite`
  - Size: 1,713,248 bytes (1.63 MB)
  - Valid FlatBuffer structure
  - **Known Issue:** Contains asymmetric weights (91/166 tensors with non-zero zero_point)

## 2. Baseline Accuracy Evaluation

### Test Dataset
- **Location:** `datasets/processed/test`
- **Total Images:** 207
- **Classes:** 5 (Alternaria_Leaf, Bacterial_Blight, Fusarium_Wilt, Healthy_Leaf, Verticillium_Wilt)

### PyTorch Baseline
- **Accuracy:** 93.72%
- **Macro F1:** 0.9312
- **Confusion Matrix:**
```
[[24  0  0  0  2]
 [ 0 28  2  0  3]
 [ 0  0 50  0  1]
 [ 0  0  1 49  0]
 [ 3  1  0  0 43]]
```

### ONNX Evaluation
- **Accuracy:** 93.72%
- **Macro F1:** 0.9312
- **Confusion Matrix:** Identical to PyTorch
- **Conclusion:** ✅ ONNX model preserves trained weights and accuracy

## 3. ESP32 Crash Status

### Crash Details
- **Firmware:** `firmware/esp32/test_inference/test_inference.ino`
- **Crash PC:** 0x420318ad (from investigation document)
- **Function:** `interpreter->AllocateTensors()`
- **Model:** cotton_disease_int8.tflite
- **Arena Sizes Tested:** 256 KB, 512 KB (both crashed)

### Previous Investigation Findings
- ELF file lacks debug symbols → addr2line inconclusive
- TensorFlow installation failed (Windows path error)
- Crash address changed with larger arena → memory unlikely
- Tensor Arena insufficient: Unlikely (6 MB free PSRAM)
- Possible causes: Unsupported operator, operator kernel bug, model format incompatibility

### Current Blocker
- Build directory (`.elf`, `.map`) is gitignored → cannot decode backtrace locally
- Map file needed to identify exact crash location

## 4. TFLite Micro Compatibility

### Asymmetric Weights Issue
- Previous Colab analysis identified 91/166 tensors with asymmetric quantization
- TFLite Micro requires symmetric weights (zero_point == 0 for filters)
- This is a known incompatibility that causes DCHECK failures in `fully_connected_common.cc`

### Simple Model Test
- Simple INT8 model (3,592 bytes) executed successfully on hardware
- Model operators: FullyConnected, Relu, Softmax
- Proves TFLite Micro runtime works for compatible models

### Conclusion
- TFLite Micro runtime is functional on ESP32-S3
- Current INT8 MobileNet model has asymmetric weights → Incompatible
- ESP32 crash likely due to asymmetric quantization (not confirmed by backtrace)

## 5. ESP-DL Feasibility

### ONNX Operator Audit
- **Total Operators:** 122
- **Unique Types:** 9
- **Breakdown:**
  - Conv: 52
  - HardSwish: 19
  - Relu: 14
  - ReduceMean: 10
  - HardSigmoid: 9
  - Mul: 9
  - Add: 6
  - Gemm: 2
  - Reshape: 1

### ESP-DL Operator Support
- **Definitely Supported:** Conv, HardSwish, Relu, Mul, Add, Reshape, Gemm
- **Potentially Supported:** ReduceMean, HardSigmoid
- **ESP-DL Requirements:**
  - Symmetric quantization with power-of-two scaling
  - .espdl format (not .tflite)
  - ESP-PPQ for conversion
  - ESP-IDF 5.3+ (not Arduino)

### Installation Status
- ESP-PPQ Colab installation failed with `ModuleNotFoundError`
- **Correction Needed:** Try official installation methods locally
  - `pip install esp-ppq`
  - Or: `pip install git+https://github.com/espressif/esp-ppq.git`

## 6. Current Recommendations

### Immediate Next Steps
1. **Test ESP-PPQ installation locally** (not in Colab)
2. **If ESP-PPQ works:** Convert ONNX → .espdl and evaluate accuracy
3. **If ESP-PPQ fails:** Investigate symmetric quantization for TFLite

### Deployment Path Decision
- **Option A (TFLite Micro):** Requires symmetric quantization or QAT
- **Option B (ESP-DL):** Requires ESP-PPQ + ESP-IDF migration
- **Recommendation:** Test ESP-PPQ installation first, then compare routes

### Hardware Proof of Concept
- No hardware changes until model is verified on PC
- Keep production `camera_capture.ino` untouched
- Create isolated diagnostic firmware after model validation

## 7. Summary

**Verified:**
- ✅ PyTorch checkpoint is valid (95.65% val acc)
- ✅ ONNX model preserves trained weights (93.72% test accuracy)
- ✅ Test dataset complete (207 images)
- ✅ TFLite Micro runtime works (simple model test)

**Blocked:**
- ❌ TFLite MobileNet has asymmetric weights → incompatible with TFLite Micro
- ❌ ESP32 crash backtrace not decoded (ELF ignored)
- ❌ ESP-PPQ installation not tested locally

**Next Action:** Test ESP-PPQ installation locally to determine ESP-DL feasibility
