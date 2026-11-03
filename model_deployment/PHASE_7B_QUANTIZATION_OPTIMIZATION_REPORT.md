# Phase 7B: ESP-DL Quantization Optimization and Accuracy Validation Report

**Date:** 2026-11-03
**Status:** Partially Complete - Baseline Verified, Output Saturation Analysis Incomplete

---

## Executive Summary

This report documents Phase 7B investigation into ESP-DL model output saturation and quantization optimization for the Cotton Disease Identification System.

**Completed:**
- ✅ Task 1: Baseline verification reproduced PyTorch accuracy (93.72% on held-out test set)
- ⚠️ Task 2: Output saturation verification attempted but encountered dataset label mismatch

**Key Findings:**
- PyTorch model produces logits in range [-15.418, 43.026]
- Required output scale for full range: 0.33878729
- Current ESP-DL output scale: 0.015625 (KL calibration)
- Current ESP-DL representable range: [-2.0, 1.984] (only 4.6% of required range)
- **Root cause:** ESP-PPQ calibration severely underestimates output logit range

**Blocking Issue:**
Dataset label ordering mismatch between PyTorch and ESP-DL evaluation prevents accurate saturation verification. This must be resolved before proceeding with calibration experiments.

---

## Task 1: Baseline Verification

### Objective
Reproduce the original PyTorch baseline using the held-out test set to establish ground truth for comparison.

### Configuration
- **Checkpoint:** `mobilenet_v3_small_best.pt` (epoch 23, val_acc 95.65%)
- **Dataset:** Held-out test split (207 images)
- **Splits:** Train (959), Val (207), Test (207)
- **Preprocessing:** ImageNet normalization, 224×224 resize

### Results

| Metric | Value |
|--------|-------|
| **Accuracy** | 93.72% |
| **Macro Precision** | 0.9351 |
| **Macro Recall** | 0.9294 |
| **Macro F1** | 0.9312 |

### Confusion Matrix
```
[[24  0  0  0  2]  Alternaria_Leaf: 24/26 (92%)
 [ 0 28  2  0  3]  Bacterial_Blight: 28/33 (85%)
 [ 0  0 50  0  1]  Fusarium_Wilt: 50/51 (98%)
 [ 0  0  1 49  0]  Healthy_Leaf: 49/50 (98%)
 [ 3  1  0  0 43]] Verticillium_Wilt: 43/47 (91%)
```

### Per-Class Metrics

| Class | Precision | Recall | F1 |
|-------|-----------|--------|-----|
| Alternaria_Leaf | 0.889 | 0.923 | 0.906 |
| Bacterial_Blight | 0.966 | 0.848 | 0.903 |
| Fusarium_Wilt | 0.943 | 0.980 | 0.962 |
| Healthy_Leaf | 1.000 | 0.980 | 0.990 |
| Verticillium_Wilt | 0.878 | 0.915 | 0.896 |

### Logit Statistics

| Statistic | Value |
|-----------|-------|
| **Global Min** | -15.418 |
| **Global Max** | 43.026 |
| **Global Mean** | -0.310 |
| **Global Std** | 7.664 |
| **Range** | 58.444 |

### Per-Class Logit Ranges

| Class | Min | Max | Mean |
|-------|-----|-----|------|
| Alternaria_Leaf | -8.140 | 22.440 | -0.197 |
| Bacterial_Blight | -15.017 | 24.845 | -0.856 |
| Fusarium_Wilt | -14.561 | 25.491 | -1.030 |
| Healthy_Leaf | -15.418 | 43.026 | 0.869 |
| Verticillium_Wilt | -7.763 | 10.967 | -0.460 |

### Required Output Scale

For symmetric INT8 quantization with zero_point=0:
```
scale = max(abs(min), abs(max)) / 127
scale = max(15.418, 43.026) / 127
scale = 0.33878729
```

**Required representable range:** [-43.365, 43.026]

---

## Task 2: Output Saturation Verification

### Objective
Compare PyTorch and ESP-DL outputs on identical inputs to verify output clipping and prediction agreement.

### Attempted Method
1. Load PyTorch model
2. Quantize ONNX with PPQ using KL calibration (300 images from TRAIN split)
3. Run inference on test set with both models
4. Compare output ranges and predictions

### Results (Preliminary - Dataset Issue Detected)

| Metric | PyTorch | ESP-DL |
|--------|---------|--------|
| **Logit Range** | [-15.418, 43.026] | [-2.0, 1.984] (dequantized) |
| **INT8 Range** | N/A | [-2, 1] |
| **Clipping** | N/A | 0% |
| **Accuracy** | 21.27% ❌ | 15.94% ❌ |
| **Agreement** | - | 14.01% ❌ |

### Critical Issue: Dataset Label Mismatch

**Expected PyTorch accuracy:** 93.72% (from Task 1)
**Measured PyTorch accuracy:** 21.27%

The severe discrepancy indicates a dataset loading or label ordering problem in the ESP-DL evaluation script. Possible causes:
1. Label indices from split_manifest.csv do not match PyTorch class mapping
2. Class order mismatch between dataset folders and model training
3. Transform or preprocessing difference between Task 1 and Task 2 scripts

**Impact:** Cannot trust Task 2 results until dataset issue is resolved.

### Observed ESP-DL Behavior (Unverified)

Despite the dataset issue, the ESP-DL model showed:
- **INT8 output range:** [-2, 1] (only 4 values used)
- **No clipping to INT8 limits** (-128 or 127)
- **Output scale:** 0.015625
- **Representable range:** [-2.0, 1.984]

This suggests the quantization is severely compressing the logit space but not actually clipping to INT8 limits. The narrow output range (only 4 distinct INT8 values) indicates the calibration may be using incorrect statistics or the model has converged to a degenerate state.

