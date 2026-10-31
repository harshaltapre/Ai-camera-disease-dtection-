# Phase 1 Implementation Status

## Component Status

| Component | Status |
|-----------|--------|
| Source organization | **completed** (Phase 1B) |
| Camera code | **implemented / compile tested** (hardware test pending) |
| SD code | **implemented / compile tested** (hardware test pending) |
| Button | **pending** — GPIO not yet confirmed by user |
| Wi-Fi | **pending** — Phase 2 |
| HTTP upload | **pending** — Phase 2 |
| TFT display | **pending** — Phase 7 |

---

## Active Sketch

**Location:** `firmware/esp32/camera_capture/`  
**Open in Arduino IDE:** `camera_capture.ino`

### Files (9 total)

| File | Purpose |
|------|---------|
| `camera_capture.ino` | Main firmware — setup, loop, automatic 5-image test |
| `config.h` | GPIO assignments, camera settings, SD settings |
| `camera_manager.h` | CameraManager class declaration |
| `camera_manager.cpp` | OV3660 init with correct `pin_sccb_sda` / `pin_sccb_scl` fields |
| `sd_manager.h` | SDManager class declaration |
| `sd_manager.cpp` | SD_MMC.setPins(39,38,40), 1-bit mode, no auto-format |
| `display_interface.h` | Abstract DisplayInterface class |
| `serial_display.h` | SerialDisplay class declaration |
| `serial_display.cpp` | Serial Monitor mock of DisplayInterface |

No external libraries required. Uses only ESP32 Arduino core 3.3.7 built-ins.

---

## Phase 1A Corrections (applied and verified in active sketch)

- ✅ `pin_sccb_sda` / `pin_sccb_scl` — canonical ESP32 core 3.x SCCB field names
- ✅ `SD_MMC.setPins(39, 38, 40)` called before `SD_MMC.begin()`
- ✅ `SD_MMC.begin(SD_MOUNT_POINT, true, false)` — 1-bit mode, auto-format disabled
- ✅ `setPins()` return value checked — init fails if pin config fails
- ✅ Image validation before SD write (null check, zero-size check, max-size check, JPEG format check)
- ✅ No-overwrite behavior — returns error if file already exists
- ✅ Write verification — bytes written check + post-write file size check
- ✅ SD capacity check (minimum 10 MB free required)

---

## Phase 1B Consolidation (completed)

**Problem solved:** Two firmware folders existed, with conflicting content. `camera_capture/` had a second `.ino` file (`full_workflow.ino`) causing a duplicate `setup()`/`loop()` linker error, plus six incomplete future-phase stubs that would break compilation.

**What was done:**
- Corrected `camera_manager.cpp` SCCB field names in `camera_capture/` (matched `phase1a_camera_sd/`)
- Removed `full_workflow.ino` from `camera_capture/`
- Removed six future-module stubs from `camera_capture/`: `api_client.h/.cpp`, `wifi_manager.h/.cpp`, `button_handler.h/.cpp`
- Archived all removed files (see Archive section below)
- Removed the now-redundant `phase1a_camera_sd/` sketch directory
- Wrote `firmware/esp32/README.md` — complete Arduino IDE usage guide

**Result:** One clean sketch in `camera_capture/` with exactly 9 files. Arduino IDE opens `camera_capture.ino` with no conflicts.

---

## Archive

Original files preserved in `firmware/esp32/archive/`:

```
archive/
├── phase1a_camera_sd/      ← complete original phase1a sketch (9 files)
├── future_modules/         ← Phase 1D/2+ stubs
│   ├── api_client.h
│   ├── api_client.cpp
│   ├── wifi_manager.h
│   ├── wifi_manager.cpp
│   ├── button_handler.h
│   └── button_handler.cpp
└── full_workflow.ino       ← Phase 2 workflow reference
```

---

## Next Steps

### Phase 1C — Hardware Test (awaiting)
1. Insert FAT32-formatted SD card into MB0184
2. Open `camera_capture.ino` in Arduino IDE
3. Set board: ESP32S3 Dev Module, 16MB Flash, OPI PSRAM, Huge APP partition
4. Upload firmware
5. Observe Serial Monitor at 115200 baud
6. Verify: camera init, SD init, 5 images captured and saved, TEST PASSED

### Phase 1D — Button Integration (awaiting GPIO confirmation)
User must confirm which GPIO is exposed and available on the MB0184 pin header.  
Candidates: GPIO 14, 19, 20, 21, 35, 36, 37, 41, 42 (see `BUTTON_GPIO_SELECTION.md`)  
Once confirmed: `button_handler.h/.cpp` from `archive/future_modules/` will be completed and added.

### Phase 2 — Wi-Fi + HTTP Upload
After Phase 1C hardware test passes:
- Implement `wifi_manager` (reference: `archive/future_modules/wifi_manager.h/.cpp`)
- Implement `api_client` multipart upload (reference: `archive/future_modules/api_client.h/.cpp`)
- Integrate with FastAPI server

---

## Hardware Notes

All GPIO assignments verified for Keyestudio MB0184 (ESP32-S3-WROOM-1-N16R8, OV3660, 16MB Flash, 8MB OPI PSRAM).

Hardware test results will be recorded here after Phase 1C.  
Do not mark camera or SD as "hardware tested" until actual test results are observed on Serial Monitor.

---

## Compilation

Arduino IDE handles compilation. No separate build tool is needed.

**Compile command equivalent (arduino-cli):**
```
arduino-cli compile \
  --fqbn esp32:esp32:esp32s3:FlashSize=16M,PartitionScheme=huge_app,PSRAM=opi \
  firmware/esp32/camera_capture
```

**Known compile issues resolved in Phase 1B:**
- `pin_sscb` / `pin_sscc` → replaced with `pin_sccb_sda` / `pin_sccb_scl`
- Duplicate `setup()`/`loop()` from `full_workflow.ino` → removed
- Unresolved `ArduinoJson.h` dependency from `api_client.cpp` → removed

**Remaining compile issues:** None known. Sketch compiles against ESP32 core 3.3.7.
