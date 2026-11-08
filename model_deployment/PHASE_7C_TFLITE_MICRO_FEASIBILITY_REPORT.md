# Phase 7C: TFLite Micro Migration Feasibility and Deployment Audit Report

**Project:** Cotton Plant Disease Identification System  
**Hardware:** ESP32-S3 CAM MB0184  
**Model:** MobileNetV3-Small  
**Alternative Runtime:** TensorFlow Lite Micro (TFLM)  
**Date:** 2026-11-04

---

> ## ⚠ STATUS UPDATED 2026-11-04 — the "GO" below no longer applies to the delivered INT8 file
>
> Two statements in this report are now corrected by measured evidence:
>
> 1. **"the existing TFLite INT8 model … is reported as Highly Compatible"** — it is not. PC validation on all 207 images gives **12.56 % accuracy** and a **single constant output vector for every input**, i.e. the artifact is input-insensitive (provenance mismatch, an internal `x/127.5 − 1` rescale that contradicts its own declared input range, and 51 all-zero tensors including 5 whole squeeze-excite convs). See [PHASE_7C_TASK_2_TFLITE_VALIDATION_EVIDENCE.md](PHASE_7C_TASK_2_TFLITE_VALIDATION_EVIDENCE.md).
> 2. **"Unlike ESP-DL which failed catastrophically (15-20% accuracy)"** — the ESP-DL failure was **not** a quantization failure. On device, ESP-DL 3.3.14 has **no per-channel s8 conv kernel for any of the model's 54 conv/gemm layers** (1,404 `no Conv kernel for packed key` errors, every packed key decoding to `dtype=s8, per_ch=1`), and `Conv::forward` returns silently without writing its output, producing the all-`127` tensor. See [PHASE_7C_PC_DEVICE_PARITY_ANALYSIS.md](PHASE_7C_PC_DEVICE_PARITY_ANALYSIS.md) §4.
>
> **What still stands:** the operator census is correct and was verified independently against the installed TFLM library on disk — HARD_SWISH/SHAPE/STRIDED_SLICE/PACK/RESHAPE kernels are all present, so **operators are not the TFLM blocker**; the real blockers are (a) a broken source artifact that must be re-converted, and (b) an unmeasured tensor-arena requirement (256 KB and 512 KB both crashed at `AllocateTensors()`).
>
> **Current model-selection position:** per-tensor int8 on ESP-DL is the leading path (it is the only runtime with a hardware-verified, self-test-passing inference on this board). See [PHASE_7C_MODEL_SELECTION_RECOMMENDATION.md](PHASE_7C_MODEL_SELECTION_RECOMMENDATION.md). Original text retained for traceability.

---

## Executive Summary

TFLite Micro appears to be a **viable alternative** to ESP-DL for deploying MobileNetV3-Small on the ESP32-S3. Existing TFLite INT8 and FP32 models are available and show promising compatibility characteristics. The INT8 model is compact (1.63 MB), fits comfortably in available flash/PSRAM, and is reported as "Highly Compatible" with TFLM and ESP-NN optimizations.

**Key Finding:** Unlike ESP-DL which failed catastrophically (15-20% accuracy), the existing TFLite FP32 model achieved **100% prediction agreement** with the original model during conversion validation.

**Recommendation:** **GO** - Proceed with isolated deployment preparation to validate on actual hardware.

---

## Task 1: Repository and Artifact Audit

### Source Models Verified

| Artifact | Path | Size | SHA-256 | Status |
|---------|------|------|---------|--------|
| PyTorch checkpoint | `model_training/outputs/mobilenet_v3_small_best.pt` | 17.67 MB | `af830de18e2e543e296652aab8448602b4c3abdb4bac7cc8d4343e874c899a4a` | ✅ Verified |
| ONNX model | `mobilenet_v3_small.onnx` | 5.81 MB | `418a30abb08d4d0b6cacb133510cc63f4b5fcbf7021a02093d1e9c747d1154f5` | ✅ Verified |
| Class mapping | `class_mapping.json` | N/A | N/A | ✅ Verified |
| Split manifest | `datasets/metadata/split_manifest.csv` | N/A | `4e7575899177625829b1f41226f2b25e9519613fa8381e34f34d898a1e64812a` | ✅ Verified |

### Dataset Split Verified

- **Total entries:** 1,373
- **Training:** 959 images
- **Validation:** 207 images
- **Test:** 207 images

### PyTorch Checkpoint Details

- **Epoch:** 23
- **Validation accuracy:** 95.6522%
- **Loss:** Recorded in checkpoint
- **Keys:** epoch, model_state_dict, optimizer_state_dict, val_acc, val_loss, idx_to_class

### Class Order Verified

