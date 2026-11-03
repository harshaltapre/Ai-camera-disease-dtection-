# Phase 6.1: Camera Integration Report

## Summary

**Status:** Code integration complete, awaiting manual build and flash

**Objective:** Integrate OV3660 camera into ESP-IDF project while preserving ESP-DL model loading and benchmarking.

**Backup:** Original espdl_inference backed up to `backups/espdl_inference_phase6_backup/`

---

## Changes Made

### 1. New Components Created

#### Component: camera/
**Location:** `firmware/esp32/espdl_inference/components/camera/`

**Files:**
- `camera_driver.h` - Camera driver header
- `camera_driver.c` - Camera driver implementation
- `CMakeLists.txt` - Component build configuration

**Functionality:**
- OV3660 camera initialization using verified GPIO configuration
- JPEG image capture (800x600 SVGA, quality 10)
- Frame buffer management with retry logic
- JPEG signature validation (SOI marker check)
- Memory logging for PSRAM monitoring

**Camera Configuration (from camera_capture):**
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

#### Component: storage/
**Location:** `firmware/esp32/espdl_inference/components/storage/`

**Files:**
- `storage_manager.h` - Storage manager header
- `storage_manager.c` - Storage manager implementation
- `CMakeLists.txt` - Component build configuration

**Functionality:**
- SD card initialization (1-bit SDMMC, GPIO 39/38/40)
- JPEG file save with verification
- File existence checking
- File size checking
- Capacity monitoring
- Chunked write for reliability

**SD Card Configuration (from camera_capture):**
```
CLK=39, CMD=38, DATA0=40
Mode: 1-bit SDMMC
Mount point: /sdcard
```

### 2. Modified Files

#### File: main/espdl_inference_main.cpp
**Changes:**
- Replaced `camera_test.h` with `camera_driver.h` and `storage_manager.h`
- Removed local SD mount function (now uses storage_manager)
- Removed local camera test code (now uses camera_driver)
- Updated app_main() to:
  1. Initialize SD card using storage_manager
  2. Load ESP-DL model from SD card
  3. Run model->test() (Phase 4 validation)
  4. Run benchmark (Phase 5)
  5. Initialize camera using camera_driver
  6. Capture one JPEG image
  7. Save image to SD card as `phase61_test_capture.jpg`
  8. Verify saved file
  9. Verify model file still accessible
  10. Log final memory state

**Preserved Functionality:**
- ✅ ESP-DL model loading
- ✅ Model header validation
- ✅ Model test with reference input
- ✅ Benchmark (20 iterations, warm-up)
- ✅ Memory logging
- ✅ Custom partition table
- ✅ PSRAM configuration

#### File: main/CMakeLists.txt
**Changes:**
- Removed `camera_test.c` from SRCS
- Added REQUIRES dependency: `espressif__esp-dl camera storage`

#### File: main/camera_test.c
**Status:** Kept as reference, not compiled

#### File: main/camera_test.h
**Status:** Kept as reference, not used

### 3. Files Not Modified

- `sdkconfig.defaults` - ESP-IDF configuration unchanged
- `partitions.csv` - Custom partition table unchanged
- `patches/esp-dl-3.3.14-s3-negative-mac-shift.patch` - ESP-DL kernel patch unchanged
- `managed_components/` - All ESP-IDF components unchanged
- `camera_capture/` - Arduino project completely untouched

---

## Build Instructions

### Prerequisites

1. ESP-IDF 5.5.6 installed at `D:\Espressif\frameworks\esp-idf-v5.5.6`
2. Python environment at `D:\Espressif\python_env\idf5.5_py3.11_env`
3. microSD card with model file at `/plant_ai/model/cotton_disease_espdl_w8a8_optimized.espdl`

### Build Steps

**Open ESP-IDF 5.5 CMD:**

```cmd
call D:\Espressif\idf_cmd_init.bat esp-idf-196c8e044634f2ee4a638cc04a937dc1
```

**Navigate to project:**

```cmd
cd /d "D:\Student Projects\Plant_Disease_Identifier -loacal\firmware\esp32\espdl_inference"
```

**Clean build:**

```cmd
idf.py fullclean
```

**Build project:**

```cmd
idf.py build
```

**Expected output:**
- Components should compile: main, camera, storage, espressif__esp-dl, espressif__esp32-camera
- Binary: `build/espdl_inference.bin`
- ELF: `build/espdl_inference.elf`

---

## Flash Instructions

**Flash to device (COM27):**

```cmd
idf.py -p COM27 flash
```

**Monitor serial output:**

```cmd
idf.py -p COM27 monitor
```

**Flash and monitor in one command:**

```cmd
idf.py -p COM27 flash monitor
```

---

## Expected Serial Output

Successful Phase 6.1 execution should produce:

