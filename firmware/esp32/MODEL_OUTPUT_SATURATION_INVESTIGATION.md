# Phase 2: Local AI Correctness - Model Output Saturation Investigation

**Status:** In Progress
**Date:** 2026-11-03
**Objective:** Investigate why ESP-DL model outputs are saturated (127/-128) and determine if predictions are reliable.

---

## Executive Summary

**Problem:** All Phase 6.4 inspections predicted "Bacterial_Blight" with saturated INT8 outputs (127 for class 1, -128 for classes 2 and 3).

**Expected Behavior:** PC-side validation shows 91.30% accuracy with balanced predictions across all five classes.

**Investigation Scope:**
1. Input tensor quantization and normalization
2. Input tensor statistics (saturation analysis)
3. Output tensor interpretation
4. PC vs ESP32-S3 comparison
5. Root cause identification

---

## 1. Current Observations

### 1.1 Phase 6.4 Results (Hardware)

| Inspection | Predicted Class | Raw INT8 Outputs | Status |
|------------|-----------------|------------------|--------|
| 001 | Bacterial_Blight | [65, 127, -128, -128, 109] | SATURATED |
| 002 | Bacterial_Blight | [65, 127, -128, -128, 109] | SATURATED |
| 003 | Bacterial_Blight | [65, 127, -128, -128, 109] | SATURATED |
| 004 | Bacterial_Blight | [65, 127, -128, -128, 109] | SATURATED |
| 005 | Bacterial_Blight | [65, 127, -128, -128, 109] | SATURATED |
| 006 | Bacterial_Blight | [65, 127, -128, -128, 109] | SATURATED |
| 007 | Bacterial_Blight | [65, 127, -128, -128, 109] | SATURATED |
| 008 | Bacterial_Blight | [65, 127, -128, -128, 109] | SATURATED |
| 009 | Bacterial_Blight | [65, 127, -128, -128, 109] | SATURATED |
| 010 | Bacterial_Blight | [65, 127, -128, -128, 109] | SATURATED |

**Key Observation:** All 10 runs produced identical outputs, suggesting:
- Either the camera captured the same scene 10 times
- Or the input tensor is constant/identical
- Or the model is producing constant outputs regardless of input

### 1.2 PC-Side Validation (Expected)

**Model:** `cotton_disease_espdl_w8a8_optimized.espdl`
**Accuracy:** 91.30%
**Confusion Matrix:**
```
[[25  0  0  0  1]  Alternaria: 25/26 (96%)
 [ 0 29  3  0  1]  Bacterial: 29/33 (88%)
 [ 0  1 48   0  2]  Fusarium: 48/51 (94%)
 [ 0  0  0 50  0]  Healthy: 50/50 (100%)
 [ 5  5  0  0 37]] Verticillium: 37/47 (79%)
```

**Expected Behavior:** Balanced predictions across all five classes, not saturated outputs.

---

## 2. Preprocessing Implementation Review

### 2.1 Current Quantization Formula (from preprocessing.cpp)

```cpp
const double kMean[3] = {0.485, 0.456, 0.406};
const double kStd[3] = {0.229, 0.224, 0.225};

// For each channel c and pixel value v [0, 255]:
const double pixel = (double)v / 255.0;
const double normalized = (pixel - kMean[c]) / kStd[c];
const double inv_scale = std::ldexp(1.0, -input_exponent);  // 2^6 = 64 for exponent -6
const double qf = normalized * inv_scale + (double)zero_point + 0.5;
int q = (int)std::floor(qf);
if (q < -128) q = -128;
if (q > 127) q = 127;
```

**Parameters:**
- Input exponent: -6
- Zero point: 0
- Quantization scale: 2^(-6) = 1/64 ≈ 0.015625

**Formula simplified:**
```
q = floor(((v/255 - mean) / std) * 64 + 0.5)
```

### 2.2 Quantization LUT Analysis

For each channel, the LUT maps uint8 [0, 255] → int8 [-128, 127].

**Expected behavior:** After ImageNet normalization, most values should be in a reasonable range that maps to non-saturated INT8 values.

**Potential issues:**
1. If normalized values are very large (e.g., > 2.0), they will saturate at 127
2. If normalized values are very small (e.g., < -2.0), they will saturate at -128
3. If the LUT generation formula is incorrect, all inputs could be mapped incorrectly

### 2.3 Input Tensor Statistics (from Phase 6.2)

**Status:** Need to examine Phase 6.2 logs for input tensor statistics (min, max, mean, stddev, saturation count).

**Required:** Check if input tensor is already saturated before inference.

---

## 3. Investigation Plan

### 3.1 Step 1: Examine Input Tensor Statistics

**Action:** Extract Phase 6.2 preprocessing statistics from logs.

