# Edge AI Architecture - Local Disease Identification

**Date:** October 31, 2026
**Project:** Plant Disease Identification System - Local Edge AI Version
**Hardware:** Keyestudio MB0184 ESP32-S3-CAM with OV3660

---

## Overview

This document describes the architectural transformation from server-based inference to local Edge AI inference on the ESP32-S3. The device will perform disease classification on-device using TensorFlow Lite for Microcontrollers, with Gemini Vision API as a secondary validator for uncertain predictions.

---

## Architecture Comparison

### Original Architecture (Server-Based)

```
ESP32-S3 Camera → SD Card → Wi-Fi Upload → Server (MobileNet+YOLO+Gemini) → ESP32 Response
```

**Characteristics:**
- Requires constant internet connection
- High latency (network round-trip + server processing)
- Server dependency for all predictions
- No offline capability
- Higher server infrastructure costs

### New Architecture (Edge AI)

```
ESP32-S3 Camera → Local TinyML → Aggregation → 
  ├─ High Confidence → TFT Display
  └─ Low Confidence → Gemini API → Compare → TFT Display
```

**Characteristics:**
- Offline-capable (local inference works without internet)
- Low latency (local inference: 500ms-2s per image)
- Server used only for uncertain cases (Gemini)
- Complete local diagnostic capability
- Reduced server infrastructure

---

## System Architecture

### Components

1. **Image Capture Module** (Existing - Preserve)
   - OV3660 camera at 800x600 JPEG
   - 5-image sequential capture
   - SD card storage
   - Image quality validation

2. **Local Inference Module** (New)
   - TensorFlow Lite for Microcontrollers (TFLite Micro)
   - Quantized MobileNetV3-Small model (int8)
   - Model loaded from SD card
   - 224x224 preprocessing pipeline
   - Per-image classification with confidence scores

3. **Prediction Aggregation Module** (New)
   - Aggregate 5-image predictions
   - Voting mechanism for final disease class
   - Confidence thresholding
   - Uncertainty detection

4. **Gemini Integration Module** (New)
   - HTTP client for Gemini Vision API
   - Called when local confidence < threshold
   - Called when local predictions disagree
   - Optional manual trigger via button
   - Comparison between local and cloud predictions

5. **TFT Display Module** (New)
   - Graphical interface for all operations
   - Home dashboard with system status
   - Capture progress indicator
   - Inference progress display
   - Final disease result with confidence
   - Prediction comparison (local vs Gemini)
   - Inspection history browser

6. **Button Control Module** (New - Integration)
   - Start inspection trigger
   - Manual Gemini request
   - Navigation through history
   - Mode selection

7. **Offline Mode Module** (New)
   - Detect Wi-Fi availability
   - Graceful degradation without internet
   - Local-only predictions when offline
   - Queue Gemini requests for later

---

## Model Architecture

### Local Model: MobileNetV3-Small (Quantized)

**Why MobileNetV3-Small:**
- Designed for mobile/edge devices
- Excellent accuracy vs size tradeoff
- 2.5M parameters (before quantization)
- Optimized for 224x224 input
- Efficient inference on ESP32-S3

**Quantization Strategy:**
- Full integer quantization (int8)
- Post-training quantization (PTQ)
- Dynamic range quantization
- Model size: ~2-3 MB
- Accuracy loss: < 5% vs float32

**Preprocessing Pipeline:**
1. Decode JPEG from camera frame buffer
2. Resize from 800x600 to 224x224 (bilinear interpolation)
3. Convert RGB to RGB (no conversion needed)
4. Normalize: subtract mean, divide by std
5. Convert to int8 quantized format

**Postprocessing:**
1. Dequantize int8 output to float
2. Apply softmax to get probabilities
3. Extract top-3 classes with scores
4. Return disease class and confidence

### Cloud Model: Gemini Vision API

**Role:**
- Secondary validation for uncertain predictions
- Provides explanations and reasoning
- Handles ambiguous cases
- Offers alternative diagnoses

**Trigger Conditions:**
- Local confidence < 70%
- Top-2 local predictions within 10% of each other
- 5-image aggregation shows mixed results
- Manual button press (user requests second opinion)

---

## Workflow States

### State 1: Idle/Home
- TFT displays system status
- SD card, camera, Wi-Fi indicators
- Battery level (if applicable)
- "Start Detection" button active
- Last inspection summary visible

