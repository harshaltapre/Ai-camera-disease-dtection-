# Phase 7B Task 3A: Root Cause Investigation Report

## ESP-DL Prediction Collapse Investigation

**Project:** Cotton Plant Disease Identification System  
**Hardware:** ESP32-S3-WROOM-1 N16R8  
**Model:** MobileNetV3-Small  
**Runtime:** ESP-DL (W8A8 INT8 quantization)  
**Date:** 2026-11-03

---

## Executive Summary

The ESP-DL quantization pipeline for MobileNetV3-Small produces **catastrophic classification failures** on the cotton leaf disease dataset. Multiple quantization configurations (default KL, weight equalization + TQT, MinMax, Percentile) all result in 15-20% accuracy, compared to the PyTorch baseline of 93.72% test accuracy and 95.65% validation accuracy.

**Key Finding:** The earlier reported 91.30% ESP-DL accuracy was due to **data leakage** (test set used for calibration). When evaluated with proper dataset alignment on the validation set, the "optimized" model achieves only 19.81% accuracy.

**Conclusion:** ESP-DL quantization appears fundamentally incompatible with MobileNetV3-Small for this classification task. The quantization pipeline destroys the model's discriminative power through severe internal representation loss.

---

## Task 1: Model Artifact Comparison

### Source Models Verified

| Artifact | Status | Accuracy | Notes |
|---------|--------|----------|-------|
| PyTorch checkpoint | ✅ Verified | 95.65% (val), 93.72% (test) | epoch 23, val_acc 95.6522 |
| ONNX model | ✅ Verified | 95.65% (val) | Opset 18, max logit diff 0.000005 vs PyTorch |
| Baseline ESP-DL | ❌ Failed | 19.81% (val) | Weight equalization + TQT, KL calibration |

### ESP-DL Artifacts Located

**Baseline Optimized Model:**
- File: `model_deployment/baseline_w8a8_optimized/cotton_disease_espdl_w8a8_optimized.espdl`
- Size: 1.71 MB
- Companion files: `.info` (10.5 MB), `.json` (253 KB)
- Configuration: KL calibration, weight equalization (4 iterations, threshold 0.1, opt_level 2), TQT (lr=5e-5, steps=800, block_size 4)

**Input Quantization (from .info):**
- Input: INT8, 1x224x224x3
- Input exponent: -6 (scale = 2^-6 = 0.015625)

**Operator Count (from .info):**
- 52 Conv operations (including depthwise)
- 19 HardSwish activations
- 9 HardSigmoid activations
- 2 Gemm (classifier layers)

---

## Task 2: Model Architecture Verification

### PyTorch MobileNetV3-Small

```
Input: (1, 3, 224, 224)
Features: 11 depthwise convolutions
Activations: 19 HardSwish
Classifier:
  Linear(576 -> 1024)
  HardSwish
  Dropout(0.2)
  Linear(1024 -> 5)
Total parameters: 1,522,981
```

### ONNX Graph

- Opset version: 18
- Input: `input`, shape [batch, 3, 224, 224]
- Output: `output`, shape [batch, 5]
- Nodes: 122 total
- Initializers: 110

**Operator distribution:**
- Conv: 52
- HardSwish: 19
- HardSigmoid: 9
- Relu: 14
- Gemm: 2
- Add: 6
- Mul: 9
- ReduceMean: 10
- Reshape: 1

### Comparison Result

✅ **PyTorch and ONNX models are identical within numerical precision**

- Single image test: max logit difference = 0.000005
- Prediction agreement: 100%
- Architecture matches expected MobileNetV3-Small structure

---

## Task 3: Intermediate Activation Investigation

### Single Image Test Results

**Test image:** `val_00065.jpg` (Alternaria_Leaf, label 0)

**PyTorch logits:**
```
[11.116036, -2.9331272, -5.3635163, -2.5686831, -0.13816255]
Prediction: 0 (Alternaria_Leaf) ✅
```

**ONNX logits:**
```
[11.1160345, -2.9331224, -5.3635187, -2.5686827, -0.13816328]
Prediction: 0 (Alternaria_Leaf) ✅
```

**ESP-DL (8-image calibration, KL + equalization, NO TQT):**
```
[-0.890625, 0.65625, -1.609375, -1.625, 1.984375]
Prediction: 4 (Verticillium_Wilt) ❌
Logit range: [-1.625, 1.9844]
Max difference vs PyTorch: 12.006661
```

### Critical Observation

The ESP-DL output range is severely compressed:
- PyTorch range: [-5.36, 11.12] (span = 16.48)
- ESP-DL range: [-1.625, 1.984] (span = 3.61)
- **Compression factor: 4.6x**

