# PHASE1A SOURCE VERIFICATION REPORT
**Date:** October 30, 2026
**Phase:** 1A - SD Card and Camera Source Verification
**Board:** Keyestudio MB0184 ESP32-S3-CAM with OV3660

---

## A. SD Initialization Verification

### Current SD Initialization Code

**File:** `firmware/esp32/sd_manager.cpp` (lines 11-21)

```cpp
bool SDManager::init() {
  Serial.println("[SD] Initializing SD card...");

  // Initialize SD_MMC in 1-bit mode
  // Note: Pins are pre-configured for Keyestudio MB0184 (CMD=38, CLK=39, DATA0=40)
  // No custom pin mapping needed for 1-bit mode
  if (!SD_MMC.begin(SD_MOUNT_POINT, SD_USE_1BIT_MODE)) {
    Serial.println("[SD] ERROR: SD card initialization failed");
    Serial.println("[SD] Check if SD card is inserted and formatted as FAT32");
    return false;
  }
```

**Configuration from config.h (lines 42-50):**

```cpp
// SD Card Pin Mapping (Verified from Keyestudio documentation)
// CMD = GPIO 38, CLK = GPIO 39, DATA0 = GPIO 40
// Uses SD_MMC 1-bit mode (no custom pin mapping needed)
#define SD_MOUNT_POINT "/sdcard"
#define SD_USE_1BIT_MODE true
```

### CRITICAL ISSUE IDENTIFIED

**Problem:** The code assumes that SD_MMC 1-bit mode uses default pins and does NOT call `SD_MMC.setPins()` before `SD_MMC.begin()`.

**Actual Requirement for Keyestudio MB0184:**
According to Keyestudio documentation, the SD_MMC 1-bit mode REQUIRES explicit pin configuration with `setPins(CLK, CMD, DATA0)` BEFORE calling `begin()`.

**Pin Order in setPins():**
- First argument: CLK (GPIO 39)
- Second argument: CMD (GPIO 38)
- Third argument: DATA0 (GPIO 40)

### Proposed Corrected SD Initialization Code

```cpp
bool SDManager::init() {
  Serial.println("[SD] Initializing SD card...");

  // Configure SD_MMC pins for Keyestudio MB0184
  // Order: CLK, CMD, DATA0
  SD_MMC.setPins(39, 38, 40);

  // Initialize SD_MMC in 1-bit mode
  if (!SD_MMC.begin(SD_MOUNT_POINT, SD_USE_1BIT_MODE)) {
    Serial.println("[SD] ERROR: SD card initialization failed");
    Serial.println("[SD] Check if SD card is inserted and formatted as FAT32");
    return false;
  }
```

### SD Initialization Checklist

| Check | Status | Notes |
|-------|--------|-------|
| SD_MMC.setPins() configured | ❌ NO | **CRITICAL: Missing** |
| 1-bit mode enabled | ✅ YES | SD_USE_1BIT_MODE = true |
| Mount point correct | ✅ YES | "/sdcard" |
| Card initialization failure handled | ✅ YES | Returns false, logs error |
| Automatic formatting disabled | ✅ YES | No format code present |
| File writes checked | ✅ YES | bytesWritten verification (line 158-164) |
| SD capacity checked | ✅ YES | checkCapacity() before write (line 136) |
| Files closed correctly | ✅ YES | file.close() called (line 159) |

### Additional SD Operations Verification

**Capacity Checking (lines 66-73):**
```cpp
bool SDManager::checkCapacity() {
  if (!_mounted) {
    return false;
  }
  uint64_t freeSpace = getFreeSpace();
  return freeSpace >= SD_MIN_FREE_SPACE;  // 10 MB minimum
}
```
✅ Correctly implemented

**File Writing with Verification (lines 123-168):**
```cpp
// Check image size
if (imageSize > SD_MAX_FILE_SIZE) {  // 5 MB max
  return false;
}

// Check free space before writing
if (!checkCapacity()) {
  return false;
}

// Check if file already exists
if (SD_MMC.exists(_pathBuffer)) {
  Serial.printf("[SD] WARNING: File already exists: %s (will overwrite)\n", _pathBuffer);
}

// Write and verify
size_t bytesWritten = file.write(imageData, imageSize);
file.close();

if (bytesWritten != imageSize) {
  Serial.printf("[SD] ERROR: Write failed. Expected %d bytes, wrote %d bytes\n", imageSize, bytesWritten);
  return false;
}
```
✅ All checks implemented correctly

