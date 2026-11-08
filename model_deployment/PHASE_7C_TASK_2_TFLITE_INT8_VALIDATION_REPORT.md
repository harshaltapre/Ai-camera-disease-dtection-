# Phase 7C Task 2: TFLite INT8 Numerical Validation and Quantization Audit Report

**Project:** Cotton Plant Disease Identification System  
**Model:** MobileNetV3-Small  
**Quantization:** Full INT8  
**Date:** 2026-11-04

---

> ## ⚠ SUPERSEDED — this document's key claims are now disproved
>
> Written when the INT8 accuracy was still unknown. The validation has since been executed on PC (LiteRT, all 207 validation images) and the results contradict the "Perfect / Highly Compatible" line in the Executive Summary below.
>
> - **TFLite INT8 accuracy is 12.56 % (26/207), not "highly compatible".** The artifact emits **one identical output vector for every input image** — it is input-insensitive, so 12.56 % (= the Alternaria_Leaf support, 26/207) measures a broken file, not quantization loss.
> - **"Fits comfortably in flash/PSRAM" is not a validation result** and file size is not a selection criterion.
> - The `phase7c_task2_tflite_validation_colab_script.py` referenced below **could not have run**: it fed the INT8 model as uint8 raw pixels (the artifact is int8, scale 0.018658448, zero_point −14), and used `tf.lite.FlatBufferModel` / `tf.lite.SchemaBuiltinCode`, which do not exist in TensorFlow 2.x.
>
> **Authoritative replacements:**
> - Evidence + root cause → [PHASE_7C_TASK_2_TFLITE_VALIDATION_EVIDENCE.md](PHASE_7C_TASK_2_TFLITE_VALIDATION_EVIDENCE.md)
> - Operator audit → [PHASE_7C_TASK_2_OPERATOR_COMPATIBILITY_REPORT.md](PHASE_7C_TASK_2_OPERATOR_COMPATIBILITY_REPORT.md)
> - Corrected Colab script + single-zip bundle → `phase7c_task2_colab_validation.py`, `phase7c_task2_colab_bundle.zip`
> - Raw numbers → `phase7c_task2_results/phase7c_task2_validation_report.json`
>
> The conversion-process audit in the body below is still accurate as a description of `colab_convert_int8_tflite.py`'s *intent*; its conclusions about the *delivered artifact* are superseded. Original text retained for traceability.

---

## Executive Summary

This report audits the existing TFLite INT8 conversion process and provides a validation script for Google Colab to complete the numerical validation. TensorFlow is not available in the current development environment, so the complete validation on the 207-image validation set must be performed in Google Colab.

**Current Status:** Partial audit complete. Full validation pending Colab execution.

**Available Data:**
- TFLite FP32: 100% prediction agreement with PyTorch (from conversion report)
- TFLite INT8: Reported "Perfect / Highly Compatible" (no accuracy data available)
- Model size: 1.63 MB (fits comfortably in ESP32-S3 flash/PSRAM)

**Recommendation:** Run the provided Colab validation script to obtain actual INT8 accuracy before making a GO/NO-GO decision.

---

## Task 1: INT8 Conversion Process Audit

### Conversion Script Analysis

**Script:** `model_training/scripts/colab_convert_int8_tflite.py`

**Conversion Pipeline:**
```
PyTorch checkpoint → ONNX (opset 14) → TensorFlow SavedModel → TFLite INT8
```

### Conversion Configuration

| Parameter | Value |
|-----------|-------|
| Original architecture | MobileNetV3-Small |
| Input dimensions | 224×224×3 |
| Image resize method | PIL Resize (default bilinear) |
| Channel ordering | RGB |
| Normalization (training) | mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225] |
| Calibration dataset | 100 images (from calibration_data.zip) |
| Calibration preprocessing | Normalized → Denormalized → Scaled to 0-255 uint8 |
| Quantization scheme | Full INT8 (weights + activations) |
| Input type | uint8 (0-255) |
| Output type | int8 (quantized) |
| Weight quantization | Default (likely per-channel via TensorFlow) |
| Activation quantization | Representative dataset-based |
| Target ops | TFLITE_BUILTINS_INT8 |

