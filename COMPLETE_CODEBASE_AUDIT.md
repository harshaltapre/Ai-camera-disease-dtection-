# Complete Codebase Audit - Plant Disease Identification System

**Date:** October 31, 2026
**Purpose:** Audit all files to distinguish genuinely implemented features from placeholders
**Goal:** Prepare for Edge AI transformation

---

## Executive Summary

### What is GENUINELY IMPLEMENTED ✅

1. **ESP32 Firmware (Phase 1-2D Complete)**
   - OV3660 camera capture (800x600 JPEG)
   - 5-image sequential capture
   - SD card storage with proper folder structure
   - Wi-Fi connectivity
   - Server health checks
   - Sequential 5-image upload with retry logic
   - Image validation (format, size, duplicates)
   - Serial display interface
   - Button handler (code exists, not integrated)

2. **Server API (Complete but no AI)**
   - FastAPI application structure
   - All API endpoints (health, inspection start, image upload, analyze, status, result)
   - File-based storage (inspections folder)
   - Authentication (Bearer token)
   - Error handling
   - Placeholder analysis (returns "INCOMPLETE")

3. **MobileNet Training Pipeline (Code Complete, No Weights)**
   - PyTorch MobileNetV3-Small model architecture
   - Dataset loading and augmentation
   - Training loop with validation
   - Evaluation metrics
   - Class mapping generation
   - NO trained model weights (.pt files)

4. **Datasets (Partially Downloaded)**
   - PlantVillage dataset: DOWNLOADED (raw format, ~54K images)
   - Cotton dataset: NOT DOWNLOADED (scripts exist)
   - Dataset organization: NOT COMPLETE (need train/val/test split)

### What is PLACEHOLDER / INCOMPLETE ❌

1. **AI Models**
   - NO trained MobileNet weights
   - NO trained YOLO weights
   - NO Gemini integration
   - NO comparison engine

2. **TFT Display**
   - Display interface abstraction exists
   - NO actual TFT display code
   - NO TFT hardware connected

3. **Button Integration**
   - Button handler code exists
   - NOT integrated into main firmware
   - GPIO not verified

4. **Local Inference**
   - NO TensorFlow Lite for Microcontrollers
   - NO local inference engine
   - NO model conversion pipeline

---

## Detailed File Audit

### 1. Firmware Files (`firmware/esp32/camera_capture/`)

| File | Status | Implementation | Notes |
|------|--------|----------------|-------|
| `camera_capture.ino` | ✅ COMPLETE | Phase 2D implementation | Auto-runs 5-image capture + upload test |
| `config.h` | ✅ COMPLETE | Verified pins | Camera pins verified, SD pins need setPins() fix |
| `camera_manager.h/cpp` | ✅ COMPLETE | OV3660 camera | PSRAM detection, JPEG capture, frame buffer management |
| `sd_manager.h/cpp` | ⚠️ COMPLETE with bug | SD card storage | Missing setPins() call (documented in audit) |
| `wifi_manager.h/cpp` | ✅ COMPLETE | Wi-Fi connectivity | Connection, reconnection, timeout handling |
| `api_client.h/cpp` | ✅ COMPLETE | HTTP client | Multipart upload, retry logic, authentication |
| `serial_display.h/cpp` | ✅ COMPLETE | Serial output | Display abstraction, progress reporting |
| `display_interface.h` | ✅ COMPLETE | Abstraction | Interface for TFT (not implemented) |
| Button handler | ⚠️ EXISTS | Not in camera_capture folder | Found in archive, not integrated |

**Firmware Verdict:** Camera, SD, Wi-Fi, API working. Button and TFT not integrated.

---

### 2. Server Files (`server/`)