### State 2: Image Capture
- Capture 5 images sequentially
- Progress indicator (1/5, 2/5, etc.)
- Image quality validation after each capture
- Re-prompt if image rejected (blur/dark)
- Save to SD card

### State 3: Local Inference
- Load model from SD card (if not loaded)
- Run inference on each image
- Display per-image results
- Aggregate predictions
- Calculate final confidence

### State 4: Decision Point

**If confidence >= 70%:**
- Skip to State 6 (Display Result)

**If confidence < 70% or disagreement:**
- Check Wi-Fi availability
- If online: Proceed to State 5 (Gemini)
- If offline: Display "Local Only" warning, proceed to State 6

### State 5: Gemini Analysis (Optional)
- Upload 1-3 representative images to Gemini
- Wait for API response (5-30s)
- Compare Gemini result with local prediction
- Generate comparison summary

### State 6: Display Result
- Show final disease class
- Show confidence percentage
- Show comparison (if Gemini used)
- Show per-image breakdown
- Save result to SD card
- Return to Home after delay

---

## Prediction Aggregation Logic

### Five-Image Voting Strategy

**Inputs:**
- 5 per-image predictions: (class, confidence)
- Image quality scores

**Algorithm:**

1. **Filter Valid Images:**
   - Remove images with quality score < threshold
   - Minimum 3 valid images required

2. **Class Voting:**
   - Count votes for each disease class
   - Weight votes by confidence
   - Weighted vote = confidence × image_quality_weight

3. **Consensus Calculation:**
   - If one class has > 60% weighted votes → Consensus
   - If top-2 classes within 15% → Disagreement
   - If no clear majority → Uncertain

4. **Final Confidence:**
   - Average confidence of consensus class
   - Adjust downward if disagreement detected
   - Final confidence < 70% triggers Gemini

### Example

```
Image 1: early_blight (0.92)
Image 2: early_blight (0.88)
Image 3: late_blight (0.65)
Image 4: early_blight (0.90)
Image 5: early_blight (0.85)

Votes:
- early_blight: 4 votes, avg confidence 0.89
- late_blight: 1 vote, confidence 0.65

Consensus: early_blight (80% of votes)
Final confidence: 0.89
Action: Display result (high confidence, no Gemini)
```

---

## Memory Management

### Memory Budget (ESP32-S3)

| Component | Size | Location |
|-----------|------|----------|
| TFLite Micro Runtime | ~300 KB | Flash |
| Quantized Model | ~2.5 MB | SD Card (loaded to PSRAM) |
| Model Runtime Buffer | ~1.5 MB | PSRAM |
| Input Tensor (224x224x3) | ~150 KB | PSRAM |
| Output Tensor (num_classes) | ~10 KB | PSRAM |
| JPEG Frame Buffer | ~200 KB | PSRAM |
| Total Peak Usage | ~4.4 MB | PSRAM |

**PSRAM Available:** 8 MB (50% utilization - safe margin)

### Model Loading Strategy

**Option A: Load on Demand**
- Load model from SD card when inspection starts
- Unload after inspection completes
- Pros: Lower memory when idle
- Cons: 1-2s loading delay per inspection

**Option B: Keep Loaded**
- Load model during setup
- Keep in PSRAM at all times
- Pros: Instant inference
- Cons: Higher constant memory usage

**Recommended:** Option B (keep loaded) - 8 MB PSRAM is sufficient

---

## Inference Performance Targets

### Single Image Inference

| Stage | Target Time |
|-------|-------------|
| JPEG decode | 50-100 ms |
| Resize to 224x224 | 100-200 ms |
| Normalization | 50-100 ms |
| TFLite inference | 300-800 ms |
| Postprocessing | 50-100 ms |
| **Total per image** | **550-1300 ms** |

### Full Inspection (5 Images)

| Stage | Target Time |
|-------|-------------|
| Capture 5 images | 5-10 s |
| Local inference (5x) | 2.5-6.5 s |
| Aggregation | 100 ms |
| Gemini (if needed) | 5-30 s |
| **Total (local only)** | **7.5-16.5 s** |
| **Total (with Gemini)** | **12.5-46.5 s** |

---

## Accuracy Expectations

### Dataset Impact

