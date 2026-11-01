# Plant Disease Identification System

**Edge AI - Local Inference on ESP32-S3-CAM**

A standalone plant disease identification device that performs local cotton leaf disease classification using TensorFlow Lite for Microcontrollers, without requiring internet connectivity or cloud servers.

---

## Overview

This system uses an ESP32-S3-CAM with an OV3660 camera to capture images of cotton leaves and classify them into 5 disease categories using a MobileNetV3-Small model running locally on the device.

**Key Features:**
- **Local Inference:** Disease classification on-device using quantized MobileNetV3-Small
- **Offline Capability:** Works without internet connection
- **Five-Image Analysis:** Captures multiple views for accurate diagnosis
- **Prediction Aggregation:** Combines results from multiple images
- **SD Card Deployment:** Model loaded from microSD card
- **Optional Cloud Sync:** Wi-Fi connectivity for optional server sync

---

## Hardware

| Component | Model | Status |
|-----------|-------|--------|
| Microcontroller | ESP32-S3-WROOM-1-N16R8 (16MB Flash, 8MB PSRAM) | ✅ Verified |
| Camera | OV3660 (800x600 JPEG) | ✅ Working |
| SD Card | Onboard microSD slot (3.8 GB usable) | ✅ Working |
| Board | Keyestudio MB0184 ESP32-S3-CAM | ✅ Verified |

### Pin Assignments

**Camera (OV3660):**
- SIOD=4, SIOC=5, VSYNC=6, HREF=7, XCLK=15
- Y9=16, Y8=17, Y7=18, Y6=12, Y5=10, Y4=8, Y3=9, Y2=11
- PCLK=13, PWDN=-1, RESET=-1

**SD Card:**
- CLK=39, CMD=38, DATA0=40 (SD_MMC 1-bit mode)

See `docs/hardware_connections.md` for full details.

---

## Project Structure

```
Plant_Disease_Identifier/
├── firmware/                     # ESP32 firmware
│   └── esp32/
│       └── camera_capture/       # Arduino IDE project
│           ├── camera_capture.ino
│           ├── config.h
│           ├── camera_manager.h/cpp
│           ├── sd_manager.h/cpp
│           └── [other modules]
│
├── model_training/               # Model training pipeline
│   ├── scripts/
│   │   ├── train_mobilenet.py
│   │   ├── evaluate_model.py
│   │   ├── verify_dataset.py
│   │   └── export_model.py
│   ├── requirements.txt
│   └── README.md
│
├── model_deployment/             # SD card deployment files
│   ├── SD_CARD_FILES/
│   │   └── plant_ai/
│   │       └── model/
│   │           ├── cotton_disease.tflite
│   │           ├── labels.txt
│   │           └── model_config.json
│   └── README.md
│
├── datasets/                     # Training datasets
│   ├── processed/                # Organized train/val/test
│   └── metadata/                 # Dataset metadata
│
├── docs/                         # Documentation
│   ├── IMPLEMENTATION_GUIDE.md   # Complete build/use guide
│   ├── ARDUINO_IDE_SETUP.md      # Arduino setup
│   ├── MODEL_TRAINING.md         # Training pipeline
│   ├── SD_CARD_SETUP.md          # SD card preparation
│   └── hardware_connections.md   # Hardware specs
│
└── README.md                     # This file
```

---

## Quick Start

### For Arduino IDE Firmware Development

1. **Install Arduino IDE 2.x**
2. **Install ESP32 Board Package**
   - File > Preferences
   - Add: `https://raw.githubusercontent.com/espressif/arduino-esp32/gh-pages/package_esp32_index.json`
   - Tools > Board Manager > Install "esp32 by Espressif Systems"
3. **Configure Board**
   - Board: ESP32S3 Dev Module
   - PSRAM: OPI PSRAM (critical)
   - Partition Scheme: Huge APP (3MB No OTA/1MB SPIFFS)
4. **Open Firmware**
   - Open `firmware/esp32/camera_capture/camera_capture.ino`
5. **Configure Wi-Fi**
   - Edit `firmware/esp32/camera_capture/config.h`
   - Set your Wi-Fi credentials
6. **Compile and Upload**
   - Select correct COM port
   - Click Upload (hold BOOT button, press RESET)
7. **Monitor Serial Output**
   - Serial Monitor at 115200 baud

See `docs/ARDUINO_IDE_SETUP.md` for detailed instructions.

### For Model Training

```bash
# Install dependencies
cd model_training
pip install -r requirements.txt

# Download dataset
python scripts/download_cotton.py

# Process dataset
python scripts/process_cotton_v2.py

# Verify dataset
python scripts/verify_dataset.py

# Train model
python scripts/train_mobilenet.py

# Evaluate model
python scripts/evaluate_model.py

# Export model
python scripts/export_model.py
```

See `docs/MODEL_TRAINING.md` for detailed instructions.

### For SD Card Deployment

```bash
# Copy exported model to deployment folder
cp model_training/exports/* model_deployment/SD_CARD_FILES/plant_ai/model/

# Format SD card as FAT32
# Copy plant_ai/ folder to SD card root
```

See `docs/SD_CARD_SETUP.md` for detailed instructions.

---

## Dataset

### Primary Dataset: Cotton

**Source:** Project-AgML Cotton Leaf Disease Classification (CC-BY-NC-4.0)

