# Stage 6 Firmware Integration Plan

## Overview

This plan details the integration of the INT8 MobileNetV3-Small model into the existing ESP32-S3 camera firmware for offline cotton leaf disease classification.

**Target Hardware:**
- Board: Keyestudio MB0184 ESP32-S3-CAM
- MCU: ESP32-S3-WROOM-1-N16R8
- Flash: 16 MB
- PSRAM: 8 MB
- Camera: OV3660
- Storage: microSD

**Model:**
- File: `cotton_disease_int8.tflite`
- Size: 1.63 MB
- Input: int8 [1, 224, 224, 3]
- Output: int8 [1, 5]
- Classes: 5 cotton diseases

---

## Current Firmware Architecture

### Existing Components (Preserved)

#### 1. Camera Module (`camera_manager.h/cpp`)
- **Camera:** OV3660
- **Pin Configuration:**
  - SIOD=4, SIOC=5, VSYNC=6, HREF=7, XCLK=15
  - Y9=16, Y8=17, Y7=18, Y6=12, Y5=10, Y4=8, Y3=9, Y2=11, PCLK=13
- **Format:** JPEG, 800×600 (SVGA)
- **Frame Buffers:** 2 buffers in PSRAM
- **Capture Workflow:** Sequential 5-image capture with delays

#### 2. SD Card Module (`sd_manager.h/cpp`)
- **Interface:** SD_MMC 1-bit mode
- **Pin Configuration:**
  - CLK=GPIO 39, CMD=GPIO 38, DATA0=GPIO 40
- **Mount Point:** `/sdcard`
- **File Structure:** `/inspection_id/inspection_id_001.jpg`
- **Current Function:** Save captured JPEG images

#### 3. Wi-Fi Module (`wifi_manager.h/cpp`)
- **Credentials:** SSID/Password in config.h
- **Function:** Server connection, reconnection logic
- **Status:** Optional for offline operation

#### 4. API Client (`api_client.h/cpp`)
- **Function:** Multi-image upload to server
- **Status:** Optional for offline operation

#### 5. Serial Display (`serial_display.h`)
- **Function:** System status messages
- **Status:** Currently used for diagnostics

---

## Proposed AI Integration Architecture

### New Components

#### 1. TFLite Micro Module (`tflite_manager.h/cpp`)

**Responsibilities:**
- Initialize TFLite Micro runtime
- Load model from SD card
- Allocate tensor arena in PSRAM
- Run inference
- Dequantize output

**Library Selection:**
- **Primary:** TFLiteMicro_ArduinoESP32S3 v1.0.0
  - GitHub: https://github.com/j-siderius/TFLiteMicro_ArduinoESP32S3
  - Based on Espressif TFLM (Feb 2025)
  - ESP-NN optimizations enabled
  - Pre-compiled for faster builds
  - Automatic operator resolver generation

**Tensor Arena Allocation:**
- **Location:** PSRAM
- **Size:** 250 KB (conservative estimate, to be measured)
- **Allocation:** `uint8_t* tensor_arena = (uint8_t*)ps_malloc(250 * 1024);`

**Model Loading:**
- **Path:** `/plant_ai/model/cotton_disease_int8.tflite`
- **Method:** Read from SD card into RAM buffer
- **Buffer Size:** 1.63 MB (in PSRAM)

#### 2. Image Preprocessing Module (`image_preprocessor.h/cpp`)

