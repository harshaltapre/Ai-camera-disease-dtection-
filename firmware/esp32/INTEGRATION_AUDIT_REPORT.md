# Phase 6.0: Architecture and Codebase Audit Report

> **SUPERSEDED (2026-11-03):** This report recommended growing the production firmware inside
> `espdl_inference/`. See `PHASE6_0_AUDIT.md` for the reviewed architecture: one new IDF project
> (`cotton_disease_system/`) seeded from verified sources, with `camera_capture` as the behavioral
> reference. Kept for history only.

## Executive Summary

**Project Goal:** Integrate proven ESP-DL local inference into the existing camera_capture firmware to create a single production firmware.

**Current State:**
- **camera_capture (Arduino):** Working camera, SD, Wi-Fi, and server communication
- **espdl_inference (ESP-IDF):** Working ESP-DL model loading, inference, and benchmarking

**Recommendation:** Migrate to ESP-IDF as the production build system and integrate camera_capture functionality into the espdl_inference project.

---

## 1. Project Audits

### 1.1 camera_capture (Arduino Firmware)

**Location:** `firmware/esp32/camera_capture/`

**Build System:** Arduino ESP32 framework

**Key Files:**
- `camera_capture.ino` - Main application logic
- `camera_manager.h/cpp` - OV3660 camera driver
- `sd_manager.h/cpp` - SD card storage
- `wifi_manager.h/cpp` - Wi-Fi connectivity
- `api_client.h/cpp` - FastAPI server communication
- `serial_display.h/cpp` - Serial display abstraction
- `config.h` - Configuration constants

**Proven Functionality:**
✅ OV3660 camera initialization and capture
✅ JPEG image capture (800x600 SVGA, quality 10)
✅ SD card mount and file storage (1-bit SDMMC)
✅ Wi-Fi connection and reconnection
✅ Sequential multi-image upload with retry logic
✅ Server health check, inspection start, image upload, analysis trigger
✅ Error handling and capacity checking

**Camera Configuration (Verified):**
```
SIOD=4, SIOC=5, VSYNC=6, HREF=7, XCLK=15
Y2=11, Y3=9, Y4=8, Y5=10, Y6=12, Y7=18, Y8=17, Y9=16
PCLK=13, PWDN=-1, RESET=-1
Resolution: 800x600 SVGA
Format: JPEG
Quality: 10
Frame buffers: 2
XCLK: 20 MHz
```

**SD Card Configuration (Verified):**
```
CLK=39, CMD=38, DATA0=40
Mode: 1-bit SDMMC
Mount point: /sdcard
File naming: insp_XXXXX_001.jpg
```

**Wi-Fi Configuration:**
```
SSID: Harshal
Password: harshal27
Server: http://10.148.78.218:8000
Device ID: ESP32-001
```

**Dependencies:**
- Arduino ESP32 framework
- esp_camera.h (Arduino ESP32 camera library)
- SD_MMC.h (Arduino SD card library)
- WiFi.h (Arduino Wi-Fi library)
- WiFiClient (Arduino HTTP client)
- ArduinoJson (JSON parsing)

**Limitations:**
- No local inference capability
- Relies on server for disease classification
- No ESP-DL integration
- Not ESP-IDF based

---

### 1.2 espdl_inference (ESP-IDF Project)

**Location:** `firmware/esp32/espdl_inference/`

**Build System:** ESP-IDF 5.5.6

**Key Files:**
- `main/espdl_inference_main.cpp` - Main application logic
- `main/camera_test.c` - Basic camera initialization test
- `main/camera_test.h` - Camera test header
- `patches/esp-dl-3.3.14-s3-negative-mac-shift.patch` - ESP-DL kernel compatibility patch
- `sdkconfig.defaults` - ESP-IDF configuration
- `partitions.csv` - Custom partition table (4MB app partition)
- `managed_components/` - ESP-DL 3.3.14, esp32-camera, esp_jpeg, dl_fft

**Proven Functionality:**
✅ ESP-IDF 5.5.6 build system
✅ ESP-DL 3.3.14 model loading from SD card
✅ Optimized W8A8 model (1.71 MB)
✅ Model test passes with reference input
✅ Phase 5 benchmark: ~293.27 ms per inference
✅ 3.41 FPS inference throughput
✅ SD card mount (native ESP-IDF)
✅ PSRAM configuration (8MB octal, 80MHz)
✅ Basic camera initialization (esp32-camera component)
✅ ESP-DL kernel patch for negative mac_shift

