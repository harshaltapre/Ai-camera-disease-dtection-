# Phase 6.2: Preprocessing Audit

**Status:** Audit complete - No code changes made

**Objective:** Investigate JPEG-to-RGB and INT8 preprocessing requirements for converting OV3660 camera output to ESP-DL model input.

**Date:** 2026-11-03

---

## 1. Model Input Specification

### 1.1 ESP-DL Model Metadata (Verified from Phase 6.1 Serial Output)

| Parameter | Value | Source |
|-----------|-------|--------|
| Input tensor name | `input` | Serial output |
| Shape | `[1, 224, 224, 3]` | Serial output |
| Data type | `int8` | Serial output |
| Exponent | `-6` | Serial output |
| Bytes | `150,528` | Serial output |
| Memory layout | NHWC (Batch, Height, Width, Channels) | ESP-DL standard |

### 1.2 Memory Layout Interpretation

- **NHWC** means: `[batch=1, height=224, width=224, channels=3]`
- **Stride calculation**: For NHWC int8:
  - Height stride: `224 * 3 = 672` bytes
  - Width stride: `3` bytes
- **Total bytes**: `1 * 224 * 224 * 3 = 150,528 bytes` (matches model output)

### 1.3 RGB vs BGR

**Conclusion:** **RGB** (not BGR)

**Evidence:**
- Training uses `torchvision.transforms` which outputs RGB by default
- MobileNetV3 pretrained on ImageNet expects RGB
- ESP-DL standard convention is RGB for 3-channel inputs
- No channel swap operations in training pipeline

---

## 2. Training Preprocessing Formula

### 2.1 Original Training Pipeline (from `train_mobilenet.py`)

```python
train_transform = transforms.Compose([
    transforms.Resize((IMAGE_SIZE, IMAGE_SIZE)),  # 224x224
    transforms.RandomHorizontalFlip(p=0.5),
    transforms.RandomRotation(15),
    transforms.ColorJitter(brightness=0.2, contrast=0.2, saturation=0.2),
    transforms.ToTensor(),                        # [0, 1] float32, RGB
    transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
])

val_test_transform = transforms.Compose([
    transforms.Resize((IMAGE_SIZE, IMAGE_SIZE)),  # 224x224
    transforms.ToTensor(),                        # [0, 1] float32, RGB
    transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
])
```

### 2.2 Inference Preprocessing (No Augmentation)

For device inference, we use the **validation/test transform**:

1. **Resize** to 224×224
2. **Convert to tensor** → float32 in range [0, 1]
3. **Normalize** with ImageNet mean/std:
   - `normalized = (pixel / 255.0 - mean) / std`
   - Or equivalently: `normalized = pixel / 255.0 * (1/std) - mean/std`

### 2.3 Exact Mathematical Formula

Given a pixel value `p` in [0, 255]:

```
p_float = p / 255.0                                   # [0, 1]
p_normalized = (p_float - mean) / std               # ImageNet normalized
```

For each channel:

```
R_norm = (R/255.0 - 0.485) / 0.229
G_norm = (G/255.0 - 0.456) / 0.224
B_norm = (B/255.0 - 0.406) / 0.225
```

### 2.4 Normalization Parameters

| Channel | Mean | Std |
|---------|------|-----|
| R | 0.485 | 0.229 |
| G | 0.456 | 0.224 |
| B | 0.406 | 0.225 |

These are the standard ImageNet statistics used in PyTorch pretrained models.

---

## 3. INT8 Quantization Conversion

### 3.1 Quantization Scheme (from Conversion Scripts)

The TFLite conversion scripts (`colab_convert_int8_tflite.py`, `colab_convert_ai_edge_torch.py`) show:

```python
# Calibration representative dataset preparation
images_np = ((images_np * np.array(STD)) + np.array(MEAN)) * 255.0
images_np = np.clip(images_np, 0, 255).astype(np.uint8)
```

This is the **inverse** of the normalization formula, which means:

- The ESP-DL model expects **uint8 input values [0, 255]**
- These uint8 values represent the **denormalized** image data
- The model's quantization parameters are derived from this [0, 255] representation

### 3.2 ESP-DL Exponent -6 Interpretation

ESP-DL uses fixed-point representation with an exponent of `-6`:

