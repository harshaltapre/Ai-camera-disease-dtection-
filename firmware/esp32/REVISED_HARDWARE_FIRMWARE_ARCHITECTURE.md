# Phase 1: Read-Only Audit - Hardware and Firmware Architecture

**Status:** Audit complete. No files modified, no code changed.
**Date:** 2026-11-03
**Scope:** ESP32-S3 ESP-IDF production firmware, camera, SD card, ESP-DL model, existing storage structure, Serial Monitor UI approach.

---

## Executive Summary

The project currently has a working ESP-IDF 5.5.6 firmware (`espdl_inference`) with:
- ✅ Stable OV3660 camera capture (900 consecutive captures tested, 0 FB-OVF)
- ✅ SD card storage and result persistence
- ✅ ESP-DL local inference (293 ms average)
- ⚠️ Model output saturation issue (unresolved - Workstream B)
- ❌ No Serial Monitor UI
- ❌ No five-image inspection scheduler
- ❌ No Wi-Fi connectivity
- ❌ No Gemini API integration
- ❌ TFT display and four-button interface (POSTPONED - hardware not available)

**Current Project Path:** `firmware/esp32/espdl_inference/`

**Revised Target:** Standalone ESP32-S3 cotton disease identification system with Serial Monitor UI, five-image inspection, local AI, SD storage, and optional Gemini cloud analysis. TFT display and four-button interface will be integrated later when hardware is available.

---

## 1. Current Firmware Architecture

### 1.1 Project Structure

```
firmware/esp32/espdl_inference/
├── main/
│   ├── espdl_inference_main.cpp  (1,700+ lines)
│   └── CMakeLists.txt
├── components/
│   ├── camera/
│   │   ├── camera_driver.h
│   │   └── camera_driver.c
│   ├── storage/
│   │   ├── storage_manager.h
│   │   └── storage_manager.c
│   ├── preprocessing/
│   │   ├── preprocessing.h
│   │   └── preprocessing.c
│   └── espressif__esp-dl/ (managed component)
├── patches/
│   ├── esp-dl-3.3.14-s3-negative-mac-shift.patch
│   └── dl_tie728_s8.S.orig
├── sdkconfig
├── sdkconfig.defaults
├── partitions.csv
└── build/
```

### 1.2 Existing Working Components

| Component | Status | Validation |
|-----------|--------|------------|
| Camera driver (OV3660) | ✅ Working | 900 captures, 0 FB-OVF |
| SD card storage | ✅ Working | FAT32, 1-bit SDMMC |
| ESP-DL model loader | ✅ Working | 1,788,944 B model |
| Local inference | ✅ Working | 293 ms avg, 3.41 FPS |
| JPEG preprocessing | ✅ Working | 493 ms avg (decode+resize+quantize) |
| Result storage | ✅ Working | JSON + JPEG sidecar |
| Model benchmark | ✅ Working | 20 iterations, stable |

### 1.3 ESP-IDF Configuration

**SDK Version:** ESP-IDF 5.5.6

**CPU Configuration:**
- CPU Frequency: 160 MHz (`CONFIG_ESP_DEFAULT_CPU_FREQ_MHZ_160=y`)
- Single-core inference mode

**PSRAM Configuration:**
- PSRAM Type: Octal (`CONFIG_SPIRAM_MODE_OCT=y`)
- PSRAM Size: 8 MB
- PSRAM Speed: 80 MHz (`CONFIG_SPIRAM_SPEED_80M=y`)
- PSRAM Allocation: `CONFIG_SPIRAM_USE_MALLOC=y`
- PSRAM Always Internal: 16,384 B
- PSRAM Reserve Internal: 32,768 B

**Flash Configuration:**
- Flash Size: 16 MB
- Factory Partition: 4 MB
- App Image Size: ~1.3 MB (camera build)

**Other:**
- FATFS Long Filename: Enabled
- Camera PSRAM DMA: Not set (uses non-PSRAM DMA path)