**Camera Configuration (matches Arduino):**
```
SIOD=4, SIOC=5, VSYNC=6, HREF=7, XCLK=15
Y2=11, Y3=9, Y4=8, Y5=10, Y6=12, Y7=18, Y8=17, Y9=16
PCLK=13, PWDN=-1, RESET=-1
Resolution: 800x600 SVGA
Format: JPEG
Quality: 10
Frame buffers: 2
XCLK: 20 MHz
```

**SD Card Configuration (matches Arduino):**
```
CLK=39, CMD=38, DATA0=40
Mode: 1-bit SDMMC
Mount point: /sdcard
Model path: /sdcard/plant_ai/model/cotton_disease_espdl_w8a8_optimized.espdl
```

**ESP-IDF Configuration:**
```
Flash: 16 MB
PSRAM: 8 MB octal, 80MHz
Partition: 4MB app partition (custom)
Long filenames: Enabled (FATFS LFN)
Main task stack: 8192 bytes
```

**Dependencies:**
- ESP-IDF 5.5.6
- ESP-DL 3.3.14 (espressif__esp-dl)
- esp32-camera component (espressif__esp32-camera)
- esp_jpeg component (espressif__esp_jpeg)
- dl_fft component (espressif__dl_fft)

**Limitations:**
- No Wi-Fi connectivity
- No server communication
- No multi-image upload logic
- Camera code is basic test only
- No image preprocessing for model input
- No disease classification logic

---

## 2. Integration Mapping

### 2.1 Components to Retain from camera_capture

| Component | Source | Destination | Notes |
|-----------|--------|-------------|-------|
| Camera initialization logic | camera_manager.cpp | espdl_inference camera/ | Port to ESP-IDF esp_camera API |
| Camera configuration | config.h | espdl_inference config/ | Already matches |
| SD card file operations | sd_manager.cpp | espdl_inference storage/ | Port to ESP-IDF VFS API |
| SD card capacity checking | sd_manager.cpp | espdl_inference storage/ | Port to ESP-IDF VFS API |
| Wi-Fi connection logic | wifi_manager.cpp | espdl_inference connectivity/ | Port to ESP-IDF esp_netif/esp_wifi |
| Wi-Fi reconnection logic | wifi_manager.cpp | espdl_inference connectivity/ | Port to ESP-IDF |
| HTTP client logic | api_client.cpp | espdl_inference connectivity/ | Port to ESP-IDF esp_http_client |
| JSON parsing | api_client.cpp | espdl_inference connectivity/ | Port to ESP-IDF esp_json/cJSON |
| Server communication workflow | camera_capture.ino | espdl_inference main/ | Port to ESP-IDF |
| Error handling patterns | All files | espdl_inference | Adapt to ESP-IDF error codes |

### 2.2 Components to Retain from espdl_inference

| Component | Source | Destination | Notes |
|-----------|--------|-------------|-------|
| ESP-DL model loading | espdl_inference_main.cpp | espdl_inference ai/ | Keep unchanged |
| ESP-DL inference | espdl_inference_main.cpp | espdl_inference ai/ | Keep unchanged |
| ESP-DL benchmark | espdl_inference_main.cpp | espdl_inference ai/ | Keep for reference |
| ESP-DL kernel patch | patches/ | espdl_inference patches/ | Must apply to ESP-DL component |
| ESP-IDF build system | CMakeLists.txt | espdl_inference | Keep unchanged |
| ESP-IDF configuration | sdkconfig.defaults | espdl_inference | Keep unchanged |
| Partition table | partitions.csv | espdl_inference | Keep unchanged |
| PSRAM configuration | sdkconfig.defaults | espdl_inference | Keep unchanged |
| ESP32-camera component | managed_components/ | espdl_inference | Keep unchanged |
| ESP-JPEG component | managed_components/ | espdl_inference | Keep unchanged |
| Model test logic | espdl_inference_main.cpp | espdl_inference ai/ | Keep for validation |

### 2.3 Components to Duplicates/Refactor

| Component | Duplicate In | Action |
|-----------|--------------|--------|
| Camera initialization | Both | Use ESP-IDF esp_camera version (already in espdl_inference) |
| SD card mount | Both | Use ESP-IDF VFS version (already in espdl_inference) |
| GPIO configuration | Both | Both match exactly - unify in config/ |
| Camera settings | Both | Both match exactly - unify in config/ |

