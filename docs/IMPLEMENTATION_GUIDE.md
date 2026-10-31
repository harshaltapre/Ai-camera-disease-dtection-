# Implementation Guide

This guide provides complete instructions for building, training, deploying, and using the Plant Disease Identification System.

## System Overview

The Plant Disease Identification System is an Edge AI device that performs local cotton leaf disease classification on an ESP32-S3-CAM without requiring internet connectivity.

**Key Features:**
- Local inference using MobileNetV3-Small
- Offline operation (no server required)
- 5-image capture for accurate diagnosis
- Prediction aggregation across multiple images
- SD card model deployment
- Optional cloud sync via Wi-Fi

**Hardware:**
- Keyestudio MB0184 ESP32-S3-CAM
- ESP32-S3-WROOM-1-N16R8 (16MB Flash, 8MB PSRAM)
- OV3660 Camera (800x600 JPEG)
- microSD card (32MB minimum, 4GB recommended)

## Prerequisites

### Hardware
- Keyestudio MB0184 ESP32-S3-CAM board
- microSD card (FAT32 formatted)
- USB data cable (not charge-only)
- PC with Arduino IDE installed

### Software
- Arduino IDE 2.x
- Python 3.8+
- pip package manager

## Implementation Workflow

```
┌─────────────────┐
│ 1. Setup Arduino │
│    IDE           │
└────────┬────────┘
         │
         ↓
┌─────────────────┐
│ 2. Train Model   │
│    (Python)      │
└────────┬────────┘
         │
         ↓
┌─────────────────┐
│ 3. Export Model  │
│    to TFLite     │
└────────┬────────┘
         │
         ↓
┌─────────────────┐
│ 4. Prepare SD    │
│    Card          │
└────────┬────────┘
         │
         ↓
┌─────────────────┐
│ 5. Flash Firmware│
│    to ESP32      │
└────────┬────────┘
         │
         ↓
┌─────────────────┐
│ 6. Test System   │
└─────────────────┘
```

## Step 1: Arduino IDE Setup

Follow the detailed instructions in `ARDUINO_IDE_SETUP.md`:

1. Install Arduino IDE 2.x
2. Add ESP32 board package
3. Configure board settings (OPI PSRAM critical)
4. Install required libraries
5. Open firmware: `firmware/esp32/camera_capture/camera_capture.ino`
6. Configure Wi-Fi in `config.h`
7. Verify compilation

**Verification:** Firmware compiles without errors.

## Step 2: Model Training

Follow the detailed instructions in `MODEL_TRAINING.md`:

1. Install Python dependencies:
   ```bash
   cd model_training
   pip install -r requirements.txt
   ```

2. Download dataset:
   ```bash
   python scripts/download_cotton.py
   ```

3. Process dataset:
   ```bash
   python scripts/process_cotton_v2.py
   ```

4. Verify dataset:
   ```bash
   python scripts/verify_dataset.py
   ```

5. Train model:
   ```bash
   python scripts/train_mobilenet.py
   ```

6. Evaluate model:
   ```bash
   python scripts/evaluate_model.py
   ```

**Verification:** Test accuracy >75%, evaluation metrics saved.

## Step 3: Model Export

Export the trained model to TFLite format:

```bash
python scripts/export_model.py
```

This generates:
- `model_training/exports/cotton_disease.tflite`
- `model_training/exports/labels.txt`
- `model_training/exports/model_config.json`

**Note:** If TFLite export fails (missing TensorFlow), export to ONNX instead and convert later.

**Verification:** TFLite file exists, size ~2-3 MB.

## Step 4: SD Card Preparation

Follow the detailed instructions in `SD_CARD_SETUP.md`:

1. Copy exported files to deployment folder:
   ```bash
   cp model_training/exports/* model_deployment/SD_CARD_FILES/plant_ai/model/
   ```

2. Format SD card as FAT32

3. Copy `plant_ai/` folder to SD card root

4. Verify structure:
   ```
   /plant_ai/model/cotton_disease.tflite
   /plant_ai/model/labels.txt
   /plant_ai/model/model_config.json
   ```

5. Eject SD card

**Verification:** SD card contains plant_ai/model/ with 3 files.

## Step 5: Flash Firmware

1. Insert SD card into ESP32-S3
2. Connect ESP32-S3 to PC via USB
3. In Arduino IDE, select correct COM port
4. Hold BOOT button, press RESET, release BOOT
5. Click Upload
6. Wait for upload to complete
7. Press RESET to start firmware

**Verification:** Firmware uploads successfully, device boots.

## Step 6: System Testing

### Test Camera and SD

Open Serial Monitor (115200 baud) and observe:

```
========================================
  PLANT DISEASE IDENTIFICATION SYSTEM
========================================
--- Initializing Camera ---
[Camera] Camera initialized successfully
--- Initializing SD Card ---
[SD] SD card mounted successfully
--- System Ready ---
Running automatic camera + SD test...
```

The firmware will automatically capture 5 test images and save them to SD card.

**Verification:** Images saved, Serial Monitor shows success.

### Test Model Loading

If TFLM inference is implemented (Stage 3), check for:

```
[MODEL] Loading model from /plant_ai/model/cotton_disease.tflite
[MODEL] Model loaded successfully
[MODEL] Tensor arena: XXXXX bytes
[MODEL] Ready for inference
```

**Verification:** Model loads without errors.

### Test Inference

Once inference is implemented:

1. Point camera at a cotton leaf
2. Trigger capture (button or Serial command)
3. Wait for 5-image capture
4. Observe prediction in Serial Monitor