```
fixed_point_value = int8_value * 2^(-6)
real_value = fixed_point_value
```

This means:
- The model's internal calculations use fixed-point arithmetic
- INT8 input values are multiplied by `2^(-6) ≈ 0.015625` internally
- The quantization scale factor is approximately `1/64`

### 3.3 Complete Device Preprocessing Formula

**Step 1: JPEG decode** → uint8 RGB [0, 255]

**Step 2: Resize** 800×600 → 224×224 (bilinear interpolation)

**Step 3: No normalization** (the model expects raw uint8 [0, 255])

**Step 4: Direct cast to int8** (clamp values that exceed [-128, 127] if needed, but [0, 255] fits in int8)

**Wait - verification needed**: The conversion script shows the inverse normalization, meaning the calibration dataset used normalized values that were denormalized back to [0, 255]. This suggests the model **IS** expecting the denormalized [0, 255] range.

### 3.4 Critical Uncertainty: Normalization Step

**Two possible interpretations:**

**Interpretation A (Direct uint8):**
- Model expects raw [0, 255] uint8 RGB
- No normalization needed
- Quantization scales [0, 255] → INT8

**Interpretation B (Normalized uint8):**
- Model expects normalized values scaled to [0, 255]
- Must apply: `uint8 = ((pixel/255.0 - mean) / std) * 255`
- Then clamp to [0, 255]

**Evidence for Interpretation A:**
- Calibration dataset in conversion scripts shows denormalization to [0, 255]
- TFLite input dtype is uint8 (0-255)
- Many MobileNet deployments use raw [0, 255] inputs with quantization

**Evidence for Interpretation B:**
- Training pipeline includes normalization
- Model trained on normalized data
- Quantization typically preserves this normalization

**Recommendation:** Implement **Interpretation A first** (direct uint8), validate by comparing ESP-DL output with PC reference. If results don't match, implement Interpretation B.

---

## 4. JPEG Decoder Evaluation

### 4.1 Available JPEG Decoders in Project

| Decoder | Version | Type | Hardware Acceleration | Status |
|---------|---------|------|----------------------|--------|
| `espressif__esp_jpeg` | 1.3.2 | Software (tjpgd) | None | ✅ Available |
| `espressif__esp_new_jpeg` | 1.0.2 | Hardware | ESP32-S3 JPEG codec | ✅ Available |
| ESP-DL `sw_decode_jpeg` | Built-in | Software | None | ✅ Available |
| ESP-DL `hw_decode_jpeg` | Built-in | Hardware | ESP32-S3 JPEG codec | ✅ Available |

### 4.2 Recommendation: ESP-DL `sw_decode_jpeg`

**Rationale:**

1. **Already integrated**: ESP-DL component is already in the project and working
2. **Consistent with ESP-DL**: Using ESP-DL's own JPEG decoder ensures compatibility with ESP-DL image types
3. **No hardware complexity**: Software decoder is simpler and more predictable
4. **Sufficient performance**: 800×600 JPEG at quality 10 is ~13KB; software decode will be <50ms
5. **Fewer dependencies**: No need to add new component dependencies
6. **API simplicity**: `dl::image::sw_decode_jpeg()` returns `img_t` compatible with ESP-DL

### 4.3 Alternative: `espressif__esp_new_jpeg` (Hardware)

**Pros:**
- Faster decode (hardware acceleration)
- Lower CPU usage

**Cons:**
- Requires ESP32-S3 JPEG codec enabled in sdkconfig
- More complex API
- Additional dependency
- Potential alignment constraints (width/height must be multiples of 8)
- Overkill for 13KB JPEG at 160MHz

**Conclusion:** Use software decoder unless performance is critical.

### 4.4 ESP-DL JPEG Decoder API

```cpp
#include "dl_image_jpeg.hpp"

// Convert JPEG buffer to RGB image
dl::image::jpeg_img_t jpeg_img;
jpeg_img.data = jpeg_buffer;
jpeg_img.size = jpeg_size;
jpeg_img.width = 800;
jpeg_img.height = 600;

dl::image::img_t rgb_img = dl::image::sw_decode_jpeg(jpeg_img, dl::image::dl::PIXEL_TYPE_RGB888);
```