---

## 2. GPIO Allocation Table

### 2.1 Current Used GPIOs

| Function | GPIO | Signal Direction | Used By | Conflict |
|----------|-----|-----------------|---------|----------|
| Camera SIOD (I2C SDA) | 4 | Input/Output | Camera | None |
| Camera SIOC (I2C SCL) | 5 | Input/Output | Camera | None |
| Camera VSYNC | 6 | Input | Camera | None |
| Camera HREF | 7 | Input | Camera | None |
| Camera XCLK | 15 | Output | Camera | None |
| Camera PCLK | 13 | Input | Camera | None |
| Camera D0 / Y2 | 11 | Input | Camera | None |
| Camera D1 / Y3 | 9 | Input | Camera | None |
| Camera D2 / Y4 | 8 | Input | Camera | None |
| Camera D3 / Y5 | 10 | Input | Camera | None |
| Camera D4 / Y6 | 12 | Input | Camera | None |
| Camera D5 / Y7 | 18 | Input | Camera | None |
| Camera D6 / Y8 | 17 | Input | Camera | None |
| Camera D7 / Y9 | 16 | Input | Camera | None |
| Camera PWDN | -1 | Output | Camera | Not wired |
| Camera RESET | -1 | Output | Camera | Not wired |
| SD CLK | 39 | Output | SD Card | None |
| SD CMD | 38 | Input/Output | SD Card | None |
| SD D0 | 40 | Input/Output | SD Card | None |
| USB D- | 19 | USB | USB Serial | Reserved |
| USB D+ | 20 | USB | USB Serial | Reserved |
| BOOT | 0 | Input | Boot | Reserved |
| STRAP | 45 | Input | Boot | Reserved |
| PSRAM CS | 26 | Output | PSRAM | Reserved |
| PSRAM CLK | 30 | Output | PSRAM | Reserved |

### 2.2 TFT and Button GPIOs - POSTPONED

**Status:** POSTPONED - Hardware not available

**Future Available GPIOs (subject to board verification when hardware arrives):**

| GPIO | Availability | Notes | Potential Use |
|------|--------------|-------|----------------|
| 14 | Likely available | Not used by camera, SD, USB, PSRAM | Button |
| 21 | Likely available | Not used by camera, SD, USB, PSRAM | Button |
| 35 | Likely available | Input-only | Button |
| 36 | Likely available | Input-only | Button |
| 37 | Likely available | Input-only | Button |
| 41 | Likely available | Input-only | Button |
| 42 | Likely available | Input-only | Button |
| 47 | Likely available | Input-only | Button |
| 48 | Likely available | Input-only | Button |

**For TFT SPI (needs 4-6 GPIOs minimum) - TBD when hardware arrives:**
- SCLK, MOSI, CS, DC, RESET, Backlight
- Cannot use GPIOs 0, 45 (boot straps)
- Cannot use camera pins (4,5,6,7,8,9,10,11,12,13,15,16,17,18)
- Cannot use SD pins (38,39,40)
- Cannot use USB pins (19,20)
- Cannot use PSRAM pins (26,30)

**Decision:** Do not assign TFT or button GPIOs now. Implement Serial Monitor UI first.

---

## 3. Serial Monitor UI (Current Phase)

### 3.1 Serial Monitor UI Requirements

**Status:** ✅ IMPLEMENTATION PRIORITY

**Objective:** Use Serial Monitor as temporary UI until TFT hardware is available.

**Serial Interface:**
- Baud rate: 115200
- Commands via UART (USB Serial JTAG)
- Menu-driven interface
- Status output for all operations

### 3.2 Serial Monitor Interface Design

**Startup Screen:**
```
================================
 COTTON DISEASE IDENTIFICATION
================================

Camera       : READY
SD Card      : READY
ESP-DL Model : LOADED
Wi-Fi        : CONNECTED
Gemini       : AVAILABLE

Select Operation:

1. Manual Mode
2. Automatic Mode
3. Settings
4. System Status
5. Inspection History

Enter option:
```