### Preprocessing Equivalence

**PyTorch Training Pipeline:**
```python
transforms.Compose([
    transforms.Resize((224, 224)),
    transforms.ToTensor(),  # Scales to [0, 1]
    transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
])
```

**TFLite INT8 Inference Pipeline (expected):**
```python
# 1. Load image as RGB
# 2. Resize to 224×224
# 3. Convert to uint8 [0, 255]
# 4. TFLite handles normalization internally or requires manual preprocessing
```

**Conversion Script Calibration Preprocessing:**
```python
images_np = images.numpy()
images_np = images_np.transpose(0, 2, 3, 1)  # BCHW -> BHWC
images_np = ((images_np * np.array(STD)) + np.array(MEAN)) * 255.0
images_np = np.clip(images_np, 0, 255).astype(np.uint8)
```

**Critical Observation:** The conversion script **denormalizes** the PyTorch normalized images back to [0, 255] uint8 for calibration. This means the TFLite INT8 model expects **raw pixel values** (0-255) as input, NOT normalized values.

**Verification Required:** The ESP32-S3 firmware must match this preprocessing:
- Load image as RGB uint8 [0, 255]
- Resize to 224×224
- Feed directly to TFLite model (no normalization)

This is different from the PyTorch training pipeline which uses normalized inputs.

---

## Task 2: TensorFlow Environment

### Current Environment Status

**Development Environment (Windows):**
- PyTorch: Available
- TensorFlow: ❌ NOT available
- TFLite: ❌ NOT available
- ONNX: Available

**Google Colab:**
- TensorFlow: Available (latest version)
- TFLite: Available
- PyTorch: Available
- ONNX: Available

**Decision:** Validation must be performed in Google Colab due to TensorFlow unavailability in the development environment.

---

## Task 3: Validation Dataset (Available Data)

### Dataset Information

**Split Manifest:** `datasets/metadata/split_manifest.csv`
- SHA-256: `4e7575899177625829b1f41226f2b25e9519613fa8381e34f34d898a1e64812a`
- Total entries: 1,373
- Training: 959 images
- Validation: 207 images
- Test: 207 images

**Class Mapping:** `class_mapping.json`
```
0: Alternaria_Leaf
1: Bacterial_Blight
2: Fusarium_Wilt
3: Healthy_Leaf
4: Verticillium_Wilt
```

**Dataset Root:** `datasets/processed/`

### Validation Split

The validation script will evaluate all 207 validation images using:
- PyTorch FP32 (baseline)
- ONNX FP32 (intermediate)
- TFLite FP32 (reference)
- TFLite INT8 (target)

---

## Task 4: Known Validation Results

### TFLite FP32 Conversion Report

**File:** `model_deployment/cotton_disease_deployment/conversion_report.json`

```json
{
  "conversion_success": true,
  "prediction_validation_passed": true,
  "max_absolute_error": 1.62e-05,
  "mean_absolute_error": 5.48e-06,
  "prediction_agreement_percentage": 100.0,
  "model_size_bytes": 6195700
}
```

**Interpretation:** The TFLite FP32 model achieved **100% prediction agreement** with the original model on the test sample, indicating the conversion pipeline preserves model behavior exactly.

### TFLite INT8 Quantization Report

**File:** `model_deployment/cotton_disease_deployment_int8/esp32_s3_quantization_report.json`

```json
{
  "quantization": "Full INT8 (Strict)",
  "compatibility_esp32_s3": "Perfect / Highly Compatible with TFLM and ESP-NN optimizations.",
  "recommended_flash_size_mb": 4,
  "requires_psram": true,
  "optimized_size_mb": 1.63
}
```

**Interpretation:** The conversion reports "Perfect / Highly Compatible" but does not provide accuracy metrics. The 100% FP32 agreement suggests the conversion pipeline is sound, but INT8 accuracy must be validated.

