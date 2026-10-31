# Implementation Roadmap - Plant Disease Identification System

## Overview

This roadmap details the step-by-step implementation of the Plant Disease Identification System, based on the reference Aislyn project with significant improvements. Each phase builds upon the previous one, with clear testing criteria before proceeding.

**Reference Project:** [Aislyn Real-Time Leaf Disease Detection](https://aislyn.in/engineering-projects/real-time-leaf-disease-detection-using-yolov5-and-esp32-cam-for-smart-agriculture-ai)

**Total Phases:** 9
**Estimated Timeline:** Variable (depends on dataset availability and model training)

## Phase 1: ESP32-S3-CAM Camera, SD Card and Button Implementation ✅ (CURRENT)

**Status:** In Progress
**Priority:** Critical

### Objectives
- Create project structure
- Document system architecture
- Identify hardware dependencies
- Define implementation sequence

### Deliverables
- [x] Project folder structure
- [x] architecture.md
- [x] hardware_connections.md
- [x] communication_protocol.md
- [x] implementation_roadmap.md (this file)
- [x] project_status.md

### Unresolved Dependencies
- [ ] Reference project URL from user
- [ ] Photograph of ESP32-S3-CAM board back (for SD pin verification)
- [ ] SD card GPIO pin assignments
- [ ] Button GPIO selection
- [ ] TFT model selection

### Exit Criteria
- All documentation files created
- Hardware dependencies clearly identified
- Implementation sequence defined
- User understands unresolved dependencies

---

## Phase 2: ESP32 Camera and SD Capture Firmware

**Status:** Pending
**Priority:** Critical
**Estimated Duration:** 2-3 days

### Objectives
- Implement camera initialization and capture
- Implement SD card read/write
- Implement button handling (manual and sequence capture)
- Add display abstraction (Serial Monitor mock)
- Test basic functionality without networking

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
   - Wait for board schematic verification
   - Configure SD_MMC with verified pins
   - Implement image save with unique filenames
   - Add SD card error handling
   - Test read/write operations

3. **Button Handler**
   - Select GPIO (after SD pins verified)
   - Implement short-press detection (manual capture)
   - Implement long-press detection (sequence mode)
   - Add debounce logic
   - Test button responsiveness

4. **Capture Logic**
   - Implement single image capture (manual mode)
   - Implement multi-image sequence (automatic mode)
   - Add capture count display
   - Add delay between sequence captures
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

### Firmware Configuration
```cpp
// config.h
#define OV3660_PIN_MAPPING { /* verified pins */ }
#define SD_CARD_PINS { /* to be verified */ }
#define BUTTON_GPIO { /* to be selected */ }
#define DEFAULT_SEQUENCE_COUNT 5
#define DEFAULT_SEQUENCE_DELAY_MS 1000
#define MAX_IMAGE_SIZE 2097152 // 2MB
```

### Arduino IDE Settings
- Board: ESP32S3 Dev Module
- Flash Size: 16MB
- PSRAM: OPI PSRAM
- CPU Frequency: 240 MHz
- Upload Speed: 921600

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

### Dependencies
- Board schematic or back-of-board photograph (REQUIRED)
- Arduino ESP32 Core installed
- esp_camera library
- SD_MMC library
- ArduinoJson library

### Exit Criteria
- Camera capture and SD save working reliably
- Button handling working in both modes
- Display abstraction functioning
- All tests passing
- Serial Monitor provides useful diagnostics

---

## Phase 3: Python FastAPI Server and ESP32 Communication

**Status:** Pending
**Priority:** Critical
**Estimated Duration:** 3-4 days

### Objectives
- Create FastAPI server with inspection endpoints
- Implement device authentication
- Implement image upload and storage
- Create placeholder AI analysis (no real models yet)
- Implement API test script
- Test ESP32-server communication

### Deliverables
- [ ] server/main.py (FastAPI application)
- [ ] server/api/routes.py (API endpoints)
- [ ] server/api/models.py (Pydantic models)
- [ ] server/utils/storage.py (file storage)
- [ ] server/utils/auth.py (authentication)
- [ ] server/config.py (configuration)
- [ ] requirements.txt
- [ ] .env.example
- [ ] server/README.md
- [ ] tests/test_api.py (API test script)

### Tasks
1. **FastAPI Application Setup**
   - Initialize FastAPI app
   - Configure CORS (for local testing)
   - Add health endpoint
   - Add logging configuration
   - Test server startup

2. **Authentication**
   - Implement device token validation
   - Add authentication middleware
   - Configure device token from environment
   - Test with valid and invalid tokens

3. **Inspection Management**
   - Implement POST /inspection/start endpoint
   - Generate unique inspection IDs
   - Create inspection folder structure
   - Save inspection metadata
   - Test inspection creation

4. **Image Upload**
   - Implement POST /inspection/{id}/image endpoint
   - Validate image format (JPEG only)
   - Validate image size
   - Save image with sequence number
   - Handle duplicate sequence numbers
   - Test image upload

5. **Analysis Trigger**
   - Implement POST /inspection/{id}/analyze endpoint
   - Validate image count
   - Create placeholder analysis status
   - Prevent duplicate analysis
   - Test analysis trigger

6. **Status Polling**
   - Implement GET /inspection/{id}/status endpoint
   - Return current analysis stage
   - Return progress percentage
   - Test status polling

7. **Result Retrieval**
   - Implement GET /inspection/{id}/result endpoint
   - Return placeholder result JSON
   - Validate analysis complete before returning
   - Test result retrieval

8. **Error Handling**
   - Add meaningful error responses
   - Handle malformed requests
   - Handle file system errors
   - Add request timeouts
   - Test error scenarios

9. **API Test Script**
   - Create Python test script
   - Test all endpoints without ESP32
   - Use sample JPEG images
   - Validate responses
   - Document test results

### Server Configuration
```python
# config.py
SERVER_HOST = "0.0.0.0"
SERVER_PORT = 8000
DEVICE_TOKEN = os.getenv("DEVICE_TOKEN")
INSPECTIONS_ROOT = "inspections"
MAX_IMAGE_SIZE_MB = 5
UPLOAD_TIMEOUT_SECONDS = 30
```

### Environment Variables
```bash
# .env
DEVICE_TOKEN=your_device_token_here
SERVER_HOST=0.0.0.0
SERVER_PORT=8000
```

### Testing Checklist
- [ ] Server starts without errors
- [ ] Health endpoint returns 200
- [ ] Invalid token returns 401
- [ ] Inspection creation returns unique ID
- [ ] Image upload saves correct file
- [ ] Duplicate sequence number returns 409
- [ ] Invalid image format returns 400
- [ ] Analysis trigger returns 202
- [ ] Status polling returns progress
- [ ] Result retrieval returns JSON
- [ ] API test script passes all tests

### Dependencies
- Python 3.9+
- FastAPI
- Uvicorn
- Python-multipart
- Pydantic
- python-dotenv

### Exit Criteria
- All API endpoints implemented and tested
- Authentication working
- Image upload and storage working
- Placeholder analysis flow complete
- API test script passing
- Ready for ESP32 integration

---

## Phase 4: MobileNetV3-Small Classification Pipeline

**Status:** Pending
**Priority:** High
**Estimated Duration:** 5-7 days (depends on dataset preparation)

### Objectives
- Implement MobileNetV3-Small training pipeline
- Prepare multi-crop disease dataset
- Train classification model
- Implement inference service
- Integrate with FastAPI server
- Test end-to-end classification

### Deliverables
- [ ] server/models/mobilenet/trainer.py
- [ ] server/models/mobilenet/inference.py
- [ ] server/models/mobilenet/dataset.py
- [ ] server/models/mobilenet/model.py
- [ ] server/models/mobilenet/README.md
- [ ] datasets/classification/ (organized dataset)
- [ ] models/mobilenet_v3_small.pt (trained model)
- [ ] models/class_mapping.json (class names)
- [ ] server/models/mobilenet/test_inference.py

### Tasks
1. **Dataset Preparation**
   - Research and obtain multi-crop disease dataset
   - Organize dataset in train/validation/test folders
   - Implement plant/session-based splits if metadata available
   - Validate dataset structure
   - Create class mapping

2. **Model Architecture**
   - Load MobileNetV3-Small from PyTorch
   - Modify final layer for custom classes
   - Configure for multi-crop classification
   - Add dropout for regularization

3. **Data Augmentation**
   - Implement rotation, flip, and color jitter
   - Add random cropping (suitable for leaves)
   - Normalize images using ImageNet stats
   - Test augmentation pipeline

4. **Training Pipeline**
   - Implement training loop
   - Add validation after each epoch
   - Implement learning rate scheduling
   - Add early stopping
   - Save best model checkpoint
   - Log training metrics

5. **Evaluation**
   - Run model on test set
   - Generate confusion matrix
   - Calculate per-class precision, recall, F1
   - Analyze misclassifications
   - Document model performance

6. **Inference Service**
   - Implement image preprocessing
   - Implement model loading
   - Implement prediction function
   - Return class label and confidence
   - Add batch processing support
   - Test with sample images

7. **FastAPI Integration**
   - Add inference service to server
   - Call MobileNet in analysis pipeline
   - Store per-image predictions
   - Handle model loading errors
   - Test with real images

### Dataset Structure
```
classification_dataset/
├── train/
│   ├── tomato_healthy/
│   ├── tomato_early_blight/
│   ├── tomato_late_blight/
│   ├── potato_healthy/
│   ├── potato_early_blight/
│   ├── grape_healthy/
│   └── cotton_healthy/
├── validation/
│   └── (same structure as train)
└── test/
    └── (same structure as train)
```

### Training Configuration
```python
IMAGE_SIZE = 224
BATCH_SIZE = 32
LEARNING_RATE = 0.001
EPOCHS = 50
AUGMENTATION = True
```

### Testing Checklist
- [ ] Dataset prepared and validated
- [ ] Training completes without errors
- [ ] Validation accuracy > 80% (target)
- [ ] Test accuracy > 75% (target)
- [ ] Confusion matrix generated
- [ ] Per-class metrics calculated
- [ ] Inference service processes images correctly
- [ ] FastAPI integration working
- [ ] Model file saved and loadable
- [ ] Class mapping saved

### Dependencies
- PyTorch
- Torchvision
- Pillow
- Scikit-learn
- Matplotlib (for visualization)
- TensorBoard (optional, for monitoring)

### Exit Criteria
- Trained MobileNet model with acceptable accuracy
- Inference service working standalone
- Integrated with FastAPI server
- Classification results stored correctly
- Ready for YOLO integration

---

## Phase 5: YOLO Disease Symptom Detection

**Status:** Pending
**Priority:** High
**Estimated Duration:** 5-7 days (depends on dataset availability)

### Objectives
- Implement YOLO training pipeline
- Prepare detection dataset with bounding boxes
- Train YOLO model for disease symptoms
- Implement inference service
- Integrate with FastAPI server
- Test detection accuracy

### Deliverables
- [ ] server/models/yolo/trainer.py
- [ ] server/models/yolo/inference.py
- [ ] server/models/yolo/data.yaml
- [ ] datasets/detection/ (YOLO format dataset)
- [ ] models/yolo_weights.pt (trained model)
- [ ] models/yolo_class_mapping.json
- [ ] server/models/yolo/README.md
- [ ] server/models/yolo/test_inference.py

### Tasks
1. **Dataset Preparation**
   - Research and obtain detection dataset
   - Organize in YOLO format (images + labels)
   - Create data.yaml configuration
   - Validate annotation format
   - Split into train/val/test

2. **YOLO Configuration**
   - Install Ultralytics YOLO library
   - Configure model architecture (YOLOv8n or YOLOv8s)
   - Set up data.yaml paths
   - Configure training hyperparameters

3. **Training Pipeline**
   - Run YOLO training
   - Monitor training metrics
   - Validate on validation set
   - Save best weights
   - Test on test set

4. **Evaluation**
   - Calculate mAP (mean Average Precision)
   - Calculate per-class precision and recall
   - Visualize detection results
   - Analyze false positives/negatives
   - Document performance

5. **Inference Service**
   - Implement image loading
   - Run YOLO inference
   - Parse detections (class, bbox, score)
   - Generate annotated images (optional)
   - Handle no-detection case
   - Test with sample images

6. **FastAPI Integration**
   - Add YOLO service to server
   - Call YOLO in analysis pipeline
   - Store per-image detections
   - Handle model loading errors
   - Test with real images

### Dataset Structure (YOLO Format)
```
detection_dataset/
├── images/
│   ├── train/
│   ├── val/
│   └── test/
├── labels/
│   ├── train/
│   ├── val/
│   └── test/
└── data.yaml
```

### data.yaml Example
```yaml
path: ./detection_dataset
train: images/train
val: images/val
test: images/test

names:
  0: early_blight_spot
  1: late_blight_lesion
  2: powdery_mildew
```

### Training Configuration
```python
MODEL = "yolov8n.pt"  # or yolov8s.pt
EPOCHS = 100
IMAGE_SIZE = 640
BATCH_SIZE = 16
```

### Testing Checklist
- [ ] Dataset prepared in YOLO format
- [ ] Training completes without errors
- [ ] Validation mAP > 0.5 (target)
- [ ] Test mAP > 0.45 (target)
- [ ] Per-class metrics calculated
- [ ] Inference service returns detections
- [ ] Annotated images generated correctly
- [ ] FastAPI integration working
- [ ] Model weights saved and loadable
- [ ] Handles no-detection case

### Dependencies
- Ultralytics YOLO
- PyTorch
- Pillow
- OpenCV

### Exit Criteria
- Trained YOLO model with acceptable mAP
- Inference service working standalone
- Integrated with FastAPI server
- Detection results stored correctly
- Ready for Gemini integration

---

## Phase 6: Gemini Vision API Integration

**Status:** Pending
**Priority:** Medium
**Estimated Duration:** 2-3 days

### Objectives
- Integrate Google Gemini Vision API
- Implement image analysis prompt
- Handle API errors and timeouts
- Integrate with FastAPI server
- Test with real leaf images

### Deliverables
- [ ] server/models/gemini/client.py
- [ ] server/models/gemini/prompts.py
- [ ] server/models/gemini/README.md
- [ ] server/models/gemini/test_client.py
- [ ] .env.example (updated with GEMINI_API_KEY)

### Tasks
1. **Gemini SDK Setup**
   - Install Google GenAI Python SDK
   - Configure API key from environment
   - Test basic API connection
   - Handle authentication errors

2. **Prompt Engineering**
   - Design prompt for leaf disease assessment
   - Request structured JSON output
   - Ask for uncertainty indication
   - Test prompt with sample images
   - Refine prompt based on results

3. **Image Processing**
   - Convert JPEG to Gemini-compatible format
   - Handle multiple images in one request
   - Manage image size limits
   - Test with various image sizes

4. **API Client Implementation**
   - Implement function to send images
   - Parse JSON response
   - Handle timeout errors
   - Handle quota errors
   - Handle network errors
   - Log API latency

5. **Error Handling**
   - Mark result unavailable on failure
   - Implement retry logic (with backoff)
   - Validate response structure
   - Handle invalid JSON
   - Log errors without exposing API key

6. **FastAPI Integration**
   - Add Gemini service to server
   - Call Gemini in analysis pipeline
   - Store inspection-level result
   - Handle service unavailability
   - Configure timeout and limits

### Prompt Example
```
Analyze these plant leaf images. Provide:
1. Crop type (if identifiable)
2. Visible disease symptoms
3. Likely disease (if symptoms match known patterns)
4. Confidence level (high/medium/low/uncertain)
5. Alternative explanations

Return as JSON with fields: crop, disease, confidence, explanation, alternatives.
If evidence is insufficient, set confidence to "uncertain".
```

### Configuration
```python
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_MODEL = "gemini-pro-vision"
GEMINI_TIMEOUT_SECONDS = 60
MAX_IMAGES_PER_REQUEST = 5
```

### Testing Checklist
- [ ] API key configured correctly
- [ ] Test connection successful
- [ ] Prompt returns structured JSON
- [ ] Single image analysis works
- [ ] Multiple image analysis works
- [ ] Timeout handling works
- [ ] Quota error handling works
- [ ] Network error handling works
- [ ] Response validation works
- [ ] FastAPI integration working

### Dependencies
- google-generativeai (Google GenAI SDK)
- python-dotenv

### Exit Criteria
- Gemini API integrated and working
- Prompt produces reliable JSON output
- Error handling robust
- Integrated with FastAPI server
- Gemini results stored correctly
- Ready for comparison engine

---

## Phase 7: Multi-Image AI Comparison Engine

**Status:** Pending
**Priority:** High
**Estimated Duration:** 3-4 days

### Objectives
- Implement comparison engine logic
- Aggregate predictions across images
- Compare model outputs
- Generate consensus status
- Provide evidence summary
- Test with various scenarios

### Deliverables
- [ ] server/engine/comparison.py
- [ ] server/engine/aggregator.py
- [ ] server/engine/consensus.py
- [ ] server/engine/README.md
- [ ] tests/test_comparison.py (unit tests)

### Tasks
1. **Prediction Aggregation**
   - Collect MobileNet predictions per image
   - Collect YOLO detections per image
   - Collect Gemini assessment (inspection-level)
   - Group by crop and disease
   - Identify dominant predictions

2. **Model Comparison**
   - Compare MobileNet predictions across images
   - Compare YOLO detections with classification
   - Compare Gemini with local models
   - Identify agreements and disagreements
   - Calculate confidence metrics

3. **Consensus Logic**
   - Define AGREED status (all models agree)
   - Define PARTIAL_AGREEMENT status (most agree)
   - Define DISAGREEMENT status (conflicting)
   - Define UNCERTAIN status (low confidence)
   - Define INCOMPLETE status (missing models)

4. **Evidence Summary**
   - Generate human-readable summary
   - List supporting evidence
   - List conflicting evidence
   - Highlight image quality issues
   - Provide recommendation

5. **Final Result Generation**
   - Compile all model outputs
   - Determine consensus status
   - Select likely disease
   - Calculate aggregate confidence
   - Format final JSON

6. **Unit Testing**
   - Test agreement scenario
   - Test disagreement scenario
   - Test partial agreement scenario
   - Test uncertain scenario
   - Test incomplete scenario
   - Test missing model scenario
   - Test poor image quality scenario

### Consensus Status Logic

```
AGREED:
- All 3 models agree on crop and disease
- Confidence > 0.8 (MobileNet)
- Gemini confidence = "high"

PARTIAL_AGREEMENT:
- 2 models agree, 1 disagrees
- Or all agree but confidence < 0.8

DISAGREEMENT:
- Models produce different diagnoses
- No clear majority

UNCERTAIN:
- Low confidence across models
- Conflicting predictions
- Insufficient evidence

INCOMPLETE:
- One or more models failed
- Too few valid images
```

### Testing Checklist
- [ ] Aggregation logic correct
- [ ] Agreement detection works
- [ ] Disagreement detection works
- [ ] Uncertainty detection works
- [ ] Incomplete detection works
- [ ] Evidence summary informative
- [ ] Final JSON format correct
- [ ] Unit tests pass
- [ ] End-to-end test passes

### Dependencies
- None (uses existing model outputs)

### Exit Criteria
- Comparison engine implemented
- All consensus statuses working
- Evidence summary generation working
- Unit tests passing
- Integrated with FastAPI server
- Ready for display integration

---

## Phase 8: TFT Display Integration and Final Testing

**Status:** Pending
**Priority:** Medium
**Estimated Duration:** 3-4 days (depends on TFT selection)

### Objectives
- Select and purchase TFT display
- Implement TFT driver
- Update display abstraction
- Implement all required screens
- Test end-to-end system
- Document final system

### Deliverables
- [ ] firmware/esp32/tft_display.cpp (TFT implementation)
- [ ] firmware/esp32/tft_config.h (TFT pins)
- [ ] firmware/esp32/screens.cpp (screen definitions)
- [ ] docs/hardware_connections.md (updated with TFT pins)
- [ ] docs/final_system_test_report.md
- [ ] docs/user_guide.md

### Tasks
1. **TFT Selection**
   - Research TFT options (ILI9341, ST7789, etc.)
   - Purchase TFT display
   - Install Arduino library
   - Test basic display operation

2. **Pin Assignment**
   - Determine TFT GPIO pins
   - Verify no conflicts with camera/SD/button
   - Update hardware_connections.md
   - Test display connectivity

3. **Display Implementation**
   - Implement concrete TFT class
   - Update display abstraction to use TFT
   - Add display initialization
   - Test basic text and graphics

4. **Screen Implementation**
   - Startup and initialization screen
   - Wi-Fi connection screen
   - Server connection screen
   - Ready to scan screen
   - Manual capture screen
   - Sequence capture screen (with count)
   - Upload progress screen
   - AI processing status screen (MobileNet, YOLO, Gemini)
   - Final assessment screen
   - Uncertain/disagreement warning screen
   - Server unavailable screen
   - Wi-Fi disconnected screen
   - Retry and scan again screen

5. **Final Assessment Display**
   - Crop name
   - Likely disease
   - Model agreement status
   - Confidence information
   - Evidence summary
   - Recommended action

6. **End-to-End Testing**
   - Test complete inspection workflow
   - Test all capture modes
   - Test network failure scenarios
   - Test server unavailable scenarios
   - Test display transitions
   - Test TFT backlight control

7. **Documentation**
   - Update hardware_connections.md
   - Create user guide
   - Create final test report
   - Document known issues
   - Provide troubleshooting guide

### Screen Flow

```
Startup → Wi-Fi Connect → Server Connect → Ready to Scan
    ↓
Capture (Manual/Sequence) → Upload → Processing
    ↓
Final Assessment → Ready to Scan (loop)
```

### Testing Checklist
- [ ] TFT initializes correctly
- [ ] All screens display correctly
- [ ] Screen transitions smooth
- [ ] Text readable
- [ ] Capture workflow works end-to-end
- [ ] Sequence capture works end-to-end
- [ ] Upload progress shown correctly
- [ ] Processing status shown correctly
- [ ] Final assessment displays correctly
- [ ] Error screens display correctly
- [ ] Retry functionality works
- [ ] Complete workflow test passes

### Dependencies
- TFT display (purchased)
- TFT Arduino library
- Confirmed pin assignments

### Exit Criteria
- TFT fully integrated
- All screens implemented
- End-to-end workflow working
- Documentation complete
- System ready for deployment

---

## Post-Implementation: Cloud Migration (Optional)

**Status:** Future
**Priority:** Low (after local system complete)

### Objectives
- Deploy FastAPI server to cloud
- Update ESP32 configuration for cloud URL
- Enable HTTPS
- Test cloud deployment

### Tasks
1. Select cloud platform (Railway, Render, AWS, etc.)
2. Deploy FastAPI application
3. Configure domain and SSL
4. Set up environment variables
5. Update ESP32 SERVER_URL
6. Enable HTTPS in firmware
7. Test end-to-end with cloud
8. Configure cloud storage (optional)

---

## Overall Testing and Validation

### Integration Testing
After all phases complete, perform full system integration testing:

1. **Hardware Integration**
   - Camera + SD + Button + TFT all working together
   - No GPIO conflicts
   - Power supply adequate

2. **Software Integration**
   - Firmware → Server communication working
   - All AI models functioning
   - Comparison engine working
   - Results displayed correctly

3. **End-to-End Workflow**
   - Button press → Capture → Upload → Analyze → Display
   - Manual mode working
   - Sequence mode working
   - Error handling working

4. **Performance Testing**
   - Total inspection time < 2 minutes (target)
   - Memory usage within limits
   - No memory leaks
   - Stable over extended use

5. **Field Testing**
   - Test with real plant leaves
   - Test in different lighting conditions
   - Test with various diseases
   - Test with healthy plants
   - Test with unknown diseases

---

## Dependencies Timeline

### External Dependencies (User Must Provide)

1. **Phase 2 (Firmware)**
   - Board schematic or back-of-board photograph (HIGH PRIORITY)
   - Button selection
   - TFT display (Phase 8)

2. **Phase 4 (MobileNet)**
   - Multi-crop disease classification dataset
   - Time for model training (hours to days)

3. **Phase 5 (YOLO)**
   - Detection dataset with bounding box annotations
   - Time for model training (hours to days)

4. **Phase 6 (Gemini)**
   - Gemini API key
   - API quota for testing

### Software Dependencies (Installable)

- Arduino IDE with ESP32 core
- Python 3.9+
- PyTorch
- FastAPI, Uvicorn
- Ultralytics YOLO
- Google GenAI SDK
- Arduino libraries (esp_camera, SD_MMC, ArduinoJson, TFT library)

---

## Risk Mitigation

### Technical Risks

1. **SD Card Pin Conflict**
   - Risk: SD pins conflict with camera
   - Mitigation: Verify pins from schematic before implementation
   - Fallback: Use external SD module with known pins

2. **Dataset Availability**
   - Risk: Suitable multi-crop disease dataset not available
   - Mitigation: Research datasets early, consider web scraping
   - Fallback: Start with single crop, expand later

3. **Model Accuracy**
   - Risk: Models insufficiently accurate for practical use
   - Mitigation: Focus on data quality, use transfer learning
   - Fallback: Add uncertainty flag to results

4. **Gemini API Cost/Latency**
   - Risk: API too expensive or slow
   - Mitigation: Limit image count, use for validation only
   - Fallback: Make Gemini optional in pipeline

5. **Power Consumption**
   - Risk: Battery life insufficient for field use
   - Mitigation: Optimize firmware, add sleep modes
   - Fallback: Use external power supply

### Project Risks

1. **TFT Compatibility**
   - Risk: Selected TFT incompatible with ESP32
   - Mitigation: Choose widely-supported display (ILI9341)
   - Fallback: Keep Serial Monitor as fallback

2. **Network Reliability**
   - Risk: Wi-Fi unreliable in field conditions
   - Mitigation: Add offline mode, retry logic
   - Fallback: Store images locally, upload later

3. **Timeline Delays**
   - Risk: Dataset preparation takes longer than expected
   - Mitigation: Start dataset research immediately
   - Fallback: Use placeholder dataset for initial testing

---

## Success Criteria

The project is considered successful when:

1. **Hardware**: ESP32-S3-CAM captures and saves images reliably
2. **Communication**: ESP32 successfully uploads images to server
3. **AI Models**: MobileNet and YOLO provide reasonable accuracy (>75%)
4. **Comparison Engine**: Correctly identifies agreement/disagreement
5. **Display**: TFT shows useful information to user
6. **Workflow**: Complete inspection works end-to-end
7. **Documentation**: All code and hardware documented
8. **Testing**: All test cases passing

---

## Notes

- Each phase should be completed and tested before proceeding
- Unresolved hardware dependencies must be resolved before Phase 2
- Dataset research should begin immediately (Phases 4 and 5)
- Cloud migration is optional and can be deferred
- User should provide reference project URL when available
- User should provide board photograph when available

## Next Immediate Actions

1. **User Actions:**
   - Provide reference project URL
   - Provide photograph of ESP32-S3-CAM board back
   - Select and purchase TFT display (for Phase 8)
   - Begin research on multi-crop disease datasets

2. **Developer Actions:**
   - Complete Phase 1 documentation (in progress)
   - Wait for hardware dependencies
   - Begin Phase 2 once dependencies resolved
   - Research datasets in parallel
