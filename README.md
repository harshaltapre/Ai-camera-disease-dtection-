# Plant Disease Identification System - Local Edge AI

**Version:** Edge AI (Local Inference)
**Hardware:** Keyestudio MB0184 ESP32-S3-CAM with OV3660
**Target:** Cotton Leaf Disease Classification

---

## Overview

This is a local Edge AI device for plant disease identification. Unlike the original server-based architecture, this version performs disease classification directly on the ESP32-S3 using TensorFlow Lite for Microcontrollers, with optional Gemini Vision API validation for uncertain predictions.

**Key Features:**
- **Local Inference:** Disease classification on-device using quantized MobileNetV3-Small
- **Offline Capability:** Works without internet connection
- **Five-Image Analysis:** Captures multiple views for accurate diagnosis
- **Prediction Aggregation:** Combines results from multiple images
- **Gemini Validation:** Optional cloud AI for uncertain cases
- **TFT Display:** On-device result visualization
- **SD Card Storage:** Image and model storage

---

## Architecture

### System Components

```
┌─────────────────────────────────────────────────────────────┐
│                     ESP32-S3 Device                          │
├─────────────────────────────────────────────────────────────┤
│  OV3660 Camera → 5-Image Capture → SD Card Storage         │
│                      ↓                                      │
│              Local TinyML (MobileNetV3-Small)                │
│                      ↓                                      │
│          5-Image Prediction Aggregation                      │
│                      ↓                                      │
│         ┌────────────┴────────────┐                         │
│         ↓                         ↓                         │
│  High Confidence           Low Confidence                 │
│         ↓                         ↓                         │
│   Display Result          Gemini API (if online)            │
│                              ↓                              │
│                      Compare Results                        │
│                              ↓                              │
│                      Display Result                         │
└─────────────────────────────────────────────────────────────┘
```

### Data Flow

1. **Capture:** Button press triggers 5-image capture
2. **Storage:** Images saved to SD card
3. **Inference:** Local model classifies each image
4. **Aggregation:** 5 predictions combined with voting
5. **Decision:**
   - High confidence (>70%): Display result
   - Low confidence: Query Gemini API (if online)
6. **Display:** Final result shown on TFT

---

## Hardware

### Components

| Component | Model | Status |
|-----------|-------|--------|
| Microcontroller | ESP32-S3-WROOM-1-N16R8 (16MB Flash, 8MB PSRAM) | ✅ Verified |
| Camera | OV3660 (800x600 JPEG) | ✅ Working |
| SD Card | Onboard microSD slot (3.8 GB usable) | ✅ Working |
| Display | TFT (to be selected) | ❌ Pending |
| Button | GPIO TBD | ⚠️ Code exists, not integrated |

### Pin Assignments

**Camera (OV3660):**
- SIOD=4, SIOC=5, VSYNC=6, HREF=7, XCLK=15
- Y9=16, Y8=17, Y7=18, Y6=12, Y5=10, Y4=8, Y3=9, Y2=11
- PCLK=13, PWDN=-1, RESET=-1

**SD Card:**
- CLK=39, CMD=38, DATA0=40 (SD_MMC 1-bit mode)

**Button:**
- GPIO TBD (user to verify)

**TFT Display:**
- Pins TBD (to be selected)

---

## Software

### Firmware (ESP32)

**Status:** Phase 2D Complete (Camera + SD + Wi-Fi + Upload)

**Implemented:**
- ✅ OV3660 camera capture (800x600 JPEG)
- ✅ 5-image sequential capture
- ✅ SD card storage with folder structure
- ✅ Wi-Fi connectivity
- ✅ Server health checks
- ✅ Sequential 5-image upload with retry
- ✅ Image validation (format, size, duplicates)
- ✅ Serial display interface
- ⚠️ Button handler (code exists, not integrated)

**Pending (Edge AI):**
- ❌ TensorFlow Lite for Microcontrollers
- ❌ Local inference engine
- ❌ Prediction aggregation logic
- ❌ Gemini API integration
- ❌ TFT display implementation
- ❌ Button integration
- ❌ Offline mode

### Machine Learning Pipeline

