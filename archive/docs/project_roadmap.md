# Project Roadmap - Plant Disease Identification System

## Overview

This roadmap details the step-by-step implementation of the Plant Disease Identification System, based on the reference Aislyn project with significant improvements. Each phase builds upon the previous one, with clear testing criteria before proceeding.

**Reference Project:** [Aislyn Real-Time Leaf Disease Detection](https://aislyn.in/engineering-projects/real-time-leaf-disease-detection-using-yolov5-and-esp32-cam-for-smart-agriculture-ai)

**Total Phases:** 9
**Estimated Timeline:** Variable (depends on dataset availability and model training)

## Phase 1: ESP32-S3-CAM Camera, SD Card and Button Implementation

**Status:** Pending
**Priority:** Critical
**Estimated Duration:** 2-3 days

### Objectives
- Implement OV3660 camera initialization and capture
- Implement onboard SD card read/write using verified pins
- Implement external button handling (manual and sequence capture)
- Add display abstraction (Serial Monitor mock)
- Test basic functionality without networking

### Hardware (Verified)
- **Board:** Keyestudio MB0184 ESP32-S3 CAM
- **Module:** ESP32-S3-WROOM-1-N16R8 (16 MB Flash, 8 MB OPI PSRAM)
- **Camera:** OV3660
- **SD Card:** Onboard microSD slot

### Verified Pin Assignments

**Camera (OV3660):**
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

**Onboard SD Card:**
| Signal | GPIO | Interface |
|--------|------|-----------|
| CMD    | 38   | SD_MMC    |
| CLK    | 39   | SD_MMC    |
| DATA0  | 40   | SD_MMC 1-bit |

**Button:** GPIO TBD (must select from available pins: 14, 19, 20, 21, 35-42)
- Do NOT use onboard RESET or BOOT buttons

### Deliverables
- [ ] firmware/esp32/camera_capture.ino
- [ ] firmware/esp32/config.h (camera and SD pins)
- [ ] firmware/esp32/display_interface.h (abstraction)
- [ ] firmware/esp32/serial_display.cpp (mock implementation)
- [ ] firmware/esp32/button_handler.cpp
- [ ] firmware/esp32/sd_manager.cpp
- [ ] firmware/esp32/README.md (compilation instructions)

### Tasks
1. **Camera Driver Implementation**
   - Configure OV3660 using verified pin mapping
   - Enable PSRAM for frame buffers
   - Implement JPEG capture with configurable quality
   - Add camera initialization error handling
   - Test camera initialization and single image capture

2. **SD Card Implementation**
   - Configure SD_MMC with verified pins (38, 39, 40)
   - Use 1-bit mode
   - Implement image save with unique filenames
   - Add SD card error handling
   - Do NOT automatically format card
   - Test read/write operations

3. **Button Handler**
   - Select GPIO from available pins (user confirmation required)
   - Implement short-press detection (manual capture)
   - Implement long-press detection (sequence mode)
   - Add debounce logic
   - Test button responsiveness

4. **Capture Logic**
   - Implement single image capture (manual mode)
   - Implement multi-image sequence (automatic mode)
   - Add capture count display
   - Add delay between sequence captures
   - Prompt user to reposition leaf between captures
   - Test both capture modes

5. **Display Abstraction**
   - Define DisplayInterface class
   - Implement SerialDisplay mock
   - Add screen states (startup, ready, capturing, etc.)
   - Print key information to Serial Monitor
   - Test display state transitions

6. **Error Handling**
   - Camera initialization failure
   - SD card failure
   - Memory allocation failure
   - PSRAM availability check
   - Frame buffer return after use
   - SD capacity check

### Testing Checklist
- [ ] Camera initializes successfully
- [ ] Single image capture works
- [ ] Image saved to SD card
- [ ] Image can be read from SD card
- [ ] Short-press triggers single capture
- [ ] Long-press triggers sequence capture
- [ ] Sequence captures correct number of images
- [ ] Serial Monitor displays correct information
- [ ] No memory leaks (monitor free heap)
- [ ] PSRAM usage is appropriate
- [ ] SD card formatting is FAT32
- [ ] Images not overwritten

### Completion Condition
Capture and save images reliably to SD card

---

## Phase 2: Wi-Fi + Laptop API Integration

**Status:** Pending
**Priority:** Critical
**Estimated Duration:** 2-3 days

### Objectives
- Implement Wi-Fi connectivity
- Integrate with FastAPI server (already built in Phase 3 of original plan)
- Upload images to server
- Receive analysis results
- Test complete upload-download workflow

### Deliverables
- [ ] firmware/esp32/wifi_manager.cpp
- [ ] firmware/esp32/http_client.cpp
- [ ] firmware/esp32/api_client.cpp
- [ ] Updated firmware with networking

### Tasks
1. **Wi-Fi Configuration**
   - Implement Wi-Fi connection
   - Add SSID and password configuration
   - Handle connection failures
   - Implement reconnection logic

2. **HTTP Client**
   - Implement HTTP POST for image upload
   - Implement HTTP GET for status and results
   - Add device token authentication
   - Handle network timeouts
   - Implement retry logic

3. **API Integration**
   - Integrate with existing FastAPI endpoints
   - POST /inspection/start
   - POST /inspection/{id}/image
   - POST /inspection/{id}/analyze
   - GET /inspection/{id}/status
   - GET /inspection/{id}/result

4. **Upload Workflow**
   - Upload all images from inspection
   - Track upload progress
   - Handle upload failures
   - Retry failed uploads

5. **Result Retrieval**
   - Poll status endpoint
   - Retrieve final result
   - Parse JSON response
   - Display result on Serial Monitor

### Testing Checklist
- [ ] Wi-Fi connects successfully
- [ ] Server reachable from ESP32
- [ ] Inspection creation works
- [ ] Image upload works
- [ ] Analysis trigger works
- [ ] Status polling works
- [ ] Result retrieval works
- [ ] Network failures handled gracefully

### Completion Condition
Upload images successfully to laptop API

---

## Phase 3: MobileNetV3 Classification

**Status:** Pending
**Priority:** High
**Estimated Duration:** 5-7 days

### Objectives
- Implement MobileNetV3-Small training pipeline
- Prepare multi-crop disease dataset
- Train classification model
- Implement inference service
- Integrate with FastAPI server

### Deliverables
- [ ] server/models/mobilenet/trainer.py
- [ ] server/models/mobilenet/inference.py
- [ ] server/models/mobilenet/dataset.py
- [ ] server/models/mobilenet/model.py
- [ ] datasets/classification/ (organized dataset)
- [ ] models/mobilenet_v3_small.pt (trained model)
- [ ] models/class_mapping.json (class names)

### Tasks
1. **Dataset Preparation**
   - Research and obtain multi-crop disease dataset
   - Organize dataset in train/validation/test folders
   - Implement plant/session-based splits if metadata available
   - Validate dataset structure

2. **Model Training**
   - Load MobileNetV3-Small from PyTorch
   - Modify final layer for custom classes
   - Implement training pipeline
   - Add data augmentation
   - Train and validate
   - Save best model

3. **Evaluation**
   - Run model on test set
   - Generate confusion matrix
   - Calculate per-class metrics
   - Document performance

4. **Inference Service**
   - Implement image preprocessing
   - Implement prediction function
   - Return class label and confidence
   - Test with sample images

5. **FastAPI Integration**
   - Add inference service to server
   - Call MobileNet in analysis pipeline
   - Store per-image predictions
   - Test with real images

### Completion Condition
Valid crop/disease classification

---

## Phase 4: YOLOv5 Detection

**Status:** Pending
**Priority:** High
**Estimated Duration:** 5-7 days

### Objectives
- Implement YOLOv5 training pipeline
- Prepare detection dataset with bounding boxes
- Train YOLO model for disease symptoms
- Implement inference service
- Integrate with FastAPI server

### Deliverables
- [ ] server/models/yolo/trainer.py
- [ ] server/models/yolo/inference.py
- [ ] server/models/yolo/data.yaml
- [ ] datasets/detection/ (YOLO format dataset)
- [ ] models/yolo_weights.pt (trained model)
- [ ] models/yolo_class_mapping.json

### Tasks
1. **Dataset Preparation**
   - Research and obtain detection dataset
   - Organize in YOLO format
   - Create data.yaml configuration
   - Validate annotation format

2. **YOLO Training**
   - Install Ultralytics YOLOv5
   - Configure model architecture
   - Run training
   - Monitor metrics
   - Save best weights

3. **Evaluation**
   - Calculate mAP
   - Calculate per-class metrics
   - Visualize detections
   - Document performance

4. **Inference Service**
   - Implement image loading
   - Run YOLO inference
   - Parse detections
   - Generate annotated images
   - Test with sample images

5. **FastAPI Integration**
   - Add YOLO service to server
   - Call YOLO in analysis pipeline
   - Store per-image detections
   - Test with real images

### Completion Condition
Valid symptom bounding boxes

---

## Phase 5: Gemini Vision API

**Status:** Pending
**Priority:** Medium
**Estimated Duration:** 2-3 days

### Objectives
- Integrate Google Gemini Vision API
- Implement image analysis prompt
- Handle API errors and timeouts
- Integrate with FastAPI server

### Deliverables
- [ ] server/models/gemini/client.py
- [ ] server/models/gemini/prompts.py
- [ ] server/models/gemini/README.md
- [ ] server/models/gemini/test_client.py

### Tasks
1. **Gemini SDK Setup**
   - Install Google GenAI Python SDK
   - Configure API key from environment
   - Test basic API connection

2. **Prompt Engineering**
   - Design prompt for leaf disease assessment
   - Request structured JSON output
   - Ask for uncertainty indication
   - Test and refine prompt

3. **API Client Implementation**
   - Implement function to send images
   - Parse JSON response
   - Handle timeout errors
   - Handle quota errors
   - Log API latency

4. **FastAPI Integration**
   - Add Gemini service to server
   - Call Gemini in analysis pipeline
   - Store inspection-level result
   - Handle service unavailability

### Completion Condition
Structured independent assessment

---

## Phase 6: Multi-Image Comparison Engine

**Status:** Pending
**Priority:** High
**Estimated Duration:** 3-4 days

### Objectives
- Implement comparison engine logic
- Aggregate predictions across images
- Compare model outputs
- Generate consensus status
- Provide evidence summary

### Deliverables
- [ ] server/engine/comparison.py
- [ ] server/engine/aggregator.py
- [ ] server/engine/consensus.py
- [ ] tests/test_comparison.py

### Tasks
1. **Prediction Aggregation**
   - Collect MobileNet predictions per image
   - Collect YOLO detections per image
   - Collect Gemini assessment
   - Group by crop and disease

2. **Model Comparison**
   - Compare predictions across images
   - Compare YOLO with classification
   - Compare Gemini with local models
   - Identify agreements/disagreements

3. **Consensus Logic**
   - Define AGREED status
   - Define PARTIAL_AGREEMENT status
   - Define DISAGREEMENT status
   - Define UNCERTAIN status
   - Define INCOMPLETE status

4. **Evidence Summary**
   - Generate human-readable summary
   - List supporting evidence
   - List conflicting evidence
   - Provide recommendation

5. **Unit Testing**
   - Test agreement scenario
   - Test disagreement scenario
   - Test uncertainty scenario
   - Test incomplete scenario

### Completion Condition
One transparent final assessment

---

## Phase 7: TFT Integration

**Status:** Pending
**Priority:** Medium
**Estimated Duration:** 3-4 days

### Objectives
- Select and purchase TFT display
- Implement TFT driver
- Update display abstraction
- Implement all required screens
- Test end-to-end system

### Deliverables
- [ ] firmware/esp32/tft_display.cpp
- [ ] firmware/esp32/tft_config.h
- [ ] firmware/esp32/screens.cpp
- [ ] Updated hardware_connections.md

### Tasks
1. **TFT Selection**
   - Research TFT options
   - Purchase TFT display
   - Install Arduino library
   - Test basic display operation

2. **Pin Assignment**
   - Determine TFT GPIO pins
   - Verify no conflicts
   - Update documentation

3. **Display Implementation**
   - Implement concrete TFT class
   - Update display abstraction
   - Add display initialization
   - Test basic text and graphics

4. **Screen Implementation**
   - Startup screen
   - Wi-Fi connection screen
   - Ready to scan screen
   - Capture screens
   - Upload progress screen
   - Processing status screen
   - Final assessment screen
   - Error screens

5. **End-to-End Testing**
   - Test complete workflow
   - Test all capture modes
   - Test error scenarios
   - Test display transitions

### Completion Condition
Show status and final diagnosis on TFT

---

## Phase 8: Live Mode Implementation

**Status:** Pending
**Priority:** Low
**Estimated Duration:** 2-3 days

### Objectives
- Implement continuous video streaming
- Sample frames for local model inference
- Display real-time results
- Separate from inspection mode

### Deliverables
- [ ] firmware/esp32/live_mode.cpp
- [ ] server/api/live_routes.py
- [ ] Updated server for frame handling

### Tasks
1. **Video Streaming**
   - Implement MJPEG streaming
   - Stream to laptop server
   - Handle network interruptions
   - Implement reconnection logic

2. **Frame Sampling**
   - Sample frames at configurable rate
   - Send sampled frames to server
   - Run local models (MobileNet, YOLO)
   - Do NOT call Gemini for live frames

3. **Real-time Display**
   - Display live preview on TFT
   - Show detection results
   - Update at reasonable frame rate

4. **Testing**
   - Test streaming stability
   - Test inference latency
   - Test reconnection after network loss

### Completion Condition
Sample frames and display selected live results

---

## Phase 9: Cloud Migration

**Status:** Future
**Priority:** Low
**Estimated Duration:** 2-3 days

### Objectives
- Deploy FastAPI server to cloud
- Update ESP32 configuration for cloud URL
- Enable HTTPS
- Test cloud deployment

### Tasks
1. **Cloud Platform Selection**
   - Select platform (Railway, Render, AWS, etc.)
   - Configure deployment
   - Set up domain and SSL

2. **Server Deployment**
   - Deploy FastAPI application
   - Configure environment variables
   - Set up cloud storage (optional)

3. **ESP32 Configuration**
   - Update SERVER_URL to cloud domain
   - Enable HTTPS (WiFiClientSecure)
   - Test SSL certificate handling

4. **Testing**
   - Test end-to-end with cloud
   - Test network latency
   - Test error handling

### Completion Condition
Same device protocol with remote server

---

## Phase Summary

| Phase | Name | Status | Completion Condition |
|-------|------|--------|---------------------|
| 1 | ESP32 Camera, SD, Button | Pending | Capture and save images reliably |
| 2 | Wi-Fi + Laptop API | Pending | Upload images successfully |
| 3 | MobileNetV3 | Pending | Valid crop/disease classification |
| 4 | YOLOv5 | Pending | Valid symptom bounding boxes |
| 5 | Gemini Vision | Pending | Structured independent assessment |
| 6 | Multi-Image Comparison | Pending | One transparent final assessment |
| 7 | TFT Integration | Pending | Show status and final diagnosis |
| 8 | Live Mode | Pending | Sample frames and display live results |
| 9 | Cloud Migration | Future | Same device protocol with remote server |

## Dependencies Timeline

### External Dependencies (User Must Provide)

1. **Phase 1 (Firmware)**
   - Button GPIO selection (from available pins)
   - FAT32-formatted SD card (≤ 64 GB recommended)

2. **Phase 3 (MobileNet)**
   - Multi-crop disease classification dataset
   - Time for model training

3. **Phase 4 (YOLO)**
   - Detection dataset with bounding box annotations
   - Time for model training

4. **Phase 5 (Gemini)**
   - Gemini API key
   - API quota for testing

5. **Phase 7 (TFT)**
   - TFT display (to be selected and purchased)

### Software Dependencies (Installable)

- Arduino IDE with ESP32 core
- Python 3.9+
- PyTorch
- FastAPI, Uvicorn
- Ultralytics YOLOv5
- Google GenAI SDK
- Arduino libraries (esp_camera, SD_MMC, ArduinoJson, TFT library)

## Risks and Mitigation

### Technical Risks

1. **Button GPIO Selection**
   - Risk: Available GPIOs may not be exposed on pin header
   - Mitigation: Verify exposed pins from board documentation
   - Fallback: Use different GPIO or external pin expander

2. **Dataset Availability**
   - Risk: Suitable multi-crop disease datasets may not be available
   - Impact: Phases 3 and 4 delayed
   - Mitigation: Begin dataset research immediately
   - Fallback: Start with single crop, expand later

3. **Model Accuracy**
   - Risk: Trained models may not achieve sufficient accuracy
   - Impact: System may not be practically useful
   - Mitigation: Focus on data quality, use transfer learning
   - Fallback: Add uncertainty flags, set realistic expectations

4. **Gemini API Cost/Latency**
   - Risk: API calls may be expensive or slow
   - Impact: Reduced performance or higher costs
   - Mitigation: Limit image count, use for validation only
   - Fallback: Make Gemini optional in pipeline

## Next Immediate Actions

1. **User Actions:**
   - [ ] Select button GPIO from available pins (14, 19, 20, 21, 35-42)
   - [ ] Confirm which GPIOs are exposed on MB0184 pin header
   - [ ] Prepare FAT32-formatted SD card (≤ 64 GB)
   - [ ] Begin research on multi-crop disease datasets
   - [ ] Research TFT display options

2. **Developer Actions:**
   - [ ] Begin Phase 1 firmware implementation
   - [ ] Implement camera capture with verified pins
   - [ ] Implement SD card with verified pins (38, 39, 40)
   - [ ] Wait for button GPIO confirmation before implementing button handler