**Responsibilities:**
- Convert JPEG to RGB888
- Resize to 224×224
- Apply ImageNet normalization
- Quantize to int8 (if runtime doesn't handle it)

**Preprocessing Pipeline:**
1. Decode JPEG to RGB888
2. Resize: 800×600 → 224×224 (bilinear interpolation)
3. Normalization: `(pixel / 255.0 - mean) / std`
   - Mean: [0.485, 0.456, 0.406]
   - Std: [0.229, 0.224, 0.225]
4. Quantization: Convert to int8 using model's scale/zero-point

**Buffer Requirements:**
- **RGB888 224×224:** 224 × 224 × 3 = 150,528 bytes ≈ 144 KB
- **Preprocessed int8 224×224×3:** 224 × 224 × 3 = 150,528 bytes ≈ 144 KB
- **Total:** ~288 KB in PSRAM

#### 3. Disease Classifier Module (`disease_classifier.h/cpp`)

**Responsibilities:**
- Run inference on 5 images
- Aggregate predictions
- Apply uncertainty handling
- Report final result

**Aggregation Strategy:**
- Majority vote (class with most predictions)
- Confidence threshold (average confidence > 0.7)
- If uncertainty > threshold, report "UNCERTAIN"

**Output Format:**
```json
{
  "predicted_class": "Alternaria_Leaf",
  "confidence": 0.85,
  "image_predictions": [
    {"class": "Alternaria_Leaf", "confidence": 0.92},
    {"class": "Alternaria_Leaf", "confidence": 0.88},
    {"class": "Bacterial_Blight", "confidence": 0.65},
    {"class": "Alternaria_Leaf", "confidence": 0.91},
    {"class": "Alternaria_Leaf", "confidence": 0.89}
  ],
  "status": "CERTAIN"
}
```

---

## SD Card Structure

### Proposed Layout

```
SD_CARD_ROOT/
├── plant_ai/
│   └── model/
│       ├── cotton_disease_int8.tflite    (1.63 MB)
│       ├── labels.txt                     (5 lines)
│       └── model_config.json              (metadata)
│
└── inspections/
    └── insp_XXXXX/
        ├── insp_XXXXX_001.jpg
        ├── insp_XXXXX_002.jpg
        ├── insp_XXXXX_003.jpg
        ├── insp_XXXXX_004.jpg
        └── insp_XXXXX_005.jpg
```

### Model Config Format (`model_config.json`)

```json
{
  "model_type": "MobileNetV3-Small-INT8",
  "input_size": 224,
  "input_channels": 3,
  "num_classes": 5,
  "input_mean": [0.485, 0.456, 0.406],
  "input_std": [0.229, 0.224, 0.225],
  "labels": [
    "Alternaria_Leaf",
    "Bacterial_Blight",
    "Fusarium_Wilt",
    "Healthy_Leaf",
    "Verticillium_Wilt"
  ]
}
```

---

## Integration Workflow

### Phase 1: Minimal Inference Test (NEW - Separate Sketch)

**File:** `firmware/esp32/camera_capture/test_inference.ino`

**Purpose:** Isolated test of TFLM inference without affecting working camera firmware

**Steps:**
1. Initialize SD card
2. Load model from `/plant_ai/model/cotton_disease_int8.tflite`
3. Load one test image from SD card
4. Preprocess to 224×224 RGB
5. Apply normalization and quantization
6. Run inference
7. Dequantize output
8. Print predicted class and confidence over Serial
9. Measure PSRAM usage before/after
10. Measure inference time

**Success Criteria:**
- Model loads successfully
- Inference completes without crash
- Output is reasonable (one of 5 classes)
- PSRAM usage is within 8 MB
- Inference time < 2 seconds

---

### Phase 2: Camera + Inference Integration

**File:** `firmware/esp32/camera_capture/camera_capture.ino` (modified)

**Changes:**

#### 2.1 Add TFLite Micro Includes
```cpp
#include <TensorFlowLite.h>
#include <tensorflow/lite/micro/micro_interpreter.h>
#include <tensorflow/lite/micro/micro_mutable_op_resolver.h>
#include <tensorflow/lite/schema/schema_generated.h>
```

#### 2.2 Add New Modules
```cpp
#include "tflite_manager.h"
#include "image_preprocessor.h"
#include "disease_classifier.h"
```

#### 2.3 Update Setup()
```cpp
void setup() {
  // ... existing init (Serial, Camera, SD, Wi-Fi) ...

  // Initialize TFLite Manager
  Serial.println("\n--- Initializing TFLite Manager ---");
  if (!tfliteManager.init()) {
    Serial.println("[FATAL] TFLite initialization failed");
    // Continue without AI for backwards compatibility
  } else {
    Serial.println("[TFLM] Initialized successfully");
  }

  // ... rest of setup ...
}
```

#### 2.4 Modify Capture Workflow
```cpp
bool runCameraSDTest() {
  // ... existing 5-image capture loop ...

  // After saving all images, run AI classification
  if (tfliteManager.isReady()) {
    Serial.println("\n--- Running AI Classification ---");
    ClassificationResult result = classifier.classifyImages(currentInspectionId);

    if (result.status == ClassificationStatus::CERTAIN) {
      Serial.printf("[AI] Predicted: %s (confidence: %.2f)\n",
                    result.predictedClass, result.confidence);
    } else {
      Serial.println("[AI] Result: UNCERTAIN");
    }
  }

  // ... existing upload test ...
}
```

---

## Memory Requirements

### Estimated PSRAM Usage

| Component | Size | Location |
|-----------|------|----------|
| Camera frame buffers (2×) | ~1.2 MB | PSRAM |
| Model buffer | 1.63 MB | PSRAM |
| Tensor arena | 250 KB | PSRAM |
| RGB 224×224 | 144 KB | PSRAM |
| Preprocessed int8 | 144 KB | PSRAM |
| Other buffers | ~100 KB | PSRAM |
| **Total Estimated** | **~3.5 MB** | PSRAM |
| **Available** | **8 MB** | PSRAM |
| **Remaining** | **~4.5 MB** | PSRAM |

**Conclusion:** Model fits comfortably in PSRAM with margin.

### Flash Usage

| Component | Size | Location |
|-----------|------|----------|
| Firmware | ~500 KB | Flash |
| Model (on SD) | 1.63 MB | SD Card |
| **Total Flash** | **~500 KB** | Flash |
| **Available** | **15.5 MB** | Flash |

**Conclusion:** Model on SD card saves flash space.

---

## Preprocessing Implementation Details

### JPEG Decoding

**Library:** ESP32 JPEG Decoder
- Fast hardware-accelerated decoding
- Output: RGB888
- Function: `jpegDecode(uint8_t* jpeg_data, size_t jpeg_len, uint8_t* rgb_output)`

### Image Resizing

**Method:** Bilinear interpolation
- 800×600 → 224×224
- Simple and fast
- Library: custom implementation or ESP32 helper

### Normalization

**Formula:**
```cpp
normalized = (pixel / 255.0 - mean[channel]) / std[channel]
```

**Implementation:**
```cpp
void normalizeImage(uint8_t* rgb, float* normalized) {
  for (int i = 0; i < 224 * 224 * 3; i++) {
    int channel = i % 3;
    normalized[i] = ((rgb[i] / 255.0f) - MEAN[channel]) / STD[channel];
  }
}
```

### Quantization

**Model Input:**
- Scale: to be extracted from model
- Zero-point: to be extracted from model

**Formula:**
```cpp
int8_value = (normalized / scale) + zero_point
int8_value = clip(int8_value, -128, 127)
```

---

## Inference Workflow

### Step-by-Step

1. **Capture Image**
   - Camera captures JPEG (800×600)
   - Returns in frame buffer

2. **Decode JPEG**
   - Decode to RGB888 (800×600)
   - Store in PSRAM buffer

3. **Resize**
   - Resize to 224×224 RGB888
   - Store in PSRAM buffer

4. **Normalize**
   - Apply ImageNet normalization
   - Convert to float32
   - Store in PSRAM buffer

5. **Quantize**
   - Convert to int8 using model scale/zero-point
   - Store in PSRAM buffer

6. **Inference**
   - Copy int8 input to TFLM input tensor
   - Call `interpreter.Invoke()`
   - Retrieve int8 output tensor

7. **Dequantize**
   - Convert int8 output to float32
   - Apply softmax (if not already done)
   - Get class probabilities

8. **Aggregation**
   - Repeat for 5 images
   - Aggregate predictions
   - Apply uncertainty handling

9. **Output**
   - Print predicted class
   - Print confidence
   - Print per-image predictions

---

## Uncertainty Handling

### Thresholds

**Confidence Threshold:** 0.7
- If average confidence < 0.7, report "UNCERTAIN"

**Consistency Threshold:** 60%
- If majority class < 60% of predictions, report "UNCERTAIN"

### Example Scenarios

**Scenario 1: Certain**
- Predictions: [Alternaria, Alternaria, Alternaria, Alternaria, Bacterial]
- Majority: 80% Alternaria
- Average confidence: 0.85
- **Result:** Alternaria_Leaf (CERTAIN)

**Scenario 2: Uncertain**
- Predictions: [Alternaria, Bacterial, Alternaria, Fusarium, Alternaria]
- Majority: 60% Alternaria
- Average confidence: 0.65
- **Result:** UNCERTAIN

---

## Backward Compatibility

### Without AI Model

If model loading fails or is not present:
- Camera capture continues normally
- Images saved to SD card
- Wi-Fi upload continues normally
- System functions as before (Phase 2D)

### Without Wi-Fi

If Wi-Fi is not available:
- Camera capture continues normally
- AI classification runs offline
- Results printed to Serial
- Images saved to SD card for later upload

---

## Implementation Order

### Step 1: SD Card Deployment
- Copy model files to SD card
- Verify structure matches plan
- Test file reading from Arduino

### Step 2: Minimal Inference Test
- Create `test_inference.ino`
- Test model loading
- Test single-image inference
- Measure memory and timing
- **Approval required before proceeding**

### Step 3: Preprocessing Module
- Implement JPEG decoding
- Implement resizing
- Implement normalization
- Implement quantization
- Test with known images

### Step 4: Classifier Module
- Implement 5-image aggregation
- Implement uncertainty handling
- Test with simulated predictions

### Step 5: Full Integration
- Integrate into `camera_capture.ino`
- Preserve existing functionality
- Test complete workflow
- Validate backward compatibility

### Step 6: Hardware Validation
- Test on actual MB0184 board
- Measure actual PSRAM usage
- Measure actual inference time
- Validate accuracy

---

## Deliverables

### Documentation
- ✅ STAGE_6_FIRMWARE_INTEGRATION_PLAN.md (this file)
- ⏳ TFLITE_INTEGRATION_GUIDE.md
- ⏳ PREPROCESSING_GUIDE.md
- ⏳ MEMORY_MEASUREMENT_REPORT.md

### Code
- ⏳ `test_inference.ino` (minimal test sketch)
- ⏳ `tflite_manager.h/cpp`
- ⏳ `image_preprocessor.h/cpp`
- ⏳ `disease_classifier.h/cpp`
- ⏳ Modified `camera_capture.ino`

### SD Card Files
- ✅ `cotton_disease_int8.tflite`
- ✅ `labels.txt`
- ✅ `model_config.json`

---

## Risks and Mitigations

### Risk 1: TFLM Library Compatibility
**Risk:** TFLM library may not support all operators
**Mitigation:** Test with minimal sketch first, use TFLiteMicro_ArduinoESP32S3 v1.0.0

### Risk 2: PSRAM Insufficient
**Risk:** Actual memory usage exceeds 8 MB
**Mitigation:** Conservative estimates, measure actual usage, reduce tensor arena if needed

### Risk 3: Inference Too Slow
**Risk:** Inference time exceeds acceptable limits
**Mitigation:** ESP-NN optimizations, reduce model size if needed

### Risk 4: Accuracy Degradation
**Risk:** INT8 quantization reduces accuracy significantly
**Mitigation:** Test accuracy on independent dataset, accept 1-3% degradation

### Risk 5: Breaking Existing Firmware
**Risk:** Integration breaks camera/SD/Wi-Fi functionality
**Mitigation:** Separate test sketch first, backward compatibility, preserve existing code

---

## Approval Checkpoints

### Checkpoint 1: Minimal Inference Test
- [ ] Model loads from SD card
- [ ] Inference completes without crash
- [ ] Output is reasonable
- [ ] PSRAM usage measured and acceptable
- [ ] Inference time measured and acceptable

### Checkpoint 2: Preprocessing Validation
- [ ] JPEG decoding works
- [ ] Resizing works
- [ ] Normalization correct
- [ ] Quantization correct
- [ ] Tested with known images

### Checkpoint 3: Full Integration
- [ ] Camera capture still works
- [ ] SD card saving still works
- [ ] Wi-Fi still works
- [ ] AI classification works
- [ ] Backward compatibility maintained

### Checkpoint 4: Hardware Validation
- [ ] Tested on actual MB0184
- [ ] PSRAM usage within limits
- [ ] Inference time acceptable
- [ ] Accuracy acceptable
- [ ] Stable operation

---

## Next Steps

1. **Review and approve this plan**
2. **Deploy model files to SD card**
3. **Create minimal inference test sketch**
4. **Run minimal test and measure results**
5. **Approve or adjust based on test results**
6. **Proceed with full integration**