| File | Status | Implementation | Notes |
|------|--------|----------------|-------|
| `main.py` | ✅ COMPLETE | FastAPI app | All endpoints, CORS, error handling |
| `config.py` | ✅ COMPLETE | Configuration | Environment variables |
| `api/models.py` | ✅ COMPLETE | Pydantic models | Request/response schemas |
| `api/routes.py` | ✅ COMPLETE | API endpoints | 6 endpoints, all functional |
| `utils/auth.py` | ✅ COMPLETE | Authentication | Bearer token validation |
| `utils/storage.py` | ✅ COMPLETE | File storage | Inspection folders, image saving |
| `models/mobilenet/model.py` | ✅ COMPLETE | Model architecture | MobileNetV3-Small |
| `models/mobilenet/trainer.py` | ✅ COMPLETE | Training loop | Full training pipeline |
| `models/mobilenet/dataset.py` | ✅ COMPLETE | Dataset loading | Transforms, dataloaders |
| `models/mobilenet/inference.py` | ✅ COMPLETE | Inference code | Prediction logic |
| `models/mobilenet/evaluate.py` | ✅ COMPLETE | Evaluation | Metrics, confusion matrix |
| `requirements.txt` | ✅ COMPLETE | Dependencies | All listed |

**Server Verdict:** Complete server scaffold, but NO trained model weights.

---

### 3. Dataset Files (`datasets/`)

| Location | Status | Size | Notes |
|----------|--------|------|-------|
| `datasets/raw/plantvillage/` | ✅ DOWNLOADED | ~54K images | Raw format, not organized |
| `datasets/raw/plantvillage_organized/` | ⚠️ EXISTS | Empty | Organization scripts not run |
| `datasets/raw/cotton/` | ❌ NOT DOWNLOADED | 0 bytes | Scripts exist, not executed |
| `datasets/classification/` | ❌ EMPTY | 0 bytes | No train/val/test structure |
| `datasets/detection/` | ❌ EMPTY | 0 bytes | No YOLO dataset |

**Dataset Verdict:** PlantVillage downloaded but not organized. Cotton not downloaded.

---

### 4. Documentation Files (`docs/`)

| File | Status | Accuracy | Action |
|------|--------|-----------|--------|
| `architecture.md` | ⚠️ OUTDATED | Server-based | Rewrite for Edge AI |
| `cloud_deployment.md` | ❌ OBSOLETE | Server deployment | Remove or archive |
| `communication_protocol.md` | ⚠️ PARTIAL | Server protocol | Update for local+Gemini |
| `model_architecture.md` | ⚠️ PARTIAL | Multi-model plan | Update for TinyML |
| `hardware_connections.md` | ✅ ACCURATE | Hardware specs | Keep, add TFT pins |
| `implementation_roadmap.md` | ❌ OBSOLETE | Server roadmap | Replace with Edge AI roadmap |
| `project_roadmap.md` | ❌ OBSOLETE | Server roadmap | Replace with Edge AI roadmap |
| `project_status.md` | ❌ INACCURATE | Old statuses | Update to actual state |
| `PHASE*.md` (11 files) | ✅ ACCURATE | Phase history | Keep as history |
| `CURRENT_IMPLEMENTATION_AUDIT.md` | ✅ ACCURATE | Previous audit | Keep reference |
| `EDGE_AI_ARCHITECTURE.md` | ✅ NEW | Edge AI plan | Keep (created today) |
| `AI_Based_Cotton_Leaf_Disease_Identification_Project_Report.docx` | ✅ REFERENCE | Original report | Keep |

**Documentation Verdict:** Phase docs accurate. High-level docs need rewrite for Edge AI.

---

### 5. Script Files (`scripts/`)

| File | Status | Purpose | Notes |
|------|--------|---------|-------|
| `download_classification_datasets.py` | ✅ COMPLETE | Download PlantVillage | Already downloaded |
| `download_cotton.py` | ✅ COMPLETE | Download cotton | Not executed |
| `process_cotton.py` | ✅ COMPLETE | Process cotton parquet | Not executed |
| `verify_classification_datasets.py` | ✅ COMPLETE | Verify datasets | Not executed |

**Scripts Verdict:** Complete, but cotton dataset not downloaded.

---

### 6. Test Files (`tests/`)

| File | Status | Notes |
|------|--------|-------|
| `test_api.py` | ✅ COMPLETE | API endpoint tests |

**Tests Verdict:** API tests exist, not executed.

---

## Critical Bug Found