**PlantVillage Dataset (Recommended):**
- 54,000+ images
- 14 crops, 38 disease classes
- High-quality annotations
- Expected accuracy: 80-90% (server), 75-85% (edge)

**Custom Dataset (If collected):**
- Quality and quantity dependent
- Minimum 1,000 images per class recommended
- Expected accuracy: 70-80% (server), 65-75% (edge)

### Quantization Impact

**Float32 Model:**
- Baseline accuracy: 80-90%

**Int8 Quantized Model:**
- Expected accuracy: 75-85%
- Accuracy loss: 3-5%
- Trade-off: 8x smaller model, 2-3x faster inference

### Edge vs Server Comparison

| Metric | Server (Float32) | Edge (Int8) |
|--------|-----------------|-------------|
| Model Accuracy | 80-90% | 75-85% |
| Inference Time | 100-500 ms | 500-1300 ms |
| Network Latency | 100-500 ms | 0 ms |
| Total Time | 200-1000 ms | 500-1300 ms |
| Privacy | Server sees images | Images stay local |

**Conclusion:** Edge inference is 2-3x slower overall (due to weaker CPU), but total time can be similar or better when considering network latency. Accuracy drop is acceptable for field use.

---

## Offline Operation

### Graceful Degradation

**With Wi-Fi:**
- Full local inference
- Gemini available for uncertain cases
- Image upload to server optional (backup)

**Without Wi-Fi:**
- Full local inference
- No Gemini validation
- Queue uncertain cases for later Gemini analysis
- Queue image uploads for when Wi-Fi returns

### Queue Management

**Queued Operations:**
- Gemini requests for uncertain predictions
- Image uploads to server (backup/storage)
- Inspection metadata sync

**Queue Storage:**
- Stored on SD card in `/queue/` folder
- JSON metadata per queued operation
- Processed when Wi-Fi reconnects
- Automatic retry with exponential backoff

---

## Hardware Requirements

### Required Components (Already Have)

- ✅ ESP32-S3-WROOM-1-N16R8 (16MB Flash, 8MB PSRAM)
- ✅ OV3660 Camera
- ✅ MicroSD Card (3.8 GB usable)
- ✅ Wi-Fi module (built-in)

### Required Components (Need to Add)

- ❌ Push button (GPIO selection needed)
- ❌ TFT display (model selection needed)
- ❌ Gemini API key (user to provide)

### Recommended TFT Display

**Option 1: ILI9341 240x320**
- Common, well-supported
- Adafruit or ESP32-TFT library
- SPI interface
- Size: 2.4" or 2.8"
- Price: ~$10-15

**Option 2: ST7789 240x240**
- Square display
- Higher pixel density
- SPI interface
- Size: 1.3" or 1.54"
- Price: ~$8-12

**Recommended:** ILI9341 2.4" (larger, easier to read results)

---

## Software Requirements

### ESP32 Libraries

**Required:**
- TensorFlow Lite for Microcontrollers (EloquentTinyML or TensorFlow Lite ESP32)
- JPEG decoder (esp_jpeg_decode or built-in camera decoder)
- Resizing library (esp_image_scale or custom bilinear)
- TFT library (Adafruit_ILI9341 or TFT_eSPI)
- ArduinoJson (already have)

**Installation:**
- Install via Arduino Library Manager
- Or add to `platformio.ini` if using PlatformIO

### Python Conversion Pipeline

**Required:**
- TensorFlow 2.x
- TensorFlow Lite Converter
- NumPy
- Pillow (for image preprocessing)
- Existing PyTorch model (already have)

**Conversion Steps:**
1. Load PyTorch model
2. Export to ONNX
3. Convert ONNX to TensorFlow SavedModel
4. Convert SavedModel to TFLite
5. Quantize to int8
6. Generate C header file

---

## File Structure

### SD Card Layout

```
/sdcard/
├── model/
│   └── mobilenet_v3_small_quantized.tflite
├── inspections/
│   └── insp_XXXXX/
│       ├── images/
│       │   ├── 001.jpg
│       │   ├── 002.jpg
│       │   ├── 003.jpg
│       │   ├── 004.jpg
│       │   └── 005.jpg
│       └── results.json
├── queue/
│   ├── gemini_requests.json
│   └── pending_uploads.json
└── config.json
```

### Firmware File Structure

