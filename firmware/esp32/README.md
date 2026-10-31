# ESP32 Firmware — Plant Disease Identification System

**Target hardware:** Keyestudio MB0184 · ESP32-S3-WROOM-1-N16R8 · OV3660  
**Arduino ESP32 core:** 3.3.7  
**Phase:** 1C — compile, flash, and hardware test (camera + SD)

---

## Sketch location

```
firmware/esp32/camera_capture/
```

Open **`camera_capture.ino`** in Arduino IDE.  
All supporting `.h` and `.cpp` files in the same folder are compiled automatically.

---

## Files in the active sketch

| File | Purpose |
|------|---------|
| `camera_capture.ino` | Main firmware — `setup()` and `loop()`, runs automatic 5-image test |
| `config.h` | All GPIO assignments, camera settings, SD settings, serial baud rate |
| `camera_manager.h` / `.cpp` | OV3660 camera init, frame buffer capture and return |
| `sd_manager.h` / `.cpp` | SD_MMC 1-bit init, folder creation, image save with verification |
| `display_interface.h` | Abstract display class (pure virtual) |
| `serial_display.h` / `.cpp` | Serial Monitor implementation of `DisplayInterface` |

No external libraries beyond the ESP32 Arduino core are required for Phase 1.

---

## Step 1 — Install the ESP32 Arduino core (if not already done)

1. Open Arduino IDE → **File → Preferences**.
2. In "Additional boards manager URLs" paste:  
   `https://raw.githubusercontent.com/espressif/arduino-esp32/gh-pages/package_esp32_index.json`
3. Open **Tools → Board → Boards Manager**, search **esp32**, install **esp32 by Espressif Systems** version **3.3.7**.

---

## Step 2 — Open the sketch

1. **File → Open…**
2. Navigate to `firmware/esp32/camera_capture/`
3. Select `camera_capture.ino` and click **Open**.

Arduino IDE will show all supporting `.h` and `.cpp` tabs automatically.

---

## Step 3 — Select the board

**Tools → Board → esp32 → ESP32S3 Dev Module**

---

## Step 4 — Configure board settings

Open the **Tools** menu and set each option:

| Option | Value |
|--------|-------|
| Flash Size | **16MB (128Mb)** |
| PSRAM | **OPI PSRAM** |
| Partition Scheme | **Huge APP (3MB No OTA/1MB SPIFFS)** |
| CPU Frequency | **240MHz (WiFi)** |
| Flash Mode | **QIO 80MHz** |
| Upload Speed | **921600** |
| USB CDC On Boot | **Disabled** |
| Core Debug Level | **None** |

**Partition scheme guidance:**  
Use **Huge APP (3MB No OTA/1MB SPIFFS)** for Phase 1 — the camera + SD sketch is large.  
If you get a "sketch too large" error, switch to **Minimal SPIFFS (1.9MB APP with OTA/190KB SPIFFS)** instead.

---

## Step 5 — Select the COM port

1. Connect the MB0184 to your computer via the **USB-UART** port (not the USB-OTG port).
2. **Tools → Port** — select the COM port that appears when the board is connected.

If no port appears: install the CP2102 or CH340 USB-UART driver for your operating system.

---

## Step 6 — Compile (Verify)

Click the **✓ Verify** button (top-left toolbar) or press **Ctrl+R**.

Expected result:
```
Sketch uses XXXXX bytes (XX%) of program storage space.
Global variables use XXXXX bytes (XX%) of dynamic memory.
```

No errors should appear. If a "sketch too large" error appears, change the partition scheme as described in Step 4.

---

## Step 7 — Upload

1. Press and hold the **BOOT** button on the MB0184.
2. Click the **→ Upload** button or press **Ctrl+U**.
3. Release BOOT once "Connecting…" appears in the output.

Upload progress shows:
```
Writing at 0x00010000... (XX %)
...
Hash of data verified.
Leaving...
Hard resetting via RTS pin...
```

---

## Step 8 — Open Serial Monitor

1. **Tools → Serial Monitor** or press **Ctrl+Shift+M**.
2. Set baud rate to **115200** (bottom-right of the Serial Monitor window).
3. Press the **RST** button on the board to restart.

---

## Step 9 — Expected Serial Monitor output

```
========================================
  PLANT DISEASE IDENTIFICATION SYSTEM
  Phase 1: Camera + SD Card Test
========================================

--- System Information ---
Chip model: ESP32-S3
...
Free PSRAM: XXXXXXX bytes

--- Initializing Camera ---
[CAMERA] PSRAM detected
[CAMERA] Camera initialized successfully
[CAMERA] Sensor PID: 0x3060

--- Initializing SD Card ---
[SD] Card type: SDHC
[SD] Card size: XXXX MB
[SD] SD card initialized successfully

--- System Ready ---
Running automatic camera + SD test...

[TEST] Capturing image 1 of 5...
[CAMERA] Image captured: XXXXX bytes
[SD] Image saved: /sdcard/inspections/insp_XXXXX/images/001.jpg (XXXXX bytes)
...
[TEST] Images saved: 5
[TEST] Free space after test: XXXX MB

========================================
  TEST PASSED
========================================
```

If you see `TEST FAILED`, check:
- SD card is inserted and formatted as **FAT32** (not exFAT).
- SD card capacity is ≤ 64 GB.
- Camera ribbon cable is fully seated.
- Board settings match the table in Step 4.

---

## Hardware connections summary

| Peripheral | Signal | GPIO |
|-----------|--------|------|
| OV3660 | SIOD (SDA) | 4 |
| OV3660 | SIOC (SCL) | 5 |
| OV3660 | VSYNC | 6 |
| OV3660 | HREF | 7 |
| OV3660 | XCLK | 15 |
| OV3660 | Y9–Y2 | 16,17,18,12,10,8,9,11 |
| OV3660 | PCLK | 13 |
| SD_MMC | CLK | 39 |
| SD_MMC | CMD | 38 |
| SD_MMC | DATA0 | 40 |

---

## Archive

Original Phase 1A files and incomplete future module stubs are preserved in:

```
firmware/esp32/archive/
├── phase1a_camera_sd/      ← original phase1a sketch
├── future_modules/         ← Phase 1D/2+ stubs (button, Wi-Fi, API)
└── full_workflow.ino       ← Phase 2 workflow reference
```

Do not add any file from `archive/` back into `camera_capture/` until the corresponding phase begins.
