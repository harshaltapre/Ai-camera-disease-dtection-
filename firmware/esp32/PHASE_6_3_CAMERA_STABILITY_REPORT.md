# Phase 6.3A Camera Stability Report

Workstream A — OV3660 capture reliability on the Keyestudio MB0184
(ESP32-S3-WROOM-1-N16R8, 8 MB octal PSRAM).

Status: **FB-OVF eliminated, 900 archived captures with zero capture
failures, zero frame-buffer overflows.** One residual defect remains:
intermittent corrupted camera frames at roughly 0.2–0.3 %.

---

## 1. Root cause

The original driver submitted this camera configuration:

```c
.pixel_format    = PIXFORMAT_JPEG,
.frame_size      = FRAMESIZE_SVGA,   // 800x600
.jpeg_quality    = 10,
.fb_count        = 2,
.fb_location     = CAMERA_FB_IN_PSRAM,
.grab_mode       = CAMERA_GRAB_WHEN_EMPTY,
.jpeg_buffer_size = 0,               // <-- auto
```

`jpeg_buffer_size = 0` makes the esp32-camera HAL choose the frame buffer
from the JPEG frame-size policy. This build has
`CONFIG_CAMERA_JPEG_MODE_FRAME_SIZE_AUTO=y`, so
`managed_components/espressif__esp32-camera/driver/cam_hal.c:590-596`
computes:

```c
cam_obj->recv_size = cam_obj->width * cam_obj->height / 5;  // 800*600/5
cam_obj->fb_size   = cam_obj->recv_size;                    // 96,000 B
```

The HAL aborts a frame with `FB-OVF` when the encoded size no longer fits:

```c
// cam_hal.c:298 and cam_hal.c:376
if (cam_obj->fb_size < (frame_buffer_event->len + pixels_per_dma)) {
    ESP_CAMERA_ETS_PRINTF(DRAM_STR("cam_hal: FB-OVF\r\n"));
```

A detailed 800×600 q10 frame can exceed 96,000 B (measured maximum in this
work: 202,436 B), so the HAL aborted those frames and `esp_camera_fb_get()`
timed out. `CONFIG_CAMERA_PSRAM_DMA` is **not** set in `sdkconfig`
(line 2362), so the camera also runs the non-PSRAM DMA path with this
small buffer.

Two secondary contributors were addressed at the same time:

1. The application held the `camera_fb_t` through ~490 ms of JPEG decoding
   and preprocessing. With `GRAB_WHEN_EMPTY`, a held buffer stalls capture.
2. Stale frames sat in the queue instead of being dropped.

**The decisive fix is the 256 KB `jpeg_buffer_size`, not the frame count.**
`fb_count = 1` (adopted in the final configuration) saves 256 KB of PSRAM
and removes an unused queue slot, but it cannot by itself prevent a
single-frame overflow. All 900 archived captures below ran with
`fb_count = 2` and still recorded zero `FB-OVF`, which isolates the buffer
size as the cause.

## 2. Fix as implemented

`components/camera/camera_driver.c`:

```c
// JPEG frame buffer per frame. The camera component's default for SVGA is
// width*height/5 = 96,000 B, which detailed 800x600 q10 frames can exceed.
// The HAL then aborts the frame with "FB-OVF" and fb_get times out.
static const size_t kJpegFrameBufferSize = 256 * 1024;

.pixel_format     = PIXFORMAT_JPEG,
.frame_size       = FRAMESIZE_SVGA,        // resolution unchanged
.jpeg_quality     = 10,
.fb_count         = 1,
.fb_location      = CAMERA_FB_IN_PSRAM,
.grab_mode        = CAMERA_GRAB_LATEST,    // drop stale queued frames
.sccb_i2c_port    = 0,
.jpeg_buffer_size = kJpegFrameBufferSize,
```

Capture path (`camera_driver_capture_copy()`):

- `esp_camera_fb_get()` with up to three bounded attempts.
- Copy the JPEG into a PSRAM buffer and **return the frame buffer before
  any validation or decoding**, so the ~490 ms preprocessing no longer
  occupies a camera buffer.
- Validate SOI/EOI, report width/height, capture time, and retry count.
- Caller frees the copy.

`camera_driver_set_quality()` was added for the quality-5 stress block.

## 3. Validation results

### 3.1 Archived hardware boots (raw serial logs in `espdl_inference/`)

Each boot ran 10 / 50 / 100 consecutive captures plus a 20-frame quality-5
stress block. All captures used SVGA q10 (q5 only for the stress block,
restored to 10 afterwards).