**Expected output:**
```
[INFERENCE] Image 1: Fusarium_Wilt (0.85)
[INFERENCE] Image 2: Fusarium_Wilt (0.87)
[INFERENCE] Image 3: Fusarium_Wilt (0.82)
[INFERENCE] Image 4: Fusarium_Wilt (0.89)
[INFERENCE] Image 5: Fusarium_Wilt (0.84)
[AGGREGATION] Final: Fusarium_Wilt (0.85)
```

**Verification:** Predictions are reasonable, confidence >70%.

## Current Implementation Status

### Completed (Stage 1-2)
- ✅ Repository cleanup and restructuring
- ✅ Model training pipeline
- ✅ Arduino IDE setup documentation
- ✅ Camera capture and SD storage (working firmware)
- ✅ Wi-Fi connectivity (optional)

### Pending (Stage 3)
- ⏳ TFLM inference module implementation
- ⏳ Image preprocessing in firmware
- ⏳ Prediction aggregation logic
- ⏳ Serial Monitor diagnostics for AI pipeline

### Pending (Stage 4)
- ⏳ Complete model training and export to TFLite
- ⏳ Generate SD-card deployment package

### Pending (Stage 5)
- ⏳ Final documentation updates
- ⏳ Main README.md update

## Troubleshooting

### Firmware Does Not Compile
- Verify ESP32 board package is installed
- Check board settings (PSRAM: OPI)
- Ensure all required libraries are installed
- See `ARDUINO_IDE_SETUP.md` for details

### Model Training Fails
- Verify Python dependencies are installed
- Check dataset was downloaded and processed
- Ensure sufficient RAM and disk space
- See `MODEL_TRAINING.md` for details

### Model Export Fails
- Install TensorFlow and onnx-tf for TFLite export
- Alternatively, export to ONNX and convert later
- See `MODEL_TRAINING.md` for details

### SD Card Not Detected
- Verify SD card is formatted as FAT32
- Check SD card pins in config.h
- Try a different SD card
- See `SD_CARD_SETUP.md` for details

### Model Loading Fails
- Verify SD card folder structure
- Check model file is TFLite format
- Review Serial Monitor for specific errors
- Ensure TFLM library is installed

### Inference Not Working
- Verify model loaded successfully
- Check image preprocessing matches training
- Review camera output quality
- Test with known-good images

## Directory Structure

```
Plant_Disease_Identifier/
├── firmware/
│   └── esp32/
│       └── camera_capture/          # Arduino firmware
│           ├── camera_capture.ino
│           ├── config.h
│           ├── camera_manager.h/cpp
│           ├── sd_manager.h/cpp
│           └── [other modules]
│
├── model_training/                  # Training pipeline
│   ├── scripts/
│   │   ├── train_mobilenet.py
│   │   ├── evaluate_model.py
│   │   ├── verify_dataset.py
│   │   └── export_model.py
│   ├── requirements.txt
│   └── README.md
│
├── model_deployment/                # SD card files
│   ├── SD_CARD_FILES/
│   │   └── plant_ai/
│   │       └── model/
│   │           ├── cotton_disease.tflite
│   │           ├── labels.txt
│   │           └── model_config.json
│   └── README.md
│
├── datasets/                        # Training data
│   ├── processed/                   # Git ignore images
│   └── metadata/                    # Git commit metadata
│
├── docs/                            # Documentation
│   ├── IMPLEMENTATION_GUIDE.md      # This file
│   ├── ARDUINO_IDE_SETUP.md
│   ├── MODEL_TRAINING.md
│   ├── SD_CARD_SETUP.md
│   └── hardware_connections.md
│
└── README.md                        # Main project README
```

## Hardware Pin Assignments

**Camera (OV3660):**
- SIOD=4, SIOC=5, VSYNC=6, HREF=7, XCLK=15
- Y9=16, Y8=17, Y7=18, Y6=12, Y5=10, Y4=8, Y3=9, Y2=11
- PCLK=13, PWDN=-1, RESET=-1

**SD Card:**
- CLK=39, CMD=38, DATA0=40 (SD_MMC 1-bit mode)

See `docs/hardware_connections.md` for full details.

## Performance Targets

| Metric | Target |
|--------|--------|
| Model Size | < 3 MB (quantized) |
| Inference Time | < 2s per image |
| 5-Image Total | < 15s (local only) |
| Memory Usage | < 6 MB PSRAM peak |
| Accuracy | > 75% on test set |
| Offline Capability | Full local inference |

## Next Steps

### Immediate (Stage 3)
1. Implement TFLM inference module in firmware
2. Implement image preprocessing
3. Implement prediction aggregation
4. Test with actual trained model

### After Stage 3
1. Complete model training and export
2. Generate SD-card deployment package
3. Update main README.md
4. Perform end-to-end testing

## References

- Arduino IDE Setup: `docs/ARDUINO_IDE_SETUP.md`
- Model Training: `docs/MODEL_TRAINING.md`
- SD Card Setup: `docs/SD_CARD_SETUP.md`
- Hardware Connections: `docs/hardware_connections.md`
- TensorFlow Lite Micro: https://www.tensorflow.org/lite/microcontrollers
- ESP32 Arduino Documentation: https://docs.espressif.com/projects/arduino-esp32/

## Support

For issues or questions:
1. Check the relevant documentation guide
2. Review Serial Monitor output for error messages
3. Verify all setup steps were completed correctly
4. Check troubleshooting sections in documentation guides

## License

This project uses the Project-AgML Cotton Leaf Disease Classification dataset (CC-BY-NC-4.0).
