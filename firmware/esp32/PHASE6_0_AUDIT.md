# Phase 6.0 — Architecture and Codebase Audit

**Status:** Audit complete. No files migrated, no working project modified.
**Date:** 2026-11-03
**Scope:** `camera_capture` (Arduino), `espdl_inference` (ESP-IDF), `test_inference` (TFLM), model artifacts, server API, docs.

> This document supersedes `INTEGRATION_AUDIT_REPORT.md`, which recommended growing the
> production firmware inside `espdl_inference/`. That would make a diagnostic project the
> production project and mixes Phase 4/5 test code with shipping code. The plan below creates
> one production project from reviewed sources instead.

---

## 0. Executive summary

**Goal:** one firmware that captures an image, classifies it on-device with the verified
W8A8 ESP-DL model, stores the result on SD, and optionally uploads to the FastAPI server.

**Architecture decision required:** the production build system must be **ESP-IDF 5.5.6**,
not Arduino.

- ESP-DL 3.3.14 is an IDF managed component. The TIE728 kernel fix is a source patch on the
  IDF component, and the verified 293 ms inference only exists in that build.
- Arduino-ESP32 can consume precompiled ESP-DL, but the patched kernel must then be rebuilt
  against the Arduino IDF core. That path has no tested artifact, no managed-component pinning,
  and no way to reproduce the Phase 5 binary. It throws away the only verified inference build.

**Therefore:** `camera_capture` is the **behavioral and hardware reference**, not the build
baseline. Its logic is ported into one new IDF production project. The result is a single
firmware that replaces both existing projects — not a second camera application.

**Nothing has been created or migrated.** The new folder appears only after this plan is approved.

**Proven facts carried forward**

| Fact | Value |
|---|---|
| Model | `cotton_disease_espdl_w8a8_optimized.espdl`, 1,788,944 B |
| SHA-256 | `a9e8ea141e300f4aa79cdebe36f9d275b6ba030740cb5d2790d1e24d777c9840` |
| Model I/O | in `[1,224,224,3]` int8, exp −6; out `[1,5]` int8, exp −6, raw logits |
| Load time | 2,602 ms from SD |
| Inference | 293.27 ms avg (293.25–293.29), 3.41 FPS, single core |
| Output stability | `output_variations=0`, output `[-24,127,-128,-128,-6]` |
| Memory after load | internal free 313,931 B, PSRAM free 6,151,152 B |
| CPU | **160 MHz** (`CONFIG_ESP_DEFAULT_CPU_FREQ_MHZ_160=y`), not 240 |
| App image (camera build) | 1,302,832 B in a 4 MB factory partition (69% free) |
| Kernel patch | `patches/esp-dl-3.3.14-s3-negative-mac-shift.patch`, patched kernel SHA-256 `c1cb547c…42c2fc0` |

---

## 1. Full codebase audit

### 1.1 Repository topology

| Path | Role | State |
|---|---|---|
| `firmware/esp32/camera_capture/` | Arduino production firmware (capture → SD → Wi-Fi → upload) | Works on hardware; never contained inference |
| `firmware/esp32/espdl_inference/` | IDF model proof: mount, load, `model->test()`, benchmark | Phases 3–5 hardware-verified; Phase 6.1 camera code added, built, **not flashed** |
| `firmware/esp32/test_inference/` | TFLM diagnostic sketches | Stale, model never actually inferred; archive |
| `firmware/esp32/backups/espdl_inference_phase5_snapshot/` | Full Phase 5 snapshot, 84 MB, excludes `build/` | Restorable baseline |
| `model_deployment/` | ESP-DL conversion, quantization audit, final report | Current |
| `model_training/` | Training scripts + `outputs/` checkpoints | Current, do not retrain |
| `server/` | FastAPI + storage + MobileNet/Gemini analysis | Works; analysis is synchronous |
| `docs/` | Hardware, training, SD setup, Arduino setup | Mixed: hardware/training current, TFLM stage docs stale |
| `inspections/` | Server-side upload storage | Runtime data |
| `class_mapping.json` | Canonical class order | Current |

No `firmware/esp32/i2c`, no BSP project, no mobile/offline app directory exists.

### 1.2 `camera_capture` (Arduino) — file by file