```
I (xxx) espdl_inference: ========================================
I (xxx) espdl_inference: Phase 6.1: Camera Integration
I (xxx) espdl_inference: ========================================
I (xxx) espdl_inference: boot: free internal=XXXXX B, free PSRAM=XXXXX B
I (xxx) espdl_inference: Phase 6.1: Initializing SD card...
I (xxx) storage_manager: Initializing SD card...
I (xxx) storage_manager: Pins: CLK=39 CMD=38 D0=40 (1-bit SDMMC)
I (xxx) storage_manager: SD card mounted at /sdcard
[Card info printed]
I (xxx) storage_manager: Free space: XXXX MB
I (xxx) espdl_inference: Model file: /sdcard/plant_ai/model/cotton_disease_espdl_w8a8_optimized.espdl (XXXXXX bytes)
I (xxx) espdl_inference: Model magic: 'EDL2'
I (xxx) espdl_inference: Loading model from SD card ...
I (xxx) espdl_inference: Model load time: XX.XX ms
I (xxx) espdl_inference: Model loaded: X input(s), X output(s)
I (xxx) espdl_inference: input 'input': shape=[1,224,224,3] dtype=int8 exponent=X bytes=XXXXX
I (xxx) espdl_inference: output 'output': shape=[1,5] dtype=int8 exponent=X bytes=X
[memory info printed]
I (xxx) espdl_inference: after model load: free internal=XXXXX B, free PSRAM=XXXXX B
I (xxx) espdl_inference: Running model->test() on the embedded reference input ...
I (xxx) espdl_inference: Model test result: ESP_OK
I (xxx) espdl_inference: Phase 4 model execution test PASSED
I (xxx) espdl_inference: Phase 5: benchmark (3 warm-up + 20 measured, single core)
[benchmark iterations printed]
I (xxx) espdl_inference: Phase 5 summary: min=XXX.XX ms max=XXX.XX ms avg=XXX.XX ms throughput=X.X FPS output_variations=0
I (xxx) espdl_inference: before camera init: free internal=XXXXX B, free PSRAM=XXXXX B
I (xxx) espdl_inference: Phase 6.1: Initializing camera...
I (xxx) camera_driver: Initializing OV3660 camera
I (xxx) camera_driver: Pins: SIOD=4 SIOC=5 VSYNC=6 HREF=7 XCLK=15 PCLK=13 PWDN=-1 RESET=-1
I (xxx) camera_driver: Data pins: D0/Y2=11 D1/Y3=9 D2/Y4=8 D3/Y5=10 D4/Y6=12 D5/Y7=18 D6/Y8=17 D7/Y9=16
I (xxx) camera_driver: Config: SVGA 800x600, JPEG quality 10, 2 PSRAM frame buffers, XCLK 20 MHz
I (xxx) camera_driver: Sensor PID: 0x3660, framesize: 7, JPEG quality: 10
I (xxx) camera_driver: OV3660 camera initialized successfully
I (xxx) espdl_inference: after camera init: free internal=XXXXX B, free PSRAM=XXXXX B
I (xxx) espdl_inference: Phase 6.1: Capturing image...
I (xxx) camera_driver: Frame captured in XXX.XX ms
I (xxx) camera_driver: Image width: 800
I (xxx) camera_driver: Image height: 600
I (xxx) camera_driver: Pixel format: 1 (JPEG=1)
I (xxx) camera_driver: Frame buffer length: XXXXX bytes
I (xxx) camera_driver: JPEG signature: 0xFF 0xD8 (valid SOI)
I (xxx) espdl_inference: Phase 6.1: Saving image to SD card as phase61_test_capture.jpg...
I (xxx) storage_manager: Saving JPEG to /sdcard/phase61_test_capture.jpg (XXXXX bytes)
I (xxx) storage_manager: JPEG saved successfully: /sdcard/phase61_test_capture.jpg (XXXXX bytes)
I (xxx) espdl_inference: Phase 6.1: Verifying saved image...
I (xxx) espdl_inference: Phase 6.1: Saved image verified: XXXXX bytes
I (xxx) espdl_inference: Model file still accessible after camera test: XXXXX bytes
I (xxx) espdl_inference: final: free internal=XXXXX B, free PSRAM=XXXXX B
I (xxx) espdl_inference: ========================================
I (xxx) espdl_inference: Phase 6.1 COMPLETE
I (xxx) espdl_inference: ========================================
I (xxx) espdl_inference: Camera: Initialized and captured successfully
I (xxx) espdl_inference: SD Card: Image saved and verified
I (xxx) espdl_inference: ESP-DL Model: Loaded and tested successfully
I (xxx) espdl_inference: Benchmark: Completed successfully
```

---

## Validation Checklist

After flashing, verify:

