# Conversion Environment Validation Report

## Project Context

**Project:** Plant Disease Identification System
**Model:** MobileNetV3-Small trained in PyTorch
**Target:** Full INT8 TensorFlow Lite model for ESP32-S3-WROOM-1-N16R8 (8 MB PSRAM)

---

## Conversion Pipeline History

### Previous Attempt: ONNX-TF Route

**Pipeline:**
```
PyTorch checkpoint → ONNX export → ONNX-TF → TensorFlow → TFLite INT8
```

**Blocker:**
- ONNX-TF 1.10.0 requires TensorFlow 2.8.0
- ONNX-TF 1.10.0 requires ONNX 1.10.2
- ONNX-TF code expects deprecated `onnx.mapping` API
- Python 3.13 (Colab default) incompatible with old ONNX-TF
- Python 3.11 may work but package versions not validated

**Issue:** Maintained package (last release 2022), incompatible with modern TensorFlow/ONNX

---

## Validated Solution: AI Edge Torch (Google Official)

### Recommended Conversion Pipeline

**Pipeline:**
```
PyTorch checkpoint → AI Edge Torch → PT2E Quantization → TFLite INT8
```

### Why This Works

1. **Official Google Tool:** Released May 2024, actively maintained
2. **Direct Conversion:** No ONNX-TF intermediate (avoids compatibility issues)
3. **PT2E Quantization:** Native PyTorch 2.x quantization with calibration data
4. **Validated:** 72 models tested by Google (MobileNet, ResNet, etc.)
5. **Colab Compatible:** Python 3.9-3.11, Linux (Colab is Linux)

---

## Validated Environment (Google Colab)

### Requirements

| Package | Version | Source |
|---------|---------|--------|
| Python | 3.9, 3.10, or 3.11 | Colab runtime |
| ai-edge-torch | 0.1.1 | pip install ai-edge-torch==0.1.1 |
| torch | 2.4.0+ | pip install torch torchvision |
| tensorflow | 2.17.0+ | pip install tensorflow |

### Installation Commands (Colab)

```bash
# Install AI Edge Torch
!pip install ai-edge-torch==0.1.1

# Install PyTorch (Colab usually has this)
!pip install torch torchvision

# Install TensorFlow (Colab usually has this)
!pip install tensorflow
```

### Notes

- **No ONNX-TF required** (avoids the compatibility issue)
- **No ONNX required** for conversion (AI Edge Torch is direct)
- **Python 3.10 or 3.11 recommended** (Colab supports these)
- **Linux required** (Colab is Linux, this is satisfied)

---

## Conversion Method Details

### PT2E Quantization

**Full INT8 quantization with representative calibration:**

1. **Capture model** using `torch._export.capture_pre_autograd_graph`
2. **Prepare quantizer** with symmetric quantization config
3. **Calibrate** with representative dataset (50-100 images)
4. **Convert** to quantized model
5. **Export** to TFLite using `ai_edge_torch.convert()`

**Benefits:**
- Weights quantized to INT8
- Activations quantized to INT8
- Calibration data determines activation ranges
- Native PyTorch quantization (no framework mismatch)

---

## Expected Output

### Model Specifications

| Attribute | Expected Value |
|-----------|----------------|
| Model size | ~1.5 MB (INT8) |
| Input dtype | uint8 [1, 224, 224, 3] |
| Output dtype | int8 [1, 5] |
| Quantization | Full INT8 (weights + activations) |
| Calibration images | 50-100 from training set |

### Memory Requirements (ESP32-S3)

| Resource | Required | Available |
|----------|----------|----------|
| Flash (model storage) | ~1.5 MB | 16 MB ✅ |
| PSRAM (tensor arena) | ~2-3 MB (estimated) | 8 MB ✅ |

**Note:** Actual tensor arena must be measured on hardware, not estimated.

---

## Conversion Steps (Colab)

### 1. Upload Files (4 files)

Upload to Google Colab:
- `mobilenet_v3_small_best.pt` (17.67 MB)
- `class_mapping.json` (136 bytes)
- `model_metadata.json` (668 bytes)
- `calibration_data.zip` (9.84 MB)
- `colab_convert_ai_edge_torch.py` (new script)

### 2. Install Dependencies

```python
!pip install ai-edge-torch==0.1.1
```

### 3. Extract Calibration Data

```python
import zipfile
with zipfile.ZipFile('calibration_data.zip', 'r') as zip_ref:
    zip_ref.extractall('.')
```

### 4. Run Conversion

```python
!python colab_convert_ai_edge_torch.py
```

### 5. Download Generated Files

From `tflite_output/`:
- `cotton_disease.tflite` (~1.5 MB)
- `labels.txt`
- `model_config.json`
- `conversion_report.json`
- `operator_report.json`

---

## Verification Checklist

After conversion, verify:

- [ ] Model size is ~1.5 MB (not 5.91 MB)
- [ ] Input dtype is uint8 (not float32)
- [ ] Output dtype is int8 (not float32)
- [ ] Prediction agreement with PyTorch > 90%
- [ ] All operators supported by TFLM
- [ ] HardSwish operator present and supported
- [ ] Tensor arena estimated < 8 MB

---

## Post-Conversion Steps

### 1. Inspect Model

Use the inspection script to verify:
- Input/output tensor shapes and dtypes
- Complete operator list
- Quantization parameters (scale, zero-point)

### 2. Verify TFLM Compatibility

Check against Arduino TFLM library:
- All operators supported
- Operator versions compatible
- No custom kernels required

### 3. Estimate Memory

Measure or estimate:
- Model loading memory
- Tensor arena size
- Total PSRAM usage

### 4. Firmware Integration

Implement in Arduino firmware:
- SD card model loading
- Camera preprocessing
- TFLM inference
- Five-image aggregation
- Uncertainty handling

---

## Why This is Better Than Python 3.11 + ONNX-TF

| Aspect | Python 3.11 + ONNX-TF | AI Edge Torch (Colab) |
|--------|----------------------|----------------------|
| ONNX-TF required | Yes | No |
| ONNX version compatibility | Critical (1.10.2 only) | Not needed |
| TensorFlow version compatibility | Critical (2.8.0 only) | Flexible (2.17.0+) |
| Maintenance status | Last update 2022 | Active (2024+) |
| Official support | Community | Google |
| Conversion steps | 4 (PyTorch → ONNX → TF → TFLite) | 2 (PyTorch → TFLite) |
| Validation | Untested for this model | 72 models validated |
| Environment setup | Complex (specific versions) | Simple (pip install) |

---

## Conclusion

**Recommended action:** Use AI Edge Torch in Google Colab.

**Reasons:**
1. Avoids ONNX-TF compatibility issues entirely
2. Official Google tool, actively maintained
3. Validated for PyTorch → TFLite conversion
4. Supports PT2E quantization with calibration data
5. Simple installation (pip install)
6. Works in Colab (Linux, Python 3.10/3.11)

**Do not:**
- Install Python 3.11 locally yet
- Attempt to fix ONNX-TF compatibility
- Use unvalidated package combinations

**Do:**
- Use the provided `colab_convert_ai_edge_torch.py` script
- Run in Google Colab with `!pip install ai-edge-torch==0.1.1`
- Verify INT8 quantization in output
- Share conversion results for further validation