| File | LOC/size | What it really does | Verdict |
|---|---|---|---|
| `camera_capture.ino` | 11,233 B | `setup()` runs a one-shot boot self-test: camera → SD → Wi-Fi → health → 5 captures → 5 uploads → analyze. `loop()` only supervises Wi-Fi. | **Rewrite** as a task/state machine. Boot self-test is not production behavior. |
| `camera_manager.cpp/.h` | 4,485 B | OV3660 init with verified pins, JPEG/SVGA/q10/2 buffers, 3 grab retries at 100 ms, PID logged only. `captureImage()` is an empty stub. | **Port** to esp32-camera IDF API; add PID check, SOI/EOI validation, explicit `fb_location`/`grab_mode`. |
| `sd_manager.cpp/.h` | 6,960 B | `setPins(39,38,40)` + 1-bit mount at `/sdcard`, 10 MB free gate, 4096-B chunked write, post-write size verify. Paths are `"/name.jpg"` (Arduino SD_MMC base path). `createInspectionFolder()` no-op; `constructPath()` dead. | **Rewrite** on `esp_vfs_fat_sdmmc_mount`; keep chunked write + verify; fix paths to `/sdcard/...`. |
| `wifi_manager.cpp/.h` | 3,327 B | Hardcoded SSID/password; blocking connect poll (30 s, 500 ms interval); reconnect with no backoff. | **Rewrite**: `esp_wifi` + `esp_netif` + event group, bounded blocking only at init, exponential backoff. |
| `api_client.cpp/.h` | 17,921 B | Hand-rolled HTTP/1.1 over `WiFiClient`. Bearer token, fixed multipart boundary, 60 s read timeout, fragile status-line/body parsing. Endpoints: `GET /api/v1/health`, `POST /api/v1/inspection/start`, `POST /api/v1/inspection/{id}/image` (multipart, `sequence_number`, `capture_mode`), `POST /api/v1/inspection/{id}/analyze` (JSON `image_count`). Dead `uploadImage()`/`parseUploadResponse()`. | **Rewrite** on `esp_http_client`; preserve endpoint order and multipart field names. |
| `config.h` | 4,772 B | All pins and settings. **Hardcoded credentials:** `WIFI_SSID "Harshal"`, `WIFI_PASSWORD "harshal27"`, `SERVER_URL "http://10.148.78.218:8000"`, `DEVICE_TOKEN "test_token_12345"`, `DEVICE_ID "ESP32-001"`. Button GPIO 14 is a placeholder, unused. | **Split** into board config + Kconfig/NVS; **rotate the exposed secrets**. |
| `serial_display.cpp/.h` | 2,638 B | Portable display abstraction over `Serial`. | **Keep** (mechanical `Arduino.h` → IDF logging). |
| `display_interface.h` | 1,203 B | Interface for serial/TFT display. | **Keep**. |

**Defects that must not be carried into production**

1. **Use-after-return** at `camera_capture.ino:233/235` — logs `fb->len` after `esp_camera_fb_return(fb)`.
2. **Boot-time one-shot workflow** — every reset performs 5 captures + 5 uploads + analysis. No idle/trigger state.
3. **Hardcoded `5` images and `"sequence"` mode** in the workflow, independent of `DEFAULT_SEQUENCE_COUNT`.
4. **Inspection ID handling** — locally generated millis-based IDs collide across reboots; the server already returns the canonical `inspection_id` from `/start`.
5. **Blocking reconnect storm** in `loop()` — no backoff, Wi-Fi failures starve everything else.
6. **Camera PID not validated** — a different sensor would be accepted silently.
7. **No JPEG EOI check** — only buffer length and SOI are validated.
8. **Unset camera config fields** (`fb_location`, `grab_mode`, `sccb_i2c_port`, `jpeg_buffer_size`) rely on driver defaults; the IDF probe sets them explicitly.
9. **Secrets in source** — see §1.7.

### 1.3 `espdl_inference` (ESP-IDF) — current state

| File | Role |
|---|---|
| `main/espdl_inference_main.cpp` | SD mount, model load, header/tensor dump, `model->test()`, 3+20 benchmark, camera probe. Phase 5 input-refill fix present. |
| `main/camera_test.c/.h` | First camera probe (path A). **Not compiled** now. |
| `components/camera/camera_driver.c/.h` | Phase 6.1 camera component (explicit pin map, PSRAM buffers, SOI check). |
| `components/storage/storage_manager.c/.h` | Phase 6.1 SD mount + JPEG save + size check. |
| `patches/` | Kernel patch + `dl_tie728_s8.S.orig`. Must remain byte-identical. |
| `sdkconfig`, `sdkconfig.defaults` | 16 MB flash, octal PSRAM 80 MHz, CPU 160 MHz, FATFS LFN. |
| `partitions.csv` | `nvs 0x6000 @0x9000`, `phy_init`, `factory 4 MB @0x10000`. |
| `build/espdl_inference.bin` | 1,302,832 B camera build; Phase 5 build was 1,197,664 B. |

