# Task 111 — PlantCare AI: Diagnosis Save and History Integration Report

**Date**: November 13, 2026  
**Status**: Build Succeeded, Offline Verified, Ready for Hardware Flash Authorization  
**Target Hardware**: Keyestudio MB0184 (ESP32-S3-WROOM-1-N16R8, OV3660, ST7789 2.8" SPI, MicroSD 1-bit SDMMC)  
**Binary Location**: `firmware/esp32/espdl_inference_task111/build/espdl_inference_task111.bin`  
**Rollback Target**: Task 110 firmware (active on COM27, fully intact in `firmware/esp32/espdl_inference_task110/`)

---

## 1. Root Cause Analysis of Original Save Failure

A complete audit of the Task 110 firmware uncovered three compounding issues preventing the Save button from operating:

1. **Unregistered UI Event in `STATE_RESULT` (`main.cpp`)**:
   - `ui_events.c` had correct coordinate bounding boxes for `kRectDiagSave` and emitted `UI_EVENT_SAVE_RESULT`.
   - However, in `main.cpp`, the state machine switch `case STATE_RESULT:` only checked for tab navigation (`UI_EVENT_TAB_DIAGNOSIS`, `UI_EVENT_TAB_TREATMENT`, `UI_EVENT_TAB_DETAILS`) and `UI_EVENT_SCAN_AGAIN`.
   - **`UI_EVENT_SAVE_RESULT` was completely omitted from the state event dispatcher**, causing touch inputs on the "Save" button to be silently dropped.

2. **Premature Buffer Deallocation (Buffer Destruction)**:
   - In Task 110, `main.cpp` (lines 824–825 and 878–883) executed `heap_caps_free(jbuf)` and `heap_caps_free(last_jpeg)` immediately after inference.
   - When the user was presented with the results screen, the captured JPEG buffer in RAM had already been destroyed. Any deferred or user-triggered save attempt was impossible without re-capturing or reading corrupt memory.

3. **Coupled Auto-Save Overwriting Scans (Rolling Slot Flaw)**:
   - Task 110 attempted an automatic save during capture using modulo 100 rolling slots (`slot = g_rolling_index % 100`), which overwrote historical scans after 100 captures.
   - There was no UI state feedback ("Saving...", "Saved", or error reporting), leaving the user with no visual indication of whether data was saved or why a save failed.

---

## 2. Architecture & Save Workflow Implementation

### A. Lifecycle JPEG Buffer Retention
- Added static buffer management in `main.cpp`:
  ```c
  static uint8_t *s_captured_jpeg = NULL;
  static size_t s_captured_jpeg_len = 0;
  ```
- During scanning (`STATE_CAPTURING`), the decoded frame is transferred to inference, while `s_captured_jpeg` retains ownership of the raw compressed JPEG in PSRAM (~18–25 KB in QVGA mode).
- The buffer remains valid throughout `STATE_RESULT` until explicitly freed when navigating to a new scan (`UI_EVENT_SCAN_AGAIN`) or returning home (`UI_EVENT_HOME_CLICKED` / `UI_EVENT_NAV_HOME`).

### B. Two-Phase Atomic Commit Protocol (`save_diagnosis_record_atomic`)
To guarantee that records and images never become desynchronized or corrupted:
1. **Pre-flight Checks**:
   - Verify SD card is mounted via `storage_manager_is_mounted()`.
   - Verify available free space exceeds 1 MB via `storage_manager_get_free_space()`.
   - Ensure target directories exist.
2. **Monotonic Unique ID Allocation**:
   - Dynamic scanning of `/sdcard/plant_ai/records` and `/sdcard/plant_ai/logs` identifies the highest existing ID across reboots and allocates `max_id + 1`. Scan ID is formatted as `REC_%06lu` (e.g., `REC_000001`).
3. **Phase 1 — JPEG Image Write**:
   - Writes image to `/sdcard/plant_ai/records/images/img_%06lu.jpg`.
   - Flushes and closes file; validates that `stat().st_size == jpeg_len`. If write fails, aborts immediately.
4. **Phase 2 — Diagnosis JSON Record Write**:
   - Formats complete JSON metadata with unique scan ID, timestamp, crop, predicted disease, confidence, cotton gate probability, model version, and timing metrics.
   - Writes to `/sdcard/plant_ai/records/rec_%06lu.json`.
   - Flushes and verifies file size.
   - **Rollback on Failure**: If Phase 2 fails or file size is invalid, the newly written JPEG from Phase 1 is immediately unlinked (`unlink(img_path)`), preventing orphaned image files.
5. **State Feedback & Debouncing**:
   - While writing: UI displays `"Saving to SD..."` with a disabled button labeled `"Saving..."`.
   - On success: UI renders `"Saved: REC_000001"` with button state `"Saved"`, preventing duplicate saves.
   - On failure: Displays the specific failure reason (`"SD Card Missing"`, `"Storage Full"`, `"JPEG Write Error"`, `"JSON Write Error"`) and sets button to `"Retry"`, preserving the diagnosis in RAM.

---

## 3. Directory Layout & JSON Storage Format

### Directory Structure
```
/sdcard/plant_ai/
├── model/
│   ├── candidate_task99.espdl
│   └── gate_binary_robust_espdl_int8.espdl
├── records/
│   ├── rec_000001.json
│   ├── rec_000002.json
│   └── images/
│       ├── img_000001.jpg
│       └── img_000002.jpg
└── logs/       <-- Legacy records preserved and indexed
```

### JSON Record Schema (`rec_000001.json`)
```json
{
  "scan_id": "REC_000001",
  "numeric_id": 1,
  "timestamp": "N/A (No RTC)",
  "crop": "Cotton",
  "scan_mode": "Standard",
  "predicted_disease": "Bacterial Blight",
  "confidence_pct": 94.50,
  "cotton_gate_prob": 0.9820,
  "model_version": "Task99-INT8-TwoStage-v111",
  "image_filename": "img_000001.jpg",
  "image_path": "/sdcard/plant_ai/records/images/img_000001.jpg",
  "diagnosis_status": "confirmed",
  "is_healthy": 0,
  "is_uncertain": 0,
  "total_ms": 142,
  "capture_ms": 1,
  "prep_ms": 20,
  "gate_ms": 23,
  "inference_ms": 98,
  "mean_luma": 118.4,
  "spatial_gradient": 34.20
}
```

---

## 4. History Screen Integration

- **Dual-Directory Discovery**: `history_stats_refresh()` scans both the modern `/sdcard/plant_ai/records/` directory and legacy `/sdcard/plant_ai/logs/`.
- **Dynamic Sorting**: Sorts records descending by ID so the latest scan appears at the top.
- **Image Thumbnail Loading**: `load_history_detail_thumbnail()` takes a `const history_entry_t *` and loads directly from `entry->image_path`, decoding the JPEG and downsampling to 112×112 for the Figma UI preview.
- **Backward Compatibility**: Fully tolerates legacy `insp_*.json` records without RTC or cotton gate fields.

---

## 5. Offline Test Suite Execution & Evidence

An offline verification suite (`test_task111_save_workflow.py`) was executed to validate all 10 requirements:

| Test Case | Description | Result | Evidence |
|---|---|---|---|
| **Test 1** | Successful JPEG + JSON Save | **PASS** | `pred['sd_saved'] == True`, `REC_000001` created, sizes match byte-for-byte. |
| **Test 2** | SD Card Missing | **PASS** | Fails safely with feedback `"SD Card Missing"`, no crashes. |
| **Test 3** | Insufficient Storage | **PASS** | Detects $<1\text{ MB}$ free space, feedback `"Storage Full"`. |
| **Test 4** | JPEG Write Failure | **PASS** | Fails safely with `"JPEG Write Error"`, diagnosis preserved in RAM. |
| **Test 5** | JSON Write Failure & Atomic Rollback | **PASS** | Orphaned JPEG immediately unlinked, zero orphaned files remaining. |
| **Test 6** | Repeated Save Button Taps | **PASS** | Debounced; secondary clicks ignored while saved, exactly 1 file created. |
| **Test 7** | Reboot History Loading | **PASS** | Reloads from SD without RAM cache, sorted newest-first (`REC_3`, `REC_2`, `REC_1`). |
| **Test 8** | Multiple Scans Unique IDs | **PASS** | 5 consecutive saves generate unique IDs 1..5 without collisions. |
| **Test 9** | Image & Diagnosis Association | **PASS** | Record links directly to `img_000001.jpg`; payload verified. |
| **Test 10**| Saving Rejected / Non-Cotton Scan | **PASS** | Saves with `"diagnosis_status": "rejected"` without inventing diagnoses. |

**Test Suite Console Output**:
```
Ran 10 tests in 0.189s
OK
```

---

## 6. Build Metrics, Flash Headroom & Binary Verification

The firmware was compiled using ESP-IDF v5.5.6 with CMake and Ninja:

- **Build Target**: `espdl_inference_task111`
- **Compiler**: Xtensa ESP32-S3 GCC 14.2.0 (`-Os -freorder-blocks`)
- **Compilation Output**: Clean build, **0 Errors, 0 Warnings**
- **Binary Size**: `1,296,736` bytes (`0x13C960`, ~1.24 MB)
- **App Partition Size**: `4,194,304` bytes (`0x400000`, 4.00 MB)
- **Remaining Free App0 Flash**: **`2,897,568` bytes (`0x2C36A0`, 69% free)**
- **Bootloader Size**: `20,464` bytes (38% free)
- **Binary SHA-256 Hash**:
  ```
  3C6B2AA40595C2E5F59C31E2F1F942C4E2BFF4FF50D046B29B461D86CDEDADA3
  ```

### Backup Artifacts Created:
- `firmware/esp32/backups/task111_backup/espdl_inference_task111.bin`
- `firmware/esp32/backups/task111_backup/bootloader.bin`
- `firmware/esp32/backups/task111_backup/partition-table.bin`

---

## 7. Remaining Known Issues
- None in the save or history pipeline.
- Device hardware lacks a physical RTC; timestamps default cleanly to `"N/A (No RTC)"` unless synchronized via Wi-Fi SNTP.

---

## 8. Rollback & Safety Assurance
- **Task 110 Firmware**: Untouched and operational on COM27.
- **Rollback Files**: Preserved in `firmware/esp32/espdl_inference_task110/`.
- **Pre-flash Compliance**: COM27 was **NOT** connected or flashed. Execution is halted per instructions to await hardware-flash authorization.
