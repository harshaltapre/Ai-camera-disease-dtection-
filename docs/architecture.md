# Plant Disease Identification System - Edge AI Architecture

**Version:** Local Edge AI
**Hardware:** Keyestudio MB0184 ESP32-S3-CAM with OV3660
**Target:** Cotton Leaf Disease Classification

---

## System Overview

This is a local Edge AI device for plant disease identification. Unlike the original server-based architecture, this version performs disease classification directly on the ESP32-S3 using TensorFlow Lite for Microcontrollers, with optional Gemini Vision API validation for uncertain predictions.

**Key Difference from Server-Based Architecture:**
- **Original:** Capture → Upload → Server AI → Response
- **Edge AI:** Capture → Local TinyML → (if uncertain) → Gemini → Display

**Benefits:**
- **Offline Capability:** Works without internet connection
- **Low Latency:** No network round-trip for primary inference
- **Privacy:** Images stay on device (Gemini only for uncertain cases)
- **Cost:** No server infrastructure required
- **Reliability:** Reduced dependency on external services

---

## Hardware Architecture

### ESP32-S3-CAM Device

**Module:** ESP32-S3-WROOM-1-N16R8
- Flash: 16 MB (model storage: ~2-3 MB)
- PSRAM: 8 MB OPI (inference buffer: ~1.5-2 MB)
- Camera: OV3660 (800x600 JPEG)
- Storage: Onboard microSD card slot (3.8 GB usable)
- Input: Physical push button (GPIO TBD)
- Display: TFT (to be selected)

### Pin Assignments

**Camera (OV3660) - Verified:**

| Signal | GPIO |
|--------|------|
| SIOD   | 4    |
| SIOC   | 5    |
| VSYNC  | 6    |
| HREF   | 7    |
| XCLK   | 15   |
| Y9     | 16   |
| Y8     | 17   |
| Y7     | 18   |
| Y6     | 12   |
| Y5     | 10   |
| Y4     | 8    |
| Y3     | 9    |
| Y2     | 11   |
| PCLK   | 13   |
| PWDN   | -1   |
| RESET  | -1   |

**SD Card - Verified:**

| SD Signal | GPIO | Interface |
|-----------|------|-----------|
| CMD       | 38   | SD_MMC    |
| CLK       | 39   | SD_MMC    |
| DATA0     | 40   | SD_MMC 1-bit |

**Button - TBD:**
- GPIO TBD (user to verify available pins)
- Do NOT use onboard RESET or BOOT buttons

**TFT Display - TBD:**
- Model to be selected (ILI9341 recommended)
- Pins to be assigned

---

## Software Architecture

### ESP32 Firmware Layers

```
┌─────────────────────────────────────────┐
│   Application Layer                      │
│   - Inspection workflow                  │
│   - 5-image capture                      │
│   - Button handling                      │
├─────────────────────────────────────────┤
│   AI Inference Layer                     │
│   - TensorFlow Lite Micro                │
│   - Model loading from SD                │
│   - Image preprocessing                  │
│   - Prediction aggregation                │
├─────────────────────────────────────────┤
│   Gemini Integration Layer (Optional)    │
│   - HTTP client                          │
│   - API key management                   │
│   - Response parsing                     │
├─────────────────────────────────────────┤
│   Display Layer                          │
│   - TFT display driver                   │
│   - Serial monitor fallback               │
├─────────────────────────────────────────┤
│   Hardware Drivers                       │
│   - Camera driver                        │
│   - SD card driver                       │
│   - Wi-Fi driver                         │
│   - Button driver                        │
├─────────────────────────────────────────┤
│   ESP32 Arduino Core                     │
└─────────────────────────────────────────┘
```

### Key Firmware Modules

**Implemented (Phase 2D):**
1. Camera Driver (esp_camera.h) - OV3660 capture
2. SD Card Driver (SD_MMC) - Image and model storage
3. Wi-Fi Driver (WiFi.h) - Network connectivity
4. HTTP Client (WiFiClient + HTTPClient) - Server upload (archived)
5. Serial Display - Debug output
6. Display Interface - Abstraction for TFT

**To Implement (Edge AI):**
1. TensorFlow Lite for Microcontrollers - Local inference
2. Inference Engine - Model loading and execution
3. Prediction Aggregator - 5-image voting logic
4. Gemini Client - Optional cloud validation
5. TFT Display Driver - Result visualization
6. Button Handler - User interaction
7. Offline Mode Manager - Graceful degradation

---

## AI Model Architecture

### Local Model: MobileNetV3-Small (Quantized)

**Why MobileNetV3-Small:**
- Designed for mobile/edge devices
- Lightweight (~2.5M parameters before quantization)
- Good accuracy vs size tradeoff
- Optimized for 224x224 input
- Efficient inference on ESP32-S3

**Quantization Strategy:**
- Full integer quantization (int8)
- Post-training quantization (PTQ)
- Model size: ~2-3 MB
- Accuracy loss: < 5% vs float32
- Inference time: 500ms-2s per image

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

### Cloud Model: Gemini Vision API (Optional)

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

## Data Flow

### Inspection Workflow (Edge AI)