```
firmware/esp32/camera_capture/
├── camera_capture.ino (main)
├── config.h
├── camera_manager.h/cpp (existing)
├── sd_manager.h/cpp (existing)
├── wifi_manager.h/cpp (existing)
├── api_client.h/cpp (existing, modify for Gemini)
├── serial_display.h/cpp (existing)
├── tft_display.h/cpp (new)
├── button_handler.h/cpp (existing, integrate)
├── inference_engine.h/cpp (new)
├── prediction_aggregator.h/cpp (new)
└── gemini_client.h/cpp (new)
```

### Server File Structure

```
server/
├── main.py (modify - add Gemini endpoint)
├── api/routes.py (modify)
├── models/mobilenet/
│   ├── model.py (existing)
│   ├── trainer.py (existing)
│   ├── convert_to_tflite.py (new)
│   └── validate_tflite.py (new)
└── scripts/
    └── prepare_dataset.py (new)
```

---

## API Integration

### Gemini Vision API

**Endpoint:** `https://generativelanguage.googleapis.com/v1beta/models/gemini-pro-vision:generateContent`

**Request Format:**
```json
{
  "contents": [{
    "parts": [
      {
        "inline_data": {
          "mime_type": "image/jpeg",
          "data": "base64_encoded_image"
        }
      },
      {
        "text": "Analyze this plant leaf image. Identify the crop type, disease (if any), and confidence level. Return as JSON with fields: crop, disease, confidence (high/medium/low/uncertain), explanation."
      }
    ]
  }]
}
```

**Response Format:**
```json
{
  "candidates": [{
    "content": {
      "parts": [{
        "text": "{\"crop\": \"tomato\", \"disease\": \"early_blight\", \"confidence\": \"high\", \"explanation\": \"...\"}"
      }]
    }
  }]
}
```

**Error Handling:**
- Timeout: 30 seconds
- Retry: 3 attempts with exponential backoff
- Fallback: Display local prediction with "Gemini unavailable" warning

---

## Configuration

### New Config.h Parameters

```cpp
// ============================================================
// TINYML CONFIGURATION
// ============================================================

#define TFLITE_MODEL_PATH "/sdcard/model/mobilenet_v3_small_quantized.tflite"
#define TFLITE_INPUT_SIZE 224
#define TFLITE_NUM_CLASSES 10  // Update based on dataset
#define TFLITE_TENSOR_ARENA_SIZE 2000000  // 2 MB

// ============================================================
// INFERENCE CONFIGURATION
// ============================================================

#define CONFIDENCE_THRESHOLD_GEMINI 0.70  // Trigger Gemini below this
#define DISAGREEMENT_THRESHOLD 0.15  // Trigger Gemini if top-2 within this
#define MIN_VALID_IMAGES 3  // Minimum valid images for aggregation

// ============================================================
// GEMINI API CONFIGURATION
// ============================================================

#define GEMINI_API_KEY "your_api_key_here"  // User to provide
#define GEMINI_API_URL "https://generativelanguage.googleapis.com/v1beta/models/gemini-pro-vision:generateContent"
#define GEMINI_TIMEOUT_MS 30000  // 30 seconds
#define GEMINI_MAX_RETRIES 3

// ============================================================
// TFT DISPLAY CONFIGURATION
// ============================================================

#define TFT_WIDTH 240
#define TFT_HEIGHT 320
#define TFT_CS_PIN 5  // Update based on wiring
#define TFT_DC_PIN 2
#define TFT_RST_PIN 4
#define TFT_MOSI_PIN 23
#define TFT_CLK_PIN 18
#define TFT_MISO_PIN 19

// ============================================================
// BUTTON CONFIGURATION
// ============================================================

#define BUTTON_GPIO_NUM 14  // Update after verification
#define BUTTON_DEBOUNCE_MS 50
#define BUTTON_LONG_PRESS_MS 1000
```

---

## Development Phases

### Phase 1: Architecture and Planning ✅
- Document current architecture
- Create Edge AI specification
- Define conversion pipeline
- Plan memory budget

### Phase 2: Dataset Preparation
- Download PlantVillage dataset
- Organize into train/val/test structure
- Verify image quality
- Create class mapping

### Phase 3: Model Training
- Train MobileNetV3-Small on dataset
- Validate accuracy > 75%
- Save PyTorch model weights
- Document class mapping