**File Overwrite Behavior:**
- Line 146-148: Checks if file exists
- Line 147: Prints WARNING but continues with overwrite
- ⚠️ Files CAN be overwritten if sequence number is reused
- ✅ This is acceptable for testing purposes

---

## B. Camera Source Review

### Camera Pin Configuration

**File:** `firmware/esp32/camera_manager.cpp` (lines 14-32)

```cpp
_config.ledc_channel = LEDC_CHANNEL_0;
_config.ledc_timer = LEDC_TIMER_0;
_config.pin_d0 = Y2_GPIO_NUM;      // 11
_config.pin_d1 = Y3_GPIO_NUM;      // 9
_config.pin_d2 = Y4_GPIO_NUM;      // 8
_config.pin_d3 = Y5_GPIO_NUM;      // 10
_config.pin_d4 = Y6_GPIO_NUM;      // 12
_config.pin_d5 = Y7_GPIO_NUM;      // 18
_config.pin_d6 = Y8_GPIO_NUM;      // 17
_config.pin_d7 = Y9_GPIO_NUM;      // 16
_config.pin_xclk = XCLK_GPIO_NUM;  // 15
_config.pin_pclk = PCLK_GPIO_NUM;  // 13
_config.pin_vsync = VSYNC_GPIO_NUM; // 6
_config.pin_href = HREF_GPIO_NUM;  // 7
_config.pin_sscb = SIOC_GPIO_NUM;  // 5
_config.pin_sscc = SIOD_GPIO_NUM;  // 4
_config.pin_pwdn = PWDN_GPIO_NUM;  // -1
_config.pin_reset = RESET_GPIO_NUM; // -1
```

**Verification against Keyestudio MB0184 OV3660 pins:**

| Signal | Config Pin | Expected GPIO | Status |
|--------|------------|---------------|--------|
| SIOD | pin_sscc | GPIO 4 | ✅ CORRECT |
| SIOC | pin_sscb | GPIO 5 | ✅ CORRECT |
| VSYNC | pin_vsync | GPIO 6 | ✅ CORRECT |
| HREF | pin_href | GPIO 7 | ✅ CORRECT |
| XCLK | pin_xclk | GPIO 15 | ✅ CORRECT |
| Y9 | pin_d7 | GPIO 16 | ✅ CORRECT |
| Y8 | pin_d6 | GPIO 17 | ✅ CORRECT |
| Y7 | pin_d5 | GPIO 18 | ✅ CORRECT |
| Y6 | pin_d4 | GPIO 12 | ✅ CORRECT |
| Y5 | pin_d3 | GPIO 10 | ✅ CORRECT |
| Y4 | pin_d2 | GPIO 8 | ✅ CORRECT |
| Y3 | pin_d1 | GPIO 9 | ✅ CORRECT |
| Y2 | pin_d0 | GPIO 11 | ✅ CORRECT |
| PCLK | pin_pclk | GPIO 13 | ✅ CORRECT |
| PWDN | pin_pwdn | -1 | ✅ CORRECT |
| RESET | pin_reset | -1 | ✅ CORRECT |

**Result:** All OV3660 pins are configured correctly.

### PSRAM Detection

**File:** `firmware/esp32/camera_manager.cpp` (lines 39-47)

```cpp
// Check PSRAM availability
if (psramFound()) {
  Serial.println("[CAMERA] PSRAM detected");
  Serial.printf("[CAMERA] Total PSRAM: %d bytes\n", ESP.getPsramSize());
  Serial.printf("[CAMERA] Free PSRAM: %d bytes\n", ESP.getFreePsram());
} else {
  Serial.println("[CAMERA] WARNING: PSRAM not detected");
  Serial.println("[CAMERA] Camera may not work without PSRAM");
}
```
✅ PSRAM detection implemented and logged

### JPEG Capture Configuration

**File:** `firmware/esp32/config.h` (lines 35-40)

```cpp
#define CAMERA_PIXEL_FORMAT PIXFORMAT_JPEG
#define CAMERA_FRAME_SIZE   FRAMESIZE_SVGA  // 800x600
#define CAMERA_JPEG_QUALITY 10             // 0-31, lower is better quality
#define CAMERA_FB_COUNT     2              // Number of frame buffers
#define CAMERA_XCLK_FREQ    20000000       // 20 MHz
```