---

## 3. Final Production Structure

### 3.1 Proposed Folder Structure

```
firmware/esp32/cotton_disease_system/
├── main/
│   ├── CMakeLists.txt
│   ├── main.cpp                    # Application entry point
│   └── app_main.cpp                # ESP-IDF app_main
├── camera/
│   ├── CMakeLists.txt
│   ├── camera_manager.h            # Camera driver header
│   ├── camera_manager.cpp          # Camera driver implementation
│   └── camera_config.h             # Camera GPIO and settings
├── ai/
│   ├── CMakeLists.txt
│   ├── model_loader.h              # ESP-DL model loading
│   ├── model_loader.cpp            # ESP-DL model loading
│   ├── inference_engine.h          # Inference wrapper
│   ├── inference_engine.cpp        # Inference wrapper
│   └── benchmark.h                 # Performance benchmarking
├── image_processing/
│   ├── CMakeLists.txt
│   ├── jpeg_decoder.h              # JPEG to RGB conversion
│   ├── jpeg_decoder.cpp            # JPEG to RGB conversion
│   ├── image_resize.h              # RGB resize to 224x224
│   ├── image_resize.cpp            # RGB resize to 224x224
│   ├── quantization.h              # INT8 quantization
│   └── quantization.cpp            # INT8 quantization
├── storage/
│   ├── CMakeLists.txt
│   ├── sd_manager.h                # SD card operations
│   ├── sd_manager.cpp              # SD card operations
│   └── file_manager.h              # File path utilities
├── connectivity/
│   ├── CMakeLists.txt
│   ├── wifi_manager.h              # Wi-Fi driver
│   ├── wifi_manager.cpp            # Wi-Fi driver
│   ├── http_client.h               # HTTP client
│   └── http_client.cpp             # HTTP client
├── results/
│   ├── CMakeLists.txt
│   ├── disease_classifier.h       # Disease class mapping
│   ├── disease_classifier.cpp     # Disease class mapping
│   └── result_formatter.h          # Result JSON formatting
├── config/
│   ├── CMakeLists.txt
│   ├── system_config.h             # System-wide configuration
│   ├── camera_config.h             # Camera GPIO and settings
│   ├── model_config.h              # Model paths and parameters
│   └── wifi_config.h               # Wi-Fi credentials
├── components/
│   └── managed_components/         # ESP-IDF component manager
│       ├── espressif__esp-dl/
│       ├── espressif__esp32-camera/
│       ├── espressif__esp_jpeg/
│       └── espressif__dl_fft/
├── patches/
│   └── esp-dl-3.3.14-s3-negative-mac-shift.patch
├── docs/
│   ├── BUILD.md                     # Build instructions
│   ├── HARDWARE_SETUP.md           # Hardware setup guide
│   ├── DEPLOYMENT.md               # Flashing and deployment
│   └── ARCHITECTURE.md             # System architecture
├── CMakeLists.txt
├── sdkconfig.defaults
├── partitions.csv
└── README.md
```

### 3.2 Integration Architecture

**Boot Sequence:**
1. Initialize ESP32-S3 and PSRAM
2. Mount microSD card at /sdcard
3. Load ESP-DL model from /sdcard/plant_ai/model/
4. Initialize OV3660 camera
5. Initialize Wi-Fi (non-blocking, optional)

**Inspection Workflow:**
1. Capture cotton leaf image (OV3660 → JPEG)
2. Decode JPEG to RGB (esp_jpeg)
3. Resize RGB to 224×224 (bilinear interpolation)
4. Apply training normalization (mean/std)
5. Quantize to INT8 (scale/zero-point from model)
6. Format as NHWC tensor (1, 224, 224, 3)
7. Execute ESP-DL inference (model->run())
8. Extract 5 output values
9. Map to disease classes (argmax + confidence)
10. Save result to microSD (/sdcard/plant_ai/results/)
11. Optionally upload to server (if Wi-Fi available)

**Offline Mode:**
- All steps 1-10 work without Wi-Fi
- Step 11 is optional and skipped if Wi-Fi unavailable
- Server is not required for local inference

---

## 4. Dependency and GPIO Conflict Report