**Manual Mode:**
```
MANUAL INSPECTION STARTED

Press C to capture image.

Image 1/5: CAPTURED
Image 2/5: CAPTURED
Image 3/5: CAPTURED
Image 4/5: CAPTURED
Image 5/5: CAPTURED

Starting AI processing...

Local AI Result:
Predicted Disease: [CLASS]
Status: [VALIDATION STATUS]

Gemini Analysis: [RESULT / UNAVAILABLE]

Inspection completed.
```

**Automatic Mode:**
```
AUTOMATIC MODE

Enter capture interval:
1. 1 minute
2. 2 minutes
3. 3 minutes
4. Custom

Enter option: 2

Capturing Image 1/5...
Capturing Image 2/5...
Capturing Image 3/5...
Capturing Image 4/5...
Capturing Image 5/5...

Starting AI processing...
```

**Settings:**
```
SETTINGS

1. Automatic capture interval
2. Number of images per inspection
3. Wi-Fi configuration
4. Gemini enable/disable
5. Back

Enter option:
```

**System Status:**
```
SYSTEM STATUS

Camera: [READY/NOT READY]
SD Card: [MOUNTED/NOT MOUNTED] [Free space]
ESP-DL Model: [LOADED/NOT LOADED]
Wi-Fi: [CONNECTED/DISCONNECTED] [SSID]
Gemini: [AVAILABLE/UNAVAILABLE]

Free Internal RAM: [XXX] KB
Free PSRAM: [XXX] KB
```

**Inspection History:**
```
INSPECTION HISTORY

ID  Date       Time   Local Result    Gemini Status
001 2026-11-03 15:30  Bacterial_Blight AVAILABLE
002 2026-11-03 16:45  Healthy_Leaf     UNAVAILABLE
...

Press M for main menu.
```

### 3.3 UI Abstraction Layer

**Critical Design Decision:**
The Serial Monitor and future TFT interface must use the same inspection-control logic.

**Architecture:**
```
Application Control Layer (Shared)
├─ start_inspection(mode, interval)
├─ capture_image()
├─ cancel_inspection()
├─ get_system_status()
├─ get_inspection_history()
└─ configure_setting(key, value)

UI Interfaces (Pluggable)
├─ Serial Monitor UI (Current)
│   └─ Calls Application Control Layer
└─ TFT + Button UI (Future)
    └─ Calls Application Control Layer
```

**Benefit:** When TFT hardware arrives, only the UI interface layer needs to be added. The camera, scheduler, AI, storage, and Gemini modules will not need to be rewritten.

### 3.4 Future TFT Display (POSTPONED)

**Status:** POSTPONED - Hardware not available

**When hardware arrives:**
1. Identify TFT controller
2. Integrate esp_lcd driver
3. Implement TFT UI interface layer
4. Implement button driver
5. Replace Serial Monitor UI calls with TFT UI calls
6. No changes to core application logic

---

## 4. Task and Scheduler Architecture

### 4.1 Current Architecture

**Current:** Single-task, single-core, sequential execution in `app_main()`

```
app_main():
  ├─ Initialize SD
  ├─ Load model
  ├─ Phase 4 model test
  ├─ Phase 5 benchmark
  ├─ Phase 6.1 camera test
  ├─ Phase 6.2 preprocessing validation
  ├─ Phase 6.3 inference test
  ├─ Phase 6.3A camera stability
  └─ Phase 6.4 result storage
```

### 4.2 Recommended Task Architecture (Serial Monitor Phase)

**Option 1: Single-Task with Serial Command Handler (Simpler for v1)**