**Disclosure — pre-existing Phase 6.1 changes (unflashed):**
`espressif/esp32-camera ^2.0.4` (resolved 2.1.8, pulls `esp_jpeg 1.3.2`) was added, the two
components above were created, and `main/espdl_inference_main.cpp` + `main/CMakeLists.txt`
were modified to save `phase61_test_capture.jpg`. Built successfully, **never flashed**.
`PHASE61_REPORT.md` claims a backup at `backups/espdl_inference_phase6_backup/`; that folder
does not exist. The only real backup is the Phase 5 snapshot.

**Consequence:** `espdl_inference/` is no longer the verified Phase 5 tree. It should either be
restored from `backups/espdl_inference_phase5_snapshot/` (recommended, so the baseline stays
reproducible) or explicitly labelled "Phase 6.1 unverified". Do not develop production code on it.

**Verified Phase 5 behavior worth reusing as acceptance criteria**

- `model->test()` = `Test Pass!`
- 20 measured runs, no crash, no watchdog, `output_variations=0`
- ~293 ms single-core inference at 160 MHz
- free internal / PSRAM unchanged before vs. after the loop

### 1.4 `test_inference` (TFLM)

Two sketches (`test_inference.ino`, `test_simple_model/`), TFLM allocation diagnostics, 32 MB
of stale build artifacts. No image is ever loaded or inferred. **Archive; do not port.**
It is evidence of the abandoned TFLM path, not a source of production code.

### 1.5 Model contract and preprocessing (authoritative)

- Input NHWC `[1,224,224,3]`, int8, exponent −6 ⇒ scale 1/64, zero-point 0, 150,528 B.
- Output `[1,5]`, int8, exponent −6, **raw logits** (no softmax in graph).
- Quantization: `q = floorf(x · 64.0f + 0.5f)`, clamp to [−128,127].
- Pipeline: RGB → stretch resize 224×224 (training used torchvision bilinear + antialias) →
  `/255` → ImageNet mean `[0.485,0.456,0.406]`, std `[0.229,0.224,0.225]`.
- Fused per-channel LUT (from the audit):
  `R: q = round(1.095984245·v − 135.545851528)`
  `G: q = round(1.120448179·v − 130.285714286)`
  `B: q = round(1.115468410·v − 115.484444444)`
- Class order (external only; **not stored inside the `.espdl`**):
  `0 Alternaria_Leaf, 1 Bacterial_Blight, 2 Fusarium_Wilt, 3 Healthy_Leaf, 4 Verticillium_Wilt`.
- Confidence = softmax(logit/64). Logits clip at ±2 ⇒ ceiling ≈ 0.93 and is uncalibrated.
- Argmax on int8 equals logit argmax except ties at 127.
- Known mismatch risks: stretch (not crop) resize, bilinear kernel/antialias differences,
  RGB vs BGR from the JPEG decoder, and calibration performed on a split that may overlap test.

### 1.6 Server contract

| Endpoint | Auth | Body | Response |
|---|---|---|---|
| `GET /api/v1/health` | none | — | 200 |
| `POST /api/v1/inspection/start` | Bearer | JSON `device_id`, `capture_mode`, `planned_image_count` | 201 + server-generated `inspection_id` (`insp_YYYYMMDD_HHMMSS_xxxxxx`) |
| `POST /api/v1/inspection/{id}/image` | Bearer | multipart `image`, `sequence_number`, `capture_mode` | 201 |
| `POST /api/v1/inspection/{id}/analyze` | Bearer | JSON `image_count` | 202 |

Analysis runs **synchronously before** the 202 is returned and may exceed the firmware's 60 s
timeout. Gemini is optional and non-fatal. Status/result endpoints exist but are unused by the
firmware. Server README is stale (wrong paths, claims placeholder AI). **Server code is unchanged
by this audit.**

### 1.7 Secrets and documentation

- Wi-Fi credentials, device token, and LAN server URL are committed in `config.h`. Rotate the
  Wi-Fi password and token; do not carry them into the new project.
- Current docs: `docs/hardware_connections.md`, `docs/MODEL_TRAINING.md`,
  `model_deployment/espdl_optimization_final_report.md`, ESP-DL audit reports.