### 4.1 GPIO Conflicts

**Result:** ✅ **NO CONFLICTS**

Both projects use identical GPIO assignments:

| Function | GPIO | camera_capture | espdl_inference | Conflict? |
|----------|-----|---------------|-----------------|-----------|
| SD CLK | 39 | ✅ | ✅ | ❌ No |
| SD CMD | 38 | ✅ | ✅ | ❌ No |
| SD DATA0 | 40 | ✅ | ✅ | ❌ No |
| Camera SIOD | 4 | ✅ | ✅ | ❌ No |
| Camera SIOC | 5 | ✅ | ✅ | ❌ No |
| Camera VSYNC | 6 | ✅ | ✅ | ❌ No |
| Camera HREF | 7 | ✅ | ✅ | ❌ No |
| Camera XCLK | 15 | ✅ | ✅ | ❌ No |
| Camera Y2 | 11 | ✅ | ✅ | ❌ No |
| Camera Y3 | 9 | ✅ | ✅ | ❌ No |
| Camera Y4 | 8 | ✅ | ✅ | ❌ No |
| Camera Y5 | 10 | ✅ | ✅ | ❌ No |
| Camera Y6 | 12 | ✅ | ✅ | ❌ No |
| Camera Y7 | 18 | ✅ | ✅ | ❌ No |
| Camera Y8 | 17 | ✅ | ✅ | ❌ No |
| Camera Y9 | 16 | ✅ | ✅ | ❌ No |
| Camera PCLK | 13 | ✅ | ✅ | ❌ No |
| Camera PWDN | -1 | ✅ | ✅ | ❌ No |
| Camera RESET | -1 | ✅ | ✅ | ❌ No |

### 4.2 PSRAM Conflicts

**Result:** ✅ **NO CONFLICTS**

Both projects use 8MB octal PSRAM at 80MHz.

### 4.3 SD Card Conflicts

**Result:** ✅ **NO CONFLICTS**

Both projects use:
- Same GPIO pins (39, 38, 40)
- Same 1-bit SDMMC mode
- Same mount point (/sdcard)
- Different libraries (Arduino SD_MMC vs ESP-IDF VFS) - will unify to ESP-IDF

### 4.4 Dependency Conflicts

**Result:** ✅ **NO CONFLICTS**

Arduino dependencies will be replaced with ESP-IDF equivalents:

| Arduino Library | ESP-IDF Equivalent | Status |
|----------------|-------------------|--------|
| esp_camera.h | espressif__esp32-camera | ✅ Already in espdl_inference |
| SD_MMC.h | esp_vfs_fat_sdmmc_mount | ✅ Already in espdl_inference |
| WiFi.h | esp_wifi/esp_netif | Need to add |
| WiFiClient | esp_http_client | Need to add |
| ArduinoJson | esp_json/cJSON | Need to add |

### 4.5 Build System Conflicts

**Result:** ⚠️ **BUILD SYSTEM CHANGE REQUIRED**

- Arduino framework → ESP-IDF 5.5.6
- This is intentional and recommended
- ESP-IDF provides better low-level control and ESP-DL integration

---

## 5. Recommended Integration Sequence

### Phase 6.1: Camera Integration (Current Focus)
- **Goal:** Verify camera works in production context
- **Action:** Enhance camera_test.c in espdl_inference
- **Deliverable:** Reliable camera capture with JPEG output

### Phase 6.2: Image Preprocessing
- **Goal:** Convert camera JPEG to model input tensor
- **Action:** Implement JPEG decode, RGB resize, INT8 quantization
- **Deliverable:** Preprocessed NHWC (1, 224, 224, 3) INT8 tensor

### Phase 6.3: Camera-to-Model Inference
- **Goal:** Connect camera to ESP-DL model
- **Action:** Feed preprocessed tensor to model->run()
- **Deliverable:** Disease prediction from camera image

### Phase 6.4: SD Card Result Storage
- **Goal:** Save inspection results locally
- **Action:** Port SD file operations from Arduino to ESP-IDF
- **Deliverable:** Results saved to /sdcard/plant_ai/results/

### Phase 6.5: Wi-Fi and Server Integration
- **Goal:** Restore optional server upload
- **Action:** Port Wi-Fi and HTTP client from Arduino to ESP-IDF
- **Deliverable:** Optional upload when Wi-Fi available