---

## 5. Image Resize Implementation

### 5.1 Resize Requirements

- **Input:** 800×600 RGB888
- **Output:** 224×224 RGB888
- **Method:** Bilinear interpolation (standard, matches training)
- **Aspect ratio:** 800/600 = 1.33, 224/224 = 1.0 → **Aspect ratio distortion will occur**

### 5.2 Training Aspect Ratio Handling

The training pipeline uses `transforms.Resize((224, 224))` which:
- Crops and stretches to exact 224×224
- Does not preserve aspect ratio
- This is acceptable for MobileNetV3 which is trained on ImageNet with various aspect ratios

### 5.3 Implementation Options

**Option 1: ESP-DL Image Processing**
- Check if ESP-DL has resize functions
- May not have direct bilinear resize

**Option 2: Custom Bilinear Resize**
- Implement standard bilinear interpolation in C
- Simple, predictable, no new dependencies
- ~100 lines of C code

**Option 3: Downscale then crop**
- First downscale to 224×168 (preserves aspect ratio)
- Then center-crop to 224×224
- More complex, loses edge information

**Recommendation:** **Option 2** - implement custom bilinear resize for simplicity and directness.

### 5.4 Bilinear Resize Algorithm

For each output pixel (x, y) in 224×224:

```
scale_x = input_width / output_width = 800 / 224 ≈ 3.571
scale_y = input_height / output_height = 600 / 224 ≈ 2.679

src_x = x * scale_x
src_y = y * scale_y

x0 = floor(src_x), x1 = x0 + 1
y0 = floor(src_y), y1 = y0 + 1

dx = src_x - x0
dy = src_y - y0

Interpolate:
- Top row: p00, p01 (x0,y0), (x1,y0)
- Bottom row: p10, p11 (x0,y1), (x1,y1)
- Horizontal: top = p00 * (1-dx) + p01 * dx
- Horizontal: bottom = p10 * (1-dx) + p11 * dx
- Vertical: result = top * (1-dy) + bottom * dy
```

Repeat for R, G, B channels.

---

## 6. Memory Budget

### 6.1 Memory Requirements per Stage

| Stage | Buffer Size | Location | Notes |
|-------|------------|----------|-------|
| JPEG input (camera) | ~13-30 KB | PSRAM | From Phase 6.1 |
| Decoded RGB (800×600) | 800×600×3 = 1,440,000 bytes = 1.44 MB | PSRAM | Full resolution |
| Resized RGB (224×224) | 224×224×3 = 150,528 bytes = 147 KB | PSRAM | Final input |
| ESP-DL input tensor | 150,528 bytes = 147 KB | PSRAM | Same as resized |
| ESP-DL model parameters | ~1.55 MB | PSRAM | From Phase 6.1 |
| ESP-DL scratch/tensors | ~350 KB | PSRAM | From Phase 6.6.1 |
| **Total PSRAM** | **~3.5 MB** | **PSRAM** | **Available: 8 MB** |
| Internal RAM | ~300 KB | Internal | Stack, variables |

### 6.2 Memory Optimization Strategy

**Critical observation:** We do NOT need to keep the full 800×600 RGB buffer after resize.

**Optimized pipeline:**

1. **Capture JPEG** → PSRAM (~13 KB)
2. **Decode JPEG to 800×600 RGB** → PSRAM (1.44 MB)
3. **Resize directly to 224×224** → PSRAM (147 KB)
4. **Free 800×600 buffer** → save 1.44 MB
5. **Populate ESP-DL input tensor** → PSRAM (147 KB)
6. **Run inference**

**Peak PSRAM usage:** ~3.5 MB (well within 8 MB limit)

### 6.3 PSRAM Allocation Strategy

```cpp
// Allocate buffers in PSRAM
uint8_t *jpeg_buffer = (uint8_t *)heap_caps_malloc(jpeg_size, MALLOC_CAP_SPIRAM);
uint8_t *rgb_full = (uint8_t *)heap_caps_malloc(800 * 600 * 3, MALLOC_CAP_SPIRAM);
uint8_t *rgb_224 = (uint8_t *)heap_caps_malloc(224 * 224 * 3, MALLOC_CAP_SPIRAM);

// After resize, free full-resolution buffer
heap_caps_free(rgb_full);
```