- Stale: `docs/STAGE_6_FIRMWARE_INTEGRATION_PLAN.md`, `STAGE_5_6_COMPLETION_SUMMARY.md`,
  TFLM crash reports, `server/README.md`. Mark superseded, do not use as design input.

---

## 2. File-by-file migration plan

Action codes: **KEEP** (copy, mechanical edits) · **PORT** (adapt API, logic preserved) ·
**REWRITE** (same purpose, new implementation) · **REFERENCE** (use as spec/test oracle, not built) ·
**DROP** (not carried).

### 2.1 From `camera_capture`

| Source | Destination | Action | Required changes |
|---|---|---|---|
| `camera_capture.ino` | `main/app_main.cpp` + `components/app/inspection_controller.{h,cpp}` | REWRITE | Split boot init from inspection; trigger-driven state machine (`IDLE → CAPTURE → INFER → STORE → UPLOAD`); one image per trigger for v1; use server `inspection_id`; remove boot self-test. |
| `camera_manager.h/.cpp` | `components/camera/camera_driver.{h,c}` | PORT | Start from the IDF probe in `components/camera`; add PID == 0x3660 check, SOI+EOI check, explicit `fb_location = CAMERA_FB_IN_PSRAM`, `grab_mode`, `sccb_i2c_port = 0`; drop `captureImage()` stub. |
| `sd_manager.h/.cpp` | `components/storage/sd_storage.{h,c}` | REWRITE | `esp_vfs_fat_sdmmc_mount` with `SDMMC_SLOT_0`, 1-bit, CLK 39/CMD 38/D0 40; keep 10 MB gate, 4096-B chunks, post-write size verify, free-space query; paths become `/sdcard/...`; add mutex if Wi-Fi task writes concurrently. |
| `wifi_manager.h/.cpp` | `components/net/wifi_manager.{h,c}` | REWRITE | `esp_netif_init` + `esp_event_loop_create_default` + `esp_wifi` STA; connect with event group and bounded timeout; exponential backoff on disconnect; no credentials in source. |
| `api_client.h/.cpp` | `components/net/api_client.{h,c}` | REWRITE | `esp_http_client`; Bearer header; keep multipart field names and endpoint order; parse `inspection_id` with cJSON; per-request timeout ≤ 15 s; bounded retries for 5xx/network; no dead functions. |
| `config.h` | `components/board/board_config.h` + `main/Kconfig.projbuild` + NVS | REWRITE | Pins as `#define`s with `static_assert` uniqueness; Wi-Fi/server/device settings via Kconfig, overridable from NVS; button GPIO confirmed or removed for v1. |
| `serial_display.h/.cpp` | `components/ui/serial_display.{h,cpp}` | KEEP | Replace `Arduino.h` with `esp_log.h`/`freertos`; interface unchanged. |
| `display_interface.h` | `components/ui/display_interface.h` | KEEP | No change. |
| `config.h` camera/SD constants | `components/board/board_config.h` | KEEP values | Values already match the verified IDF probe; single source of truth. |

### 2.2 From `espdl_inference`

| Source | Destination | Action | Required changes |
|---|---|---|---|
| `main/espdl_inference_main.cpp` — model load + tensor dump | `components/inference/model_loader.{h,cpp}` | PORT | Keep magic `EDL2`, size/SHA check, tensor logging; return a typed handle; no benchmark globals. |
| `main/espdl_inference_main.cpp` — run loop + input-refill fix | `components/inference/classifier.{h,cpp}` | PORT | Keep "refill input before every run" semantics; expose `classify(const int8_t* nhwc_150528) → {logits[5], top1, confidence}`; single-core run mode. |
| `main/espdl_inference_main.cpp` — benchmark | `tools/benchmark/` + `components/inference/benchmark.{h,cpp}` | PORT | Keep as a build-time option / separate app, excluded from production path but preserved. |
| `main/espdl_inference_main.cpp` — `model->test()` | `components/inference/model_loader.cpp` (dev build flag) | PORT | Gate behind `CONFIG_APP_RUN_MODEL_SELF_TEST`; off in production. |
| `components/camera/*` | `components/camera/*` | KEEP | Already IDF-correct; add missing validations. |
| `components/storage/*` | `components/storage/*` | KEEP | Rename to `sd_storage`, remove model-specific helpers if any. |
| `main/camera_test.c/.h` | — | DROP | Superseded by `camera_driver`; keep only in the snapshot. |
| `patches/*` | `patches/*` | KEEP byte-identical | Patch + `.orig` + `apply.sh`; verify hash after every `idf.py reconfigure`. |
| `sdkconfig.defaults`, `partitions.csv` | project root | KEEP | 16 MB flash, octal PSRAM, CPU 160 MHz, FATFS LFN, 4 MB factory. |
| `backups/espdl_inference_phase5_snapshot/` | outside new project | REFERENCE | Baseline for diffing and rollback. |