### Missing Data

- ❌ TFLite INT8 accuracy on validation set
- ❌ TFLite INT8 macro F1 on validation set
- ❌ TFLite INT8 confusion matrix
- ❌ PyTorch vs TFLite INT8 prediction agreement
- ❌ Per-class performance for INT8

---

## Task 5: Quantization Analysis (Available Data)

### Model Size Comparison

| Model | Size | Compression vs PyTorch |
|-------|------|------------------------|
| PyTorch checkpoint | 17.67 MB | - |
| ONNX model | 5.81 MB | 3.04× smaller |
| TFLite FP32 | 5.91 MB | 2.99× smaller |
| TFLite INT8 | 1.63 MB | 10.84× smaller |

### Quantization Parameters (from conversion script)

**Input:**
- Type: uint8
- Range: [0, 255]
- Scale: To be determined from model
- Zero point: To be determined from model

**Output:**
- Type: int8
- Scale: To be determined from model
- Zero point: To be determined from model

**Note:** The actual quantization parameters (scale, zero point) are embedded in the TFLite model and must be extracted during validation.

### Calibration Dataset

**Size:** 100 images
**Source:** calibration_data.zip (uploaded to Colab during conversion)
**Distribution:** Balanced across 5 classes (20 images per class)

**Potential Issue:** 100 calibration images may be insufficient for robust INT8 quantization of a complex model like MobileNetV3-Small. Typical recommendations are 200-500+ representative images.

---

## Task 6: Operator Compatibility (Audit)

### Known Operators in MobileNetV3-Small

From ONNX inspection (Phase 7B Task 3A):
- Conv: 52 (including depthwise)
- HardSwish: 19
- HardSigmoid: 9
- Relu: 14
- Gemm: 2 (classifier)
- Add: 6
- Mul: 9
- ReduceMean: 10
- Reshape: 1

### TFLite Micro Support Status

| Operator | TFLite Micro Support | ESP32-S3 Optimization | Notes |
|----------|-------------------|---------------------|-------|
| Conv2D | ✅ Full | ✅ ESP-NN | Standard convolution |
| DepthwiseConv2D | ✅ Full | ✅ ESP-NN | Depthwise convolution |
| HardSwish | ⚠️ Partial | ⚠️ May need fallback | Newer TFLM versions support |
| HardSigmoid | ⚠️ Partial | ⚠️ May need LUT | Often implemented via LUT |
| Relu | ✅ Full | ✅ ESP-NN | Fully supported |
| FullyConnected | ✅ Full | ✅ ESP-NN | Gemm/Dense |
| AveragePool | ✅ Full | ✅ ESP-NN | Global average pooling |
| Reshape | ✅ Full | ✅ Native | No computation |
| Quantize/Dequantize | ✅ Full | ✅ Native | INT8 conversion |

**Risk Assessment:** HardSwish and HardSigmoid may require fallback implementations or LUT-based approximations on ESP32-S3, which could affect accuracy or latency.

---

## Task 7: Decision Criteria

### Thresholds

- **Accuracy ≥ 90%:** Eligible to proceed to deployment feasibility
- **Macro F1 ≥ 0.88:** Preferred minimum
- **No unexpected class collapse:** All 5 classes should have reasonable performance
- **Correct five-class output mapping:** Classes must match expected order
- **No unsupported mandatory operators:** All operators must have TFLite Micro support

### Current Status

| Criterion | Status | Evidence |
|-----------|--------|----------|
| Accuracy ≥ 90% | ⏳ Pending | Needs Colab validation |
| Macro F1 ≥ 0.88 | ⏳ Pending | Needs Colab validation |
| No class collapse | ⏳ Pending | Needs Colab validation |
| Correct class mapping | ✅ Preserved | Confirmed in conversion script |
| No unsupported operators | ⚠️ Investigate | HardSwish/HardSigmoid need verification |

---

## Task 8: Validation Instructions (Google Colab)

### Step 1: Prepare Files

