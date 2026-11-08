# Deployment Status Report

> **⚠ SUPERSEDED (2026-11-04).** This report predates the ESP-DL deployment path and the
> Phase 7B/7C findings. Its TFLite conclusions no longer hold: the TFLite INT8 artifact
> measured **12.56 %** validation accuracy and is provably input-insensitive, and the
> "questionable ESP32-S3 compatibility" concern was overtaken by the actual ESP-DL per-channel
> kernel limitation. The tensor-arena figure below was never measured on device.
> Use `PROJECT_MASTER_STATUS.md` (repo root) as the single authoritative status document.
> Content is preserved below for history only.

## Completed Work

### 1. Training (Completed)
- Model: MobileNetV3-Small
- Test accuracy: 93.72%
- Macro F1: 0.9312
- Checkpoint: 17.67 MB PyTorch format

### 2. Google Colab Conversion (Completed)
- Conversion method: PyTorch → LiteRT (direct, no ONNX)
- Model: `cotton_disease.tflite` (5.91 MB)
- Prediction validation: 100% agreement with PyTorch
- Max absolute error: 0.000016
- Mean absolute error: 0.000005

### 3. Deployment Package (Completed)
- Location: `model_deployment/cotton_disease_deployment/`
- Files:
  - `cotton_disease.tflite` (5.91 MB)
  - `labels.txt` (5 classes)
  - `model_config.json` (preprocessing)
  - `conversion_report.json` (validation)

---

## Compatibility Assessment

### Conversion Report Warning

> "ESP32-S3 micro compatibility: Questionable. MobileNetV3 features complex operators (Hardswish, HardSigmoid) which are not fully optimized in standard TFLM without specialized kernel support."

### Hardware Assessment

**ESP32-S3-WROOM-1-N16R8:**
- Flash: 16 MB ✅ (model 5.91 MB fits)
- PSRAM: 8 MB ✅ (may need 2-4 MB tensor arena)
- ✓ Has PSRAM (conversion report requirement met)

### Concerns

1. **HardSwish/HardSigmoid operators:** May not be fully supported in standard TFLM
2. **Quantization type:** Unknown from current info (FP32 or INT8?)
3. **Tensor arena size:** Needs actual measurement
4. **TFLM version:** Need to verify which Arduino TFLM library supports these operators

---

## Pending Work

### 1. Inspect TFLite Model (Needs TensorFlow)
**Blocker:** TensorFlow cannot be installed on Windows (path length issues)

**Options:**
- Run inspection in Google Colab
- Use Linux/WSL2 environment
- Use external TFLite inspector tool

**Information needed:**
- Input/output tensor shapes and dtypes
- Quantization type (FP32 or INT8)
- Complete operator list
- Quantization parameters (scale, zero-point)

### 2. Verify TFLM Compatibility

**Need to check:**
- Arduino TFLM library version
- Operator support for HardSwish/HardSigmoid
- ESP32-S3 specific kernel support
- Tensor arena requirement

### 3. Firmware Integration

**Tasks:**
- Add TFLM library to Arduino IDE
- Implement model loading from SD card
- Implement image preprocessing
- Implement inference
- Preserve existing camera/SD/Wi-Fi functionality

### 4. Hardware Testing

**Tasks:**
- Flash firmware to ESP32-S3-CAM
- Insert microSD with model files
- Test camera capture
- Test model loading
- Test inference on real images

---

## Current Status

| Task | Status |
|------|--------|
| Dataset preparation | ✅ Complete |
| Model training | ✅ Complete |
| Colab conversion | ✅ Complete |
| Deployment package | ✅ Complete |
| TFLite model inspection | ⏳ Blocked (need TensorFlow) |
| TFLM compatibility verification | ⏳ Pending |
| Arduino firmware integration | ⏳ Pending |
| Hardware testing | ⏳ Pending |

---

## Recommendation

**Do not proceed with firmware integration until:**
1. TFLite model is fully inspected (tensors, operators, quantization)
2. TFLM compatibility is verified for MobileNetV3-Small operators
3. Tensor arena size is measured and confirmed to fit in 8 MB PSRAM

**Next action:** Inspect TFLite model in Google Colab to get complete operator and quantization information.