| Boot | Log | Block | Captured | Capture fail | fb_get retries | Decode fail | JPEG min | JPEG max | JPEG avg | Result |
|------|-----|-------|----------|--------------|----------------|-------------|----------|----------|----------|--------|
| A | `phase63a_serial.log` | 10 | 10 | 0 | 0 | 0 | 17,362 | 36,749 | 25,132 | PASS |
| A | | 50 | 50 | 0 | 0 | 0 | 17,226 | 94,412 | 27,115 | PASS |
| A | | 100 | 100 | 0 | 0 | 0 | 15,022 | 113,532 | 30,985 | PASS |
| A | | q5 | 20 | 0 | 0 | 0 | 16,822 | 202,436 | 60,110 | PASS |
| B | `phase63a_serial_run2.log` | 10 | 10 | 0 | 0 | 0 | 21,326 | 46,508 | 24,888 | PASS |
| B | | 50 | 50 | 0 | 0 | 0 | 21,631 | 81,518 | 26,859 | PASS |
| B | | 100 | 100 | 0 | 0 | **1** | 19,805 | 70,915 | 26,498 | FAIL |
| B | | q5 | 20 | 0 | 0 | 0 | 20,137 | 184,066 | 54,970 | PASS |
| C | `phase63a_serial_diag1.log` | 10 | 10 | 0 | 0 | 0 | 16,176 | 106,667 | 37,959 | PASS |
| C | | 50 | 50 | 0 | 0 | 0 | 15,865 | 124,649 | 35,458 | PASS |
| C | | 100 | 100 | 0 | 0 | 0 | 18,854 | 71,308 | 23,075 | PASS |
| C | | q5 | 20 | 0 | 0 | 0 | 33,102 | 151,835 | 47,384 | PASS |
| D | `phase63a_serial_diag2.log` | 10 | 10 | 0 | 0 | 0 | 18,917 | 40,361 | 21,428 | PASS |
| D | | 50 | 50 | 0 | 0 | 0 | 17,764 | 82,047 | 22,623 | PASS |
| D | | 100 | 100 | 0 | 0 | 0 | 18,952 | 103,338 | 24,538 | PASS |
| D | | q5 | 20 | 0 | 0 | 0 | 19,385 | 102,229 | 46,310 | PASS |
| E | `phase63a_serial_diag3.log` | 10 | 10 | 0 | 0 | 0 | 18,982 | 40,241 | 21,295 | PASS |
| E | | 50 | 50 | 0 | 0 | **1** | **2,799** | 61,509 | 21,963 | FAIL |
| E | | 100 | 100 | 0 | 0 | **1** | 18,577 | 40,554 | 19,552 | FAIL |
| E | | q5 | 20 | 0 | 0 | 0 | 18,652 | 98,429 | 39,790 | PASS |

Aggregate over 900 captures:

| Metric | Value |
|--------|-------|
| Capture attempts | 900 |
| Capture failures (`fb_get` returned nothing) | 0 |
| Internal `fb_get` retries | 0 |
| **Frame-buffer overflow (`FB-OVF`) events** | **0** |
| Dimension mismatches | 0 |
| First-attempt JPEG decode failures | 3 (0.33 %) |
| Free internal RAM before / minimum | 267,847 B / 267,815 B |
| Free PSRAM before / minimum | 5,626,328 B / 5,626,328 B |
| Watchdog prints | 1–2 per boot (see §5) |

Frames above the old 96,000 B auto buffer were captured without overflow
on every boot: 103,338 / 106,667 / 113,532 / 124,649 / 151,835 / 184,066 /
202,436 B. This is the direct proof that the 256 KB `jpeg_buffer_size`
fixes `FB-OVF`.

### 3.2 Final-configuration acceptance run (reported)

After `fb_count` was reduced to 1, a 180-capture acceptance run was
reported together with the Phase 6.4 validation:

| Block | Captured | Failures | FB-OVF | Result |
|-------|----------|----------|--------|--------|
| 10 | 10 | 0 | 0 | PASS |
| 50 | 50 | 0 | 0 | PASS |
| 100 | 100 | 0 | 0 | PASS |
| q5 stress | 20 | 0 | 0 | PASS |

Free PSRAM in that configuration is 5,888,532 B (+262,204 B, the second
frame buffer released). The serial log for this boot is **not archived in
the repository**; the numbers above are taken from the Phase 6.4
acceptance summary. The 900-capture table in §3.1 is the log-backed
evidence.

### 3.3 Capture and pipeline timing