```
Main Task:
├─ Initialize all components (SD, camera, model, Wi-Fi)
├─ Start Serial command handler
├─ Process commands:
│   ├─ Manual capture (trigger by 'C' command)
│   ├─ Automatic capture (timer-based)
│   ├─ Settings (configuration)
│   ├─ Status (diagnostic output)
│   └─ History (list inspections)
└─ Yield to other FreeRTOS tasks
```

**Option 2: Multi-Task with Queues (Scalable for v2)**

**Independent Tasks:**

1. **Main Task** (Priority: Medium)
   - Orchestrates inspection workflow
   - Manages Serial command parsing
   - Coordinates other tasks

2. **Camera Task** (Priority: High)
   - Captures images from OV3660
   - Releases frame buffers immediately
   - Non-blocking capture
   - Driven by trigger from main task

3. **Preprocessing Task** (Priority: High)
   - JPEG decode
   - Resize to 224x224
   - ImageNet normalization
   - INT8 quantization
   - Queue results for inference

4. **Inference Task** (Priority: High)
   - Runs ESP-DL model
   - Returns predictions
   - Non-blocking (can be on same core as camera if pipelined)

5. **Serial UI Task** (Priority: Medium)
   - Handles UART input
   - Parses commands
   - Outputs status
   - Must remain responsive during operations

6. **Storage Task** (Priority: Low)
   - Saves JPEG to SD
   - Saves JSON results
   - Writes can be batched
   - Non-blocking

7. **Network Task** (Priority: Low)
   - Wi-Fi connection management
   - Gemini API communication
   - Upload/sync when available
   - Never blocks local operations

**Synchronization:**
- FreeRTOS queues for image data and results
- Task notifications for triggers
- Mutexes for shared resources (SD card, camera)

**Recommendation for v1:** Start with single-task with command handler. Move to multi-task if performance demands it.

---

## 5. Gemini API Integration Architecture

### 5.1 Security Requirements

**Requirement:** Do not hardcode Gemini API key in firmware.

**Problem:** API key embedded in firmware can be extracted from device or binary.

### 5.2 Recommended Architecture

**Option 1: Authenticated Lightweight Cloud Proxy (Recommended)**

```
ESP32-S3
|
| HTTPS request (JPEG image + device auth)
v
Lightweight Proxy Server
├─ Stores Gemini API key securely (server-side environment variable)
├─ Authenticates device requests (device token or certificate)
├─ Validates payload (image size, format)
├─ Enforces rate limiting
├─ Forwards to Gemini API
└─ Returns analysis to ESP32
```

**Authentication Options:**
- Device token (Bearer token in Authorization header)
- Mutual TLS (client certificate)
- API key per device (rotatable)

**Proxy Implementation:**
- Can be built into existing FastAPI server
- Endpoints:
  - `POST /api/v1/gemini/analyze` (upload image, get analysis)
- Stores Gemini API key in `.env` (not in git)
- Request validation, TLS verification, error handling

**Option 2: Direct ESP32-to-Gemini (Not Recommended Without Approval)**

- Requires storing API key in NVS (still extractable)
- Or requires user to enter API key via TFT (poor UX)
- Risk of API key exposure
- Must be approved before choosing

### 5.3 Network Communication

**Protocol:** HTTPS (TLS 1.2+)

**ESP-IDF Component:** `esp_http_client` with `esp_tls`

**Flow:**
1. Check Wi-Fi connectivity
2. If connected and Gemini enabled:
   - Read JPEG from SD
   - Create HTTPS request to proxy
   - Send image (multipart or base64)
   - Receive JSON response
   - Parse and validate response
   - Save to inspection record
3. If unavailable:
   - Mark Gemini as unavailable in result
   - Do not block local AI

**Timeout Handling:**
- Connection timeout: 15 seconds
- Read timeout: 30 seconds
- On timeout: Save error, don't retry immediately
- Retry on next inspection if still unsynced

---

## 6. Model Output Saturation Issue

### 6.1 Current Status

**Status:** ⚠️ UNRESOLVED (Workstream B)