**Current Status:**
- ✅ PyTorch MobileNetV3-Small model architecture
- ✅ Training pipeline code
- ✅ Dataset loading and augmentation
- ❌ NO trained model weights
- ❌ NO quantized TFLite model

**Target:**
- Dataset: Cotton leaf disease (5 classes)
- Model: MobileNetV3-Small (quantized int8)
- Format: TFLite for Microcontrollers
- Size: ~2-3 MB
- Accuracy target: >75%

---

## Dataset

### Primary Dataset: Cotton

**Source:** Project-AgML Cotton Leaf Disease Classification

**Classes (5 total):**
1. Bacterial Blight
2. Fusarium Wilt
3. Alternaria Leaf Spot
4. Verticillium Wilt
5. Healthy

**Status:**
- ✅ Downloaded (1,373 images)
- ✅ Processed into train/val/test splits
- ✅ Metadata generated

### Backup Dataset: PlantVillage

**Source:** PlantVillage Dataset

**Status:**
- ✅ Downloaded (~54K images, raw format)
- ❌ Not organized into train/val/test
- Used only if cotton model performance is inadequate

---

## Project Structure

```
Plant_Disease_Identifier -loacal/
├── firmware/esp32/camera_capture/     # ESP32 firmware
│   ├── camera_capture.ino             # Main firmware
│   ├── config.h                       # Configuration
│   ├── camera_manager.h/cpp           # Camera driver
│   ├── sd_manager.h/cpp               # SD card driver
│   ├── wifi_manager.h/cpp             # Wi-Fi driver
│   ├── api_client.h/cpp               # HTTP client
│   ├── serial_display.h/cpp           # Serial output
│   └── display_interface.h            # Display abstraction
├── datasets/                          # Training datasets
│   ├── raw/
│   │   ├── plantvillage/              # PlantVillage (downloaded)
│   │   └── cotton/                    # Cotton (downloaded)
│   ├── processed/                     # Organized train/val/test
│   └── metadata/                      # Dataset metadata
├── scripts/                           # Dataset scripts
│   ├── download_cotton.py
│   ├── process_cotton.py
│   └── verify_classification_datasets.py
├── docs/                              # Documentation
│   ├── EDGE_AI_ARCHITECTURE.md        # Edge AI architecture
│   ├── COMPLETE_CODEBASE_AUDIT.md     # Implementation audit
│   ├── hardware_connections.md        # Hardware specs
│   └── PHASE*.md                      # Development history
├── archive/                           # Archived components
│   ├── server_backup/                 # Original server code
│   └── docs/                          # Archived documentation
└── CHANGELOG.md                       # Project modifications
```

---

## Development Phases

### Phase 1: Fix Existing Firmware ✅
- [x] Verify SD card initialization (setPins bug already fixed)
- [x] Verify 5-image capture mechanism
- [ ] Integrate button handler
- [ ] Test complete capture workflow

### Phase 2: Project Restructuring ✅
- [x] Archive server components
- [x] Archive obsolete documentation
- [x] Rewrite main documentation
- [x] Update project status

### Phase 3: Cotton Dataset Preparation ✅
- [x] Download cotton dataset
- [x] Process parquet to images
- [x] Organize into train/val/test
- [x] Check for corrupted images
- [x] Verify class distribution

### Phase 4: Machine Learning
- [ ] Train MobileNetV3-Small on cotton
- [ ] Evaluate accuracy (>75% target)
- [ ] Convert to ONNX
- [ ] Convert to TFLite
- [ ] Quantize to int8
- [ ] Validate quantized model accuracy
- [ ] Benchmark TFLite vs ESP-DL

### Phase 5: ESP32 Local Inference
- [ ] Add TensorFlow Lite for Microcontrollers library
- [ ] Implement image preprocessing (resize, normalize)
- [ ] Implement model loading from SD card
- [ ] Implement inference function
- [ ] Implement postprocessing (softmax, top-k)
- [ ] Test with sample images

### Phase 6: Prediction Aggregation
- [ ] Implement 5-image voting logic
- [ ] Implement confidence calculation
- [ ] Implement uncertainty detection
- [ ] Test aggregation with multi-image scenarios

### Phase 7: Gemini Integration
- [ ] Implement Gemini HTTP client
- [ ] Implement API key management
- [ ] Implement retry logic
- [ ] Implement response parsing
- [ ] Test with real API calls