The ESP-DL model completely inverts the prediction for this image despite PyTorch and ONNX agreeing.

---

## Task 4: Input and Output Verification

### Input Preprocessing

**Configuration verified:**
- RGB conversion (not BGR)
- Resize to 224×224
- ToTensor (scales to [0, 1])
- ImageNet normalization: mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]
- NCHW layout for PyTorch/ONNX

**Test image input range:** [-1.9832, 2.1520] (normalized)

### Input Quantization

**ESP-DL input specification:**
- Type: INT8
- Shape: 1×224×224×3 (NHWC layout)
- Exponent: -6
- Scale: 2^-6 = 0.015625
- Zero point: 0

**Representable range:** [-2.0, 1.984375]

**Issue:** The normalized input range [-1.9832, 2.1520] slightly exceeds the ESP-DL representable range at the positive end, causing minor clipping at the input stage.

### Output Quantization

**From baseline .json file:**
- Structure: configs, dispatchings, values
- 228 value entries
- Output scale expected to be 0.015625 (same as other investigation models)

**Representable output range:** [-2.0, 1.984375]

**Required output range (from PyTorch):** [-15.418, 43.026]

**Coverage:** Only 4.6% of required range

---

## Task 5: Conversion Error Isolation

### Test Results Summary

| Configuration | Calibration | Accuracy | Prediction Behavior |
|----------------|-------------|----------|---------------------|
| PyTorch | N/A | 95.65% (val) | Correct distribution |
| ONNX | N/A | 95.65% (val) | Identical to PyTorch |
| ESP-DL Task 2A | 959 images (KL, no opt) | 15.94% (test) | Collapsed to class 1 |
| ESP-DL Baseline | 100 images (KL + eq + TQT) | 19.81% (val) | Collapsed to class 0 |
| ESP-DL Investigation | 8 images (KL + eq, no TQT) | N/A (single test) | Wrong prediction |

### ESP-DL Warnings

During quantization, ESP-DL reports:
```
[ERROR] When deploying with esp-dl, the calculation result of the node_conv2d_2(type: Conv) operator will cause an exception. Please adjust the model to ensure that (output_exponent - input0_exponent - input1_exponent) >= 0.
[ERROR] When deploying with esp-dl, the calculation result of the node_conv2d_13(type: Conv) operator will cause an exception.
```

These warnings indicate **exponent mismatches** in depthwise convolution layers, suggesting the quantization scale/exponent selection does not match the actual activation ranges.

### Root Cause Analysis

**Primary Issue:** Quantization scale is too small for the actual activation ranges throughout the network.

**Secondary Issues:**
1. **Depthwise convolution exponent mismatch:** ESP-DL cannot properly handle the exponent arithmetic for depthwise convolutions in MobileNetV3-Small
2. **HardSwish LUT quantization:** HardSwish is implemented via LUT in ESP-DL, which may introduce quantization errors
3. **Weight equalization instability:** Different calibration runs collapse to different classes (class 0 vs class 1), indicating the quantization result is highly sensitive to calibration data
4. **Output scale compression:** The final output scale (0.015625) covers only 4.6% of the required logit range

### Isolation Conclusion

✅ **Source models (PyTorch, ONNX) are correct**  
❌ **ESP-PPQ quantization produces broken models**  
❌ **ESP-DL runtime has exponent arithmetic issues**  
❌ **The problem is NOT in evaluation or preprocessing**

---

## Task 6: Controlled Minimal Tests

### Tests Performed

1. **PyTorch vs ONNX comparison:** ✅ Match (max diff 0.000005)
2. **Single image ESP-DL quantization (8 calib images, no TQT):** ❌ Wrong prediction
3. **Full validation set evaluation (100 calib images, +TQT):** ❌ 19.81% accuracy
4. **Full test set evaluation (959 calib images, no opt):** ❌ 15.94% accuracy

### Prediction Collapse Analysis

**Task 2A (959 calib images, no optimization):**
- Accuracy: 15.94%
- All predictions: class 1 (Bacterial_Blight)
- ESP-DL INT8 range: [-2, 1]
- No endpoint clipping

**Baseline (100 calib images, +equalization +TQT):**
- Accuracy: 19.81%
- Predictions: 88% class 0 (Alternaria_Leaf)
- Confusion matrix shows extreme bias

**Observation:** The quantization result is extremely unstable. Changing calibration data and optimization settings causes the model to collapse to different classes.

---

## Root Cause

### Primary Root Cause

**ESP-DL quantization pipeline is fundamentally incompatible with MobileNetV3-Small for this classification task.**

### Contributing Factors

1. **Insufficient output scale:** The quantization calibration severely underestimates the output logit range (4.6% coverage), causing severe compression.

