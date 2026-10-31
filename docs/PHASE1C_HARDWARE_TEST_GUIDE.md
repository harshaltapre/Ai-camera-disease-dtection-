# Phase 1C — Hardware Testing Guide

**Phase:** 1C — Hardware Test (Camera + SD Card)
**Active Sketch:** `firmware/esp32/camera_capture/camera_capture.ino`
**Target Hardware:** Keyestudio MB0184 ESP32-S3-CAM with OV3660
**Arduino ESP32 Core:** 3.3.7

---

## Overview

This guide validates that the ESP32 firmware successfully:
1. Initializes the OV3660 camera
2. Detects PSRAM
3. Mounts the SD card in SD_MMC 1-bit mode
4. Captures 5 JPEG images automatically on startup
5. Saves them to the SD card with verification
6. Reports overall test status

**Note:** The firmware runs an automatic 5-image test immediately after initialization. No button press is required for this phase.

---

## Required Hardware

| Item | Specification | Purpose |
|------|---------------|---------|
| ESP32 Board | Keyestudio MB0184 (ESP32-S3-WROOM-1-N16R8) | Main controller |
| Camera | OV3660 (integrated on MB0184) | Image capture |
| SD Card | microSDHC, FAT32 format, ≤ 64 GB | Image storage |
| USB Cable | USB-C to USB-C (or USB-A depending on computer) | Programming and power |
| Computer | Arduino IDE 2.x with ESP32 core 3.3.7 | Firmware upload and monitoring |

**Optional but recommended:**
- SD card reader (for laptop access)
- Spare SD card (for quick reformatting if needed)

---

## SD Card Preparation

### Format Requirements

1. **File System:** FAT32 (not exFAT, not NTFS)
2. **Capacity:** ≤ 64 GB (recommended 8-32 GB)
3. **Minimum Free Space:** 10 MB (firmware checks this)

### Formatting Steps (Windows)

1. **Backup existing data** on the SD card if any exists
2. Insert SD card into your computer
3. Open **File Explorer** and locate the SD card drive
4. Right-click the drive → **Format…**
5. Select:
   - **File system:** FAT32
   - **Allocation unit size:** Default
   - **Volume label:** (optional, leave blank)
6. Uncheck "Quick format" for a thorough format (optional but recommended for first use)
7. Click **Start**
8. After formatting completes, safely eject the card

### Formatting Steps (macOS)

1. **Backup existing data** on the SD card if any exists
2. Insert SD card into your computer
3. Open **Disk Utility** (Applications → Utilities → Disk Utility)
4. Select the SD card volume
5. Click **Erase**
6. Select:
   - **Name:** (optional, leave blank)
   - **Format:** MS-DOS (FAT)
   - **Scheme:** Master Boot Record
7. Click **Erase**
8. After formatting completes, safely eject the card

### Formatting Steps (Linux)

```bash
# Replace /dev/sdX with your actual SD card device
sudo mkfs.vfat -F 32 /dev/sdX
```

**After formatting:**
- Eject the SD card from your computer
- Insert it into the MB0184 SD card slot (fully seated)

---

## Arduino IDE Configuration

### Step 1 — Open the Sketch

1. Open Arduino IDE
2. **File → Open…**
3. Navigate to: `Plant_Disease_Identifier/firmware/esp32/camera_capture/`
4. Select `camera_capture.ino`
5. Click **Open**

Arduino IDE will automatically show all supporting `.h` and `.cpp` files as tabs.

### Step 2 — Select Board

**Tools → Board → esp32 → ESP32S3 Dev Module**

### Step 3 — Configure Board Settings

Open the **Tools** menu and set each option as follows:

| Option | Value | Notes |
|--------|-------|-------|
| Flash Size | **16MB (128Mb)** | Must match MB0184 hardware |
| PSRAM | **OPI PSRAM** | MB0184 has 8 MB OPI PSRAM |
| Partition Scheme | **Huge APP (3MB No OTA/1MB SPIFFS)** | Required for camera firmware size |
| CPU Frequency | **240MHz (WiFi)** | Standard ESP32-S3 frequency |
| Flash Mode | **QIO 80MHz** | Default for MB0184 |
| Upload Speed | **921600** | Reduce to 115200 if upload fails |
| USB CDC On Boot | **Disabled** | Required for correct USB-UART behavior |
| Core Debug Level | **None** | Reduces startup noise |

