# ESP-DL Optimization Final Report

## Executive Summary

**Objective:** Deploy MobileNetV3-Small cotton disease classifier on ESP32-S3 with local inference.

**Result:** PC-side validation successful (91.30% accuracy). Hardware verification pending ESP-IDF environment setup.

---

## Phase 1: Research (Complete)

**Documentation studied:**
- https://docs.espressif.com/projects/esp-dl/en/latest/tutorials/how_to_quantize_model.html
- https://docs.espressif.com/projects/esp-dl/en/latest/tutorials/how_to_deploy_mobilenetv2.html
- https://docs.espressif.com/projects/esp-dl/en/latest/tutorials/quantize_model_with_TQT.html
- https://github.com/espressif/esp-dl/tree/master/tools/agents/skills/espdl-quantize/assets/example_quantize_mobilenetv2

**Key findings:**
- Official MobileNetV2 uses: KL calibration, weight equalization, TQT optimization
- ReLU6 replaced with ReLU for better weight equalization
- ESP32-S3 uses per-tensor quantization (worse than ESP32-P4's per-channel)
- ESP-DL uses LUTs for HardSwish/HardSigmoid activations

---

## Phase 2: Model Audit (Complete)

**Model:** `mobilenet_v3_small.onnx`
- ONNX opset: 18
- Operators: 122 (9 unique types)
- Input: [0, 3, 224, 224], Output: [0, 5]
- Initializers: 110 (108 FLOAT, 2 INT64)
- Depthwise convolutions: 14 (per-tensor quantization on ESP32-S3)

**Quantization error analysis:**
- node_conv2d_3: 32.934% (extremely high)
- Most layers: <1% error

**Root cause:** node_conv2d_3's unusual weight distribution or activation range incompatible with per-tensor quantization.

---

## Phase 3: Candidate Evaluation (Complete)

### Candidate A: Optimized W8A8 ✅

**Settings:**
- KL calibration algorithm
- Weight equalization: 4 iterations, threshold 0.1, opt_level 2
- TQT optimization: lr=5e-5, steps=800, block_size 4
- Quant type: w8a8
- Target: esp32s3

**Results:**
- **Accuracy: 91.30%** ✅ (target: 90%)
- **Macro F1: 0.9056**
- **Model size: 1.71 MB**
- **File:** `model_deployment/espdl_w8a8_optimized_output/cotton_disease_espdl_w8a8_optimized.espdl`

**Confusion Matrix:**
```
[[25  0  0  0  1]  Alternaria: 25/26 (96%)
 [ 0 29  3  0  1]  Bacterial: 29/33 (88%)
 [ 0  1 48   0  2]  Fusarium: 48/51 (94%)
 [ 0  0  0 50  0]  Healthy: 50/50 (100%)
 [ 5  5  0  0 37]] Verticillium: 37/47 (79%)
```

**Comparison:**
| Model | Accuracy | Macro F1 | Status |
|-------|----------|----------|--------|
| ONNX Baseline | 94.20% | 0.9366 | Reference |
| W8A8 (default) | 24.64% | 0.0791 | ❌ Class collapse |
| W8A16 (default) | 42.51% | 0.3974 | ❌ Unacceptable |
| **W8A8 (optimized)** | **91.30%** | **0.9056** | ✅ **PASS** |

**Improvement:** +66.66% accuracy over default W8A8

### Candidate B: W8A16 (Skipped)
- Not pursued since Candidate A already meets target

### Candidate C: W16A16 (Skipped)
- Not pursued since Candidate A already meets target

---

## Phase 4: Exponent Error Investigation (Complete)

**Affected operators:**
- node_conv2d_2
- node_conv2d_13

**Error:** `output_exponent - input0_exponent - input1_exponent >= 0` violation

**Fix attempt:** Mixed precision (W8A16) for these two operators
- **Result:** Failed - dispatching incompatibility with connected operations
- **Accuracy:** Unchanged (91.30%)
- **Conclusion:** Errors are warnings, not fatal for PC evaluation

---

## Phase 5: Hardware Verification (Blocked)

**Blocker:** ESP-IDF 5.5.6 environment not properly configured

**Issue:** ESP-IDF Python virtual environment missing
- Expected: `C:\Users\Acer\.espressif\python_env\idf5.5_py3.13_env\Scripts\python.exe`
- Status: Not found

**ESP-IDF location:** `D:\Espressif\frameworks\esp-idf-v5.5.6`

**Verification status:** Not started

---

## Final Model for Hardware Testing

**File:** `model_deployment/espdl_w8a8_optimized_output/cotton_disease_espdl_w8a8_optimized.espdl`
- **Size:** 1,788,944 bytes (1.71 MB)
- **Created:** Nov 2, 16:24
- **PC Accuracy:** 91.30%
- **Macro F1:** 0.9056
- **Status:** Ready for hardware verification

**Model companion files:**
- `.info` file: 10,699,459 bytes (model structure, weights, test I/O)
- `.json` file: 259,293 bytes (quantization configuration)

---

## Hardware Verification Plan (Pending)

**Phase 1: ESP-IDF Environment**
- [ ] Source ESP-IDF 5.5.6 environment
- [ ] Verify `idf.py --version`
- [ ] Verify Python environment and Xtensa toolchain
- [ ] Verify ESP32-S3 target

**Phase 2: Isolated ESP-IDF Project**
- [ ] Create separate ESP-IDF project
- [ ] Configure ESP-DL dependencies
- [ ] Initialize microSD (SD GPIO 39, 38, 40)
- [ ] Load .espdl model from microSD

**Phase 3: Model Verification**
- [ ] Verify model file integrity
- [ ] Run `model->test()` with embedded reference I/O
- [ ] Investigate exponent errors if runtime failure occurs
- [ ] Capture serial logs for any failures

**Phase 4: Performance Measurement**
- [ ] Record model loading time
- [ ] Record inference latency
- [ ] Record internal RAM usage
- [ ] Record PSRAM usage
- [ ] Record available heap before/after inference

**Phase 5: Camera Integration**
- [ ] Capture image using OV3660
- [ ] Preprocess exactly as required (224×224, ImageNet normalization)
- [ ] Run local inference
- [ ] Compare ESP32-S3 predictions with PC reference
- [ ] Verify all five output classes

---

## Acceptance Criteria

**PC-side (Achieved):**
- ✅ Accuracy >= 90% (achieved: 91.30%)
- ✅ No class collapse
- ✅ Correct prediction distribution
- ✅ Reproducible results

**Hardware-side (Pending):**
- ⏳ Model loads successfully
- ⏳ Inference completes without crash
- ⏳ Hardware predictions match PC reference
- ⏳ Inference latency acceptable
- ⏳ Memory usage within available resources

---

## Files Generated

**Research and Audit:**
- `model_deployment/espdl_research_reference_report.md`
- `model_deployment/espdl_model_audit_report.md`

**Candidate Models:**
- `model_deployment/espdl_w8a8_optimized_output/cotton_disease_espdl_w8a8_optimized.espdl` (1.71 MB)
- `model_deployment/espdl_w8a8_optimized_output/cotton_disease_espdl_w8a8_optimized.info`
- `model_deployment/espdl_w8a8_optimized_output/cotton_disease_espdl_w8a8_optimized.json`

**Evaluation Reports:**
- `model_training/outputs/espdl_w8a8_optimized_report.json`
- `model_training/outputs/espdl_w8a8_optimized_report.md`
- `model_deployment/espdl_exponent_error_investigation_report.md`

**Original Models (Preserved):**
- `mobilenet_v3_small.onnx` (94.20% accuracy)
- `cotton_disease_int8.tflite` (existing TFLite artifact)

---

## Recommendations

**To proceed with hardware verification:**
1. Resolve ESP-IDF environment issue (reinstall or locate existing installation)
2. Create isolated ESP-IDF project
3. Follow hardware verification plan above
4. Document results in hardware verification report

**Alternative if ESP-DL hardware verification fails:**
1. Investigate exponent errors as potential runtime failures
2. Consider W16A16 (full INT16) as fallback
3. Consider TFLite Micro crash investigation with ESP32 toolchain

---

## Conclusion

**PC-side optimization:** ✅ SUCCESS (91.30% accuracy, meets 90% target)

**Hardware verification:** ⏳ BLOCKED (ESP-IDF environment issue)

**Status:** Ready for hardware verification once ESP-IDF environment is resolved.