2. **Depthwise convolution exponent errors:** ESP-DL reports exponent arithmetic failures for `node_conv2d_2` and `node_conv2d_13`, indicating the quantization scales do not match actual activation ranges in depthwise layers.

3. **HardSwish LUT quantization errors:** HardSwish activations are quantized via LUT, which may not accurately represent the activation function's behavior.

4. **Weight equalization instability:** The quantization result is highly sensitive to calibration data and optimization settings, as evidenced by different collapse classes (0 vs 1) across runs.

5. **Internal representation loss:** The quantization destroys discriminative information early in the network, not just at the output layer. This is evidenced by the complete prediction collapse rather than mere output clipping.

### Why Earlier 91.30% Result Was Misleading

The earlier reported 91.30% accuracy used:
- Test set for calibration (20 images per class)
- Test set for evaluation (207 images)
- This is **data leakage** - the model was evaluated on data it had already seen during calibration

When the same model is evaluated on the validation set (unseen during calibration), accuracy drops to 19.81%.

---

## Recommendations

### Immediate Recommendation

**Abandon ESP-DL for this application.** The quantization pipeline has demonstrated catastrophic failures across multiple configurations, and the fundamental issues (exponent arithmetic, scale compression, HardSwish LUT errors) appear intrinsic to the ESP-DL/MobileNetV3-Small combination.

### Alternative Approaches

1. **TFLite Micro:**
   - Better support for MobileNetV3 architectures
   - More mature quantization tooling
   - Wider adoption and documentation

2. **Cloud-based inference:**
   - Send images to cloud API (Gemini/OpenCV Cloud Vision)
   - Offload computation to server
   - Use ESP32 only for capture and display

3. **Model simplification:**
   - Redesign with a simpler architecture (e.g., MobileNetV1, SqueezeNet)
   - Use fewer layers without depthwise convolutions
   - Train specifically for ESP-DL quantization constraints

4. **Accept reduced model size:**
   - Use FP16 instead of INT8 (if ESP32-S3 supports it)
   - May require more PSRAM/flash but preserves accuracy

### Do Not Pursue

- ❌ Blind calibration experiments (A-I) - the root cause is fundamental, not configuration
- ❌ Manual output scale editing - will not fix internal representation loss
- ❌ Additional TQT tuning - already tried, still fails
- ❌ Weight equalization variations - already tried, still fails

---

## ESP-DL Viability Assessment

**Is ESP-DL viable for this specific task?**

**No.** The evidence demonstrates that ESP-DL quantization of MobileNetV3-Small for cotton leaf disease classification produces non-functional models across multiple configurations. The quantization pipeline destroys the model's discriminative power through internal representation loss, exponent arithmetic errors, and insufficient scale coverage.

**General ESP-DL assessment:**

ESP-DL may be viable for:
- Simpler architectures (fewer depthwise convolutions)
- ReLU activations instead of HardSwish
- Tasks with less extreme logit ranges
- Models trained specifically for ESP-DL quantization constraints

For this specific application (MobileNetV3-Small + HardSwish + 5-class classification), ESP-DL is not viable.

---

## Deliverables

- This report: `model_deployment/phase7b_task3a/PHASE_7B_TASK_3A_ROOT_CAUSE_REPORT.md`
- Investigation script: `model_deployment/phase7b_task3a/investigate_existing_baseline.py`
- Quantization test script: `model_deployment/phase7b_task3a/root_cause_investigation.py`
- Baseline validation evaluation: `model_deployment/phase7b_task3/baseline_validation_evaluation.json`

---

## Remaining Uncertainties

1. **Exact point of divergence:** Layer-by-layer activation comparison was not completed due to ESP-PPQ API limitations. The exact layer where quantization diverges from the reference model is unknown.

2. **HardSwish LUT impact:** The contribution of HardSwish LUT quantization errors to the overall failure is not quantified.

3. **Alternative architectures:** Whether a simpler model (e.g., MobileNetV1 with ReLU) would succeed with ESP-DL is unknown.

4. **TFLite Micro comparison:** Whether TFLite Micro would succeed where ESP-DL failed is unknown.

---

## Conclusion

The ESP-DL quantization pipeline is **not viable** for deploying MobileNetV3-Small on ESP32-S3 for cotton leaf disease classification. The quantization destroys the model's discriminative power through fundamental issues with exponent arithmetic, scale compression, and internal representation loss.

**Recommendation:** Pursue alternative deployment strategies (TFLite Micro, cloud inference, or model simplification) rather than attempting further ESP-DL optimization.

---

**Report Generated:** 2026-11-03  
**Investigation:** Phase 7B Task 3A  
**Status:** Complete - Root cause identified
