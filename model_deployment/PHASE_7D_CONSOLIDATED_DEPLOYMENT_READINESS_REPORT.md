# Phase 7D: Consolidated Model Selection and Hardware Deployment Readiness Report

**Project:** Cotton Plant Disease Identification System  
**Hardware:** ESP32-S3 CAM MB0184  
**Date:** 2026-11-04

---

## Executive Summary

This report consolidates all model candidates and hardware deployment readiness for the ESP32-S3 cotton leaf disease identification system. After comprehensive audit, the **primary recommendation is to complete TFLite INT8 PC validation** before proceeding with hardware deployment.

**Key Finding:** ESP-DL per-channel quantization (E07) has a **fundamental runtime limitation** on ESP32-S3 that cannot be fixed through configuration changes. The E01 per-tensor candidate has not been hardware-tested and achieves only 88.89% PC accuracy (below the 90% target). TFLite INT8 has not been validated on the full validation set but shows promise based on TFLite FP32's 100% prediction agreement.

**Critical Decision:** Stop ESP-DL assembly modifications. The E07 failure is not a configuration error but a fundamental ESP-DL runtime limitation for per-channel quantization on ESP32-S3.

---

## Task 1: Model Candidate Audit

### Complete Model Inventory

| Candidate | Path | Size (MB) | SHA-256 (prefix) | Quantization | PC Accuracy | Status |
|-----------|------|----------|------------------|--------------|-------------|--------|
| PyTorch Checkpoint | `model_training/outputs/mobilenet_v3_small_best.pt` | 17.67 | af830de18e2e | FP32 | 95.65% (val) | Training baseline |
| ONNX FP32 | `mobilenet_v3_small.onnx` | 5.81 | 418a30abb08d | FP32 | 95.65% (val) | Intermediate format |
| E07 Per-Channel ESP-DL | `model_deployment/phase7b_task3b/frozen_candidate/candidate.espdl` | 1.86 | 8fabbb832c6d | INT8 per-channel | 94.69% | ❌ Hardware failed |
| E07 SD Copy | `firmware/esp32/espdl_test_3b/sd_staging/plant_ai/model/E07_shift_fixed.espdl` | 1.86 | 8fabbb832c6d | INT8 per-channel | 94.69% | Hardware test copy |
| E01 Per-Tensor ESP-DL | `model_deployment/phase7b_task3/experiments/E01_kl_eq_tqt_100/candidate.espdl` | 1.71 | 67d11c623764 | INT8 per-tensor | 88.89% | ⏳ Hardware pending |
| S16 Experimental ESP-DL | `model_deployment/phase7b_task3/experiments/S01_kl_100_w16a16/candidate.espdl` | 3.36 | d096c7742281 | S16/W16 per-tensor | 68.12% | ❌ Not acceptable |
| TFLite FP32 | `model_deployment/cotton_disease_deployment/cotton_disease.tflite` | 5.91 | 00845dacee81 | FP32 | 100% agreement | ✅ Reference |
| TFLite INT8 | `model_deployment/cotton_disease_deployment_int8/cotton_disease_int8.tflite` | 1.63 | abc0fd795b0d | Full INT8 | Unknown | ⏳ Validation pending |

### Artifact Verification

All key artifacts have been verified and SHA-256 hashes calculated. The PyTorch checkpoint, ONNX model, and both TFLite models are available and intact.

---

## Task 2: E07 Hardware Failure Review

### PC Validation Results

- **Validation accuracy:** 94.69%
- **Macro F1:** 0.9412
- **Prediction agreement with PyTorch:** 96.62%
- **Output exponent:** -2

The E07 model achieved excellent PC validation results, making it a strong candidate in theory.

### Hardware Failure Sequence

**Failure 1: Missing Kernel Lookup Entries**
- **Issue:** ESP-DL kernel lookup failed for 9 packed keys
- **Fix:** Added 96 lookup rules in Conv.yml
- **Status:** ✅ Resolved

**Failure 2: Null-Pointer Crash**
- **Issue:** ESP-DL ESP32-S3 implementation did not populate the per-channel scale-factor pointer
- **Root Cause:** Fundamental ESP-DL runtime limitation for per-channel quantization on ESP32-S3
- **Status:** ❌ Unresolved

### Conclusion

E07 is a promising PC model candidate (94.69% accuracy) but is **not currently a working ESP32-S3 model** due to a fundamental ESP-DL runtime limitation with per-channel quantization. This is not a configuration error that can be fixed through assembly modifications or parameter tuning.

**Critical Constraint:** Do NOT continue modifying ESP-DL assembly to fix per-channel issues. The null-pointer crash is a runtime limitation, not a configuration problem.

---

## Task 3: E01 Audit

### Model Details

- **Path:** `model_deployment/phase7b_task3/experiments/E01_kl_eq_tqt_100/candidate.espdl`
- **Size:** 1.71 MB
- **SHA-256:** 67d11c623764317510b0...
- **Quantization scheme:** Per-tensor INT8
- **PC validation accuracy:** 88.89%
- **Status:** PC validated; hardware pending