**Required data:**
- Input tensor min/max values
- Input tensor mean/stddev
- Input tensor saturation count (count_neg128, count_pos127)
- Input tensor hash

**Expected result:** Input tensor should have reasonable variance and minimal saturation (< 5%).

**If saturated:** The quantization LUT is incorrect or normalization is being applied incorrectly.

### 3.2 Step 2: Verify Quantization LUT Values

**Action:** Calculate expected LUT values for representative pixel values.

**Test cases:**
- v = 0 (black pixel)
- v = 128 (mid-gray)
- v = 255 (white pixel)

**Expected LUT values (approximate):**
- v=0: q ≈ floor(((0/255 - 0.485) / 0.229) * 64 + 0.5) ≈ floor(-2.117 * 64 + 0.5) ≈ -135 → clamped to -128
- v=128: q ≈ floor(((128/255 - 0.485) / 0.229) * 64 + 0.5) ≈ floor(0.12 * 64 + 0.5) ≈ 8
- v=255: q ≈ floor(((255/255 - 0.485) / 0.229) * 64 + 0.5) ≈ floor(2.247 * 64 + 0.5) ≈ 144 → clamped to 127

**Expected result:** LUT should map reasonable pixel values to non-saturated INT8 range.

### 3.3 Step 3: Check Output Dequantization

**Current dequantization formula (from espdl_inference_main.cpp):**
```cpp
const float dequantized = output_data[i] * powf(2.0f, output_exponent);
```

For exponent -6:
```
dequantized = int8_value * 2^(-6) = int8_value / 64
```

**Example:**
- 127 → 127/64 ≈ 1.984
- -128 → -128/64 ≈ -2.000

**Expected result:** Dequantized logits should be in reasonable range (e.g., -5 to +5).

### 3.4 Step 4: Compare PC vs ESP32-S3 Inference

**Action:** Run PC-side inference on the same test image to get reference outputs.

**Required:**
- Test image captured from camera (saved to SD)
- PC-side preprocessing using same formula
- PC-side ESP-DL inference (if possible) or PyTorch reference
- Compare output logits

**Expected result:** PC and ESP32-S3 should produce similar output logits (within quantization tolerance).

### 3.5 Step 5: Check Model Loading

**Action:** Verify model is loaded correctly and kernel patch is applied.

**Checks:**
- Model file SHA-256 matches expected value
- Model magic bytes are "EDL2"
- Input/output tensor shapes are correct
- Kernel patch is applied

**Expected result:** Model should load without errors and pass model->test().

---

## 4. Hypotheses

### Hypothesis 1: Input Tensor is Saturated

**If true:** The quantization LUT is mapping most/all pixel values to -128 or 127.

**Evidence needed:** Input tensor statistics showing high saturation count.

**Fix:** Correct quantization formula or LUT generation.

### Hypothesis 2: Model Input is Not Populated

**If true:** The input tensor buffer is not being written, contains zeros, or contains garbage.

**Evidence needed:** Input tensor hash should change between different camera captures.

**Fix:** Ensure preprocessing_run() correctly populates the input tensor buffer.

### Hypothesis 3: Model Output Interpretation is Wrong

**If true:** The model is producing correct outputs, but the dequantization or argmax logic is wrong.

**Evidence needed:** Compare raw INT8 outputs with PC reference.

**Fix:** Correct output interpretation logic.

### Hypothesis 4: Model is Degraded or Incorrect

**If true:** The ESP-DL model file is corrupted, has wrong quantization parameters, or kernel patch is not applied.

**Evidence needed:** Compare model->test() results with PC validation.

**Fix:** Re-generate model or apply correct kernel patch.

### Hypothesis 5: Camera Captured Same Scene

**If true:** The camera was not moved between captures, so all 10 inspections captured the same leaf.

**Evidence needed:** Input tensor hash should be identical if scene is same.

**Fix:** This is expected behavior, not a bug. Test with different scenes.

---

## 5. Next Steps

### Immediate Actions

1. **Extract Phase 6.2 input tensor statistics** from build logs
2. **Calculate expected LUT values** for test cases
3. **Capture test image** from camera and save to SD
4. **Run PC-side inference** on test image for reference
5. **Compare inputs and outputs** between PC and ESP32-S3

### Required Files

- Phase 6.2 preprocessing statistics (from logs)
- Test image from camera (saved to SD)
- PC-side inference script
- Model comparison tool

---

## 6. Deliverables

### Phase 2 Report

Will include:
1. Root cause of output saturation
2. PC vs ESP32-S3 comparison using identical input tensors
3. Input and output quantization details
4. Actual prediction results across all five classes
5. Proposed correction and affected files
6. Hardware test logs and measured inference performance

---

**Status:** Investigation in progress - need to extract Phase 6.2 statistics and perform PC comparison.