### 2.3 Other artifacts

| Source | Destination | Action |
|---|---|---|
| `model_deployment/espdl_w8a8_optimized_output/*.espdl` | SD `/sdcard/plant_ai/model/` | KEEP; add `model.sha256` manifest |
| `class_mapping.json` | `components/inference/class_labels.h` + `docs/` | KEEP values, converted to a C array |
| `test_inference/` | archive | DROP from production |
| `server/` | unchanged | no migration in this phase |
| TFLM stage docs | `docs/archive/` | mark superseded |

**Migration rule:** copy files into the new tree, never move them out of `camera_capture` or
`espdl_inference`. Both originals stay runnable until the new firmware passes end-to-end.

---

## 3. Final production folder structure

Proposed: `firmware/esp32/cotton_disease_system/` (not created yet).

```
cotton_disease_system/
├── CMakeLists.txt
├── partitions.csv                  # 4 MB factory, nvs, phy_init
├── sdkconfig.defaults              # 16 MB flash, octal PSRAM 80 MHz, CPU 160 MHz, LFN
├── dependencies.lock               # committed after first resolve
├── README.md
├── main/
│   ├── CMakeLists.txt
│   ├── Kconfig.projbuild           # Wi-Fi/server/device/feature flags
│   ├── app_main.cpp                # init order, task creation, idle loop
│   └── app_config.h                # compile-time constants + pin map asserts
├── components/
│   ├── board/
│   │   ├── CMakeLists.txt
│   │   └── board_config.h          # single source of truth for all GPIOs
│   ├── camera/
│   │   ├── CMakeLists.txt
│   │   └── camera_driver.{h,c}     # OV3660 init/capture, PID + JPEG validation
│   ├── inference/
│   │   ├── CMakeLists.txt
│   │   ├── model_loader.{h,cpp}    # EDL2 load, SHA check, tensor contract
│   │   ├── classifier.{h,cpp}      # run + argmax + softmax(logit/64)
│   │   ├── class_labels.h          # 5-class order, canonical
│   │   └── benchmark.{h,cpp}       # preserved Phase 5 harness (dev flag)
│   ├── vision/
│   │   ├── CMakeLists.txt
│   │   ├── jpeg_decode.{h,c}       # JPEG → RGB888 (one decoder only)
│   │   ├── resize_bilinear.{h,c}   # 800×600 → 224×224, antialias-aware
│   │   └── quantize_lut.{h,c}      # fused ImageNet LUT → int8 NHWC
│   ├── storage/
│   │   ├── CMakeLists.txt
│   │   ├── sd_storage.{h,c}        # mount, free space, chunked write + verify
│   │   └── result_store.{h,c}      # JPEG + JSON sidecar per inspection
│   ├── net/
│   │   ├── CMakeLists.txt
│   │   ├── wifi_manager.{h,c}      # STA + event group + backoff
│   │   └── api_client.{h,c}        # esp_http_client, 4 endpoints
│   └── ui/
│       ├── CMakeLists.txt
│       ├── display_interface.h
│       └── serial_display.{h,cpp}  # optional TFT later
├── tools/
│   ├── apply_espdl_patch.sh
│   ├── verify_patch_hash.py
│   ├── golden_preprocess.py        # PC reference tensor for fixed JPEGs
│   └── make_golden_vectors.py
├── patches/
│   ├── esp-dl-3.3.14-s3-negative-mac-shift.patch
│   └── dl_tie728_s8.S.orig
└── docs/
    ├── ARCHITECTURE.md
    ├── BUILD.md
    ├── VALIDATION.md
    └── API.md
```

**Boot order (production):** NVS → board checks → SD mount → model load → camera init →
Wi-Fi init (non-fatal) → create inspection task → idle/trigger.

**Inspection order:** capture JPEG → save JPEG → decode RGB → resize → quantize → inference →
argmax/confidence → write JSON sidecar → optional upload (never blocks the result).

Rationale for `components/`: each unit has its own `CMakeLists.txt`, explicit `REQUIRES`, and no
cyclic dependencies; `main` only orchestrates. This is what keeps camera, inference, and network
independently testable.

---

## 4. Dependency and GPIO conflict report

### 4.1 GPIO map