### E01 Assessment

**Advantages:**
- ✅ Per-tensor INT8 (simpler than per-channel, better ESP-DL support)
- ✅ Compact size (1.71 MB)
- ✅ Model file exists with companion ONNX (6.1 MB)

**Disadvantages:**
- ❌ PC validation accuracy 88.89% (below 90% target)
- ⚠️ Hardware validation pending
- ❌ Per-class performance unknown
- ⚠️ Does not meet accuracy target

### Risk Assessment

**Medium Risk:** 
- Accuracy below target may indicate quantization quality issues
- Per-tensor may have lower accuracy than per-channel
- Hardware validation could reveal additional issues
- If hardware fails, E07 already failed, leaving no ESP-DL options

---

## Task 4: TFLite INT8 Audit

### Model Details

- **Path:** `model_deployment/cotton_disease_deployment_int8/cotton_disease_int8.tflite`
- **Size:** 1.63 MB
- **SHA-256:** abc0fd795b0d7e16fb67...
- **Quantization:** Full INT8 (weights + activations)
- **Input type:** uint8 (0-255)
- **Output type:** int8 (quantized)
- **PC validation status:** NOT COMPLETED
- **Reported compatibility:** "Perfect / Highly Compatible with TFLM and ESP-NN"

### Companion Files

- `model_config.json` (406 bytes)
- `labels.txt` (77 bytes)
- `esp32_s3_quantization_report.json` (260 bytes)

### Resource Estimates

- **Model size:** 1.63 MB (fits in 16 MB flash)
- **Estimated tensor arena:** 3.3 MB (fits in 8 MB PSRAM)
- **Estimated inference time:** 200-500 ms

### TFLite FP32 Reference

The TFLite FP32 model achieved **100% prediction agreement** with PyTorch during conversion validation, indicating the TFLite conversion pipeline preserves model behavior exactly.

### TFLite INT8 Assessment

**Advantages:**
- ✅ Compact size (1.63 MB)
- ✅ Resource constraints met (flash/PSRAM)
- ✅ TFLite FP32 achieved 100% agreement (pipeline is sound)
- ✅ Mature ecosystem (industry-standard)
- ✅ Better documentation than ESP-DL
- ✅ Better operator support (HardSwish, HardSigmoid)

**Disadvantages:**
- ❌ Full 207-image validation NOT completed
- ❌ Actual accuracy and macro F1 unknown
- ⚠️ HardSwish/HardSigmoid ESP32-S3 support needs verification
- ⚠️ Preprocessing requires raw pixels [0-255], not normalized (different from PyTorch training)

### Missing Evidence

- Actual INT8 accuracy on validation set
- INT8 macro F1 score
- Per-class performance
- Prediction agreement with PyTorch
- Confusion matrix
- HardSwish/HardSigmoid ESP32-S3 support verification
- Actual hardware memory usage
- Actual hardware inference latency

---

## Task 5: Firmware Projects Audit

### Production ESP-DL Firmware

- **Path:** `firmware/esp32/espdl_inference`
- **Status:** Current deployment target
- **Contains:** main/, components/, CMakeLists.txt
- **Status:** ✅ Exists and intact

### ESP-DL Isolated Test Firmware

- **Path:** `firmware/esp32/espdl_test_3b`
- **Status:** E07 hardware test project
- **Contains:** main/, components/, CMakeLists.txt
- **Status:** ✅ Exists and intact
- **Note:** Contains experimental Conv.yml changes (96 lookup rules added for E07 test)

### TFLite Micro Test Project

- **Path:** `firmware/esp32/tflite_micro_test`
- **Status:** Not created yet
- **Status:** ❌ Does not exist

### Camera Integration

Camera capture pipeline exists in production firmware but is not integrated with any hardware-validated inference engine yet.

---

## Task 6: Recommendation

### Candidate Comparison

| Candidate | PC Accuracy | Hardware Status | Complexity | Risk |
|-----------|--------------|-----------------|------------|------|
| E07 Per-Channel ESP-DL | 94.69% | ❌ FAILED | High | High - fundamental ESP-DL incompatibility |
| E01 Per-Tensor ESP-DL | 88.89% | ⏳ PENDING | Medium | Medium - accuracy below target, untested |
| TFLite INT8 | UNKNOWN | ⏳ PENDING | Medium | Medium - validation incomplete, operator support uncertain |

### Primary Recommendation

**Complete TFLite INT8 PC validation first.**

**Reasoning:**
1. **E07 failed fundamentally:** ESP-DL runtime cannot handle per-channel quantization on ESP32-S3. This is not a configuration error.
2. **E01 below target:** 88.89% PC accuracy is below the 90% target. Hardware validation is pending.
3. **TFLite FP32 pipeline proven:** 100% prediction agreement indicates the conversion pipeline is sound.
4. **TFLite has mature ecosystem:** Industry-standard with better documentation and operator support.
5. **Alternative available:** If TFLite fails, E01 hardware test is a fallback.

### Immediate Next Step