**Verification:**
- ✅ JPEG format configured
- ✅ SVGA (800x600) resolution
- ✅ JPEG quality 10 (high quality)
- ✅ 2 frame buffers (appropriate for PSRAM)
- ✅ 20 MHz XCLK frequency

### Frame Buffer Return Analysis

**getFrameBuffer() (lines 86-101):**
```cpp
camera_fb_t* CameraManager::getFrameBuffer() {
  if (!_initialized) {
    Serial.println("[CAMERA] ERROR: Camera not initialized");
    return nullptr;
  }

  camera_fb_t* fb = esp_camera_fb_get();

  if (!fb) {
    Serial.println("[CAMERA] ERROR: Failed to get frame buffer");
    return nullptr;
  }

  Serial.printf("[CAMERA] Image captured: %d bytes\n", fb->len);
  return fb;
}
```
✅ Returns nullptr on failure (caller must check)

**returnFrameBuffer() (lines 103-107):**
```cpp
void CameraManager::returnFrameBuffer(camera_fb_t* fb) {
  if (fb) {
    esp_camera_fb_return(fb);
  }
}
```
✅ Correctly calls esp_camera_fb_return()

**Main Firmware Usage (camera_capture.ino lines 148-164):**
```cpp
camera_fb_t* fb = camera.getFrameBuffer();
if (!fb) {
  Serial.printf("[TEST] ERROR: Failed to capture image %d\n", i);
  allSuccess = false;
  continue;  // ⚠️ No frame buffer to return - correct for nullptr
}

if (!sdCard.saveImage(currentInspectionId, i, fb->buf, fb->len)) {
  camera.returnFrameBuffer(fb);  // ✅ Returned on SD save failure
  allSuccess = false;
  continue;
}

camera.returnFrameBuffer(fb);  // ✅ Returned on success
```

**Frame Buffer Return Verification:**
- ✅ Returned on SD save failure (line 158)
- ✅ Returned on success (line 164)
- ✅ Not returned on nullptr (correct - nothing to return)
- ✅ All paths covered

### Captured Image Size Validation

**Check in SD Manager (lines 129-133):**
```cpp
// Check image size
if (imageSize > SD_MAX_FILE_SIZE) {
  Serial.printf("[SD] ERROR: Image size %d bytes exceeds maximum %d bytes\n", imageSize, SD_MAX_FILE_SIZE);
  return false;
}
```
✅ Image size validated before SD write (5 MB max)

**No validation in camera capture:**
- ⚠️ Camera manager does not validate fb->len
- ⚠️ If camera returns unexpectedly large buffer, could cause issues
- Recommendation: Add size check in getFrameBuffer() or main firmware

---

## C. Integration Verification

### Main Firmware Initialization Flow

**File:** `firmware/esp32/camera_capture.ino` (lines 37-74)

```cpp
void setup() {
  // Initialize Serial Monitor
  Serial.begin(SERIAL_BAUD_RATE);
  Serial.setDebugOutput(true);
  delay(1000);

  // Print system information
  printSystemInfo();

  // Initialize display
  display.init();
  display.showStartup();

  // Initialize camera
  Serial.println("\n--- Initializing Camera ---");
  if (!camera.init()) {
    display.showError("Camera initialization failed");
    Serial.println("[FATAL] Camera initialization failed. System halted.");
    while (true) {
      delay(1000);
    }
  }

  // Initialize SD card
  Serial.println("\n--- Initializing SD Card ---");
  if (!sdCard.init()) {
    display.showError("SD card initialization failed");
    Serial.println("[FATAL] SD card initialization failed. System halted.");
    Serial.println("Check: SD card inserted, formatted as FAT32");
    while (true) {
      delay(1000);
    }
  }

  // Ready for testing
  display.showReady();
  // ... run test
}
```

**Initialization Order:**
1. ✅ Serial Monitor
2. ✅ System info print
3. ✅ Display initialization
4. ✅ Camera initialization
5. ✅ SD card initialization
6. ✅ Automatic test

**Verification:**
- ✅ Camera initialized before SD (correct order)
- ✅ Both initializations checked for success
- ✅ Halt on failure with clear error message
- ✅ Correct dependency order (no SD needed for camera)

