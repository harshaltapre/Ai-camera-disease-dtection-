# Phase 6.3: Camera-to-Model Local Inference Integration Report

**Date:** November 3, 2026
**Project:** Cotton Disease Identification System - ESP32-S3
**Phase:** 6.3 - Camera-to-Model Local Inference Integration

---

## Executive Summary

Phase 6.3 successfully integrated the OV3660 camera capture, Phase 6.2 preprocessing pipeline, and ESP-DL model inference into an end-to-end local inference system. The firmware completed 5 inference runs without crashes, watchdog resets, or memory leaks. However, **all 5 runs predicted the same class (Healthy_Leaf)** with severely saturated output values, indicating a preprocessing-quantization mismatch that requires investigation before production deployment.

**Status:** ⚠️ **PARTIAL SUCCESS** - Pipeline functional, but model outputs saturated

---

## Implementation

### Modified Files

1. **`firmware/esp32/espdl_inference/main/espdl_inference_main.cpp`**
   - Added class name mapping array for 5 disease classes
   - Added `kInferenceRuns = 5` constant
   - Updated main header to reflect Phase 6.3
   - Replaced `idle_forever()` after Phase 6.2 with Phase 6.3 inference loop
   - Added debug logging for input tensor hash and sample values

2. **`firmware/esp32/espdl_inference/build_phase63.bat`**
   - Created batch file for build, flash, and monitor

### Phase 6.3 Pipeline

```
OV3660 Camera Capture (800×600 JPEG)
  ↓
JPEG Decoding (ESP-DL/software JPEG)
  ↓
RGB888 (800×600)
  ↓
Bilinear/Antialiased Resize (224×224)
  ↓
ImageNet Normalization
  ↓
INT8 Quantization (exponent -6, zero_point 0)
  ↓
ESP-DL Inference
  ↓
5-Class Prediction
```

### Code Changes Summary

```cpp
// Class mapping
static const char *kClassNames[5] = {
    "Alternaria_Leaf",
    "Bacterial_Blight",
    "Fusarium_Wilt",
    "Healthy_Leaf",
    "Verticillium_Wilt"
};

// Inference loop (5 runs with 5-second gaps)
for (int run = 0; run < kInferenceRuns; run++) {
    // 1. Capture from camera
    camera_driver_capture(&fb);

    // 2. Preprocess into model input tensor
    preprocessing_run(fb->buf, fb->len, input_exponent, input_zero_point, tensor_data, ...);

    // 3. Run ESP-DL inference
    model->run(dl::RUNTIME_MODE_SINGLE_CORE);

    // 4. Read outputs and find argmax
    output_data = static_cast<const int8_t *>(output->get_element_ptr());
    // ... find max index and log prediction
}
```

---

## Test Results

### Hardware Configuration
- **MCU:** ESP32-S3-WROOM-1-N16R8
- **Board:** Keyestudio MB0184 ESP32-S3 CAM
- **Camera:** OV3660 (800×600 SVGA, JPEG quality 10)
- **PSRAM:** 8 MB AP Memory
- **Flash:** 16 MB
- **SD Card:** 3.79 GB FAT32 (SDMMC 1-bit, 20 MHz)
- **CPU Frequency:** 160 MHz
- **Model:** `/sdcard/plant_ai/model/cotton_disease_espdl_w8a8_optimized.espdl` (1,788,944 bytes)

### Previous Phases Status

| Phase | Status | Key Results |
|-------|--------|-------------|
| Phase 4 | ✅ PASS | Model test with embedded reference input |
| Phase 5 | ✅ PASS | Benchmark: 293.59 ms avg, 3.4 FPS |
| Phase 6.1 | ✅ PASS | Camera capture 800×600 JPEG |
| Phase 6.2 | ✅ PASS | Preprocessing validation (deterministic, no memory leaks) |

### Phase 6.3 Inference Results

All 5 runs completed successfully. The camera captured different images (JPEG sizes varied from 13,564 to 13,759 bytes), but the model predicted the same class each time.

| Run | Predicted Class | Raw INT8 Outputs [A, B, F, H, V] | Dequantized Outputs | JPEG Size (bytes) | Total Time (ms) |
|-----|-----------------|-----------------------------------|---------------------|-------------------|------------------|
| 1 | Healthy_Leaf | [-128, 5, -128, 127, 127] | [-2.0, 0.078, -2.0, 1.984, 1.984] | 13,564 | 812.83 |
| 2 | Healthy_Leaf | [-128, 32, -128, 127, 127] | [-2.0, 0.500, -2.0, 1.984, 1.984] | 13,730 | 813.14 |
| 3 | Healthy_Leaf | [-128, 19, -128, 127, 127] | [-2.0, 0.297, -2.0, 1.984, 1.984] | 13,731 | 812.61 |
| 4 | Healthy_Leaf | [-128, -3, -128, 127, 127] | [-2.0, -0.047, -2.0, 1.984, 1.984] | 13,755 | 813.09 |
| 5 | Healthy_Leaf | [-128, 35, -128, 127, 127] | [-2.0, 0.547, -2.0, 1.984, 1.984] | 13,759 | 813.13 |