---

## 7. File-by-File Implementation Plan

### 7.1 New Component: `image_processing/`

**Location:** `firmware/esp32/espdl_inference/components/image_processing/`

**Files to create:**

#### `image_processing.h`
```c
#pragma once
#include <stdint.h>
#include <esp_err.h>

// Image preprocessing for ESP-DL model input
esp_err_t preprocess_camera_jpeg(
    const uint8_t *jpeg_data,
    size_t jpeg_size,
    int8_t *model_input_buffer,  // Output: NHWC [1, 224, 224, 3] int8
    size_t input_size
);
```

#### `image_processing.c`
```c
#include "image_processing.h"
#include "esp_log.h"
#include "esp_heap_caps.h"
#include "dl_image_jpeg.hpp"
#include "dl_image_define.hpp"

static const char *TAG = "image_processing";

esp_err_t preprocess_camera_jpeg(
    const uint8_t *jpeg_data,
    size_t jpeg_size,
    int8_t *model_input_buffer,
    size_t input_size
) {
    // Step 1: Decode JPEG to RGB
    // Step 2: Resize 800×600 → 224×224
    // Step 3: Convert to int8 (direct cast, or normalize then scale)
    // Step 4: Format as NHWC
    // Step 5: Copy to model input buffer
}
```

#### `CMakeLists.txt`
```cmake
idf_component_register(
    SRCS "image_processing.c"
    INCLUDE_DIRS "."
    REQUIRES espressif__esp-dl
)
```

### 7.2 Modifications to `main/espdl_inference_main.cpp`

Add after camera capture in Phase 6.1:

```cpp
#include "image_processing.h"

// After camera capture:
uint8_t *model_input_buffer = (int8_t *)heap_caps_malloc(input_size, MALLOC_CAP_SPIRAM);

esp_err_t preprocess_err = preprocess_camera_jpeg(
    fb->buf,
    fb->len,
    model_input_buffer,
    150528  // 1 * 224 * 224 * 3
);

if (preprocess_err != ESP_OK) {
    ESP_LOGE(TAG, "Preprocessing failed");
    idle_forever();
}

// Populate ESP-DL input tensor
dl::TensorBase *input = model->get_input();
memcpy(input->get_element_ptr(), model_input_buffer, input_size);

// Run inference
model->run(dl::RUNTIME_MODE_SINGLE_CORE);

heap_caps_free(model_input_buffer);
```

---

## 8. Implementation Details

### 8.1 Bilinear Resize Implementation

```c
static void bilinear_resize(
    const uint8_t *src, int src_w, int src_h,
    uint8_t *dst, int dst_w, int dst_h
) {
    float scale_x = (float)src_w / dst_w;
    float scale_y = (float)src_h / dst_h;

    for (int y = 0; y < dst_h; y++) {
        for (int x = 0; x < dst_w; x++) {
            float src_x = x * scale_x;
            float src_y = y * scale_y;

            int x0 = (int)src_x;
            int x1 = x0 + 1;
            int y0 = (int)src_y;
            int y1 = y0 + 1;

            float dx = src_x - x0;
            float dy = src_y - y0;

            // Clamp to image bounds
            if (x1 >= src_w) x1 = src_w - 1;
            if (y1 >= src_h) y1 = src_h - 1;

            // Get 4 neighboring pixels for each channel
            for (int c = 0; c < 3; c++) {
                int p00 = src[(y0 * src_w + x0) * 3 + c];
                int p01 = src[(y0 * src_w + x1) * 3 + c];
                int p10 = src[(y1 * src_w + x0) * 3 + c];
                int p11 = src[(y1 * src_w + x1) * 3 + c];

                float top = p00 * (1 - dx) + p01 * dx;
                float bottom = p10 * (1 - denx) + p11 * dx;
                float result = top * (1 - dy) + bottom * dy;

                dst[(y * dst_w + x) * 3 + c] = (uint8_t)(result + 0.5f);
            }
        }
    }
}
```

### 8.2 ESP-DL JPEG Decode Integration