1. Run `phase7c_task2_tflite_validation_colab.py` in Google Colab
2. Obtain actual TFLite INT8 accuracy on 207-image validation set
3. If TFLite INT8 ≥ 90%: Prioritize TFLite Micro hardware test
4. If TFLite INT8 < 90%: Consider E01 hardware test as fallback

### Fallback Recommendation

If TFLite INT8 validation fails or shows poor accuracy:
- Proceed with E01 hardware verification (per-tensor is simpler)
- Accept 88.89% if it's the best achievable result
- Consider model simplification (replace HardSwish with ReLU) if necessary

### GO/NO-GO Decision Matrix

| Condition | Decision |
|----------|----------|
| TFLite INT8 ≥ 90% after Colab validation | ✅ GO - Prioritize TFLite Micro hardware test |
| E01 hardware test succeeds with acceptable accuracy | ✅ GO - Accept E01 if best available |
| E07 (per-channel) | ❌ NO-GO - Hardware failed, ESP-DL limitation |
| S16 (68.12% accuracy) | ❌ NO-GO - Too low, negative shift error |

---

## Do NOT List

To avoid repeating earlier development problems:

- ❌ Do NOT retrain MobileNetV3-Small without a clear reason
- ❌ Do NOT overwrite the frozen E07 model
- ❌ Do NOT continue modifying ESP-DL assembly for per-channel issues
- ❌ Do NOT integrate camera, Gemini and TFT simultaneously
- ❌ Do NOT claim 94.69% or 88.89% as hardware accuracy
- ❌ Do NOT use the held-out test set for calibration
- ❌ Do NOT discard the TFLite conversion work
- ❌ Do NOT flash the board during this audit
- ❌ Do NOT modify production firmware

---

## Complete Future Development Roadmap

### Phase 1: Finalize Local ML Deployment (Immediate Priority)

**Task 1:** Complete TFLite INT8 PC validation
- Run Colab validation script
- Obtain actual metrics
- Make GO/NO-GO decision

**Task 2:** If TFLite INT8 GO
- Create isolated TFLite Micro test project
- Build test firmware
- Flash to ESP32-S3
- Run parity tests
- Measure RAM/PSRAM and latency

**Task 3:** If TFLite INT8 NO-GO and E01 fallback
- Build isolated E01 test firmware
- Flash to ESP32-S3
- Run parity tests
- Measure RAM/PSRAM and latency
- Accept or reject based on results

**Task 4:** Candidate Decision
- Select the model that achieves hardware-verified predictions
- Freeze model and SHA-256
- Document preprocessing requirements

### Phase 2: Validate Selected Model

- Run frozen model against all 207 held-out test images
- Compare PC and ESP32 predictions
- Calculate accuracy, macro precision, recall, F1
- Generate confusion matrix
- Record misclassified image filenames
- **Do NOT use test results to tune the model**

### Phase 3: OV3660 Camera Integration

- Initialize OV3660
- Capture JPEG image
- Save original to SD card
- Decode and resize to 224×224
- Apply correct preprocessing
- Convert to runtime tensor format
- Run local inference
- Print result in serial terminal

### Phase 4: Gemini API Integration

- Analyze same original JPEG
- Independent from local prediction
- Local prediction must work without Wi-Fi
- Gemini must never block local prediction
- Handle timeouts and failures
- Queue cloud analysis when offline
- Compare and report both results

### Phase 5: SD Card Inspection Records

Standardize structure:
```
plant_ai/
├── model/
├── image/
├── result/
└── config/
```

Each record includes image, local prediction, Gemini prediction, agreement, timestamps, model version, inference times.

### Phase 6: TFT Display and Physical Buttons

(Later development - after camera, local inference, and Gemini are stable)

### Phase 7: Final System Testing

Test all components:
- Camera capture
- Local inference
- Offline operation
- Gemini availability
- SD card storage
- TFT display
- Power restart

---

## Conclusion

### Current Status

- **E07:** PC validated (94.69%) but hardware failed due to ESP-DL per-channel limitation
- **E01:** PC validated (88.89%) but hardware untested and below target
- **TFLite INT8:** Validation incomplete but shows promise (TFLite FP32: 100% agreement)

### Recommendation

**PRIMARY:** Complete TFLite INT8 PC validation via Google Colab before proceeding with any hardware deployment.

**FALLBACK:** If TFLite fails, proceed with E01 hardware verification as the remaining ESP-DL option.

**CRITICAL:** Stop ESP-DL assembly modifications. The E07 failure is a fundamental runtime limitation, not a configuration error.

### Overall Recommendation

Stop expanding model experiments and concentrate on getting **one reliable local model** running on the physical ESP32-S3. Once that milestone is achieved, camera, Gemini comparison, SD card logging, and TFT integration can be developed systematically.

---

**Report Generated:** 2026-11-04  
**Task:** Phase 7D  
**Status:** Complete - Recommendation: Complete TFLite INT8 validation first  
**Next Step:** Run `phase7c_task2_tflite_validation_colab.py` in Google Colab