**Observation:**
- All 10 Phase 6.4 inspections predicted "Bacterial_Blight"
- Raw INT8 outputs show saturation: `[65, 127, -128, -128, 109]`
- Class 1 (Bacterial_Blight) saturates at 127
- Classes 2 and 3 saturate at -128
- This pattern appears in all previous runs

**Impact:**
- Model predictions may not be reliable
- Cannot treat predictions as production-accurate
- Confidence scores are uncalibrated
- Model output interpretation needs investigation

### 6.2 Required Investigation (Workstream B)

Before treating predictions as reliable, verify:
1. Input preprocessing
   - RGB channel order (RGB vs BGR from JPEG decoder)
   - Resize implementation (stretch vs crop)
   - Bilinear kernel/antialias differences
2. ImageNet normalization
   - Mean/std values are correct
   - Applied in correct order
3. INT8 quantization parameters
   - Scale and zero-point are correct
   - Input tensor values before quantization
4. Output tensor interpretation
   - Output exponent is correct
   - Dequantization formula is correct
   - Are outputs logits or probabilities?
5. ESP-DL kernel behavior
   - TIE728 kernel patch is applied correctly
   - Kernel operation matches PC-side reference
6. PC vs ESP32-S3 inference consistency
   - Compare outputs on identical test inputs
   - Identify discrepancies

**Do not hide this issue by:**
- Changing display confidence values
- Inventing prediction percentages
- Assuming saturation is "normal"

---

## 7. Expected Five-Image Local Processing Time

### 7.1 Measured Timings (from Phase 6.4)

| Operation | Average Time | Notes |
|-----------|--------------|-------|
| Camera capture | 7.91 ms | Single frame buffer, JPEG quality 10 |
| JPEG decode | ~103 ms | 800x600 → RGB888 |
| Resize | ~369 ms | 800x600 → 224x224, bilinear |
| Quantization | ~20 ms | ImageNet normalize → INT8 |
| Preprocessing total | ~493 ms | decode + resize + quantize |
| ESP-DL inference | ~294 ms | Single-core, 160 MHz |
| **Total per image** | **~795 ms** | capture + preprocess + inference |

### 7.2 Five-Image Pipeline Time Estimates

**Sequential (no pipelining):**
- 5 images × 795 ms = ~3.98 seconds
- Plus SD writes and overhead: ~4.5-5 seconds

**Pipelined (capture overlaps with processing):**
- Capture 5 images: ~40 ms (7.91 ms × 5)
- Process 5 images: ~3.98 seconds
- Total after last capture: ~2-3 seconds (some processing already done)

**Recommendation:**
- Start with sequential for simplicity
- Optimize to pipelined if performance is critical
- Measure actual timings after integration

### 7.3 SD Card Write Time

- JPEG save: ~100-200 ms per image (16-50 KB)
- JSON save: ~50-100 ms per inspection
- Total SD overhead: ~1-2 seconds for 5 images

---

## 8. SD Card Storage Structure

### 8.1 Current Structure (Phase 6.4)

```
/sdcard/
├── plant_ai/
│   ├── model/
│   │   └── cotton_disease_espdl_w8a8_optimized.espdl
│   ├── images/
│   │   ├── inspection_001.jpg
│   │   ├── inspection_002.jpg
│   │   └── ...
│   ├── results/
│   │   ├── inspection_001.json
│   │   ├── inspection_002.json
│   │   └── ...
│   └── test/
│       ├── phase62_source.jpg
│       ├── phase62_tensor_int8.bin
│       ├── phase62_resized_rgb.bin
│       └── phase62_stats.txt
```

### 8.2 Recommended Structure for Five-Image Inspection System

