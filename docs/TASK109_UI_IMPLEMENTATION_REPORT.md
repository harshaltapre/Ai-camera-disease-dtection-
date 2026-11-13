# Task 109 — Figma to ESP32-S3 Firmware UI Implementation Report

**Workspace:** `firmware/esp32/espdl_inference_task109/` (later superseded by `espdl_inference_task110/`)  
**Authoritative Figma Design:** `https://www.figma.com/design/Ibmcypwyw4y13o9XPPDp5E/Untitled?node-id=2-50&m=dev&t=w61H5RyiFXEnyskL-1`  
**Status:** Implemented, Geometry-Verified, Optimized & Physically Flashed (`app-flash` on `COM27`)

---

## 1. Build Binary, Size, and Flashing Summary

- **Initial Task 109 Binary:** `espdl_inference_task108.bin` — `1,275,616` bytes (`0x1376E0` bytes, `70%` of `0x400000` app partition free), SHA-256 `A53A7E50991EDD80CDBBF0E704B0A7A837857356CD3D3A82F41C9B424B41B5D5`
- **Visual Fix Build (Color Inversion + Rounded Corners):** `1,275,648` bytes (`0x137700` bytes), flashed to `COM27` (`0x10000`–`0x147FFF`, `Hash of data verified.`)
- **PSRAM Backbuffer & Wi-Fi NVS Build:** `1,277,376` bytes (`0x137DC0` bytes), flashed to `COM27` (`0x10000`–`0x147FFF`, `Hash of data verified.`)
- **20 MHz SPI + Diagnostics Build:** `1,277,536` bytes (`0x137E60` bytes, `70%` free)
- **Toolchain:** ESP-IDF `v5.5.6`, `idf.py build` / `idf.py -p COM27 app-flash` (app-only flash preserving bootloader, partition table, NVS, and SD card)

---

## 2. Touchscreen Geometry Test Results (Phase 7)

Automated geometry verification (`firmware/esp32/espdl_inference_task109/verify_task109_geometry.py`):
- **Result:** `GEOMETRY TEST PASSED`
- **Coverage:** `36` UI hitboxes (`ui_rect_t`) across `11` screen groups (`Home`, `Footer`, `MainNav`, `Scanner`, `ScanModes`, `Diagnosis`, `History`, `SettingsHub`, `WiFi`, `Display`, `StorageConfirm`) + `35` keyboard keys (`26` character keys at exact `28 × 34 px` with `3 px` gutters).
- **Overlaps:** `0`
- **Out-of-bounds (`320 × 240`):** `0`
- **Hit-test Semantics:** Half-open `[x, x+w), [y, y+h)` per Figma Engineering Contract (`3:7066`), with release debounce (`s_touch_was_pressed`) enforced across all screens.

---

## 3. Screen-by-Screen Verification (Phase 9)

*Physical boot and `app-flash` verification was performed on `COM27` (ESP32-S3 QFN56 rev v0.2, 8 MB PSRAM, ST7789 320×240, HR2046 touch, OV3660 PID `0x3660`, FAT32 microSD `3790 MB`). Visual inspection of device photos identified and resolved panel color inversion (`esp_lcd_panel_invert_color(..., false)` for `SBT240-W01`) and rounded-corner notch artifacts (`ui_draw_rounded_rect` starting at `dy = 0` with circular `dx*dx + dy*dy <= r*r`).*

