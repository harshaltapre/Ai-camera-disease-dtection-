# ESP32-S3 Compatibility Assessment

## Model Details

### File Information
- **File:** `cotton_disease.tflite`
- **Size:** 6,195,700 bytes (5.91 MB)
- **Input:** [1, 3, 224, 224] float32 (NCHW format)
- **Output:** [1, 5] float32
- **Quantization:** None (FP32)

### Operator Summary (113 total, 9 unique)

| Operator | Count | Version | TFLM Support |
|----------|-------|---------|--------------|
| CONV_2D | 41 | 1 | ✅ Yes |
| HARD_SWISH | 19 | 1 | ✅ Yes |
| MUL | 18 | 1 | ✅ Yes |
| DEPTHWISE_CONV_2D | 11 | 1 | ✅ Yes |
| MEAN | 10 | 1 | ✅ Yes |
| ADD | 6 | 1 | ✅ Yes |
| PAD | 5 | 1 | ✅ Yes |
| FULLY_CONNECTED | 2 | 5 | ✅ Yes |
| TRANSPOSE | 1 | 1 | ✅ Yes |

---

## TFLM Operator Compatibility

### Arduino-Compatible TFLM Libraries

#### Option 1: TFLiteMicro_ArduinoESP32S3 (Recommended)
- **Repository:** https://github.com/j-siderius/TFLiteMicro_ArduinoESP32S3
- **Version:** v1.0.0 (February 2025)
- **Based on:** Espressif ESP-TFLiteMicro
- **Features:**
  - Latest TFLM kernel (as of Feb 2025)
  - ESP-NN optimizations for ESP32-S3
  - Pre-compiled for faster Arduino IDE compilation
  - Includes `tflm_converter.py` to convert .tflite to Arduino headers
  - Automatically generates operator resolver
- **Installation:** Add .ZIP library to Arduino IDE

#### Option 2: ESP_TF
- **Repository:** https://github.com/Nickjgniklu/ESP_TF
- **Based on:** Espressif TFLM repository
- **Build flags required:**
  ```
  -DESP_NN
  -DCONFIG_NN_OPTIMIZED
  -DARCH_ESP32_S3
  ```

### Operator Support Verification

All 9 operators are supported by TFLM:

1. **HARD_SWISH** ✅
   - TFLM has reference kernel for float32, int8, uint8
   - Source: `tensorflow/lite/micro/kernels/hard_swish.cc`
   - Confirmed supported in MCUXpresso TFLM documentation

2. **TRANSPOSE** ✅
   - Espressif TFLM implementation supports float32, int8, int16
   - Source: `esp-tflite-micro/tensorflow/lite/micro/kernels/transpose.cc`
   - Handles NCHW ↔ NHWC conversion

3. **CONV_2D, DEPTHWISE_CONV_2D, FULLY_CONNECTED** ✅
   - Core operators, fully supported with ESP-NN optimizations

4. **ADD, MUL, MEAN, PAD** ✅
   - Standard TFLM operators

**Conclusion:** All operators are supported. No custom kernels required.

---

## Memory Analysis

### Hardware Specifications
- **Chip:** ESP32-S3-WROOM-1-N16R8
- **Flash:** 16 MB
- **PSRAM:** 8 MB
- **Internal SRAM:** ~520 KB

### Memory Requirements

#### Model Storage (Flash)
- **Model size:** 5.91 MB FP32
- **Flash available:** 16 MB - 5.91 MB = **10.09 MB** ✅

#### Tensor Arena (RAM/PSRAM)

**Critical Issue:** The model is FP32, not INT8.