- [ ] Camera initializes successfully
- [ ] OV3660 sensor detected (PID 0x3660)
- [ ] One 800×600 JPEG captured
- [ ] JPEG signature valid (0xFF 0xD8)
- [ ] Image saved to SD card as `phase61_test_capture.jpg`
- [ ] Saved file size matches captured size
- [ ] ESP-DL model loads successfully
- [ ] Model test passes (ESP_OK)
- [ ] Benchmark completes (~293ms average)
- [ ] Model file still accessible after camera init
- [ ] No memory leaks (PSRAM stable)
- [ ] No watchdog resets

---

## SD Card Verification

After successful execution, verify the saved image:

1. Remove SD card from ESP32-S3
2. Insert into PC
3. Open `phase61_test_capture.jpg` from SD card root
4. Verify:
   - File opens in image viewer
   - Image is 800×600 pixels
   - Image is valid JPEG (not corrupted)
   - Image shows camera view

---

## Potential Issues and Solutions

### Issue 1: Build fails with component not found
**Solution:** Ensure `components/camera` and `components/storage` folders exist

### Issue 2: Camera init fails
**Solution:** Check GPIO assignments match hardware, ensure OV3660 connected

### Issue 3: SD card mount fails
**Solution:** Ensure SD card inserted, formatted as FAT32, GPIO 39/38/40 correct

### Issue 4: Model load fails
**Solution:** Ensure model file exists at `/plant_ai/model/cotton_disease_espdl_w8a8_optimized.espdl`

### Issue 5: PSRAM exhaustion
**Solution:** Monitor memory logs, consider reducing frame buffer count

### Issue 6: JPEG signature invalid
**Solution:** Camera may need time to stabilize, add delay before capture

---

## Dependencies

### ESP-IDF Components
- `espressif__esp-dl` (3.3.14) - Already in managed_components
- `espressif__esp32-camera` - Already in managed_components
- `espressif__esp_jpeg` - Already in managed_components
- `espressif__dl_fft` - Already in managed_components

### ESP-IDF Components (Built-in)
- `driver` - GPIO, LEDC, SDMMC
- `esp_vfs_fat` - FAT filesystem
- `sdmmc` - SD card driver

---

## Files Summary

### Created
- `components/camera/camera_driver.h`
- `components/camera/camera_driver.c`
- `components/camera/CMakeLists.txt`
- `components/storage/storage_manager.h`
- `components/storage/storage_manager.c`
- `components/storage/CMakeLists.txt`

### Modified
- `main/espdl_inference_main.cpp`
- `main/CMakeLists.txt`

### Preserved (Not Modified)
- `sdkconfig.defaults`
- `partitions.csv`
- `patches/esp-dl-3.3.14-s3-negative-mac-shift.patch`
- `main/camera_test.c` (reference)
- `main/camera_test.h` (reference)
- `camera_capture/` (Arduino project)

---

## Next Steps (After Phase 6.1 Validation)

If Phase 6.1 passes successfully:
1. Review camera image quality
2. Proceed to Phase 6.2: Image preprocessing (JPEG→RGB→INT8)
3. Implement bilinear resize to 224×224
4. Implement INT8 quantization with training parameters
5. Validate preprocessing with PC reference

If Phase 6.1 fails:
1. Review serial output for error messages
2. Check GPIO and hardware connections
3. Verify SD card format and model file
4. Adjust camera or SD card configuration as needed

---

## Architecture Notes

### Modular Design
- `camera/` - Camera driver, independent of AI
- `storage/` - SD card operations, independent of camera
- `main/` - Orchestrates all components

### Memory Modularity
- Camera uses PSRAM for frame buffers
- ESP-DL uses PSRAM for model and tensors
- No shared buffers between camera and AI
- Memory logged at each stage

### Data Flow (Phase 6.1)
```
OV3660 → JPEG (800×600) → PSRAM → SD Card (file)
```

### Data Flow (Future Phase 6.4)
```
OV3660 → JPEG → Decode → RGB → Resize → Quantize → INT8 → ESP-DL → Disease Prediction
```

---

## Risk Assessment

**Low Risk:**
- GPIO assignments verified (identical to camera_capture)
- SD card configuration verified (identical to camera_capture)
- Camera settings verified (identical to camera_capture)
- ESP-DL components unchanged

**Medium Risk:**
- PSRAM allocation conflicts (monitored)
- Camera + AI memory pressure (logged)
- SD card write conflicts (chunked writes)

**Mitigation:**
- Memory logging at each stage
- Frame buffer release after save
- File verification after write
- Model file accessibility check

---

## Conclusion

Phase 6.1 code integration is complete. The firmware is ready for:
1. Manual build with ESP-IDF 5.5.6 CMD
2. Flash to ESP32-S3 (COM27)
3. Serial monitor validation
4. SD card image verification

All original ESP-DL functionality is preserved and will be validated during Phase 6.1 testing.

---

**Report Generated:** 2026-11-03
**Status:** Ready for manual build and flash
**Next Phase:** Phase 6.2 (after Phase 6.1 validation)