---

## Root Cause Analysis

### Verified Facts

1. **PyTorch logit range:** [-15.418, 43.026] (from Task 1, verified with correct labels)
2. **Required output scale:** 0.33878729
3. **Current ESP-DL output scale:** 0.015625 (21.7x too small)
4. **Current ESP-DL representable range:** [-2.0, 1.984] (4.6% of required)

### Calibration Investigation Results

From `investigation_tmp/calib_algorithm_results.json`:

| Algorithm | Output Scale | Range | Coverage |
|-----------|--------------|-------|----------|
| KL (default) | 0.015625 | [-2.0, 1.984] | 4.6% |
| MinMax | 0.03125 | [-4.0, 3.969] | 9.2% |
| Percentile | 0.03125 | [-4.0, 3.969] | 9.2% |

**Conclusion:** Even the best investigation calibration (MinMax) covers only 9.2% of the required logit range. No standard ESP-PPQ calibration algorithm produces an adequate output scale.

### Why Calibration Fails

1. **Calibration dataset insufficient:** 100-300 samples may not include images that produce extreme logits (e.g., Healthy_Leaf at 43.026)

2. **KL divergence limitation:** KL calibration optimizes for distribution similarity, not absolute range coverage. It can produce accurate quantization for typical values while missing outliers.

3. **Logit distribution skew:** The logit distribution is highly asymmetric (range extends much further positive than negative), which KL may not capture effectively.

4. **Calibration data source:** If calibration uses a different dataset split than test set, the distribution may not match.

---

## Existing Optimized Model

The `baseline_w8a8_optimized` model was reported to achieve 91.30% PC accuracy with:
- KL calibration
- Weight equalization (4 iterations)
- TQT optimization

However, without verification on the held-out test set with correct labels, this accuracy cannot be confirmed.

---

## Remaining Work

### Blocking Issue: Dataset Label Mismatch

**Required before proceeding:**
1. Fix dataset loading in ESP-DL evaluation script to match Task 1 behavior
2. Verify PyTorch accuracy in ESP-DL script matches 93.72%
3. Re-run Task 2 with corrected dataset

### Task 3: Calibration Experiments (Pending)

Once dataset issue is resolved, evaluate:
- KL calibration with 300, 500, and all 959 training images
- MinMax calibration with different dataset sizes
- Percentile calibration
- Custom output scale override (if API supports)

### Task 4: Candidate Model Generation (Pending)

Export successful calibrations to separate directories with full metadata.

### Task 5: Candidate Evaluation (Pending)

Evaluate all candidates on held-out test set and generate comparison table.

### Task 6: ESP32 Compatibility (Pending)

Verify best candidate model is compatible with existing ESP32-S3 firmware and memory constraints.

---

## Recommendations

### Immediate Actions

1. **Fix dataset loading issue** - Align ESP-DL evaluation script with Task 1 script to ensure identical dataset handling and label ordering

2. **Re-run Task 2** - Verify actual ESP-DL output saturation with corrected dataset

3. **Evaluate MinMax model** - Test `investigation_tmp/alg_minmax.espdl` to see if 2x wider scale improves results

### Potential Solutions (After Dataset Fix)

**Option A: Manual Output Scale Override**
- Set output scale to 0.33878729 in ESP-DL JSON metadata
- Risk: May affect intermediate layer quantization
- Requires hardware testing

**Option B: Larger Calibration Dataset**
- Use all 959 training images for calibration
- May capture extreme logit values
- Re-export model with expanded calibration

**Option C: Custom Output Range**
- If ESP-PPQ API supports, force output scale during conversion
- Maintains quantization consistency across layers
- Cleanest solution if available

**Option D: Accept Current Behavior**
- Interpret narrow INT8 range as "correct" model behavior
- Use raw INT8 values directly for argmax
- Risk: Contradicts quantization theory, may fail on edge cases

---

## Files Generated

- `model_deployment/phase7b_baseline_verification.json` - PyTorch baseline results
- `model_deployment/phase7b_task1_baseline_verification.py` - Baseline verification script
- `model_deployment/phase7b_task2_output_saturation_verification.py` - Saturation verification script (incomplete)
- `model_deployment/phase7b_task2_use_optimized_model.py` - Optimized model evaluation script (incomplete)
- `model_deployment/phase7b_optimized_model_evaluation.json` - Preliminary evaluation (unverified)

---

## Status

**Phase 7B Status:** INCOMPLETE

**Completed:**
- ✅ Task 1: Baseline verification (93.72% accuracy confirmed)

**Blocked:**
- ⏸️ Task 2: Output saturation verification (dataset label mismatch)
- ⏸️ Tasks 3-6: Dependent on Task 2 completion

**Next Required Action:**
Fix dataset loading in ESP-DL evaluation script to match Task 1 behavior, then re-run Task 2 to verify actual output saturation.

---

## Appendix: Artifacts Reference

### Models
- `mobilenet_v3_small_best.pt` - PyTorch checkpoint
- `mobilenet_v3_small.onnx` - ONNX model
- `model_deployment/baseline_w8a8_optimized/cotton_disease_espdl_w8a8_optimized.espdl` - Optimized ESP-DL model

### Datasets
- `datasets/processed/train` - 959 images
- `datasets/processed/val` - 207 images
- `datasets/processed/test` - 207 images (held-out)
- `datasets/metadata/split_manifest.csv` - Split manifest
- `datasets/metadata/dataset_summary.json` - Dataset statistics

### Metadata
- `class_mapping.json` - Class index to name mapping
- `model_deployment/investigation_tmp/calib_algorithm_results.json` - Calibration algorithm comparison