**Research findings:**
- ~2 MB FP32 model requires ~5 MB tensor arena on ESP32-S3 (source: GitHub issue #94)
- INT8 models reduce tensor arena by ~72% (research papers)
- Our model is 5.91 MB FP32 (3x larger than the 2 MB example)

**Estimated tensor arena for our model:**
- Conservative estimate: 5.91 MB × 2.5 = **~14.8 MB**
- Optimistic estimate: 5.91 MB × 1.5 = **~8.9 MB**

**Problem:** Both estimates exceed 8 MB PSRAM capacity.

**Comparison with real deployments:**
| Model Size | Quantization | Tensor Arena | Fits in 8 MB PSRAM? |
|------------|--------------|--------------|---------------------|
| 1.9 MB | FP32 | ~5 MB | ✅ Yes |
| 2.0 MB | FP32 | ~5 MB | ✅ Yes |
| 5.91 MB | FP32 | ~8.9-14.8 MB | ❌ No |
| 5.91 MB | INT8 (estimated) | ~2.5-4.2 MB | ✅ Yes |

### Why FP32 is a Problem

1. **Activations are FP32:** Each intermediate tensor uses 4 bytes per value
2. **Weights are FP32:** 4 bytes per weight
3. **No quantization overhead reduction:** INT8 uses 1 byte per value (4x reduction)

**Example:**
- 224×224×3 RGB image (input)
  - FP32: 224 × 224 × 3 × 4 = **602,112 bytes** (~0.6 MB)
  - INT8: 224 × 224 × 3 × 1 = **150,528 bytes** (~0.15 MB)

**Total memory estimation:**
- Model storage: 5.91 MB (flash)
- Input buffer: ~0.6 MB (PSRAM)
- Output buffer: ~0.02 MB (PSRAM)
- Intermediate activations: ~7-12 MB (PSRAM)
- **Total PSRAM needed: ~8-13 MB**

**Hardware limit:** 8 MB PSRAM

---

## Input Layout Consideration

### Model Input Format
- **Shape:** [1, 3, 224, 224] (NCHW format)
- **PyTorch default:** NCHW
- **TFLite default:** NHWC [1, 224, 224, 3]

### Camera Preprocessing

**Issue:** OV3660 camera outputs in pixel format, likely RGB565 or YUV.

**Required preprocessing:**
1. Capture image from camera
2. Resize to 224×224
3. Convert to RGB888
4. Apply ImageNet normalization (mean: [0.485, 0.456, 0.406], std: [0.229, 0.224, 0.225])
5. **Transpose to NCHW format** [1, 3, 224, 224]

**TRANSPOSE operator in model:**
- The single TRANSPOSE operator at the start likely converts NHWC → NCHW
- This means the firmware should provide NHWC input [1, 224, 224, 3]
- The model will transpose it internally to NCHW

**Firmware approach:**
```cpp
// Expected input: NHWC [1, 224, 224, 3]
// Camera → resize → normalize → NHWC array
// Model's TRANSPOSE operator handles NHWC → NCHW
```

---

## Critical Blocker: FP32 Memory Requirements

### Problem Summary
1. ✅ All operators supported by TFLM
2. ✅ Model fits in flash (5.91 MB < 16 MB)
3. ❌ **Tensor arena likely exceeds 8 MB PSRAM for FP32 model**

### Conversion Result vs Expected

**Expected:** INT8 quantized model (~1.5 MB, ~2-3 MB tensor arena)
**Actual:** FP32 model (5.91 MB, ~8-14 MB tensor arena)

**Why?**
The Colab conversion script may have used `lite_torch.convert()` without quantization parameters, resulting in FP32 output.

---

## Recommended Solution

### Option 1: Reconvert with INT8 Quantization (Preferred)

**Action:** Re-run conversion in Colab with explicit INT8 quantization.

**Steps:**
1. Use LiteRT Torch with quantization-aware calibration
2. Use the 100 representative training images for calibration
3. Export as INT8 TFLite (weights and activations quantized)
4. Verify prediction agreement with original PyTorch model

**Expected result:**
- Model size: ~1.5 MB (INT8)
- Tensor arena: ~2-3 MB
- Total PSRAM usage: ~4-5 MB ✅

**Risk:** Slight accuracy degradation (typically 1-3%)

### Option 2: Use FP32 with Custom Memory Management (Risky)

**Action:** Attempt to fit FP32 model by:
- Optimizing tensor arena allocation
- Using internal SRAM for small buffers
- Increasing cache sizes in menuconfig

**Expected result:**
- May still fail due to memory constraints
- Inference will be slow if everything is in PSRAM
- Not recommended for production

### Option 3: Use Smaller Model Architecture (Last Resort)

**Action:** Retrain with MobileNetV3-Tiny or custom architecture.

**Drawbacks:**
- Loses current 93.72% test accuracy
- Requires full retraining pipeline
- Time-consuming

---

## Next Steps

### Immediate: Reconvert with INT8 Quantization

1. **Modify Colab conversion script** to enforce INT8 quantization
2. **Use representative dataset** (100 calibration images)
3. **Export INT8 TFLite** with proper quantization parameters
4. **Verify predictions** match PyTorch within tolerance
5. **Inspect new model** (should be ~1.5 MB, INT8 input/output)
6. **Reassess memory** (should fit in 8 MB PSRAM)

### After INT8 Conversion

1. **Convert to Arduino header** using `tflm_converter.py`
2. **Generate operator resolver** automatically
3. **Implement firmware** with:
   - SD card model loading
   - Camera capture and preprocessing
   - NHWC input format
   - TFLM inference
   - Five-image aggregation
   - Uncertainty handling
4. **Test on hardware**

---

## Library Recommendation

**Use TFLiteMicro_ArduinoESP32S3 v1.0.0**

**Reasons:**
- Latest TFLM kernel (Feb 2025)
- ESP-NN optimizations for ESP32-S3
- Automatic operator resolver generation
- Simplified Arduino integration
- Pre-compiled for faster builds

**Installation:**
1. Download `Source Code (zip)` from: https://github.com/j-siderius/TFLiteMicro_ArduinoESP32S3/releases
2. Arduino IDE: Sketch → Include Library → Add .ZIP Library
3. Use `tools/tflm_converter.py` to convert .tflite to header

---

## Conclusion

**Current FP32 model is NOT suitable for ESP32-S3 deployment.**

**Reason:** Tensor arena requirements (~8-14 MB) exceed 8 MB PSRAM capacity.

**Solution:** Reconvert with INT8 quantization using the 100 representative calibration images.

**Expected outcome after INT8 conversion:**
- Model size: ~1.5 MB (vs 5.91 MB FP32)
- Tensor arena: ~2-3 MB (vs 8-14 MB FP32)
- Total PSRAM usage: ~4-5 MB ✅
- All operators supported
- Slight accuracy degradation expected (1-3%)

**Do not proceed with firmware integration** until INT8 model is verified and memory requirements are confirmed to fit in 8 MB PSRAM.