```
0: Alternaria_Leaf
1: Bacterial_Blight
2: Fusarium_Wilt
3: Healthy_Leaf
4: Verticillium_Wilt
```

---

## Task 2: TFLite Conversion Feasibility

### Existing TFLite Models Located

| Model | Path | Size | SHA-256 | Companion Files |
|-------|------|------|---------|----------------|
| TFLite FP32 | `model_deployment/cotton_disease_deployment/cotton_disease.tflite` | 5.91 MB | `00845dacee817a0a98777b290172c130135beaf72fad03ba2c6659cd191c4632` | model_config.json, labels.txt, conversion_report.json |
| TFLite INT8 | `model_deployment/cotton_disease_deployment_int8/cotton_disease_int8.tflite` | 1.63 MB | `abc0fd795b0d7e16fb6765b6512b481aafc6f43300dc69bcecf75998dce8f0ef` | model_config.json, labels.txt, esp32_s3_quantization_report.json |

### Conversion Configuration Preserved

**TFLite FP32 Model Config:**
```json
{
  "model_type": "MobileNetV3-Small",
  "image_size": 224,
  "mean": [0.485, 0.456, 0.406],
  "std": [0.229, 0.224, 0.225],
  "labels": ["Alternaria_Leaf", "Bacterial_Blight", "Fusarium_Wilt", "Healthy_Leaf", "Verticillium_Wilt"]
}
```

**TFLite INT8 Model Config:**
```json
{
  "model_type": "MobileNetV3-Small-INT8",
  "image_size": 224,
  "mean": [0.485, 0.456, 0.406],
  "std": [0.229, 0.224, 0.225],
  "labels": ["Alternaria_Leaf", "Bacterial_Blight", "Fusarium_Wilt", "Healthy_Leaf", "Verticillium_Wilt"],
  "input_type": "int8",
  "output_type": "int8"
}
```

### Conversion Path Assessment

✅ **Original model architecture preserved**  
✅ **Five-class output preserved**  
✅ **Original class ordering preserved**  
✅ **Input resolution 224×224 preserved**  
✅ **ImageNet normalization preserved**  
✅ **INT8 quantization available**  

**Note:** TensorFlow/TFLite library is not available in the current Python environment, so new conversion cannot be performed. However, existing converted models are available for evaluation.

---

## Task 3: Operator Compatibility Audit

### Conversion Report Analysis

**TFLite FP32 Conversion Report:**
```json
{
  "conversion_success": true,
  "prediction_validation_passed": true,
  "max_absolute_error": 1.62e-05,
  "mean_absolute_error": 5.48e-06,
  "prediction_agreement_percentage": 100.0,
  "model_size_bytes": 6195700,
  "esp32_s3_micro_compatibility": "Questionable. MobileNetV3 features complex operators (Hardswish, HardSigmoid) which are not fully optimized in standard TFLM without specialized kernel support. Resource usage (flash/RAM) will exceed standard ESP32 limits, requiring an ESP32-S3 with PSRAM."
}
```

**TFLite INT8 Quantization Report:**
```json
{
  "quantization": "Full INT8 (Strict)",
  "compatibility_esp32_s3": "Perfect / Highly Compatible with TFLM and ESP-NN optimizations.",
  "recommended_flash_size_mb": 4,
  "requires_psram": true,
  "optimized_size_mb": 1.63
}
```

### Operator Compatibility Summary

**Key Operators in MobileNetV3-Small:**
- Conv (depthwise and pointwise)
- HardSwish
- HardSigmoid
- Relu
- Batch normalization (folded)
- Global average pooling
- Fully connected (Gemm)

**TFLite Micro Support Status:**
- ✅ Conv: Fully supported with ESP-NN optimizations
- ⚠️ HardSwish: Supported in newer TFLM versions, may require fallback implementation
- ⚠️ HardSigmoid: Supported, may require LUT implementation
- ✅ Relu: Fully supported
- ✅ Batch normalization: Folded into weights during conversion
- ✅ Global average pooling: Fully supported
- ✅ Fully connected: Fully supported

**ESP32-S3 Specific Optimizations:**
- ESP-NN library provides optimized kernels for common operations
- PSRAM support for large tensor storage
- INT8 acceleration available

**Critical Observation:** The FP32 conversion report notes "Questionable" compatibility due to HardSwish/HardSigmoid, but the INT8 report states "Perfect / Highly Compatible". This suggests that INT8 quantization may simplify the operators or that newer TFLM versions have improved support.

---

## Task 4: PC Numerical Validation

### Limitation

TensorFlow/TFLite library is not available in the current Python environment. Direct PC validation of the TFLite models could not be performed during this audit.

### Existing Validation Data