### Phase 4: Model Conversion
- Convert PyTorch to ONNX
- Convert ONNX to TensorFlow SavedModel
- Convert to TFLite
- Quantize to int8
- Validate accuracy after quantization
- Generate C header file
- Test on reference data

### Phase 5: Firmware - Inference Engine
- Add TFLite Micro library
- Implement image preprocessing
- Implement model loading from SD
- Implement inference function
- Test with sample images

### Phase 6: Firmware - Prediction Aggregation
- Implement 5-image voting logic
- Implement confidence calculation
- Implement uncertainty detection
- Test with multi-image scenarios

### Phase 7: Firmware - Gemini Integration
- Implement Gemini HTTP client
- Implement API key management
- Implement retry logic
- Test with real API calls

### Phase 8: Firmware - TFT Display
- Select and purchase TFT display
- Install TFT library
- Implement display initialization
- Implement home screen
- Implement capture progress screen
- Implement result display screen
- Implement history browser

### Phase 9: Firmware - Button Integration
- Verify GPIO availability
- Integrate button handler
- Implement start detection trigger
- Implement manual Gemini request
- Implement navigation

### Phase 10: Firmware - Offline Mode
- Implement Wi-Fi detection
- Implement graceful degradation
- Implement queue system
- Test offline scenarios

### Phase 11: Integration Testing
- End-to-end testing
- Test accuracy on real plant images
- Test inference speed
- Test memory usage
- Test offline operation
- Test Gemini integration

### Phase 12: Documentation
- Update architecture documentation
- Create user guide
- Create troubleshooting guide
- Document conversion pipeline
- Document model performance

---

## Risks and Mitigations

### Risk 1: Model Accuracy Too Low
**Impact:** System not useful for field diagnosis
**Mitigation:**
- Use high-quality PlantVillage dataset
- Perform data augmentation
- Fine-tune on custom data if available
- Set realistic expectations (75-85% is acceptable)

### Risk 2: Model Too Large for ESP32-S3
**Impact:** Out of memory errors
**Mitigation:**
- Use aggressive quantization (int8)
- Consider smaller model (MobileNetV2 0.35x)
- Optimize tensor arena size
- Use PSRAM effectively

### Risk 3: Inference Too Slow
**Impact:** Poor user experience
**Mitigation:**
- Optimize image preprocessing
- Use hardware JPEG decoder
- Consider model pruning
- Display progress to user

### Risk 4: TFT Display Compatibility Issues
**Impact:** Display not working
**Mitigation:**
- Choose widely-supported display (ILI9341)
- Test with simple sketch first
- Have Serial Monitor fallback
- Clear pin documentation

### Risk 5: Gemini API Cost/Quota
**Impact:** Running out of quota, unexpected costs
**Mitigation:**
- Use Gemini only for uncertain cases
- Limit image count sent to Gemini
- Implement rate limiting
- Monitor usage in logs

### Risk 6: Offline Mode Too Limited
**Impact:** System useless without internet
**Mitigation:**
- Ensure local model is good enough (target 75%+)
- Clear UI indication of "Local Only" mode
- Queue operations for later
- Optional server upload only

---

## Success Criteria

The Edge AI upgrade is successful when:

- [ ] Local model achieves > 75% accuracy on test set
- [ ] Quantized model size < 3 MB
- [ ] Single image inference < 2 seconds
- [ ] 5-image inspection < 15 seconds (local only)
- [ ] Memory usage < 6 MB PSRAM peak
- [ ] TFT display shows all required screens
- [ ] Button triggers inspection reliably
- [ ] Offline mode works without errors
- [ ] Gemini integration validates uncertain predictions
- [ ] Prediction aggregation produces sensible results
- [ ] System runs for 24+ hours without memory leaks
- [ ] Documentation updated to reflect Edge AI architecture

---

## References

- TensorFlow Lite for Microcontrollers: https://www.tensorflow.org/lite/microcontrollers
- ESP32-S3 TinyML Guide: https://github.com/espressif/esp-tflite-micro
- MobileNetV3 Paper: https://arxiv.org/abs/1905.02244
- PlantVillage Dataset: https://github.com/spMohanty/PlantVillage-Dataset
- Gemini Vision API: https://ai.google.dev/docs/vision
- ILI9341 TFT Library: https://github.com/adafruit/Adafruit_ILI9341

---

**End of Edge AI Architecture Document**