| Function | GPIO | Used by | Conflict |
|---|---|---|---|
| Camera SIOD / SIOC | 4 / 5 | camera | none (no other I2C device) |
| Camera VSYNC / HREF / PCLK | 6 / 7 / 13 | camera | none |
| Camera XCLK | 15 | camera | none |
| Camera D0–D7 | 11, 9, 8, 10, 12, 18, 17, 16 | camera | none |
| Camera PWDN / RESET | −1 / −1 | camera | not wired |
| SD CLK / CMD / D0 | 39 / 38 / 40 | SDMMC 1-bit | **overlaps JTAG (39–42)**; JTAG disabled — acceptable |
| Button (placeholder) | 14 | none (unused) | free, but confirm board routing before enabling |
| USB D− / D+ | 19 / 20 | USB-Serial/JTAG | do not repurpose |
| UART0 TX / RX | 43 / 44 | console | do not repurpose |
| Strapping | 0, 3, 45, 46 | boot/JTAG sel/VDD_SPI | avoid |
| SPI flash | 26–32 | N16R8 flash | unavailable |
| Octal PSRAM | 33–37 | N16R8 PSRAM | unavailable |
| Free candidates | 1, 2, 21–25, 41, 42 | — | 41/42 are JTAG MTDI/MTDO; usable if JTAG stays off |

**Verdict:** camera and SD do not overlap. The only shared resource is JTAG vs. SD on 39/40,
which is already the working configuration in both projects. No GPIO change is required.

Electrical note: camera + SD transients on the 3.3 V rail; use a stable 5 V supply and keep the
camera XCLK lead short. Do not power the camera from a GPIO.

### 4.2 Component inventory and duplicates

| Component | Version | Source | Notes |
|---|---|---|---|
| ESP-IDF | 5.5.6 | local install | target esp32s3 |
| `espressif/esp-dl` | 3.3.14 | managed | **pin exactly**; source-patched |
| `espressif/esp32-camera` | 2.1.8 (from `^2.0.4`) | managed | requires IDF ≥5.1 |
| `espressif/esp_jpeg` | 1.3.2 | transitive (esp32-camera) | candidate decode path |
| `espressif/esp_new_jpeg` | 1.0.2 | transitive (esp-dl) | second JPEG decoder |
| `espressif/dl_fft` | 0.8.0 | transitive (esp-dl) | unused by this model |
| `esp_wifi`, `esp_netif`, `esp_http_client`, `mbedtls`, `nvs_flash`, `fatfs`, `sdmmc`, `driver`, `esp_timer`, `json` | IDF built-in | — | add to `REQUIRES` |

**Duplicate decoder risk:** both `esp_jpeg` and `esp_new_jpeg` provide JPEG decode. Pick **one**
for the vision path (prefer `esp_jpeg`, the camera-aligned API), confirm no duplicate symbols at
link, and do not call both. ESP-DL may keep `esp_new_jpeg` internally regardless.

**Not needed:** Wi-Fi provisioning libs, OTA, HTTPS/mbedTLS certs (server is HTTP on LAN),
ArduinoJson (use cJSON), TFLM.

### 4.3 Flash and partition budget

| Item | Bytes |
|---|---|
| Camera build today | 1,302,832 |
| Estimated Wi-Fi + lwIP + HTTP + cJSON | +400–600 KB |
| Estimated vision (decode/resize/quantize) | +50–100 KB |
| Projected app | ~1.8–2.0 MB |
| Factory partition | 4 MB |
| Projected free | ~2.0–2.2 MB (50%+) |

16 MB flash total; `factory` occupies 0x10000–0x410000. No OTA slot is planned, so no partition
change is needed. **Measure after M6; do not assume.**

### 4.4 RAM / PSRAM budget

| Item | Approx. |
|---|---|
| Model + runtime tensors (measured drop) | ~2.24 MB PSRAM |
| PSRAM free after Phase 5 load | 6.15 MB |
| 2× SVGA JPEG frame buffers | ~0.2–0.4 MB |
| Decoded RGB888 800×600 | 1.44 MB |
| Quantized input 224×224×3 | 0.15 MB |
| Peak estimate | ~4.2 MB of 8 MB |
| Internal free after load | 313,931 B |
| Wi-Fi/lwIP/mbedtls internal demand | ~50–80 KB |

**Verdict:** PSRAM is sufficient if decode buffers are freed before the next capture and
inference does not overlap with a second decode. Internal RAM is the tighter constraint: verify
Wi-Fi init *after* model load (313 KB free) and measure; if it fails, load Wi-Fi first or reduce
task stacks. Plan: one capture at a time, single inspection worker task, 8 KB stack.