### Phase 6.6: Full System Testing
- **Goal:** Validate complete workflow
- **Action:** End-to-end testing with real cotton leaves
- **Deliverable:** Production-ready firmware

---

## 6. Risks and Validation Tests

### 6.1 Risks

| Risk | Severity | Mitigation |
|------|----------|------------|
| Camera memory conflicts with ESP-DL | High | Use separate PSRAM regions, monitor heap |
| JPEG decode performance | Medium | Use ESP-JPEG hardware decoder, benchmark |
| Image resize quality | Medium | Use bilinear interpolation, validate with PC |
| INT8 quantization accuracy | High | Use exact training scale/zero-point, validate |
| Wi-Fi blocking inference | Medium | Run Wi-Fi in separate task, make optional |
| SD card corruption | Medium | Implement file verification, chunked writes |
| PSRAM exhaustion | High | Monitor PSRAM usage, optimize memory allocation |

### 6.2 Validation Tests

**Test 1: Camera Only**
- Initialize camera
- Capture 10 JPEG images
- Verify all images valid (SOI/EOI markers)
- Measure capture time
- **Pass criteria:** 10/10 valid, <500ms per capture

**Test 2: Preprocessing Only**
- Load sample JPEG from SD
- Decode to RGB
- Resize to 224×224
- Quantize to INT8
- Compare with PC preprocessing
- **Pass criteria:** Pixel difference <1% (quantization tolerance)

**Test 3: Model Inference Only**
- Load deterministic INT8 input
- Run inference
- Compare output with PC reference
- **Pass criteria:** Output values identical to PC

**Test 4: Camera-to-Model**
- Capture camera image
- Preprocess to INT8 tensor
- Run inference
- Verify 5 outputs valid
- **Pass criteria:** No crashes, output within expected range

**Test 5: SD Card Storage**
- Save 100 inspection results
- Verify all files readable
- Check SD card integrity
- **Pass criteria:** 100/100 files valid, no corruption

**Test 6: Wi-Fi Upload**
- Upload 10 images to server
- Verify server receives all
- Test reconnection logic
- **Pass criteria:** 10/10 uploads successful

**Test 7: Offline Mode**
- Disable Wi-Fi
- Run complete inspection
- Verify local inference works
- **Pass criteria:** Inference succeeds without Wi-Fi

**Test 8: Memory Stability**
- Run 100 inferences
- Monitor heap and PSRAM
- Check for memory leaks
- **Pass criteria:** No memory leaks, stable PSRAM usage

---

## 7. Recommendations

### 7.1 Immediate Actions

1. **Start with espdl_inference as base**
   - Use ESP-IDF 5.5.6 build system
   - Keep ESP-DL 3.3.14 and kernel patch
   - Keep custom partition table

2. **Enhance camera_test.c to production camera driver**
   - Port robust retry logic from camera_manager.cpp
   - Add JPEG validation
   - Add frame buffer management

3. **Implement image preprocessing**
   - Use ESP-JPEG for JPEG decode
   - Implement bilinear resize
   - Implement INT8 quantization with training parameters

4. **Connect camera to model**
   - Create inference wrapper
   - Add disease class mapping
   - Add confidence calculation

5. **Port SD card operations**
   - Replace Arduino SD_MMC with ESP-IDF VFS
   - Keep file naming convention
   - Add result storage logic

6. **Port Wi-Fi and HTTP client**
   - Use ESP-IDF esp_wifi
   - Use ESP-IDF esp_http_client
   - Use cJSON for JSON parsing
   - Make completely optional

### 7.2 Backup Strategy

- Archive camera_capture as reference
- Archive espdl_inference Phase 5 snapshot
- Create integration milestone branches
- Keep model files safe on SD card

### 7.3 Documentation

- Document GPIO assignments
- Document build process
- Document deployment steps
- Document troubleshooting procedures

---

## 8. Conclusion

**Integration Feasibility:** ✅ **HIGH**

Both projects are highly compatible:
- Identical GPIO assignments
- Identical camera configuration
- Identical SD card configuration
- Complementary functionality (camera vs AI)

**Recommended Approach:**
Migrate camera_capture functionality into espdl_inference using ESP-IDF as the unified build system.

**Next Step:**
Proceed with Phase 6.1 - Camera Integration in espdl_inference project.

---

**Report Generated:** 2026-11-03
**Status:** Ready for review and implementation