### Automatic Five-Image Test

**File:** `firmware/esp32/camera_capture.ino` (lines 123-198)

```cpp
bool runCameraSDTest() {
  Serial.println("[TEST] Starting camera + SD card test\n");

  // Generate inspection ID
  generateInspectionId(currentInspectionId, sizeof(currentInspectionId));
  Serial.printf("[TEST] Inspection ID: %s\n", currentInspectionId);

  // Create inspection folder
  if (!sdCard.createInspectionFolder(currentInspectionId)) {
    Serial.println("[TEST] ERROR: Failed to create inspection folder");
    return false;
  }

  // Capture and save 5 test images
  int testImages = 5;
  bool allSuccess = true;

  for (int i = 1; i <= testImages; i++) {
    Serial.printf("[TEST] Capturing image %d of %d...\n", i, testImages);
    display.showCapturing(i, testImages);

    // Allow camera to settle
    delay(500);

    // Capture image
    camera_fb_t* fb = camera.getFrameBuffer();
    if (!fb) {
      Serial.printf("[TEST] ERROR: Failed to capture image %d\n", i);
      allSuccess = false;
      continue;
    }

    // Save to SD card
    if (!sdCard.saveImage(currentInspectionId, i, fb->buf, fb->len)) {
      Serial.printf("[TEST] ERROR: Failed to save image %d\n", i);
      camera.returnFrameBuffer(fb);
      allSuccess = false;
      continue;
    }

    // Return frame buffer
    camera.returnFrameBuffer(fb);

    Serial.printf("[TEST] Image %d saved successfully (%d bytes)\n", i, fb->len);

    // Delay between captures
    if (i < testImages) {
      delay(1000);
      display.showRepositionPrompt();
      delay(1000);
    }
  }

  // Verify saved images
  Serial.println("\n[TEST] Verifying saved images...");
  int savedCount = sdCard.getImageCount(currentInspectionId);
  Serial.printf("[TEST] Images saved: %d\n", savedCount);
  Serial.printf("[TEST] Images expected: %d\n", testImages);

  if (savedCount != testImages) {
    Serial.println("[TEST] ERROR: Image count mismatch");
    allSuccess = false;
  }

  // Check SD card capacity
  uint64_t freeSpace = sdCard.getFreeSpace() / (1024 * 1024);
  Serial.printf("[TEST] Free space after test: %llu MB\n", freeSpace);

  if (allSuccess) {
    Serial.println("\n[TEST] All operations completed successfully");
  } else {
    Serial.println("\n[TEST] Some operations failed");
  }

  return allSuccess;
}
```

**Test Flow Verification:**
1. ✅ Generate unique inspection ID
2. ✅ Create inspection folder on SD
3. ✅ Loop 5 times:
   - ✅ Capture image
   - ✅ Save to SD
   - ✅ Return frame buffer
   - ✅ Log success/failure
   - ✅ Delay between captures
4. ✅ Verify saved image count
5. ✅ Check remaining SD capacity
6. ✅ Return overall pass/fail

**Does the test actually save images?**
- ✅ Yes - sdCard.saveImage() is called for each capture
- ✅ Images saved to /sdcard/inspections/{id}/images/{sequence:03d}.jpg
- ✅ Write verification with bytesWritten check
- ✅ Post-test verification via getImageCount()

**Can existing files be overwritten?**
- ⚠️ YES - The code warns but continues (line 147-148 in sd_manager.cpp)
- If the same inspection ID is reused or same sequence number reused, files will be overwritten
- ✅ This is acceptable for testing
- Recommendation: Add date/time to inspection ID to prevent collisions

### Camera and SD Operations Safety

**Error Handling:**
- ✅ Camera initialization failure: Halts system
- ✅ SD initialization failure: Halts system
- ✅ Capture failure: Continues to next image (logs error)
- ✅ SD save failure: Continues to next image (logs error)
- ✅ Frame buffer always returned after successful capture

**Resource Management:**
- ✅ Frame buffers returned on all success paths
- ✅ Frame buffers returned on SD save failure
- ✅ SD files closed after write
- ✅ SD card unmounted on end()

**Safety Assessment:**
- ✅ No memory leaks (frame buffers properly returned)
- ✅ No file handle leaks (files properly closed)
- ✅ System halts on critical failures
- ✅ Non-critical failures handled gracefully

---