```
User Action
    ↓
ESP32: Button Press
    ↓
ESP32: Capture 5 Images Sequentially
    ↓
ESP32: Save to SD Card
    ↓
ESP32: Load Model from SD Card
    ↓
ESP32: Run Local Inference (5 images)
    ↓
ESP32: Aggregate Predictions (voting)
    ↓
Decision Point:
    ├─ Confidence >= 70% → Display Result
    └─ Confidence < 70% → Check Wi-Fi
        ├─ Online → Query Gemini API
        │              ↓
        │          Compare Results
        │              ↓
        │          Display Result
        └─ Offline → Display "Local Only" Warning
                      ↓
                  Display Result
```

### Data Storage Structure (SD Card)

```
/sdcard/
├── model/
│   └── mobilenet_v3_small_quantized.tflite
├── labels/
│   └── labels.txt
├── config/
│   └── model_config.json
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
└── history/
    └── predictions.csv
```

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
Image 1: bacterial_blight (0.92)
Image 2: bacterial_blight (0.88)
Image 3: fusarium_wilt (0.65)
Image 4: bacterial_blight (0.90)
Image 5: bacterial_blight (0.85)

Votes:
- bacterial_blight: 4 votes, avg confidence 0.89
- fusarium_wilt: 1 vote, confidence 0.65

Consensus: bacterial_blight (80% of votes)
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

**Recommended:** Keep model loaded in PSRAM
- Load during setup
- Keep resident at all times
- Pros: Instant inference
- Cons: Higher constant memory usage (acceptable with 8 MB PSRAM)

---

## Performance Targets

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

**Cotton Dataset (Primary):**
- Expected accuracy: 75-85% (local inference)
- Classes: 5 (Bacterial Blight, Fusarium Wilt, Alternaria Leaf Spot, Verticillium Wilt, Healthy)
- Images: ~6,336 (raw + augmented)

**PlantVillage Dataset (Backup):**
- Expected accuracy: 80-90% (if used)
- Not recommended for initial deployment (multi-crop complexity)

### Quantization Impact

**Float32 Model:**
- Baseline accuracy: 80-90%

**Int8 Quantized Model:**
- Expected accuracy: 75-85%
- Accuracy loss: 3-5%
- Trade-off: 8x smaller model, 2-3x faster inference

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

## Design Principles

1. **Offline-First:** Core functionality works without internet
2. **Privacy-Preserving:** Images stay local unless user opts in
3. **Incremental Development:** System built in phases, each tested
4. **Error Resilience:** Graceful handling of model failures, network issues
5. **Configurability:** All critical parameters configurable
6. **Evidence Preservation:** All predictions and images stored for auditability
7. **Uncertainty Handling:** System explicitly reports uncertainty
8. **Hardware Preservation:** Don't break working camera/SD/upload mechanisms

---

## Technology Stack

### Firmware
- Framework: Arduino ESP32 Core
- Language: C++
- Camera Driver: esp_camera.h
- SD Card: SD_MMC
- Network: WiFi.h
- ML Runtime: TensorFlow Lite for Microcontrollers
- Display: TFT library (to be selected)

### Model Training
- Framework: PyTorch
- Dataset: Cotton leaf disease (Project-AgML)
- Conversion: ONNX → TensorFlow → TFLite
- Quantization: TensorFlow Lite Converter

### Development Environment
- Platform: Windows
- IDE: Arduino IDE (firmware), VS Code (scripts)
- Python: 3.9+
- Arduino ESP32 Core: Latest stable

---

## Known Limitations

1. **Model Accuracy:** ~75-85% accuracy (acceptable for field use)
2. **Inference Speed:** 500ms-2s per image (slower than server GPU)
3. **TFT Not Purchased:** Display implementation pending hardware selection
4. **Button GPIO TBD:** Requires board verification
5. **Dataset Limited:** Cotton only initially (multi-crop future)
6. **Gemini Latency:** 5-30s if triggered (acceptable for uncertain cases)
7. **Battery Life:** Not addressed in initial design

---

## Next Phases

1. **Phase 1:** Fix existing firmware (SD card, button integration) ✅
2. **Phase 2:** Project restructuring (archive server, rewrite docs) 🔄
3. **Phase 3:** Cotton dataset preparation
4. **Phase 4:** Machine learning (train, convert, quantize)
5. **Phase 5:** ESP32 local inference
6. **Phase 6:** Prediction aggregation
7. **Phase 7:** Gemini integration
8. **Phase 8:** TFT display
9. **Phase 9:** Button integration
10. **Phase 10:** Offline mode
11. **Phase 11:** Testing and validation

---

## References

- TensorFlow Lite for Microcontrollers: https://www.tensorflow.org/lite/microcontrollers
- ESP32-S3 TinyML Guide: https://github.com/espressif/esp-tflite-micro
- MobileNetV3 Paper: https://arxiv.org/abs/1905.02244
- Project-AgML Cotton: https://huggingface.co/datasets/Project-AgML/cotton_leaf_disease_classification
- Gemini Vision API: https://ai.google.dev/docs/vision

---

**Last Updated:** October 31, 2026
**Status:** Edge AI Architecture Defined