---

## 5. Recommended integration sequence

Each milestone is independently flashable and has an explicit rollback. **No milestone starts
until this plan is approved.**

| Milestone | Work | Pass criteria | Rollback |
|---|---|---|---|
| **M0 — Freeze** | Record hashes of model, patched kernel, Phase 5 bin; decide `espdl_inference` restore; tag/commit current state; archive TFLM docs | Hashes recorded; snapshot verified restorable | n/a |
| **M1 — Skeleton** | Create `cotton_disease_system` with board config, sdkconfig, partitions, patches; empty `app_main`; apply patch; build | Builds; patched kernel SHA matches; binary < 1.4 MB | Delete new folder |
| **M2 — Storage + model** | Port `sd_storage`, `model_loader`, `classifier`, benchmark; SD mount + load + `test()` + 20-run benchmark | SD mounts at `/sdcard`; load ≈2.6 s; test passes; avg 293 ms ±5%; `output_variations=0`; heap/PSRAM stable | Revert to M1 |
| **M3 — Camera** | Port camera driver; init + one SVGA JPEG; save to SD and verify | PID 0x3660; 800×600; SOI+EOI valid; file size matches; model still accessible after init | Disable camera component |
| **M4 — Preprocess** | Decode JPEG → RGB, stretch resize 224×224, fused LUT quantize; golden test vs PC | Fixed JPEGs: int8 tensor matches PC golden vector exactly; no BGR swap; memory peak measured | Keep M3 |
| **M5 — On-device classify** | camera → preprocess → inference → argmax/confidence; log only, no upload | 20/20 captures classify without crash; PC/device argmax agree 100% on fixed set; ≤1 LSB tensor diff; stable outputs | Keep M4 |
| **M6 — Persist results** | JPEG + JSON sidecar per inspection; inspection ID from `/start` or local UTC timestamp; free-space gate | 50 inspections: 50/50 files valid, no corruption, free-space gate works | Keep M5 |
| **M7 — Network** | Wi-Fi STA + 4 HTTP endpoints; upload JPEG + analyze; non-blocking; offline fallback | 20 uploads OK; reconnect after AP drop; analysis timeout handled; inspection completes offline | Disable net task |
| **M8 — Soak** | 100-inspection end-to-end + 30 min powered run | No WDT/reset; internal free drift <8 KB; PSRAM drift <32 KB; all files valid | Keep M7 |

Ordering rationale: model first (proves the patched kernel survives the new project), camera
second (proves coexistence), preprocessing third (the highest-accuracy-risk step, testable in
isolation), inference fourth, network last (largest RAM consumer and least critical).

**CPU frequency:** keep 160 MHz for parity with the verified 293 ms result. A 240 MHz experiment
is a separate, re-benchmarked change; do not silently switch.

---

## 6. Risks and validation tests

### 6.1 Risk register

| # | Risk | Sev. | Detection | Mitigation |
|---|---|---|---|---|
| R1 | Kernel patch lost/overwritten by component re-resolve | High | Kernel SHA check in build script | Patch + `.orig` + `verify_patch_hash.py`; fail build on mismatch; pin esp-dl 3.3.14 |
| R2 | Preprocessing mismatch → wrong predictions | High | Golden-vector diff; confusion on fixed set | Fused LUT with exact constants; resize test vs torchvision; no BGR swap; validate on 50 labeled images |
| R3 | JPEG decode color order or format wrong | High | Compare decoded RGB against PC | Fixed test JPEG; check R/G/B channel means; use one decoder |
| R4 | Internal RAM exhaustion with Wi-Fi | High | `esp_get_free_heap_size` at each init | Order init; 8 KB stacks; no TLS; measure before enabling AP |
| R5 | PSRAM fragmentation from repeated decode | Medium | Free/max-block PSRAM per cycle | Decode into one preallocated buffer; free frame buffer immediately after copy |
| R6 | Blocking upload delays capture | Medium | Timing logs | Separate net task + queue; upload best-effort; result stored locally first |
| R7 | Synchronous server analysis > 60 s | Medium | HTTP timeout logs | 15 s per request; treat analyze as fire-and-forget; do not block UI |
| R8 | SD corruption / write failure | Medium | Post-write size + reopen | Chunked write, fsync, free-space gate, JSON written after JPEG |
| R9 | Hardcoded credentials leaked | High | Repo scan | Rotate password/token; Kconfig/NVS; keep secrets out of git |
| R10 | Camera + SD + Wi-Fi current spikes / brownout | Medium | Reset reason, brownout logs | Stable 5 V supply; bulk cap; shorter XCLK leads |
| R11 | Confidence is clipped/uncalibrated | Medium | Logit distribution | Report top-1 + relative margin; do not present 0.93 as calibrated probability |
| R12 | Label order mismatch | High | Golden classification | Single `class_labels.h` generated from `class_mapping.json`; unit test string↔index |
| R13 | App partition overflow after net added | Low | `idf.py size` | 4 MB factory; measure at M7; no OTA |
| R14 | Watchdog from long inference | Low | Task WDT warnings | Inference in its own task; feed WDT; `vTaskDelay(1)` per cycle (Phase 5 fix) |