### SD Card Pin Configuration Bug

**Location:** `firmware/esp32/camera_capture/sd_manager.cpp`

**Issue:** Missing `SD_MMC.setPins()` call before `SD_MMC.begin()`

**Current Code:**
```cpp
SD_MMC.begin("/sdcard", true);
```

**Required Code:**
```cpp
SD_MMC.setPins(SD_CLK_GPIO, SD_CMD_GPIO, SD_D0_GPIO);
SD_MMC.begin("/sdcard", true);
```

**Impact:** SD card will not work on Keyestudio MB0184 without this fix.

**Status:** Documented in `CURRENT_IMPLEMENTATION_AUDIT.md`, not yet fixed.

---

## Missing Components for Edge AI

### Must Add

1. **Model Conversion Pipeline**
   - PyTorch → ONNX conversion script
   - ONNX → TensorFlow conversion script
   - TensorFlow → TFLite conversion script
   - Quantization script (int8)
   - C header file generator

2. **Firmware - Inference Engine**
   - TensorFlow Lite for Microcontrollers library
   - Image preprocessing (resize, normalize)
   - Model loading from SD card
   - Inference function
   - Postprocessing (softmax, top-k)

3. **Firmware - Prediction Aggregation**
   - 5-image voting logic
   - Confidence calculation
   - Uncertainty detection

4. **Firmware - Gemini Integration**
   - HTTP client for Gemini API
   - API key management
   - Retry logic
   - Response parsing

5. **Firmware - TFT Display**
   - TFT library selection and installation
   - Display initialization
   - Screen implementations (home, capture, result, history)
   - Navigation logic

6. **Firmware - Button Integration**
   - GPIO verification
   - Button handler integration
   - Trigger logic

7. **Firmware - Offline Mode**
   - Wi-Fi detection
   - Graceful degradation
   - Queue system

---

## Dataset Strategy

### Current Situation

- PlantVillage: Downloaded (raw), not organized
- Cotton: Not downloaded
- Both datasets need train/val/test split

### Recommended Approach (Based on Original Project Report)

**Focus on Cotton First:**
1. Download cotton dataset using `scripts/download_cotton.py`
2. Process cotton parquet using `scripts/process_cotton.py`
3. Organize into train/val/test structure
4. Train MobileNetV3-Small on cotton (5 classes)
5. Convert to TFLite quantized
6. Deploy to ESP32

**Why Cotton First:**
- Original project report is specifically about cotton
- Smaller dataset (faster training)
- Focused scope (easier to validate)
- Can expand to other crops later if needed

**PlantVillage Status:**
- Keep as backup
- Use if cotton model performance is inadequate
- Not primary dataset for initial Edge AI deployment

---

## Model Deployment Format Decision

### Two Options

**Option A: TFLite (.tflite)**
- Runtime: TensorFlow Lite for Microcontrollers
- Pros: Well-documented, widely used, good tooling
- Cons: Larger runtime (~300 KB), slower on ESP32