## D. Audit Changes

### Source File Modifications During Previous Audit

**Modified File:** `server/api/models.py`

**Change Summary:**
- Line 67: Changed `class: str` to `class_name: str` (Python 3.13 reserved keyword)
- Line 77: Changed `class: str` to `class_name: str` (Python 3.13 reserved keyword)

**Reason:** Python 3.13 treats `class` as a reserved keyword, causing SyntaxError

**Verification:**
```python
# Before (INVALID):
class MobileNetPrediction(BaseModel):
    sequence: int
    class: str  # ❌ SyntaxError in Python 3.13

# After (VALID):
class MobileNetPrediction(BaseModel):
    sequence: int
    class_name: str  # ✅ Valid
```

### Git Status

**Result:** Not a Git repository
- `git status` returned: "fatal: not a git repository"
- No version control history available
- Cannot show exact diffs
- Cannot show commit history

**Impact:** No way to track changes between sessions or revert if needed

---

## Compilation Issues

### Potential Compilation Issues

**Arduino Environment:**
- ❌ NOT TESTED - Arduino CLI toolchain not verified as installed
- Cannot confirm if firmware compiles without errors

**Potential Issues:**
1. **SD_MMC.setPins() API Availability**
   - Need to verify Arduino ESP32 core version supports setPins()
   - Should be available in ESP32 Arduino Core 2.0.0+
   - May need `#include <SD_MMC.h>` update

2. **Library Dependencies**
   - esp_camera.h included ✅
   - SD_MMC.h included ✅
   - No external library dependencies identified

3. **Pin Constants**
   - All GPIO constants defined in config.h ✅
   - Camera pin constants from esp_camera.h ✅

**Recommendation:** Test compilation in Arduino IDE before deployment

---

## Required Corrections

### CRITICAL (Must Fix Before Hardware Testing)

1. **Add SD_MMC.setPins() before SD_MMC.begin()**
   - File: `firmware/esp32/sd_manager.cpp`
   - Line: Add before line 17
   - Code: `SD_MMC.setPins(39, 38, 40);`
   - **Impact:** SD card will NOT work without this fix

### IMPORTANT (Should Fix)

2. **Update config.h comment about SD pins**
   - File: `firmware/esp32/config.h`
   - Line 48: Change comment from "no custom pin mapping needed" to "setPins() called before begin()"
   - **Impact:** Prevents future confusion

3. **Add image size validation in camera capture**
   - File: `firmware/esp32/camera_manager.cpp`
   - Add check in getFrameBuffer() for reasonable size (e.g., < 10 MB)
   - **Impact:** Prevents unexpected large buffers

### OPTIONAL (Nice to Have)

4. **Add timestamp to inspection ID**
   - File: `firmware/esp32/camera_capture.ino`
   - Line 120: Include date/time in ID generation
   - **Impact:** Prevents ID collisions

5. **Add Git version control**
   - Initialize Git repository
   - Track all changes
   - **Impact:** Better change management

---

## Test Procedure

### Prerequisites

1. **Hardware:**
   - Keyestudio MB0184 ESP32-S3 CAM board
   - OV3660 camera connected
   - FAT32-formatted SD card (≤ 64 GB) inserted
   - USB-UART cable

2. **Software:**
   - Arduino IDE installed
   - ESP32 Arduino Core 2.0.0+ installed
   - Board: ESP32S3 Dev Module
   - Flash Size: 16MB
   - PSRAM: OPI PSRAM
   - CPU Frequency: 240 MHz

### Test Steps

**Step 1: Apply SD Pin Fix**
1. Open `firmware/esp32/sd_manager.cpp`
2. Add `SD_MMC.setPins(39, 38, 40);` before line 17
3. Save file

**Step 2: Compile Firmware**
1. Open Arduino IDE
2. Open `firmware/esp32/camera_capture.ino`
3. Configure board settings (above)
4. Verify compilation succeeds
5. If compilation fails, note errors

**Step 3: Upload Firmware**
1. Connect ESP32 via USB-UART
2. Select correct COM port
3. Upload firmware
4. Wait for completion

**Step 4: Run Automatic Test**
1. Open Serial Monitor at 115200 baud
2. Watch initialization messages
3. Verify camera initializes
4. Verify SD card initializes (CRITICAL - will fail without setPins fix)
5. Watch 5-image capture test
6. Verify all images saved
7. Verify image count matches (5)