**Classes (5 total):**
1. Alternaria_Leaf
2. Bacterial_Blight
3. Fusarium_Wilt
4. Healthy_Leaf
5. Verticillium_Wilt

**Splits:**
- Train: 959 images (70%)
- Validation: 207 images (15%)
- Test: 207 images (15%)
- Total: 1,373 images

**Status:**
- ✅ Training pipeline implemented
- ✅ Dataset scripts ready
- ⏳ Training pending (Stage 4)

---

## Model

**Architecture:** MobileNetV3-Small (pretrained on ImageNet)
**Input:** 224x224 RGB images
**Output:** 5 disease class probabilities
**Quantization:** INT8 (for ESP32-S3 deployment)
**Size:** ~2-3 MB (quantized)

**Training Configuration:**
- Epochs: 50 (with early stopping)
- Batch Size: 32
- Learning Rate: 0.001 (Adam)
- Data Augmentation: Random flip, rotation, color jitter
- Class Weighting: Enabled for imbalance

**Target Accuracy:** >75% on test set

---

## Implementation Status

### Completed (Stage 1-4)
- ✅ Repository cleanup and restructuring
- ✅ Model training pipeline
- ✅ Arduino IDE setup documentation
- ✅ Camera capture and SD storage (working firmware)
- ✅ Wi-Fi connectivity (optional cloud sync)
- ✅ Essential documentation (4 guides)
- ✅ MobileNetV3-Small model training (93.72% test accuracy)
- ✅ ONNX export and TFLite conversion
- ✅ INT8 quantization (1.63 MB model)
- ✅ Tensor verification (int8 input/output)
- ✅ TFLM compatibility assessment
- ✅ Memory estimation (fits in 8 MB PSRAM)
- ✅ Stage 6 firmware integration plan
- ✅ Minimal inference test sketch

### In Progress (Stage 5)
- ⏳ Independent INT8 operator extraction (requires TF 2.20 or flatc)
- ⏳ Accuracy comparison with original PyTorch model (Colab script ready)
- ⏳ Minimal inference test on hardware (next step)

### Pending (Stage 6)
- ⏳ TFLM inference module implementation
- ⏳ Image preprocessing in firmware
- ⏳ Prediction aggregation logic
- ⏳ Full integration into camera_capture.ino
- ⏳ Hardware validation on MB0184

**Note:** The system currently has working camera capture and SD storage. The INT8 model has been converted and verified. The next step is to run the minimal inference test on hardware to verify TFLM runtime support before full integration.

---

## Documentation

- **Implementation Guide:** `docs/IMPLEMENTATION_GUIDE.md` - Complete build and use instructions
- **Arduino IDE Setup:** `docs/ARDUINO_IDE_SETUP.md` - Arduino configuration
- **Model Training:** `docs/MODEL_TRAINING.md` - Training pipeline
- **SD Card Setup:** `docs/SD_CARD_SETUP.md` - SD card preparation
- **Hardware Connections:** `docs/hardware_connections.md` - Pin assignments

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

## Development Workflow

1. **Setup Arduino IDE** - Configure ESP32-S3 board
2. **Train Model** - Train MobileNetV3-Small on cotton dataset
3. **Export Model** - Convert to TFLite format
4. **Prepare SD Card** - Copy model files to SD card
5. **Flash Firmware** - Upload firmware to ESP32-S3
6. **Test System** - Verify camera, SD, and inference

See `docs/IMPLEMENTATION_GUIDE.md` for complete workflow.

---

## Troubleshooting

### Firmware Issues
- **Compilation fails:** Check ESP32 board package installation and board settings
- **Upload fails:** Hold BOOT button, press RESET, then upload
- **Camera fails:** Verify PSRAM is set to OPI, check camera pins
- **SD card fails:** Verify FAT32 format, check SD card pins

### Training Issues
- **Dataset download fails:** Check internet connection, HuggingFace access
- **Training fails:** Verify Python dependencies, check RAM availability
- **Poor accuracy:** Verify dataset quality, try more epochs or different augmentation

### Deployment Issues
- **Model not found:** Verify SD card folder structure
- **Model incompatible:** Check TFLite format and quantization
- **Inference fails:** Verify TFLM library installation, check operator support

See individual documentation guides for detailed troubleshooting.

---

## License

This project uses the Project-AgML Cotton Leaf Disease Classification dataset (CC-BY-NC-4.0).

---

## References

- TensorFlow Lite for Microcontrollers: https://www.tensorflow.org/lite/microcontrollers
- ESP32-S3 Arduino Documentation: https://docs.espressif.com/projects/arduino-esp32/
- Project-AgML Cotton Dataset: https://huggingface.co/datasets/Project-AgML/cotton_leaf_disease_classification
- MobileNetV3 Paper: https://arxiv.org/abs/1905.02244

---

## Status

**Last Updated:** October 31, 2026
**Current Phase:** Stage 5-6 - Model Verification and Firmware Integration Planning
**Next Milestone:** Minimal Inference Test on Hardware

**IMPORTANT:** The INT8 model has been converted and verified. The next step is to run the minimal inference test (`test_inference.ino`) on the actual MB0184 hardware to verify TFLM runtime support, measure actual memory usage, and validate inference performance before full integration into the camera firmware.