**Option B: ESP-DL (.espdl)**
- Runtime: ESP-DL (Espressif's optimized library)
- Pros: Optimized for ESP32, faster inference, smaller runtime
- Cons: Less documentation, fewer examples, vendor lock-in

### Recommendation

**Start with TFLite (Option A)**
- Better documentation and community support
- Easier debugging
- Can switch to ESP-DL later if performance insufficient

**Benchmark both if time permits**
- Convert model to both formats
- Test inference speed and accuracy
- Choose best performer

---

## Cleanup Plan

### Files to Remove

| Category | Files | Reason |
|----------|-------|--------|
| Server-specific | `server/` folder | Edge AI doesn't need server |
| Server docs | `cloud_deployment.md` | No cloud deployment |
| Server docs | `implementation_roadmap.md` | Server roadmap |
| Server docs | `project_roadmap.md` | Server roadmap |
| Server docs | `communication_protocol.md` | Server protocol (archive) |
| Old training scripts | Keep in separate folder | May need for conversion |

### Files to Archive

| File | Action | Location |
|------|--------|----------|
| `server/` | Move to `archive/server_backup/` | Preserve original server code |
| `cloud_deployment.md` | Move to `archive/docs/` | Reference only |
| `implementation_roadmap.md` | Move to `archive/docs/` | Reference only |
| `project_roadmap.md` | Move to `archive/docs/` | Reference only |

### Files to Rewrite

| File | New Content |
|------|-------------|
| `README.md` | Edge AI project overview |
| `architecture.md` | Edge AI architecture |
| `model_architecture.md` | TinyML model architecture |
| `project_status.md` | Actual implementation status |
| `communication_protocol.md` | Local + Gemini protocol |

### Files to Keep Unchanged

| File | Reason |
|------|--------|
| `hardware_connections.md` | Accurate hardware specs |
| All `PHASE*.md` files | Accurate development history |
| `CURRENT_IMPLEMENTATION_AUDIT.md` | Important reference |
| `EDGE_AI_ARCHITECTURE.md` | New Edge AI plan |
| All firmware files | Working code, preserve |
| Cotton/PlantVillage datasets | Valuable data |

---

## New Documentation Structure

```
docs/
├── README.md (new - project overview)
├── PROJECT_OVERVIEW.md (new - objectives and scope)
├── SYSTEM_ARCHITECTURE.md (new - Edge AI architecture)
├── HARDWARE_CONNECTIONS.md (keep - add TFT pins)
├── FIRMWARE_GUIDE.md (new - firmware structure)
├── CAMERA_CAPTURE.md (new - capture mechanism)
├── DATASET_GUIDE.md (new - training dataset)
├── MODEL_CONVERSION.md (new - PyTorch to TFLite)
├── MODEL_INFERENCE.md (new - local inference)
├── PREDICTION_ENGINE.md (new - aggregation logic)
├── GEMINI_INTEGRATION.md (new - API integration)
├── TFT_INTERFACE.md (new - display screens)
├── SD_CARD_STRUCTURE.md (new - SD layout)
├── TESTING_AND_VALIDATION.md (new - testing guide)
├── TROUBLESHOOTING.md (new - common errors)
├── IMPLEMENTATION_ROADMAP.md (new - Edge AI phases)
├── PROJECT_STATUS.md (update - actual status)
├── CHANGELOG.md (new - modifications)
└── archive/
    ├── PHASE*.md (keep as history)
    ├── server_docs/ (archived server docs)
    └── ORIGINAL_PROJECT_REPORT.docx (reference)
```

---

## Next Steps

### Immediate Actions

1. **Fix SD Card Bug**
   - Add `SD_MMC.setPins()` to `sd_manager.cpp`
   - Test on hardware

2. **Download Cotton Dataset**
   - Run `scripts/download_cotton.py`
   - Run `scripts/process_cotton.py`
   - Organize into train/val/test

3. **Train MobileNet on Cotton**
   - Modify `trainer.py` for cotton classes
   - Train model
   - Validate accuracy > 75%

4. **Model Conversion**
   - Create conversion pipeline
   - Convert to TFLite
   - Quantize to int8
   - Validate accuracy

5. **Firmware - Inference Engine**
   - Add TFLite Micro library
   - Implement inference module
   - Test with sample images

### Documentation Actions

1. **Archive Server Components**
   - Move `server/` to `archive/`
   - Move server docs to `archive/docs/`

2. **Rewrite High-Level Docs**
   - Update `README.md`
   - Update `architecture.md`
   - Update `project_status.md`

3. **Create New Docs**
   - Create model conversion guide
   - Create inference guide
   - Create TFT interface guide

---

## Success Criteria for Edge AI Transformation

- [ ] SD card bug fixed and tested
- [ ] Cotton dataset downloaded and organized
- [ ] MobileNet trained on cotton (>75% accuracy)
- [ ] Model converted to quantized TFLite
- [ ] Local inference working on ESP32
- [ ] 5-image aggregation implemented
- [ ] Gemini integration functional
- [ ] TFT display showing results
- [ ] Button triggering inspections
- [ ] Offline mode working
- [ ] All documentation updated
- [ ] Server components archived (not deleted)

---

**End of Complete Codebase Audit**