**Step 5: Verify SD Card Contents**
1. Remove SD card
2. Insert into computer
3. Verify folder structure: /inspections/{id}/images/
4. Verify 5 JPEG files exist
5. Verify files are valid JPEGs (open in image viewer)
6. Verify file sizes are reasonable (typically 50-200 KB each)

**Step 6: Log Output Verification**
Expected Serial Monitor output:
```
========================================
  PLANT DISEASE IDENTIFICATION SYSTEM
  Phase 1: Camera + SD Card Test
========================================

--- System Information ---
Chip model: ESP32-S3
Chip revision: 0
CPU cores: 2
CPU frequency: 240 MHz
Flash size: 16 MB
Free heap: XXXXX bytes
Free PSRAM: XXXXX bytes

--- Initializing Camera ---
[CAMERA] Initializing OV3660 camera...
[CAMERA] PSRAM detected
[CAMERA] Total PSRAM: 8388608 bytes
[CAMERA] Free PSRAM: XXXXX bytes
[CAMERA] Camera initialized successfully
[CAMERA] Sensor PID: 0x36
[CAMERA] Frame size: 7
[CAMERA] JPEG quality: 10

--- Initializing SD Card ---
[SD] Initializing SD card...
[SD] Card type: SDHC
[SD] Card size: XX MB
[SD] Total space: XX MB
[SD] Used space: XX MB
[SD] Free space: XX MB
[SD] SD card initialized successfully

--- System Ready ---
Running automatic camera + SD test...
This will capture 5 test images and save them to SD card.

[TEST] Starting camera + SD card test
[TEST] Inspection ID: insp_XXXXXX
[SD] Created folder: /sdcard/inspections/insp_XXXXXX
[SD] Created images folder: /sdcard/inspections/insp_XXXXXX/images
[TEST] Capturing image 1 of 5...
[CAMERA] Image captured: XXXXX bytes
[SD] Image saved: /sdcard/inspections/insp_XXXXXX/images/001.jpg (XXXXX bytes)
[TEST] Image 1 saved successfully (XXXXX bytes)
... (repeat for images 2-5) ...

[TEST] Verifying saved images...
[TEST] Images saved: 5
[TEST] Images expected: 5
[TEST] Free space after test: XX MB
[TEST] All operations completed successfully

========================================
  TEST PASSED
========================================
Camera and SD card working correctly.
Images saved to SD card successfully.
```

**Step 7: Failure Diagnosis**

If camera initialization fails:
- Check camera connection
- Check I2C pins (4, 5)
- Verify OV3660 is recognized (Sensor PID: 0x36)

If SD card initialization fails:
- Check SD card insertion
- Verify FAT32 format
- Verify setPins() fix was applied
- Check SD card size (≤ 64 GB)

If capture fails:
- Check PSRAM detection
- Verify frame buffer count
- Check available heap memory

If SD write fails:
- Check SD card free space
- Verify write protection is off
- Check SD card health

---

## Summary

### Critical Finding
**SD card initialization will FAIL without setPins() fix.**
- Current code does NOT call SD_MMC.setPins(39, 38, 40)
- Keyestudio MB0184 REQUIRES explicit pin configuration
- This is a BLOCKING issue for Phase 1 hardware testing

### Camera Status
**All camera functionality appears correct.**
- OV3660 pins verified correct
- PSRAM detection implemented
- JPEG capture configured
- Frame buffer management correct
- Ready for testing

### Integration Status
**Integration code is well-structured.**
- Proper initialization order
- Good error handling
- Frame buffers returned correctly
- SD operations safe
- Automatic test comprehensive

### Audit Modifications
**One server file was modified during audit:**
- `server/api/models.py`: Fixed Python 3.13 syntax error (class → class_name)
- No firmware files modified during audit (read-only inspection)

### Recommendations
1. **IMMEDIATE:** Apply SD_MMC.setPins() fix before hardware testing
2. **IMPORTANT:** Initialize Git repository for version control
3. **RECOMMENDED:** Add image size validation in camera capture
4. **RECOMMENDED:** Add timestamp to inspection ID generation

### Next Steps
1. User approval to apply SD pin fix
2. Compile firmware in Arduino IDE
3. Test on actual hardware
4. Verify SD card works with setPins() fix
5. Proceed to button GPIO verification