```c
#include "dl_image_jpeg.hpp"

// Create JPEG image wrapper
dl::image::jpeg_img_t jpeg_img;
jpeg_img.data = (uint8_t *)jpeg_data;
jpeg_img.size = jpeg_size;
jpeg_img.width = 800;
jpeg_img.height = 600;

// Decode to RGB
dl::image::img_t rgb_img = dl::image::sw_decode_jpeg(
    jpeg_img,
    dl::image::dl::PIXEL_TYPE_RGB888
);

// Access RGB data
uint8_t *rgb_data = (uint8_t *)rgb_img.data;
```

### 8.3 NHWC Formatting

ESP-DL expects NHWC layout. After resize, the 224×224×3 RGB is already in HWC format. We just need to add the batch dimension of 1:

```c
// 224×224×3 HWC is already correct for ESP-DL
// Just copy directly to model input
memcpy(model_input_buffer, rgb_224, 224 * 224 * 3);
```

### 8.4 INT8 Conversion

**Interpretation A (Direct):**
```c
for (int i = 0; i < 224 * 224 * 3; i++) {
    model_input_buffer[i] = (int8)rgb_224[i];  // [0, 255] fits in int8
}
```

**Interpretation B (Normalized):**
```c
const float mean[3] = {0.485, 0.456, 0.406};
const float std[3] = {0.229, 0.224, 0.225};

for (int i = 0; i < 224 * 224 * 3; i++) {
    int c = i % 3;
    float p = rgb_224[i] / 255.0f;
    float norm = (p - mean[c]) / std[c];
    int uint8_val = (int)(norm * 255.0f);
    model_input_buffer[i] = (int8)uint8_val;
}
```

---

## 9. Potential Compatibility Issues

### 9.1 ESP-DL Image Type Compatibility

**Issue:** ESP-DL `sw_decode_jpeg` returns `dl::image::img_t` which may have specific memory layout requirements.

**Mitigation:** Inspect `dl_image_define.hpp` to understand `img_t` structure before implementation.

### 9.2 Memory Alignment

**Issue:** ESP-DL may require 16-byte alignment for tensors.

**Mitigation:** Use `heap_caps_malloc` with `MALLOC_CAP_SPIRAM` and check alignment requirements.

### 9.3 Quantization Mismatch

**Issue:** If Interpretation A is wrong (direct uint8), model predictions will be incorrect.

**Mitigation:**
1. Implement Interpretation A first
2. Capture test image from camera
3. Preprocess on device
4. Run inference
5. Compare output with PC reference (same image processed on PC with PyTorch model)
6. If mismatch, switch to Interpretation B

### 9.4 Resize Quality

**Issue:** Custom bilinear resize may differ from PyTorch's `transforms.Resize`

**Mitigation:**
- Implement standard bilinear interpolation (matches most implementations)
- Validate with PC reference by resizing same image on PC and device
- Compare pixel values (allow small floating-point differences)

### 9.5 JPEG Decode Errors

**Issue:** Camera JPEG may have progressive encoding or unsupported features

**Mitigation:**
- Camera configuration already tested in Phase 6.1 (baseline JPEG, quality 10)
- tjpgd decoder in `espressif__esp_jpeg` handles baseline JPEGs
- Add error checking and retry logic

---

## 10. PC-vs-Device Validation Strategy

### 10.1 Validation Setup

**Step 1: Capture test image**
- Save `phase62_test_image.jpg` to SD card via Phase 6.1
- Copy to PC

**Step 2: PC reference preprocessing**
```python
from PIL import Image
import torch
import torchvision.transforms as transforms

img = Image.open("phase62_test_image.jpg").convert('RGB')
transform = transforms.Compose([
    transforms.Resize((224, 224)),
    transforms.ToTensor(),
    transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
])
tensor = transform(img)
```

**Step 3: PC reference inference**
- Load PyTorch model (`mobilenet_v3_small_best.pt`)
- Run inference on tensor
- Record output probabilities and predicted class

**Step 4: Device preprocessing**
- Flash ESP32-S3 with Phase 6.2 firmware
- Load same `phase62_test_image.jpg` from SD card
- Preprocess with implemented pipeline
- Run ESP-DL inference
- Record output values

**Step 5: Compare outputs**
- Compare predicted class
- Compare probability values (after dequantization)
- Calculate difference metric (e.g., MSE)

