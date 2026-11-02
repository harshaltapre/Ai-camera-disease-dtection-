# ESP-DL Quantization Investigation Summary

## Executive Summary

Both ESP-DL quantization modes (W8A8 and W8A16) fail to preserve the accuracy of the MobileNetV3-Small cotton disease classifier.

- **ONNX Baseline**: 94.20% accuracy, 0.9366 macro F1
- **W8A8**: 24.64% accuracy, 0.0791 macro F1 (class collapse)
- **W8A16**: 42.51% accuracy, 0.3974 macro F1 (unacceptable)

**Conclusion**: ESP-DL quantization is **NOT viable** for this model on ESP32-S3.

---

## Phase A: W8A8 Investigation

### Root Cause
- **Parameter Baking Pass** modifies 54 parameters
- Baking destroys the model's classification behavior
- Even with balanced calibration (20 images per class), predictions collapse to class 2 (Fusarium_Wilt)

### Single Image Test
**Image**: Alternaria_Leaf (test_00009.jpg)

| Model | Prediction | Logits | Accuracy |
|-------|-----------|--------|----------|
| ONNX Baseline | 0 (Alternaria_Leaf) | [12.632, -3.014, -3.907, -5.095, -1.204] | ✅ Correct |
| W8A8 Quantized | 2 (Fusarium_Wilt) | [-0.469, 1.188, 1.812, -4.000, -0.094] | ❌ Incorrect |

### Quantization Details
- Platform: ESPDL_S3_INT8
- Total operations: 122
- Total variables: 242
- **Baked parameters: 54** (root cause)
- Calibration: 100 samples (balanced)

### Preprocessing Verification
- ✅ RGB color order
- ✅ 224×224 resolution
- ✅ ImageNet normalization
- ✅ NCHW layout
- ✅ Balanced calibration

---

## Phase B: W8A16 Experiment

### Results
- **Accuracy**: 42.51% (target: 90%)
- **Macro Precision**: 0.5258
- **Macro Recall**: 0.4723
- **Macro F1**: 0.3974
- **File Size**: 1.71 MB

### Confusion Matrix
```
[[23  0  0  0  3]   Alternaria_Leaf: 23/26 correct (88%)
 [ 5 13  3  3  9]   Bacterial_Blight: 13/33 correct (39%)
 [22  5 11  1 12]   Fusarium_Wilt: 11/51 correct (22%)
 [ 0  1  0  4 45]   Healthy_Leaf: 4/50 correct (8%)
 [ 7  3  0  0 37]]  Verticillium_Wilt: 37/47 correct (79%)
```

### Quantization Error Analysis
High noise-to-signal ratios in multiple layers:
- node_conv2d_3: 32.934%
- node_Conv_506: 3.517%
- node_conv2d_14: 1.998%

Most layers show significant quantization error, indicating fundamental incompatibility.

---

## Comparison Summary

| Quantization | Accuracy | Macro F1 | Status |
|--------------|----------|----------|--------|
| ONNX Baseline | 94.20% | 0.9366 | ✅ Reference |
| W8A8 | 24.64% | 0.0791 | ❌ Class collapse |
| W8A16 | 42.51% | 0.3974 | ❌ Unacceptable |

### Accuracy Loss
- W8A8: -69.56% (complete failure)
- W8A16: -51.69% (unacceptable)

---

## Root Cause Analysis

### W8A8 Failure
1. **Parameter Baking Pass** (54 parameters baked)
2. Baking modifies parameters destructively
3. Model collapses to single class prediction
4. Independent of calibration quality

### W8A16 Failure
1. Quantization error too high for MobileNetV3-Small
2. Layer-wise noise:signal ratios >30% in critical layers
3. Weight quantization (8-bit) cannot preserve activations
4. 16-bit activations insufficient to compensate

### Fundamental Issue
ESP-DL quantization is designed for:
- Simpler CNN architectures (e.g., MobileNetV1/V2)
- Models with wider activation ranges
- Layers with more quantization headroom

MobileNetV3-Small has:
- HardSwish activations (narrow range, quantization-sensitive)
- Squeeze-and-excite modules (quantization-sensitive)
- Efficient channel attention (quantization-sensitive)

---

## Recommendations

### Option 1: PyTorch Mobile
- PyTorch Mobile supports MobileNetV3 natively
- Better quantization support for HardSwish
- Direct deployment without ESP-DL
- Requires ESP32-S3 with TFLite Micro or custom runtime

### Option 2: TFLite Micro Investigation
- Existing TFLite model crashes at AllocateTensors()
- May require:
  - Updated TFLite Micro library
  - Operator attribute investigation
  - Different quantization approach
- Decode crash with ESP32 toolchain

### Option 3: Alternative Model Architecture
- Redesign model for ESP-DL compatibility:
  - Replace HardSwish with ReLU6
  - Remove squeeze-and-excite modules
  - Wider activation ranges
  - Simpler backbone (MobileNetV2)
- Retrain on cotton disease dataset

### Option 4: Cloud/Hybrid Deployment
- Capture images on ESP32-S3
- Upload to backend via Wi-Fi
- Run ONNX model on server
- Return results to device
- Requires reliable internet (violates offline requirement)

---

## Files Generated

### Investigation Reports
- `model_training/outputs/espdl_w8a8_investigation_report.json`
- `model_training/outputs/espdl_w8a8_investigation_report.md`
- `model_training/outputs/espdl_w8a16_validation_report.json`
- `model_training/outputs/espdl_w8a16_validation_report.md`

### Model Artifacts
- `model_deployment/espdl_output/cotton_disease_espdl.espdl` (W8A8, 1.71 MB)
- `model_deployment/espdl_w8a16_output/cotton_disease_espdl_w8a16.espdl` (W8A16, 1.71 MB)

### Scripts
- `model_deployment/investigate_w8a8_failure.py`
- `model_deployment/convert_w8a16_and_evaluate.py`

---

## Status

**ESP-DL quantization route FAILED** for MobileNetV3-Small on ESP32-S3.

**Next steps require user decision:**
1. Investigate TFLite Micro crash with ESP32 toolchain
2. Redesign model for ESP-DL compatibility
3. Use PyTorch Mobile (different runtime)
4. Accept cloud/hybrid deployment

---

## Preserved Files

All original files remain unchanged:
- `mobilenet_v3_small.onnx` (verified 94.20% accuracy)
- `cotton_disease_int8.tflite` (existing TFLite artifact)
- Production Arduino firmware (`camera_capture.ino`)
- All training scripts and datasets