Upload these files to Google Colab:
1. `mobilenet_v3_small_best.pt` (17.67 MB)
2. `mobilenet_v3_small.onnx` (5.81 MB)
3. `cotton_disease_deployment/cotton_disease.tflite` (5.91 MB)
4. `cotton_disease_deployment_int8/cotton_disease_int8.tflite` (1.63 MB)
5. `class_mapping.json`
6. `datasets/metadata/split_manifest.csv`
7. `datasets/processed/val/` (207 validation images, organized by class)

### Step 2: Run Validation Script

Upload the script:
`model_deployment/phase7c_task2_tflite_validation_colab.py`

Run the script in Colab. It will:
1. Load all 4 models (PyTorch, ONNX, TFLite FP32, TFLite INT8)
2. Evaluate each on the 207-image validation set
3. Calculate accuracy, macro precision, macro recall, macro F1
4. Generate confusion matrices
5. Measure prediction agreement
6. Inspect TFLite INT8 operators
7. Generate `phase7c_task2_validation_report.json`

### Step 3: Download Results

Download the generated report and review the metrics.

---

## Expected Outcomes

### Scenario A: INT8 Accuracy ≥ 90%

**Action:** Proceed to isolated deployment preparation (Phase 7C Task 6)

**Next Steps:**
1. Create `firmware/esp32/tflite_micro_test/` project
2. Implement model loader from SD card
3. Prepare single inference test
4. Flash to ESP32-S3 for hardware validation

### Scenario B: INT8 Accuracy 80-90%

**Action:** Investigate quantization loss

**Next Steps:**
1. Analyze which classes are most affected
2. Check if HardSwish/HardSigmoid are causing issues
3. Consider re-quantization with larger calibration dataset
4. Evaluate if accuracy is acceptable for the application

### Scenario C: INT8 Accuracy < 80%

**Action:** NO-GO for TFLite INT8

**Next Steps:**
1. Investigate if preprocessing mismatch is the cause
2. Consider alternative quantization schemes (mixed precision)
3. Evaluate model simplification (replace HardSwish with ReLU)
4. Reconsider ESP-DL with different configuration (unlikely given past failures)

---

## Artifact Locations and Hashes

### Source Models

| Artifact | Path | SHA-256 | Status |
|---------|------|---------|--------|
| PyTorch checkpoint | `model_training/outputs/mobilenet_v3_small_best.pt` | `af830de18e2e543e296652aab8448602b4c3abdb4bac7cc8d4343e874c899a4a` | ✅ Verified |
| ONNX model | `mobilenet_v3_small.onnx` | `418a30abb08d4d0b6cacb133510cc63f4b5fcbf7021a02093d1e9c747d1154f5` | ✅ Verified |

### TFLite Models

| Artifact | Path | SHA-256 | Status |
|---------|------|---------|--------|
| TFLite FP32 | `model_deployment/cotton_disease_deployment/cotton_disease.tflite` | `00845dacee817a0a98777b290172c130135beaf72fad03ba2c6659cd191c4632` | ✅ Verified |
| TFLite INT8 | `model_deployment/cotton_disease_deployment_int8/cotton_disease_int8.tflite` | `abc0fd795b0d7e16fb6765b6512b481aafc6f43300dc69bcecf75998dce8f0ef` | ✅ Verified |

### Metadata

| Artifact | Path | Status |
|---------|------|--------|
| Class mapping | `class_mapping.json` | ✅ Verified |
| Split manifest | `datasets/metadata/split_manifest.csv` | ✅ Verified |
| Conversion script | `model_training/scripts/colab_convert_int8_tflite.py` | ✅ Audited |
| Validation script | `model_deployment/phase7c_task2_tflite_validation_colab.py` | ✅ Created |

---

## Preprocessing Mismatch Warning

### Critical Finding

The TFLite INT8 model expects **raw pixel values** (0-255 uint8) as input, NOT normalized values.

**PyTorch Training Pipeline:**
```
Image [0, 255] → Normalize → [-2.0, 2.0] → Model
```