| Screen | Figma Reference | Firmware Implementation (`ui_render.c` / `ui_events.c`) | Visual & Functional Notes |
|---|---|---|---|
| **Status Bar** | `2:79` (`320×24`, `#153E32`) | `ui_render_status_bar()` | Live Wi-Fi glyph + SSID/state from `wifi_manager_get_status()`, SD warning icon when `!sd_ok`. Battery/clock omitted truthfully. |
| **Boot / Error** | `2:177`, `2:194`, `2:210` | `ui_render_screen_boot()`, `ui_render_boot_anim_step()` | `#F6F6EE` canvas, `Initializing hardware` white card, `6 px` `#E1EEDF`/`#23744C` progress bar, real module failure reporting. |
| **Home** | `2:226` | `ui_render_screen_home()` | `Ready for the field`, full-width `New scan` (`#23744C`), 2-col `History`/`Statistics`, 3-col `Guide`/`Apps`/`Settings` (`#E1EEDF`). |
| **Main Nav & Notifications** | `2:248`, `2:267`, `2:284`, `2:298` | `ui_render_screen_main_nav()`, `ui_render_screen_notifications()` | `Your applications` (`Treatment guide`, `File manager`), live Wi-Fi/SD/Model/No-clock notifications. |
| **Scanner / Crop / Modes** | `2:325`, `2:343`, `2:358` | `ui_render_screen_camera_lighting()`, `ui_render_screen_crop_load()`, `ui_render_screen_mode_select()` | Live OV3660 preview `[12,64,184,124]`, `Crop` & `Standard` selectors, `Capture` `[88,200,140,40]`. |
| **Validation & Reject** | `2:386`–`2:541` | `ui_render_screen_processing()`, `ui_render_screen_reject()` | Real quality/leaf/crop gates before inference; `#F9E6E2`/`#A52C30` rejection card with `Retry`. |
| **Diagnosis** | `2:557` | `ui_render_screen_result()` | Thumbnail, `Cotton - accepted`, real class & softmax confidence, `Guide`/`Save`/`New scan` row at `y=152`. |
| **History & Details** | `2:680`, `2:699`, `2:732` | `ui_render_screen_history()`, `ui_render_screen_history_detail()` | 2-row paginated list (`y=66, 114`), empty state card, `Filter / sort` CTA, real SD records. |
| **Statistics & Dist** | `2:769`, `2:790` | `ui_render_screen_stats()`, `ui_render_screen_stats_dist()` | `Total` (`#153E32`), `Healthy` (`#E1EEDF`), `Diseased` (`#E1EEDF`) with `scale=3` numbers + 5-class bars. |
| **Settings 1–3 & Subpages** | `2:816`–`2:1540` | `ui_render_screen_settings_hub()` & subpages | 3-page paginated list with `16×16` icons, Display LEDC PWM, EN/HI/MR language, Storage, Model, Diagnostics, 5-point Calibration. |
| **Wi-Fi & Keyboard** | `2:1570`–`2:2317` | `ui_render_screen_settings_wifi()`, `ui_render_screen_settings_wifi_keyboard()`, `mini_keyboard.c` | Real `wifi_manager` scan/connect; `28×34 px` keys, `3 px` gutters, `123`/`#+=`/Shift/Mask modes, partial key feedback helper. |

**Known Typography Adaptation:** Figma specifies `Inter` (18/23, 14/18, 12/15); firmware uses pre-rendered 8×8 / 16×16 / 24×24 bitmap ASCII glyphs plus pre-rasterized `IBM Plex Sans Devanagari` strips (`i18n_data.c`) to avoid runtime web fonts or large flash font tables.

---

## 4. Memory & Performance Architecture (Phase 8)

- **PSRAM Offscreen Backbuffer + Dirty-Rect DMA Flush:** `display_driver.c` allocates a `320 × 240` RGB565 backbuffer (`153,600` bytes in 8 MB PSRAM) and batches all `34` `ui_render_*` functions with nested `display_begin_frame()` / `display_end_frame()`, flushing only the dirty bounding box via internal DMA line buffers (`20 MHz` SPI clock).
- **Partial Keyboard & Status Bar Updates:** `ui_render_keyboard_input_only()` redraws only `[6, 30, 233, 75]` on keypress/backspace/clear/mask toggle; live Wi-Fi state changes refresh only the `24 px` status bar (or Wi-Fi screen when active).
- **Wi-Fi NVS Persistence:** `wifi_manager.c` persists saved networks (most-recent at index `0`) and `enabled` state in NVS (`plantcare_wifi`), auto-reconnecting on boot when enabled.
- **Cooperative Yielding:** Main loop yields `vTaskDelay(pdMS_TO_TICKS(20))` for responsive touch polling without starving FreeRTOS or camera/inference tasks.

---

## 5. Strict Preservation Checklist (Phase 10)

- Production AI model (`candidate_task99.espdl`), partition table (`partitions.csv`), and bootloader untouched.
- Task103B, Task106, Task107, and Task108 directories untouched.
- Flashed app-only (`0x10000`) on `COM27` only after explicit user authorization; flash was not erased and `/sdcard` was not formatted.