### 6.2 Validation test matrix

| Test | Procedure | Pass criteria |
|---|---|---|
| V0 — Integrity | SHA-256 of model + patched kernel; `model->test()` | Exact hashes; `Test Pass!` |
| V1 — Build | Clean build of new project | Success; patched-kernel hash unchanged; `idf.py size` recorded |
| V2 — Storage | Mount, write 10 MB test pattern, read back, delete | 10/10 byte-identical; mount time logged |
| V3 — Model | Load, dump tensors, 3+20 benchmark | Load 2.6 s ±10%; avg 293 ms ±5%; variations 0; memory delta <8 KB |
| V4 — Camera | 10 captures, save each, verify | 10/10 SOI+EOI; 800×600; PID 0x3660; model file readable after |
| V5 — Preprocess parity | 5 fixed JPEGs: PC golden tensor vs device | int8 tensors identical; if decode libs differ, ≤1 LSB on ≥99.9% elements |
| V6 — Classification parity | Same 5 JPEGs through PC and device | Argmax identical 5/5; logits within ±1 on ≥99% elements |
| V7 — Accuracy spot check | 50 labeled images through device | Top-1 ≥ PC model accuracy − 3 points; no class collapse |
| V8 — Persistence | 50 inspections | 50 JPEG + 50 JSON valid; timestamps/IDs unique; free-space gate triggers |
| V9 — Network | 20 uploads; AP drop mid-run; server stopped | 20/20 accepted; reconnect ≤30 s; inspection completes offline |
| V10 — Soak | 100 cycles, 30 min | No reset/WDT; heap drift <8 KB; PSRAM drift <32 KB; all outputs stable |
| V11 — Regression | Re-run Phase 4 test after camera + Wi-Fi enabled | `Test Pass!`; benchmark unchanged |

**Golden data:** commit 5 representative JPEGs (2 healthy, 3 diseased, 1 low-light) and their
PC-generated int8 tensors + logits under `tools/golden/`. These are test fixtures, not training
data; the model is never retrained in this phase.

---

## 7. Decisions needed before M1

1. **`espdl_inference` disposition:** restore from the Phase 5 snapshot (recommended) or keep the
   unflashed Phase 6.1 camera additions as-is?
2. **New project seeding:** copy `sdkconfig.defaults`, `partitions.csv`, and `patches/` from
   `espdl_inference`, plus the audited camera/storage components (recommended), or scaffold from
   `idf.py create-project`?
3. **v1 trigger:** serial command / single button on a confirmed GPIO / automatic boot cycle?
   (`camera_capture` used an automatic boot cycle; that is the behavior being replaced.)
4. **Upload policy:** store-then-upload best-effort (recommended), or upload-only with local
   fallback?
5. **Credentials storage:** Kconfig with a git-ignored `sdkconfig.defaults.local` (simplest) or
   NVS provisioning (safer)?
6. **Image format on SD:** keep JPEG only, or JPEG + JSON sidecar (recommended)?

---

## 8. Audit conclusion

- Camera, SD, and model are **hardware-compatible and GPIO-clean**; no pin changes are needed.
- The verified inference path is reproducible **only** in IDF with the patched kernel; the
  production build must preserve it byte-for-byte.
- `camera_capture` contributes proven workflow logic but contains real defects (use-after-return,
  boot-time one-shot, ID collisions, blocking reconnect) that must be rewritten, not copied.
- The highest-risk technical work is **preprocessing parity**, not inference speed or memory.
- `espdl_inference` is currently in an unflashed, modified state; it must be restored or labelled
  before it is used as a baseline.

**Stopping here.** No folders created, no files migrated, no project modified. Awaiting review of
this plan before M0/M1.