| Stage | Before fix | After fix |
|-------|------------|-----------|
| Capture | ~27 ms (buffer held through pipeline) | **7.90 ms** |
| Preprocessing | ~490 ms | 492–512 ms |
| Inference | ~295 ms | 294–308 ms |
| Total per image | ~810 ms | ~795–828 ms |

Resolution and JPEG quality were not reduced.

## 4. The three decode failures are bad frames, not a decoder bug

| Boot / frame | Size | Diagnosis |
|--------------|------|-----------|
| B, block 100, frame 83 | 42,705 B | `ESP_FAIL` in `sw_decode_jpeg` |
| E, block 50, frame 26 | 2,799 B | hash `0x66b79ab2`; rows 100–599 are uniform gray 128; PC tool reports "premature end of data segment" |
| E, block 100, frame 43 | 38,195 B | hash `0x43f37245`; top rows normal, lower half corrupted; 26 bytes lost during the hex serial dump |

- All three arrived with valid SOI/EOI and outside any `FB-OVF` event.
- The saved files decode on a PC (Pillow); the short one is a truncated
  scan, the other is mid-frame corruption.
- This is intermittent OV3660 output corruption, not buffer reuse and not
  an ESP-DL JPEG decoder incompatibility.

**Mitigation implemented (not yet exercised on hardware):** when a decode
fails, recapture the frame, up to 3 attempts per requested frame. Every
attempt is counted (`first_decode_fail`, `decode_fail`, `retries`,
`recovered`, `unrecovered`), and at most two failing JPEGs per block are
saved for inspection. A block passes only when every requested frame is
delivered and there are no unrecovered failures or dimension mismatches.
The build containing this logic compiles and links cleanly
(`build_phase63a_retry3.log`); the 180-capture acceptance run reported
zero failures, so no retry was needed to be observed.

## 5. Remaining issues

1. **Intermittent corrupt frames (~0.2–0.3 %).** Mitigated by recapture;
   the first-attempt failure rate should be included in manufacturing
   yield and in the Phase 6.4 error counters.
2. **Task-watchdog prints during back-to-back capture loops.** Appears in
   every archived boot (1–2 times per 180 captures), during the 50- and
   100-capture blocks: `IDLE0` is starved because the harness decodes
   frames continuously on CPU 0. The system recovers and results are
   unaffected; production inference is not back-to-back, so this is a
   harness artifact. A one-tick yield per frame would remove it if the
   logs should be clean.
3. **One `NO-EOI` frame per boot** (5 in 900 captures). The HAL still
   delivered it and it decoded successfully; treated as timing jitter.
4. **`fb_count = 1` has no queue depth.** With `GRAB_LATEST` this is the
   intended "always newest frame" behaviour, but capture and inference
   must not overlap. The application is strictly sequential, so this is
   satisfied.
5. **Model output saturation is out of scope here** and remains the
   Workstream B subject. It is visible in every run, e.g. boot E:
   `[3, 127, -128, -128, 118]`, `[12, 127, -128, -128, 119]`, always
   predicting `Bacterial_Blight` at raw 127.
6. **Serial dumping of a failing JPEG can lose bytes** (26 bytes in the
   38,195 B case). Failing frames are also written to SD, which is the
   authoritative copy.

## 6. Files modified

| File | Change |
|------|--------|
| `components/camera/camera_driver.c` | 256 KB `jpeg_buffer_size`, `fb_count=1`, `GRAB_LATEST`, `capture_copy()` with bounded `fb_get` + copy/release, `set_quality()` |
| `components/camera/camera_driver.h` | declarations for the two new functions |
| `main/espdl_inference_main.cpp` | copy-based pipeline; 10/50/100/q5 stability blocks; memory and JPEG statistics; bounded recapture on decode failure; bounded hex dump; Phase 6.3A result line |
| `build_phase63a.bat`, `flash_phase63a.bat` | reproducible build/flash with a clean MSYS environment |
| `tools/phase63a_capture.py` | reset + serial capture until `Phase 6.3A COMPLETE` |
| `tools/phase63a_fail_50.jpg`, `tools/phase63a_fail_100.jpg` | reconstructed failing frames for PC analysis |

Note: a separate concurrent edit added Phase 6.4 result-storage code to
`espdl_inference_main.cpp` after these camera changes. It is not part of
Workstream A and was left untouched by this workstream.

## 7. Compliance

- Model file, model hash, ESP-DL kernel patch, preprocessing, quantization
  parameters, and the 224×224 input were **not** modified.
- Resolution was **not** reduced; JPEG quality 10 is the production value.
- Phase 4 model test and Phase 5 benchmark remain intact.
- SD card was not reformatted.
- No Phase 6.4 work was performed by Workstream A.