### 10.2 Acceptance Criteria

- **Class match:** Predicted class must match PC reference
- **Probability tolerance:** MSE < 0.05 (quantization tolerance)
- **Pixel tolerance:** If implementing normalized preprocessing, pixel values should be within 1-2 units of PC reference

### 10.3 Debugging Mismatch

If outputs don't match:
1. Compare resized images (PC vs device) - ensure resize is correct
2. Compare INT8 values - check quantization step
3. Try Interpretation B (normalization) if Interpretation A fails
4. Check ESP-DL model input pointer is populated correctly
5. Verify ESP-DL input tensor shape matches [1, 224, 224, 3]

---

## 11. Dependencies

### 11.1 Required Components

| Component | Already in Project? | Action |
|-----------|---------------------|--------|
| `espressif__esp-dl` | ✅ | Use for JPEG decode |
| `espressif__esp_jpeg` | ✅ | Alternative, not needed |
| `espressif__esp_new_jpeg` | ✅ | Alternative, not needed |
| `camera` | ✅ | Provides JPEG data |
| `storage` | ✅ | Loads test images |

### 11.2 CMakeLists.txt Requirements

```cmake
idf_component_register(
    SRCS "image_processing.c"
    INCLUDE_DIRS "."
    REQUIRES espressif__esp-dl
)
```

---

## 12. Performance Estimates

### 12.1 JPEG Decode Performance

- **Software decoder (tjpgd):** ~10-30ms for 13KB JPEG at 160MHz
- **Hardware decoder:** ~5-10ms (not recommended)

### 12.2 Resize Performance

- **Bilinear resize:** 224×224×3 = 150,528 pixels
- **Operations per pixel:** ~8 (4 bilinear calculations × 3 channels)
- **Total operations:** ~1.2M operations
- **Estimated time:** ~20-50ms at 160MHz

### 12.3 Total Preprocessing Time

- JPEG decode: ~20ms
- Resize: ~30ms
- **Total:** ~50ms

**Impact on Phase 6.3:**
- Phase 6.1 capture: ~130ms
- Preprocessing: ~50ms
- ESP-DL inference: ~293ms
- **Total pipeline:** ~473ms (~2.1 FPS)

---

## 13. Risks and Mitigations

| Risk | Severity | Mitigation |
|------|----------|------------|
| Wrong quantization formula | High | Implement both interpretations, validate with PC reference |
| Bilinear resize mismatch | Medium | Use standard algorithm, validate with PC reference |
| PSRAM exhaustion | Medium | Free full-resolution buffer after resize, monitor memory |
| ESP-DL image type incompatibility | Medium | Inspect `dl_image_define.hpp` before implementation |
| JPEG decode failure | Low | Camera already produces valid JPEG in Phase 6.1 |
| Memory alignment issues | Low | Use heap_caps_malloc with proper flags |

---

## 14. Open Questions / TODO for Phase 6.2 Implementation

1. **Confirm quantization formula:** Need to verify whether ESP-DL expects raw [0,255] or normalized uint8
2. **Inspect ESP-DL image types:** Check `dl_image_define.hpp` for `img_t` structure and memory layout
3. **Validate ESP-DL input pointer:** Ensure `model->get_input()->get_element_ptr()` can be directly written to
4. **Test resize quality:** Implement resize, compare with PC reference
5. **Test preprocessing end-to-end:** Run complete pipeline with captured image, compare with PC

---

## 15. Conclusion

**Phase 6.2 Preprocessing Requirements:**

1. **JPEG decoder:** Use ESP-DL `sw_decode_jpeg` (software, tjpgd-based)
2. **Resize:** Custom bilinear resize 800×600 → 224×224
3. **Quantization:** Two interpretations - implement direct uint8 first, validate with PC
4. **Memory:** Peak ~3.5 MB PSRAM (within 8 MB limit)
5. **Performance:** ~50ms preprocessing time (acceptable)
6. **Validation:** Compare device output with PC reference for same image

**Recommendation:** Proceed with Phase 6.2 implementation following this audit. Start with Interpretation A (direct uint8), validate results, and switch to Interpretation B if needed.

---

**Report Generated:** 2026-11-03
**Status:** Audit complete, ready for Phase 6.2 implementation