```
/sdcard/
├── plant_ai/
│   ├── model/
│   │   └── cotton_disease_espdl_w8a8_optimized.espdl
│   ├── inspections/
│   │   ├── inspection_0001/
│   │   │   ├── image_01.jpg
│   │   │   ├── image_02.jpg
│   │   │   ├── image_03.jpg
│   │   │   ├── image_04.jpg
│   │   │   ├── image_05.jpg
│   │   │   └── results.json
│   │   ├── inspection_0002/
│   │   │   └── ...
│   │   └── ...
│   └── config/
│       └── settings.json (NVS backup)
```

**Results.json Fields:**
- Inspection ID
- Date and time
- Operating mode (manual/auto)
- Capture interval (if auto)
- Image filenames
- Local AI predictions for each image
- Model confidence (if calibrated)
- Overall local result
- Gemini result (if available)
- Gemini availability/status
- Local/Gemini agreement status
- Capture, preprocessing, inference timings
- Errors or warnings

---

## 9. Exact Implementation Sequence and Dependencies

### 9.1 Phase Dependencies (Revised for Serial Monitor First)

```
Phase 1: Read-Only Audit (THIS PHASE)
├─ Inspect existing code
├─ Document architecture
├─ Identify GPIO conflicts
└─ Wait for approval

Phase 2: Local AI Correctness (Workstream B - CRITICAL)
├─ Investigate output saturation
├─ Validate all five classes
├─ Compare PC vs ESP32-S3 inference
├─ Measure pipeline
└─ Must complete before displaying predictions

Phase 3: Serial Monitor UI (NEW - CURRENT PRIORITY)
├─ Implement Serial command handler
├─ Add inspection control layer
├─ Implement Manual Mode (serial commands)
├─ Implement Automatic Mode (timer-based)
├─ Add Settings menu
├─ Add System Status output
├─ Add Inspection History listing
└─ Ensure UI abstraction for future TFT

Phase 4: Five-Image Inspection Scheduler
├─ Implement Manual Mode capture logic
├─ Implement Automatic Mode with interval
├─ Add interval configuration (1/2/3/custom minutes)
├─ Save settings to NVS
└─ Test five-image workflow

Phase 5: Local AI and Result Display
├─ Integrate validated ESP-DL (after Phase 2)
├─ Display individual predictions via Serial
├─ Implement aggregation method (majority vote)
├─ Display final results via Serial
└─ Display uncertain results honestly

Phase 6: Updated Storage Structure
├─ Implement inspection-based storage
├─ Save five images per inspection
├─ Save comprehensive results.json
├─ Implement inspection history
└─ Test recovery from interruption

Phase 7: Wi-Fi Integration
├─ Implement Wi-Fi manager (esp_wifi)
├─ Add connection handling
├─ Add reconnection logic
└─ Test offline operation

Phase 8: Gemini Integration (After Phase 2)
├─ Develop HTTPS proxy (server-side)
├─ Integrate ESP32 HTTPS client
├─ Send images for analysis
├─ Parse and validate response
└─ Test offline fallback

Phase 9: Complete System Testing (Serial Monitor)
├─ Test all phases end-to-end
├─ Verify offline operation
├─ Test network timeout/recovery
├─ Validate performance
└─ Create validation report

Phase 10: TFT Display Integration (POSTPONED - Hardware Not Available)
├─ Identify TFT controller
├─ Select display driver
├─ Integrate with ESP-IDF
├─ Test SPI communication
└─ Verify screen resolution

Phase 11: Four-Button Interface (POSTPONED - Hardware Not Available)
├─ Implement button drivers
├─ Add debouncing
├─ Implement navigation
├─ Build main menu
└─ Test all buttons

Phase 12: Final System Testing (TFT + Buttons)
├─ Test all phases end-to-end
├─ Verify offline operation
├─ Test network timeout/recovery
└─ Validate performance
```

### 9.2 Critical Path

**Critical:** Phase 2 (Model Correctness) must complete before Phase 5 (Result Display) because we cannot display reliable predictions without validating the model output.

**Immediate Priority:** Phase 3 (Serial Monitor UI) + Phase 4 (Inspection Scheduler) - These are the current development targets.