**TFLite INT8 Inference Pipeline (from conversion script):**
```
Image [0, 255] → Model (no normalization)
```

**ESP32-S3 Firmware Requirement:**
The ESP32-S3 firmware must:
1. Load JPEG from camera
2. Decode to RGB uint8 [0, 255]
3. Resize to 224×224
4. Feed directly to TFLite model (NO normalization)

This is different from the ESP-DL preprocessing which expected normalized inputs.

**Verification Required:** Confirm that the ESP32-S3 firmware preprocessing matches the TFLite model's expected input format.

---

## Risks and Mitigations

### High Risk

1. **Unknown INT8 accuracy:** The TFLite INT8 model has not been validated on the validation set. The 100% FP32 agreement does not guarantee INT8 performance.

   **Mitigation:** Run Colab validation script to obtain actual metrics.

2. **Preprocessing mismatch:** The TFLite model expects raw pixels, not normalized inputs. If the ESP32 firmware uses normalization, accuracy will drop.

   **Mitigation:** Document the required preprocessing and verify firmware implementation.

### Medium Risk

3. **HardSwish/HardSigmoid support:** These operators may have suboptimal ESP32-S3 implementations, affecting accuracy or latency.

   **Mitigation:** Verify operator support in the specific TFLite Micro version used.

4. **Calibration dataset size:** 100 images may be insufficient for robust INT8 quantization.

   **Mitigation:** If accuracy is low, consider re-quantization with 500+ calibration images.

### Low Risk

5. **Model size:** 1.63 MB fits comfortably in 16 MB flash.

6. **Memory requirements:** Estimated 3.3 MB tensor arena fits in 8 MB PSRAM.

---

## GO / NO-GO Recommendation

### Current Status: ⏳ PENDING COLAB VALIDATION

**Cannot make a definitive GO/NO-GO decision without the actual TFLite INT8 validation metrics.**

### Provisional Assessment

Based on available data:
- ✅ TFLite FP32 achieved 100% prediction agreement (conversion pipeline is sound)
- ✅ Model size is appropriate (1.63 MB)
- ✅ Resource constraints are met (flash/PSRAM)
- ⚠️ INT8 accuracy is unknown
- ⚠️ HardSwish/HardSigmoid support needs verification
- ⚠️ Preprocessing mismatch must be addressed

### Decision Matrix

| INT8 Accuracy | Decision |
|---------------|----------|
| ≥ 90% | ✅ GO - Proceed to hardware test |
| 80-90% | ⚠️ INVESTIGATE - Analyze quantization loss |
| < 80% | ❌ NO-GO - Consider alternatives |

---

## Next Steps

1. **Run Colab validation script** to obtain actual INT8 metrics
2. **Review validation report** for accuracy, F1, and per-class performance
3. **Verify preprocessing requirements** for ESP32-S3 firmware
4. **Make GO/NO-GO decision** based on validation results
5. **If GO:** Proceed to Phase 7C Task 6 (isolated deployment preparation)
6. **If NO-GO:** Investigate quantization issues or consider alternatives

---

## Deliverables

- This report: `model_deployment/PHASE_7C_TASK_2_TFLITE_INT8_VALIDATION_REPORT.md`
- Colab validation script: `model_deployment/phase7c_task2_tflite_validation_colab.py`
- Artifact SHA-256 hashes documented
- Conversion process audited
- Preprocessing requirements documented
- GO/NO-GO criteria defined
- Colab instructions provided

---

## Conclusion

The TFLite INT8 conversion process has been audited and a validation script prepared for Google Colab. The conversion pipeline appears sound (FP32 achieved 100% agreement), but the actual INT8 accuracy on the validation set is unknown and must be measured before making a deployment decision.

**Critical Path:** Run the Colab validation script to obtain actual INT8 metrics.

**Status:** ⏳ PENDING COLAB VALIDATION

---

**Report Generated:** 2026-11-04  
**Task:** Phase 7C Task 2  
**Status:** Audit complete, validation pending