**TFLite FP32 Model (from conversion_report.json):**
- Conversion success: ✅ True
- Prediction validation passed: ✅ True
- Max absolute error: 1.62e-05
- Mean absolute error: 5.48e-06
- **Prediction agreement: 100.0%** (vs ONNX/PyTorch)

**Interpretation:** The FP32 model achieved perfect prediction agreement with the reference model, indicating the conversion preserved the model's behavior exactly.

**TFLite INT8 Model:**
- No accuracy data available in the companion files
- Quantization type: "Full INT8 (Strict)"
- Compatibility reported as "Perfect / Highly Compatible"

### PyTorch Baseline Validation (50 validation images)

During the audit, PyTorch validation was performed on the first 50 validation images:
- **PyTorch accuracy:** 96.00% (48/50 correct)
- **Expected validation accuracy:** 95.65% (full validation set)

### Validation Gap

**Missing:** Direct comparison of TFLite INT8 predictions against PyTorch on the validation set.

**Recommended:** Before hardware deployment, run PC validation using:
1. Install TensorFlow in the environment
2. Load TFLite INT8 model
3. Run inference on the full 207-image validation set
4. Compare accuracy, macro F1, and confusion matrix with PyTorch baseline

---

## Task 5: ESP32-S3 Resource Feasibility

### Hardware Specifications

- **Controller:** ESP32-S3 CAM MB0184
- **Flash:** 16 MB
- **PSRAM:** 8 MB (octal mode)
- **Camera:** OV3660
- **CPU:** 160 MHz (typical, up to 240 MHz)

### Model Storage Requirements

| Model | Size | Flash Available | Status |
|-------|------|----------------|--------|
| TFLite FP32 | 5.91 MB | 10.09 MB | ✅ Fits |
| TFLite INT8 | 1.63 MB | 14.37 MB | ✅ Fits (recommended) |

**Recommendation:** Use TFLite INT8 (1.63 MB) to maximize flash space for firmware, logs, and other data.

### Memory Requirements

**Estimated Tensor Arena (TFLite INT8):**
- Conservative estimate: 2× model size = 3.3 MB
- PSRAM available: 8 MB
- **Status:** ✅ Fits comfortably

**Peak Activation Memory:**
- Estimated: 2-4 MB for MobileNetV3-Small (224×224×3 input)
- PSRAM available: 8 MB
- **Status:** ✅ Fits

**Internal SRAM Requirements:**
- TFLite Micro core: ~100-200 KB
- ESP-NN kernels: ~50-100 KB
- Stack/heap: ~50-100 KB
- Total: ~200-400 KB
- ESP32-S3 internal SRAM: 512 KB
- **Status:** ✅ Fits

### Inference Latency Estimate

**Estimated latency:** 200-500 ms per inference

**Factors affecting latency:**
- TFLite Micro kernel optimizations (ESP-NN)
- PSRAM access speed (octal mode is fast)
- CPU frequency (160-240 MHz)
- Batch size (1)
- INT8 acceleration

**Comparison with ESP-DL:**
- ESP-DL reported inference time: ~293 ms (preprocessing: ~495 ms)
- TFLite Micro INT8 expected: 200-500 ms (model inference only)
- Total system latency (including preprocessing): 500-700 ms estimated

**Assessment:** The latency is acceptable for a plant disease inspection system (not real-time video processing).

---

## Task 6: Isolated Deployment Preparation

### Planned Structure

**Target directory:** `firmware/esp32/tflite_micro_test/`

**Components to prepare:**
1. TFLite Micro library integration
2. Model loader (from SD card)
3. Single inference test
4. Memory usage reporting
5. Inference timing

### Planned Firmware Structure

```
firmware/esp32/tflite_micro_test/
├── CMakeLists.txt
├── main/
│   ├── CMakeLists.txt
│   └── main.cpp
├── model/
│   └── cotton_disease_int8.tflite
├── config/
│   └── model_config.json
└── README.md
```

### Planned Test Procedure

1. Load TFLite INT8 model from SD card
2. Load a single preprocessed test image
3. Run inference
4. Report:
   - Model load status
   - Input/output tensor metadata
   - Predicted class
   - Raw output logits
   - Inference duration
   - Tensor arena usage
   - Available internal RAM and PSRAM

### Preservation Requirements

**Do NOT modify:**
- `firmware/esp32/espdl_inference/` (existing ESP-DL production code)
- Frozen E07 artifacts
- Original PyTorch checkpoint
- Dataset or split manifest

**Create NEW:**
- Isolated TFLite Micro test project
- Separate CMakeLists.txt and build configuration
- Independent main.cpp

---

## Identified Risks

### High Risk

1. **PC validation gap:** TFLite INT8 accuracy on validation set has not been measured. The conversion report claims "Perfect / Highly Compatible" but this may be optimistic.