**Legend:**
- A = Alternaria_Leaf
- B = Bacterial_Blight
- F = Fusarium_Wilt
- H = Healthy_Leaf
- V = Verticillium_Wilt

### Performance Metrics (Average)

| Stage | Time (ms) | Percentage |
|-------|-----------|------------|
| Capture | 27.17 | 3.3% |
| Preprocessing | 490.62 | 60.3% |
| Inference | 295.18 | 36.3% |
| **Total** | **812.96** | **100%** |

**Throughput:** ~1.23 FPS

### Timing Breakdown (Averages)

- **JPEG Decode:** ~101 ms
- **Resize:** ~369 ms
- **Quantization:** ~20 ms
- **ESP-DL Inference:** ~295 ms

### Memory Stability

| Stage | Internal RAM Free | PSRAM Free |
|-------|-------------------|------------|
| Before capture | 267,843 B | 5,959,616 B |
| After capture | 267,843 B | 5,959,616 B |
| After preprocessing | 267,843 B | 5,959,616 B |
| After inference | 267,843 B | 5,959,616 B |

**Memory Usage:** Stable across all 5 runs - no leaks detected.

### Preprocessing Validation (from Phase 6.2)

- **Decode:** 800×600 RGB888
- **Resize:** 224×224×3 (antialiased bilinear)
- **Normalization:** ImageNet (mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
- **Quantization:** INT8, exponent=-6, zero_point=0
- **Determinism:** 10 runs, identical hashes
- **Tensor Range:** [-90, 104], mean=-33.48, std=45.12

---

## Critical Issue: Model Output Saturation

### Problem Description

All 5 inference runs produced severely saturated output values:
- **Healthy_Leaf:** 127 (maximum positive INT8)
- **Verticillium_Wilt:** 127 (maximum positive INT8)
- **Alternaria_Leaf:** -128 (maximum negative INT8)
- **Fusarium_Wilt:** -128 (maximum negative INT8)
- **Bacterial_Blight:** Varies between -3 and 35 (only class that changes)

This pattern matches the benchmark warm-up output: `[-24, 127, -128, -128, -6]`

### Evidence of Functional Pipeline

The varying Bacterial_Blight scores (5, 32, 19, -3, 35) and different JPEG sizes prove:
1. ✅ Camera is capturing different images
2. ✅ Preprocessing is processing different inputs
3. ✅ Model is running on real data (not using deterministic test input)
4. ✅ Input tensor is being populated (would otherwise be identical)

### Possible Causes

1. **Input tensor population issue** - Preprocessed data might not be correctly written to ESP-DL input buffer
2. **Preprocessing-quantization mismatch** - The quantization formula might not match the training setup
3. **Training preprocessing difference** - The model might have been trained with different normalization/quantization
4. **Zero point issue** - Model might expect non-zero zero_point despite metadata showing 0

### Preprocessing vs Training Pipeline Comparison

**Training Pipeline** (`candidate_a_optimized_w8a8.py`):
```python
img_array = np.array(img, dtype=np.float32) / 255.0
img_array = (img_array - np.array(MEAN, dtype=np.float32)) / np.array(STD, dtype=np.float32)
img_array = img_array.transpose(2, 0, 1)  # NCHW
```

**Device Pipeline** (`preprocessing.cpp`):
```cpp
const double pixel = (double)v / 255.0;
const double normalized = (pixel - kMean[c]) / kStd[c];
const double qf = normalized * inv_scale + (double)zero_point + 0.5;
int q = (int)std::floor(qf);
// NHWC layout
```

**Constants:**
- Mean: [0.485, 0.456, 0.406] ✅ Match
- Std: [0.229, 0.224, 0.225] ✅ Match
- Input exponent: -6 ✅ Match
- Zero point: 0 ✅ Match

**Difference:** Layout (NCHW vs NHWC) - ESP-DL expects NHWC for the input tensor, which matches the device implementation.

### Quantization Formula Verification

**ESP-DL Documentation:**
```
real_value = int_value * 2^exponent
Q = Clip(Round(R / Scale), MIN, MAX)
```

**Device Implementation:**
```cpp
const double inv_scale = std::ldexp(1.0, -input_exponent);  // 2^6 = 64
const double qf = normalized * inv_scale + (double)zero_point + 0.5;
int q = (int)std::floor(qf);
```

With exponent=-6, scale=2^-6=0.015625, inv_scale=64:
- normalized value × 64 + 0.5 → floor → clip to [-128, 127]

This formula matches ESP-DL's expectations.

---

## Serial Log

Complete serial output from the 5 inference runs is documented in the session history. Key excerpts:

```
I (19309) espdl_inference: Phase 6.3: Inference run 1/5
I (19409) espdl_inference: Phase 6.3: Captured 800x600 JPEG (13564 bytes) in 27.17 ms
I (19919) espdl_inference: Phase 6.3: Preprocessed 800x600 -> 224x224x3 in 490.51 ms
I (20229) espdl_inference: Phase 6.3: Inference completed in 295.15 ms
I (20239) espdl_inference:   [0] Alternaria_Leaf: -128 (dequantized: -2.000000)
I (20239) espdl_inference:   [1] Bacterial_Blight: 5 (dequantized: 0.078125)
I (20249) espdl_inference:   [2] Fusarium_Wilt: -128 (dequantized: -2.000000)
I (20259) espdl_inference:   [3] Healthy_Leaf: 127 (dequantized: 1.984375)
I (20269) espdl_inference:   [4] Verticillium_Wilt: 127 (dequantized: 1.984375)
I (20269) espdl_inference: Phase 6.3: Predicted class: Healthy_Leaf (index 3, raw value 127)
```

---

## Unresolved Issues

### 1. Model Output Saturation (HIGH PRIORITY)

**Status:** 🔴 **UNRESOLVED**

The model outputs are saturated at INT8 extremes (-128 and 127), causing all predictions to default to Healthy_Leaf. This prevents meaningful disease classification.

**Next Steps:**
- Add debug logging to verify input tensor hash changes between runs (implemented)
- Verify preprocessed data is actually written to ESP-DL input buffer
- Test with PC-side inference on the same quantized input to isolate the issue
- Review ESP-DL model metadata to confirm input/output quantization parameters
- Consider re-quantizing the model with different calibration settings

### 2. Preprocessing Pipeline Validation

**Status:** 🟡 **PARTIALLY VALIDATED**

Phase 6.2 PC-vs-device validation showed small differences due to resize implementation differences (21.40% exact match in RGB, max error 7/255). These differences are small but may affect model accuracy.

**Note:** The user explicitly instructed not to modify preprocessing to force Pillow bit-level compatibility.

---

## Conclusion

### What Works

1. ✅ **End-to-end pipeline functional** - Camera → Preprocessing → Inference → Prediction
2. ✅ **No crashes or watchdog resets** - Stable across 5 runs
3. ✅ **No memory leaks** - Internal RAM and PSRAM stable
4. ✅ **Camera capture working** - Different images captured successfully
5. ✅ **Preprocessing deterministic** - Phase 6.2 validated
6. ✅ **ESP-DL model loads and runs** - Inference completes in ~295 ms
7. ✅ **Timing consistent** - Capture: 27 ms, Preprocessing: 491 ms, Inference: 295 ms

### What Needs Investigation

1. 🔴 **Model output saturation** - All predictions default to Healthy_Leaf due to saturated outputs
2. 🟡 **Preprocessing accuracy** - Small PC/device differences in resize implementation

### Phase 6.3 Status

**Status:** ⚠️ **PARTIAL SUCCESS**

The camera-to-model inference pipeline is technically functional and stable, but the model outputs are saturated, preventing meaningful disease classification. This issue must be resolved before proceeding to Phase 6.4 (result storage) or Phase 6.5 (Wi-Fi integration).

### Recommendation

**Do not proceed to Phase 6.4 until the saturation issue is resolved.** The current implementation cannot reliably classify cotton diseases.

**Immediate next step:** Run the firmware with the added debug logging to verify input tensor population and identify whether the issue is in preprocessing, quantization, or model loading.

---

## Appendix

### Files Modified

1. `firmware/esp32/espdl_inference/main/espdl_inference_main.cpp`
2. `firmware/esp32/espdl_inference/build_phase63.bat`

### Files Created

1. `firmware/esp32/PHASE_6_3_INFERENCE_REPORT.md` (this file)

### Related Reports

- `firmware/esp32/PHASE61_REPORT.md` - Camera integration
- `firmware/esp32/PHASE_6_2_PREPROCESSING_AUDIT.md` - Preprocessing audit
- `firmware/esp32/PHASE_6_2_PC_DEVICE_VALIDATION.md` - PC-vs-device validation
- `model_training/esp32_validation/PHASE_6_2_PC_DEVICE_VALIDATION.md` - Validation copy

### Class Mapping

| Index | Class Name |
|-------|------------|
| 0 | Alternaria_Leaf |
| 1 | Bacterial_Blight |
| 2 | Fusarium_Wilt |
| 3 | Healthy_Leaf |
| 4 | Verticillium_Wilt |

### Quantization Parameters

- **Input Shape:** [1, 224, 224, 3]
- **Input Type:** INT8
- **Input Exponent:** -6
- **Input Scale:** 0.015625 (2^-6)
- **Input Zero Point:** 0
- **Output Shape:** [1, 5]
- **Output Type:** INT8
- **Output Exponent:** -6

### ImageNet Normalization Constants

- **Mean:** [0.485, 0.456, 0.406]
- **Std:** [0.229, 0.224, 0.225]
