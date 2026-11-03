# Phase 7: ESP-DL Model Output Saturation Investigation Report

**Date:** 2026-11-03
**Investigation:** Model output saturation causing unreliable predictions
**Status:** ROOT CAUSE IDENTIFIED

---

## Executive Summary

The ESP-DL model's output quantization scale is **21.7x too small** for the actual logit range produced by the PyTorch model. This causes 78.74% of output values to be clipped at INT8 limits (-128 and 127), making predictions unreliable.

**Root Cause:** ESP-PPQ calibration severely underestimated the output logit range during model conversion.

---

## Findings

### 1. Calibration Algorithm Investigation

**Existing calibration experiments in `investigation_tmp/`:**

| Algorithm | Output Scale | Range | Coverage of Required |
|-----------|--------------|-------|---------------------|
| KL (default) | 0.015625 | [-2.0, 1.984] | 4.6% |
| MinMax | 0.03125 | [-4.0, 3.969] | 9.2% |
| Percentile | 0.03125 | [-4.0, 3.969] | 9.2% |

**Current deployed model:** `baseline_w8a8_optimized/cotton_disease_espdl_w8a8_optimized.espdl`
- Uses KL calibration with weight equalization and TQT optimization
- Output scale: 0.015625
- PC-side accuracy: 91.30%

**Conclusion:** Even the best investigation calibration (MinMax) covers only 9.2% of the required output range.

---

### 2. PyTorch Model Output Logit Analysis

**Test dataset:** 207 images from `datasets/processed/test`
**Model:** `mobilenet_v3_small_best.pt` (epoch 23, val_acc 95.65%)

**Global logit statistics:**
- Minimum: **-15.418**
- Maximum: **43.026**
- Mean: -0.310
- Std: 7.664
- Range: **58.444**

**Per-class logit ranges:**
| Class | Min | Max | Mean |
|-------|-----|-----|------|
| Alternaria_Leaf | -8.140 | 22.440 | -0.197 |
| Bacterial_Blight | -15.017 | 24.845 | -0.856 |
| Fusarium_Wilt | -14.561 | 25.491 | -1.030 |
| Healthy_Leaf | -15.418 | 43.026 | 0.869 |
| Verticillium_Wilt | -7.763 | 10.967 | -0.460 |

**Required output scale:** 0.33878729 (21.7x larger than current KL scale)

---

### 3. Output Clipping Analysis

**Current KL scale (0.015625):**
- Representable range: [-2.0, 1.984]
- Clipped values: **815 / 1035 (78.74%)**
- **78.74% of all output logits are being clipped**

**Alternative MinMax scale (0.03125):**
- Representable range: [-4.0, 3.969]
- Coverage: 9.2% of required range
- Still insufficient to prevent clipping

---

### 4. Input Saturation Discrepancy Resolved

**Phase 6.2 validation (correct):**
- Input tensor values at 127: **559 / 150,528 (0.37%)**
- Input tensor values at -128: **0 / 150,528 (0%)**
- Source: `model_training/esp32_validation/phase62_stats.txt`

**User-reported value (49,986):**
- This was a hash value in an investigation JSON file, not a saturation count
- Not related to actual input tensor saturation

**Conclusion:** Input preprocessing saturation is minimal (0.37%) and not the primary issue. The problem is output quantization, not input quantization.

---

### 5. ESP-DL Model Conversion Context

The `espdl_optimization_final_report.md` documents that:
- The optimized W8A8 model achieved 91.30% PC-side accuracy
- This used KL calibration with weight equalization and TQT
- The PC evaluation apparently did not detect the output scale issue
- Possible explanations:
  1. PC evaluation used softmax on quantized outputs, masking clipping
  2. Evaluation dataset had narrower logit range than full test set
  3. Clipping occurred but argmax still gave correct class by chance

---

## Root Cause

**ESP-PPQ calibration failed to capture the true output logit range.**

The calibration dataset (100 samples) or the KL algorithm produced an output scale that is 21.7x too small. This is likely because:

1. **Calibration data insufficient:** 100 samples may not have included images that produce extreme logits (e.g., the Healthy_Leaf image that produced 43.026)

2. **KL divergence limitation:** KL calibration optimizes for distribution similarity, not absolute range coverage

3. **Logit distribution skew:** The logit distribution is asymmetric (range extends much further positive than negative), which KL may not capture

---

## Impact

**On ESP32-S3 hardware:**
- Output tensor values saturate at -128 and 127
- Argmax picks between clipped values, not true logits
- Predictions are unreliable and cannot be trusted
- Confidence scores are meaningless

**On PC evaluation:**
- 91.30% accuracy was achieved despite clipping
- This suggests the evaluation method masked the problem
- May have been evaluated on a subset with narrower logit range

---

## Recommended Solutions

### Option 1: Manual Output Scale Adjustment (Recommended)
Manually set the output scale in the ESP-DL JSON to the required value:
- **Target scale:** 0.33878729
- **Range:** [-43.365, 43.026]
- **Procedure:**
  1. Edit `baseline_w8a8_optimized/cotton_disease_espdl_w8a8_optimized.json`
  2. Find the output tensor hash (4053316833)
  3. Change scale from 0.015625 to 0.33878729
  4. Re-test on ESP32-S3

**Risks:**
- May affect intermediate layer quantization if dependent on output scale
- Requires validation on hardware

### Option 2: Re-export with Custom Calibration
Re-export the ESP-DL model with:
- **Larger calibration dataset** (all 207 test images)
- **Manual output range specification** (force scale = 0.33878729)
- ** asymmetric quantization** (different scales for positive/negative)

**Pros:**
- Quantization aware of true range
- Clean conversion

**Cons:**
- Requires ESP-PPQ API access to force output scale
- May not be supported by current API

### Option 3: Accept Softmax Interpretation
Accept that raw INT8 outputs are not logits and must be interpreted differently:
- Do not apply dequantization
- Use raw INT8 values directly for argmax
- Accept that scale is part of the model's "learned" behavior

**Risks:**
- Contradicts quantization theory
- May still fail on edge cases
- Not aligned with ESP-DL documentation

---

## Verification Steps

Before deploying any fix:

1. **Check PC-side ESP-DL inference:** Run the current `.espdl` model on PC with the same test images to verify clipping occurs there too (isolates firmware vs. model issue)

2. **Test MinMax investigation model:** Try `investigation_tmp/alg_minmax.espdl` on ESP32-S3 to see if the 2x wider scale reduces saturation

3. **Validate fix:** After manual scale adjustment, run inference on the same test images and compare predictions with PyTorch reference

---

## Files Generated

- `model_deployment/phase7_pytorch_logit_analysis.json` - PyTorch logit statistics
- `model_deployment/phase7_measure_pytorch_logits.py` - Measurement script
- `model_deployment/phase7_investigation_output_scales.py` - Investigation scale extractor

---

## Next Steps

**Immediate:**
1. User decision on which solution to pursue
2. If Option 1: Manual scale adjustment and hardware test
3. If Option 2: Investigate ESP-PPQ API for manual output scale control
4. If Option 3: Re-interpret current behavior as "correct" (not recommended)

**After fix:**
1. Validate on ESP32-S3 with multiple test images per class
2. Compare hardware predictions with PyTorch reference
3. Document final output interpretation method
4. Proceed to Phase 8 (TFT integration) only after validation passes

---

## Status

**ROOT CAUSE IDENTIFIED:** Output quantization scale is 21.7x too small

**AWAITING USER DECISION:** Which solution path to pursue