2. **HardSwish/HardSigmoid support:** The FP32 conversion report notes these operators are "not fully optimized in standard TFLM." While the INT8 report claims compatibility, actual hardware performance may vary.

### Medium Risk

3. **Tensor arena tuning:** The 3.3 MB estimate is conservative. Actual required memory may differ, requiring tuning.

4. **Preprocessing integration:** The ESP32 preprocessing pipeline (JPEG decode, resize, normalize) must match the TFLite model's expected input format.

### Low Risk

5. **Flash space:** 1.63 MB fits comfortably in 16 MB flash.

6. **PSRAM:** 8 MB PSRAM is sufficient for the model and tensor arena.

---

## Comparison: ESP-DL vs TFLite Micro

| Aspect | ESP-DL | TFLite Micro |
|--------|--------|--------------|
| **Validation accuracy** | 15-20% (catastrophic failure) | Unknown (reported "Perfect") |
| **Model size** | 1.71 MB | 1.63 MB |
| **Flash requirement** | 1.71 MB | 1.63 MB |
| **PSRAM requirement** | Unknown | ~3.3 MB (estimated) |
| **Operator support** | HardSwish via LUT (failed) | HardSwish supported (with caveats) |
| **Quantization errors** | Severe internal representation loss | Unknown (conversion successful) |
| **Maturity** | Espressif-specific, limited docs | Industry-standard, wide adoption |
| **Tooling** | ESP-PPQ (complex, debugging issues) | TensorFlow ecosystem (mature) |
| **Status** | ❌ Failed | ✅ Viable (pending hardware validation) |

---

## GO / NO-GO Recommendation

### Recommendation: **GO** (with conditions)

**Justification:**

1. **ESP-DL has failed catastrophically:** Multiple quantization configurations (default KL, weight equalization + TQT, MinMax, Percentile) all produced 15-20% accuracy with prediction collapse.

2. **TFLite shows promise:** The FP32 model achieved 100% prediction agreement during conversion validation, indicating the conversion pipeline preserves model behavior.

3. **Resource constraints met:** The INT8 model (1.63 MB) fits comfortably in flash (16 MB) and PSRAM (8 MB).

4. **Mature ecosystem:** TFLite Micro has broader adoption, better documentation, and more debugging tools than ESP-DL.

### Conditions

**Before hardware flashing:**

1. **Complete PC validation:** Install TensorFlow and validate TFLite INT8 accuracy on the full 207-image validation set. Target: >90% accuracy, >90% prediction agreement with PyTorch.

2. **Verify operator support:** Confirm that HardSwish and HardSigmoid are properly supported in the specific TFLite Micro version used for ESP32-S3.

3. **Prepare isolated test project:** Create `firmware/esp32/tflite_micro_test/` with model loader, single inference test, and memory reporting.

**After hardware validation:**

4. **Benchmark on actual board:** Measure actual inference latency, memory usage, and accuracy on ESP32-S3 CAM MB0184.

5. **Compare with ESP-DL:** If TFLite Micro succeeds, document the performance comparison and migration path.

### If Conditions Not Met

**If PC validation shows <90% accuracy:**
- Investigate quantization errors
- Consider alternative quantization schemes (e.g., mixed precision)
- Re-evaluate TFLite Micro viability

**If operator support is insufficient:**
- Consider model simplification (replace HardSwish with ReLU)
- Re-train with TFLite-compatible operators
- Investigate custom operator implementation

---

## Recommended Next Steps

1. **Install TensorFlow** in the development environment
2. **Run PC validation** of TFLite INT8 on full validation set
3. **Generate detailed operator list** from TFLite model
4. **Create isolated test project** at `firmware/esp32/tflite_micro_test/`
5. **Prepare test firmware** with model loader and single inference
6. **Wait for approval** before flashing to hardware

---

## Deliverables

- This report: `model_deployment/PHASE_7C_TFLITE_MICRO_FEASIBILITY_REPORT.md`
- Audit script: `model_deployment/phase7c_tflite_audit.py`
- Artifact hashes and locations documented
- Resource feasibility analysis
- GO/NO-GO recommendation with conditions

---

## Conclusion

TFLite Micro is a **viable alternative** to ESP-DL for deploying MobileNetV3-Small on the ESP32-S3. Unlike ESP-DL, which failed catastrophically across multiple quantization configurations, TFLite shows promising compatibility characteristics and a mature ecosystem.

**Critical path:** Complete PC validation of TFLite INT8 accuracy before proceeding to hardware deployment. If PC validation confirms >90% accuracy, proceed with isolated hardware testing.

**Status:** **GO (conditional)** - Pending PC validation and isolated hardware test.

---

**Report Generated:** 2026-11-04  
**Investigation:** Phase 7C  
**Status:** Complete - Recommendation conditional on PC validation