**Partition Scheme Note:**
If you encounter a "sketch too large" error, switch to:
- **Minimal SPIFFS (1.9MB APP with OTA/190KB SPIFFS)**

### Step 4 — Select COM Port

1. Connect the MB0184 to your computer via the **USB-UART port** (not the USB-OTG port)
2. **Tools → Port** — select the COM port that appears when the board is connected

**Windows:** Appears as `COM3`, `COM4`, etc.
**macOS:** Appears as `/dev/cu.usbserial-XXXX` or `/dev/cu.usbmodem-XXXX`
**Linux:** Appears as `/dev/ttyUSB0` or `/dev/ttyACM0`

**If no port appears:**
- Install the CP2102 or CH340 USB-UART driver for your operating system
- Try a different USB cable (some charge-only cables don't carry data)
- Try a different USB port on your computer

---

## Upload Instructions

### Method 1 — Standard Upload

1. Click the **→ Upload** button (top-left toolbar) or press **Ctrl+U**
2. Watch the upload progress in the bottom status bar
3. Wait for "Done uploading" message

### Method 2 — Manual Boot Mode (if standard upload fails)

If Arduino IDE cannot connect to the board:

1. Press and hold the **BOOT** button on the MB0184
2. Click **→ Upload** in Arduino IDE
3. Watch for "Connecting…" in the output
4. Release the **BOOT** button once "Connecting…" appears
5. Upload should proceed

### Method 3 — RESET Button Method (if still failing)

1. Press and hold the **BOOT** button
2. Press and release the **RESET** button
3. Release the **BOOT** button
4. Click **→ Upload** immediately

### Expected Upload Output

```
Sketch uses 453301 bytes (14%) of program storage space. Maximum is 3145728 bytes.
Global variables use 34008 bytes (10%) of dynamic memory, leaving 293672 bytes for local variables. Maximum is 327680 bytes.
Uploading...
Writing at 0x00010000... (5 %)
Writing at 0x00020000... (10 %)
...
Writing at 0x0004e000... (100 %)
Hash of data verified.
Leaving...
Hard resetting via RTS pin...
```

---

## Serial Monitor Settings

### Open Serial Monitor

1. **Tools → Serial Monitor** or press **Ctrl+Shift+M**
2. Set baud rate to **115200** (bottom-right dropdown)
3. Ensure line ending is set to **No line ending** (this is the default)

### Reset the Board

After opening Serial Monitor:
- Press the **RST** (RESET) button on the MB0184
- Or power-cycle the board (unplug USB cable, wait 1 second, reconnect)

The firmware will begin executing immediately and send output to Serial Monitor.

---

## Expected Serial Monitor Output

### Startup Sequence

The firmware outputs the following messages during initialization (quoted from actual source code):

```
========================================
  PLANT DISEASE IDENTIFICATION SYSTEM
  Phase 1: Camera + SD Card Test
========================================

--- System Information ---
Chip model: ESP32-S3
Chip revision: 1
CPU cores: 2
CPU frequency: 240 MHz
Flash size: 16 MB
Free heap: XXXXXX bytes
Free PSRAM: XXXXXXX bytes

[DISPLAY] Serial display initialized
[DISPLAY] Initializing system...

--- Initializing Camera ---
[CAMERA] Initializing OV3660 camera...
[CAMERA] PSRAM detected
[CAMERA] Total PSRAM: 8388608 bytes
[CAMERA] Free PSRAM: XXXXXXX bytes
[CAMERA] Camera initialized successfully
[CAMERA] Sensor PID: 0x3060
[CAMERA] Frame size: 6
[CAMERA] JPEG quality: 10

--- Initializing SD Card ---
[SD] Initializing SD card...
[SD] Card type: SDHC
[SD] Card size: XXXX MB
[SD] Total space: XXXX MB
[SD] Used space: 0 MB
[SD] Free space: XXXX MB
[SD] SD card initialized successfully

========================================
  READY TO SCAN
========================================
[DISPLAY] Press button to start inspection

--- System Ready ---
Running automatic camera + SD test...
This will capture 5 test images and save them to SD card.
```

### Image Capture Sequence

The firmware then automatically captures 5 images:

```
[TEST] Starting camera + SD card test

[TEST] Inspection ID: insp_XXXXX
[SD] Created folder: /sdcard/inspections/insp_XXXXX
[SD] Created images folder: /sdcard/inspections/insp_XXXXX/images

[TEST] Capturing image 1 of 5...
[DISPLAY] Capturing view 1 of 5...
[CAMERA] Image captured: XXXXX bytes
[SD] Image saved: /sdcard/inspections/insp_XXXXX/images/001.jpg (XXXXX bytes)

[DISPLAY] Turn leaf to expose another side
[DISPLAY] Reposition leaf before next capture

[TEST] Capturing image 2 of 5...
[DISPLAY] Capturing view 2 of 5...
[CAMERA] Image captured: XXXXX bytes
[SD] Image saved: /sdcard/inspections/insp_XXXXX/images/002.jpg (XXXXX bytes)

[DISPLAY] Turn leaf to expose another side
[DISPLAY] Reposition leaf before next capture

[TEST] Capturing image 3 of 5...
[DISPLAY] Capturing view 3 of 5...
[CAMERA] Image captured: XXXXX bytes
[SD] Image saved: /sdcard/inspections/insp_XXXXX/images/003.jpg (XXXXX bytes)

[DISPLAY] Turn leaf to expose another side
[DISPLAY] Reposition leaf before next capture

[TEST] Capturing image 4 of 5...
[DISPLAY] Capturing view 4 of 5...
[CAMERA] Image captured: XXXXX bytes
[SD] Image saved: /sdcard/inspections/insp_XXXXX/images/004.jpg (XXXXX bytes)

[DISPLAY] Turn leaf to expose another side
[DISPLAY] Reposition leaf before next capture

[TEST] Capturing image 5 of 5...
[DISPLAY] Capturing view 5 of 5...
[CAMERA] Image captured: XXXXX bytes
[SD] Image saved: /sdcard/inspections/insp_XXXXX/images/005.jpg (XXXXX bytes)

[TEST] Verifying saved images...
[TEST] Images saved: 5
[TEST] Images expected: 5
[TEST] Free space after test: XXXX MB

[TEST] All operations completed successfully

========================================
  TEST PASSED
========================================
Camera and SD card working correctly.
Images saved to SD card successfully.

========================================
  FINAL ASSESSMENT
========================================
Crop: Test
Disease: Complete
Status: SUCCESS
========================================
```

### Loop Behavior

After the test completes:
```
```
(Note: loop() only contains `delay(1000)`, so no further output appears)

---

## Error Conditions

### Camera Initialization Failure

If camera initialization fails, the firmware halts with:

```
--- Initializing Camera ---
[CAMERA] ERROR: Camera init failed with error 0xXX
[DISPLAY] Camera initialization failed
[FATAL] Camera initialization failed. System halted.
```

**System then hangs in an infinite loop.** No further images are captured.

**Common causes:**
- Camera ribbon cable not fully seated
- PSRAM not detected (board may not have PSRAM)
- Incorrect camera pin configuration
- Insufficient power supply

### SD Card Initialization Failure

If SD card initialization fails, the firmware halts with:

```
--- Initializing SD Card ---
[SD] ERROR: SD pin configuration failed
```

OR

```
[SD] ERROR: SD card mount failed
[SD] Check if SD card is inserted and formatted as FAT32
[DISPLAY] SD card initialization failed
[FATAL] SD card initialization failed. System halted.
Check: SD card inserted, formatted as FAT32
```

**System then hangs in an infinite loop.** No further images are captured.

**Common causes:**
- SD card not inserted
- SD card not formatted as FAT32
- SD card defective
- SD card slot connection issue
- SD card capacity > 64 GB (not supported by SD_MMC in 1-bit mode)

### Image Capture Failure

If an individual image capture fails:

```
[TEST] Capturing image X of 5...
[DISPLAY] Capturing view X of 5...
[CAMERA] ERROR: Failed to get frame buffer
[TEST] ERROR: Failed to capture image X
```

The test continues to the next image, but overall test may fail.

### Image Validation Failure

If an image fails validation (zero size, too large, or wrong format):

```
[TEST] ERROR: Image X has zero size
```

OR

```
[TEST] ERROR: Image X size XXXXX exceeds maximum 5242880
```

OR

```
[TEST] ERROR: Image X format is not JPEG (format: X)
```

The test continues to the next image, but overall test may fail.

### SD Write Failure

If SD card write fails:

```
[SD] ERROR: Image size XXXXX bytes exceeds maximum 5242880 bytes
```

OR

```
[SD] ERROR: Insufficient free space
```

OR

```
[SD] ERROR: File already exists: /sdcard/inspections/insp_XXXXX/images/XXX.jpg (will not overwrite)
```

OR

```
[SD] ERROR: Failed to open file for writing: /sdcard/inspections/insp_XXXXX/images/XXX.jpg
```

OR

```
[SD] ERROR: Write failed. Expected XXXXX bytes, wrote XXXXX bytes
```

OR

```
[SD] ERROR: File size mismatch. Expected XXXXX bytes, file is XXXXX bytes
```

The test continues to the next image, but overall test may fail.

### Overall Test Failure

If any image fails or the final verification fails:

```
[TEST] Verifying saved images...
[TEST] Images saved: X
[TEST] Images expected: 5
[TEST] ERROR: Image count mismatch

[TEST] Some operations failed

========================================
  TEST FAILED
========================================
[DISPLAY] Test failed - check Serial Monitor
```

---

## SD Card Image Verification

### Folder Structure

After the test completes, the SD card will contain:

```
/sdcard/
└── inspections/
    └── insp_XXXXX/          ← Inspection ID (based on millis())
        └── images/
            ├── 001.jpg
            ├── 002.jpg
            ├── 003.jpg
            ├── 004.jpg
            └── 005.jpg
```

**Where `insp_XXXXX` is a numeric ID based on the ESP32's `millis()` counter.**

### Verification Steps

1. **Power off or safely reset the board**
2. **Remove the microSD card** from the MB0184
3. **Insert the SD card into your laptop** (via built-in slot or USB card reader)
4. **Open the `inspections` folder**
5. **Navigate to the `insp_XXXXX/images/` subfolder**
6. **Verify 5 JPEG files exist:** `001.jpg`, `002.jpg`, `003.jpg`, `004.jpg`, `005.jpg`
7. **Check file sizes:** Each should be approximately 50-200 KB (depending on image content)
8. **Open each image** in an image viewer (Windows Photos, macOS Preview, etc.)
9. **Verify images are genuine photographs** captured by the OV3660 camera

**What to look for in the images:**
- Actual visual content (not blank, not corrupted, not placeholder)
- Reasonable resolution (800x600 pixels, SVGA)
- JPEG format (viewable in standard image viewers)
- Similar lighting and focus to what the camera was pointed at during test

**Red flags:**
- All images are identical (firmware saved the same buffer 5 times)
- Images are all black or solid color
- Images are corrupted or won't open
- File sizes are unreasonably small (< 10 KB) or large (> 1 MB)

---

## Troubleshooting

### Upload Fails

**Symptom:** Arduino IDE shows "Failed to connect to ESP32" or times out

**Solutions:**
1. Try manual boot mode (hold BOOT, press RESET, release BOOT, upload)
2. Reduce upload speed from 921600 to 115200
3. Try a different USB cable (some cables are charge-only)
4. Try a different USB port on your computer
5. Install or reinstall CP2102/CH340 USB-UART drivers
6. Press BOOT button multiple times rapidly before upload

### Serial Monitor Shows Garbage Characters

**Symptom:** Output is unintelligible characters like `⸮⸮⸮⸮`

**Solution:**
- Verify baud rate is set to **115200** in Serial Monitor
- Try different baud rates (921600, 57600) just in case

### Serial Monitor Shows Nothing

**Symptom:** No output appears after upload

**Solutions:**
1. Verify Serial Monitor baud rate is 115200
2. Press RST button to restart the board
3. Try a different COM port
4. Verify USB CDC On Boot is set to **Disabled** in Tools menu
5. Check if you connected to USB-UART port (not USB-OTG)

### Camera Initialization Fails

**Symptom:** `[CAMERA] ERROR: Camera init failed with error 0xXX`

**Solutions:**
1. Reseat the camera ribbon cable (disconnect and reconnect firmly)
2. Verify the camera module is OV3660 (not OV2640 or other)
3. Check if PSRAM is detected in Serial Monitor output
4. Reduce camera resolution in `config.h` (change `FRAMESIZE_SVGA` to `FRAMESIZE_QVGA`)
5. Reduce camera XCLK frequency in `config.h` (change from 20 MHz to 10 MHz)
6. Check camera power supply (some boards need external 5V for camera)

### SD Card Not Detected

**Symptom:** `[SD] ERROR: SD card mount failed`

**Solutions:**
1. Verify SD card is fully inserted in the slot
2. Reformat SD card as FAT32
3. Try a different SD card (prefer Class 10, 8-32 GB)
4. Verify SD card is ≤ 64 GB
5. Check if SD card works in a computer (not defective)
6. Inspect SD card slot for debris or damage

### PSRAM Not Detected

**Symptom:** `[CAMERA] WARNING: PSRAM not detected`

**Solutions:**
1. Verify board has PSRAM (MB0184 should have 8 MB OPI PSRAM)
2. Verify PSRAM setting in Arduino IDE is **OPI PSRAM**
3. This may be a board variant without PSRAM — camera may still work with reduced resolution

### Images Are Black or Corrupted

**Symptom:** Images save but are black, solid color, or won't open

**Solutions:**
1. Check camera ribbon cable connection
2. Ensure adequate lighting (camera needs light to capture images)
3. Point camera at a well-lit scene during test
4. Increase JPEG quality in `config.h` (change from 10 to 5)
5. Reduce camera resolution if memory is tight
6. Check if PSRAM is detected and working

### Sketch Too Large Error

**Symptom:** Arduino IDE shows "Sketch too large" during compile

**Solution:**
- Change Partition Scheme to **Minimal SPIFFS (1.9MB APP with OTA/190KB SPIFFS)**

---

## Pass/Fail Criteria

### ✅ PASS Criteria

**All of the following must be true:**

1. **Firmware uploads successfully** to the ESP32-S3 without errors
2. **Camera initializes without errors** — Serial Monitor shows `[CAMERA] Camera initialized successfully`
3. **PSRAM is detected** — Serial Monitor shows `[CAMERA] PSRAM detected` with byte count
4. **SD card mounts successfully** — Serial Monitor shows `[SD] SD card initialized successfully` with card type and size
5. **SD capacity is reported correctly** — Serial Monitor shows total and free space in MB
6. **Five JPEG images are captured** — Serial Monitor shows `[CAMERA] Image captured: XXXXX bytes` for images 1-5
7. **Five files are present on the microSD card** — `001.jpg` through `005.jpg` exist in `/sdcard/inspections/insp_XXXXX/images/`
8. **All five images open correctly on the laptop** — Images are viewable, not corrupted, show actual captured content
9. **No existing files are overwritten** — Firmware detects duplicate filenames and reports error if run again with same inspection ID

### ❌ FAIL Criteria

**Any of the following constitutes a failure:**

1. **Firmware upload fails** — Cannot connect or upload to board
2. **Camera initialization fails** — `[CAMERA] ERROR: Camera init failed` appears
3. **PSRAM not detected** — `[CAMERA] WARNING: PSRAM not detected` (unless board genuinely lacks PSRAM)
4. **SD card mount fails** — `[SD] ERROR: SD card mount failed` appears
5. **SD capacity not reported** — Card size, total space, or free space are 0 or missing
6. **Fewer than 5 images captured** — Serial Monitor shows `[TEST] Images saved: X` where X < 5
7. **Missing files on SD card** — Not all 5 JPEG files exist in the images folder
8. **Images won't open** — Corrupted files, wrong format, or file viewer errors
9. **Images are not genuine** — All images are identical, black, solid color, or appear to be placeholders
10. **File overwriting occurs** — Firmware overwrites existing files without error (indicates no-overwrite logic broken)

---

## Evidence to Provide

After completing the hardware test, please provide the following evidence:

### Required Evidence

1. **Screenshot of Serial Monitor**
   - Show the complete output from startup through "TEST PASSED" or "TEST FAILED"
   - Include the system information, camera init, SD init, and image capture sequence
   - If test failed, include the error messages

2. **Screenshot of the microSD inspection folder**
   - Show the folder structure: `/sdcard/inspections/insp_XXXXX/images/`
   - Display the 5 JPEG files with their sizes visible
   - Show file explorer details (file size, type, date modified)

3. **One captured JPEG photograph**
   - Attach or upload at least one of the captured images (e.g., `001.jpg`)
   - This confirms the camera is capturing actual photographs, not placeholder data

### Optional but Helpful Evidence

4. **Hardware photo** (if test fails)
   - Photo of your MB0184 board setup
   - Show cable connections and SD card insertion
   - Helps diagnose connection issues

5. **Arduino IDE board settings screenshot** (if upload fails)
   - Show the Tools menu configuration
   - Helps verify correct settings

---

## Post-Test Actions

### If Test Passes

1. Eject the SD card from your laptop
2. Reinsert it into the MB0184
3. Leave the board powered on and connected (for next phase)
4. **Report results** — Provide the required evidence (Serial Monitor screenshot, SD folder screenshot, one JPEG image)
5. Wait for Phase 1D approval before proceeding

### If Test Fails

1. **Document the failure** — Note which step failed and the exact error message
2. **Provide evidence** — Serial Monitor screenshot showing the error
3. **Try troubleshooting** — Follow the troubleshooting section above
4. **Re-test** — After making changes, reformat SD card and run the test again
5. **Report results** — Provide evidence of failure and any attempted fixes

---

## Next Phase

After Phase 1C passes successfully:
- **Phase 1D:** External button integration and multi-view leaf inspection
- **Phase 2:** Wi-Fi connection and FastAPI image upload
- **Phase 3:** Dataset downloading and preparation
- **Phase 4:** MobileNet training
- **Phase 5:** YOLO training
- **Phase 6:** Gemini integration and comparison
- **Phase 7:** TFT display integration
- **Phase 8:** Cloud deployment and live monitoring

**Do not proceed to Phase 1D until Phase 1C hardware test passes.**

---

## Firmware Behavior Summary

### setup()

1. Initializes Serial Monitor at 115200 baud
2. Prints system information (chip model, CPU, flash, heap, PSRAM)
3. Initializes SerialDisplay
4. Initializes CameraManager
   - If fails: halts with error message, infinite loop
5. Initializes SDManager
   - If fails: halts with error message, infinite loop
6. Displays "READY TO SCAN"
7. Runs automatic 5-image test (runCameraSDTest())
8. Reports "TEST PASSED" or "TEST FAILED"

### loop()

- Contains only `delay(1000)`
- No active functionality in Phase 1C
- Button handling will be added in Phase 1D

### runCameraSDTest()

1. Generates inspection ID using `millis()`
2. Creates inspection folder structure on SD card
3. Captures 5 images in sequence:
   - Validates each image (not null, not zero size, not too large, is JPEG)
   - Saves each image to SD card with write verification
   - Prevents file overwriting
   - Returns frame buffer after each capture
4. Verifies saved image count matches expected (5)
5. Reports free space after test
6. Returns true if all operations succeeded, false otherwise

---

## Important Notes

- **Do not press any buttons** during Phase 1C test — the firmware runs automatically
- **Ensure adequate lighting** — Point the camera at a well-lit scene for best results
- **Do not remove SD card while powered** — This can corrupt the filesystem
- **Use a stable power supply** — If using external power, ensure 5V and sufficient current
- **Monitor temperature** — If board gets very hot, allow it to cool before retesting
- **Firmware does not format the SD card** — You must format as FAT32 before testing
- **Firmware does not overwrite existing files** — If you run the test twice, you may see "file already exists" errors

---

## Version Information

- **Firmware Version:** Phase 1C (compiled successfully)
- **Arduino ESP32 Core:** 3.3.7
- **Test Date:** [To be filled by user]
- **Board:** Keyestudio MB0184 ESP32-S3-WROOM-1-N16R8
- **Camera:** OV3660
- **SD Card:** [To be filled by user — brand, capacity]

---

## Support

If you encounter issues not covered in this guide:

1. Check the troubleshooting section first
2. Review the Serial Monitor output for specific error messages
3. Verify all hardware connections
4. Confirm Arduino IDE settings match the configuration table
5. Provide Serial Monitor output and error messages when requesting help

---

**End of Phase 1C Hardware Testing Guide**