**Parallel:** Phase 7 (Wi-Fi) can proceed after Phase 4 if needed.

**Sequential:** Phase 2 → Phase 5 → Phase 6 → Phase 8 → Phase 9

**Postponed:** Phase 10 (TFT) and Phase 11 (Buttons) until hardware arrives

---

## 10. Unresolved Hardware Dependencies

### 10.1 TFT Display (POSTPONED)

**Status:** POSTPONED - Hardware not available

**Required When Hardware Arrives:**
1. Inspect TFT module markings
2. Identify controller chip
3. Verify resolution
4. Confirm pinout and electrical requirements
5. Confirm available GPIOs on the board

**Current Action:** None - proceed with Serial Monitor UI

### 10.2 Button GPIOs (POSTPONED)

**Status:** POSTPONED - Hardware not available

**Required When Hardware Arrives:**
1. Inspect board schematic or photographs
2. Confirm available GPIOs
3. Identify button header location

**Current Action:** None - proceed with Serial Monitor UI

### 10.3 Power Requirements

**Current:** Only camera + ESP32 + SD card (already tested and working)

**Future:** When TFT arrives, need to verify:
- Total current draw with TFT backlight
- Whether power supply can handle camera + TFT + ESP32
- Backlight current consumption

---

## 11. Risks and Mitigations

### 11.1 Memory Constraints

**Risk:** Adding TFT, UI, and network may exceed available memory.

**Current Memory (Phase 6.4):**
- Free internal RAM: ~265 KB
- Free PSRAM: ~5.9 MB

**Mitigation:**
- Use PSRAM for frame buffers and UI buffers
- Keep UI minimal (no LVGL if possible)
- Use fonts sparingly
- Profile memory after each phase

### 11.2 GPIO Conflicts

**Risk:** TFT or button GPIOs may conflict with camera, SD, or reserved pins.

**Mitigation:**
- Document all used GPIOs before assigning new ones
- Verify board routing before implementation
- Use static_assert in code to catch conflicts

### 11.3 Performance

**Risk:** TFT updates may block camera capture or inference.

**Mitigation:**
- Use separate task for UI
- Update display asynchronously
- Keep UI render time < 50 ms
- Yield CPU during long operations

### 11.4 Model Saturation

**Risk:** Model outputs are unreliable due to saturation.

**Mitigation:**
- Complete Workstream B investigation
- Do not claim confidence until validated
- Display raw outputs honestly
- Mark results as uncertain if unclear

---

## 12. Deliverables

### 12.1 This Phase (Phase 1)

✅ `REVISED_HARDWARE_FIRMWARE_ARCHITECTURE.md` (this document)

### 12.2 Final System (After All Phases)

- One consolidated ESP-IDF production firmware project
- Working OV3660 camera integration
- Working SD card storage
- Working 2.8-inch SPI TFT interface
- Four-button navigation
- Manual inspection mode
- Automatic inspection mode
- Configurable automatic capture interval
- Validated local ESP-DL disease identification
- Gemini cloud image analysis
- Secure API-key handling
- Local and cloud result display
- Inspection history
- Offline functionality
- Complete source code and configuration
- Hardware setup and GPIO documentation
- Build, flash, and testing instructions
- Final performance and validation report

---

## 13. Approval Required

Before proceeding to Phase 3 (Serial Monitor UI), approve:

1. **Architecture approach:** Single-task with Serial command handler vs multi-task with queues
2. **UI abstraction layer:** Application control layer shared between Serial Monitor and future TFT
3. **Storage structure:** Proposed inspection-based structure with five images per inspection
4. **Phase sequence:** Phase 2 (Model Correctness) before Phase 5 (Result Display)
5. **Postponement plan:** TFT and button integration postponed until hardware arrives

---

**Phase 1 Status:** ✅ COMPLETE - WAITING FOR APPROVAL