### Phase 8: TFT Display
- [ ] Select and purchase TFT display
- [ ] Install TFT library
- [ ] Implement display initialization
- [ ] Implement home screen
- [ ] Implement capture progress screen
- [ ] Implement result display screen
- [ ] Implement history browser

### Phase 9: Button Integration
- [ ] Verify GPIO availability
- [ ] Integrate button handler
- [ ] Implement start detection trigger
- [ ] Implement manual Gemini request
- [ ] Implement navigation

### Phase 10: Offline Mode
- [ ] Implement Wi-Fi detection
- [ ] Implement graceful degradation
- [ ] Implement queue system
- [ ] Test offline scenarios

### Phase 11: Testing and Validation
- [ ] End-to-end testing
- [ ] Accuracy testing on real cotton leaves
- [ ] Inference speed testing
- [ ] Memory usage testing
- [ ] Long-running stability test

---

## Quick Start

### For Firmware Development

1. **Open Arduino IDE**
2. **Install ESP32-S3 Board Support**
3. **Open firmware:** `firmware/esp32/camera_capture/camera_capture.ino`
4. **Configure Wi-Fi:** Edit `config.h` with your credentials
5. **Upload to ESP32**
6. **Monitor Serial Output:** 115200 baud

### For Dataset Preparation

```bash
# Download cotton dataset
python scripts/download_cotton.py

# Process parquet to images
python scripts/process_cotton.py

# Verify dataset
python scripts/verify_classification_datasets.py
```

### For Model Training

```bash
# Navigate to server folder (archived but kept for training code)
cd archive/server_backup/server/models/mobilenet

# Train model (after dataset is ready)
python trainer.py
```

---

## Configuration

### Firmware Configuration

Edit `firmware/esp32/camera_capture/config.h`:

```cpp
// Wi-Fi
#define WIFI_SSID "your_ssid"
#define WIFI_PASSWORD "your_password"

// Device
#define DEVICE_ID "ESP32-001"

// Gemini API (optional)
#define GEMINI_API_KEY "your_api_key_here"

// Display
#define USE_TFT_DISPLAY false  // Set to true when TFT is connected
```

### Model Configuration

Edit dataset and training parameters in training scripts.

---

## Performance Targets

| Metric | Target |
|--------|--------|
| Model Size | < 3 MB (quantized) |
| Inference Time | < 2s per image |
| 5-Image Total | < 15s (local only) |
| Memory Usage | < 6 MB PSRAM peak |
| Accuracy | > 75% on test set |
| Offline Capability | Full local inference |

---

## Documentation

- **System Architecture:** `docs/EDGE_AI_ARCHITECTURE.md`
- **Implementation Audit:** `docs/COMPLETE_CODEBASE_AUDIT.md`
- **Hardware Connections:** `docs/hardware_connections.md`
- **Development History:** `docs/PHASE*.md`
- **Changelog:** `CHANGELOG.md`

---

## Migration from Server-Based Architecture

The original server-based architecture has been archived in `archive/server_backup/`. This Edge AI version replaces server inference with local TinyML inference, enabling offline operation and reducing infrastructure costs.

**Key Changes:**
- ❌ Removed: Server dependency for all predictions
- ✅ Added: Local TensorFlow Lite inference
- ✅ Added: Offline capability
- ✅ Added: Optional Gemini validation
- ✅ Added: TFT display interface
- ✅ Added: Prediction aggregation

---

## License

This project uses the following datasets:
- PlantVillage: CC-BY-SA-3.0
- Project-AgML Cotton: CC-BY-NC-4.0

---

## References

- TensorFlow Lite for Microcontrollers: https://www.tensorflow.org/lite/microcontrollers
- ESP32-S3 TinyML Guide: https://github.com/espressif/esp-tflite-micro
- MobileNetV3 Paper: https://arxiv.org/abs/1905.02244
- Project-AgML Cotton: https://huggingface.co/datasets/Project-AgML/cotton_leaf_disease_classification
- PlantVillage: https://huggingface.co/datasets/mohanty/PlantVillage

---

**Status:** Phase 3 Complete - Cotton Dataset Ready
**Last Updated:** October 31, 2026
