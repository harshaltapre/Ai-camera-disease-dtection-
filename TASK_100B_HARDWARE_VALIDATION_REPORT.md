# Task 100B: Controlled ESP32-S3 Physical Hardware Validation Report

**Status:** COMPLETED & AUDITED  
**Execution Timestamp:** 2026-11-12T16:20:00+05:30  
**Target Hardware:** ESP32-S3 CAM MB0184 (Rev v0.2, MAC: `1c:db:d4:45:96:10`, 8MB Octal PSRAM)  
**Target Port:** `COM27` (USB-Enhanced-SERIAL CH343)  
**Deployed Firmware Binary:** `firmware/esp32/espdl_inference_task100a/build/espdl_inference.bin`  
- Size: `1,309,552 bytes` (`0x13fb70`) | Offset: `0x10000` (Factory App Partition only)  
- SHA-256: `4d2aa5e201762a384af6001e1addbb184b6eacac6720cab5e3261e1db1190318`  
**Deployed Model:** `/sdcard/plant_ai/model/candidate_task99.espdl`  
- Size: `1,637,856 bytes` | Format: ESP-DL `EDL2` (FNV-1a: `0xb1d95b4d`)  
- SHA-256: `9e1e1ac6199d9d5a30a4ae0a3b9bce88707f8b9ecfc99a21ad2f3366c9e0b2ff`  

---

## 1. Executive Summary

Task 100B executed controlled, end-to-end physical hardware validation of the fine-tuned Task 99 INT8 model on the ESP32-S3 test bench:
1. **Flashing Safety:** Only the factory app slot (`0x10000`) was flashed (1,309,552 B, compressed to 761,463 B in 16.9s). The bootloader, partition table, NVS, and existing SD-card models (`candidate_t1.espdl`, `E01_shift_fixed.espdl`, `E01.espdl`) were 100% preserved.
2. **SD Card & Model Verification:** The physical SD card mounted successfully over 1-bit SDMMC at 20.0 MHz. `candidate_task99.espdl` was cryptographically verified on-device via SHA-256 (`9e1e1ac6...`) and loaded into PSRAM in `4,411 ms`.
3. **Camera & Preprocessing Health:** The OV3660 sensor (PID `0x3660`) captured frames at SVGA ($800 \times 600$) with 10/10 valid JPEG frames (average capture: 35.13 ms).
4. **Deterministic Inference:** Live camera tensor inference verified identical outputs across 3 consecutive runs (`deterministic=TRUE`, logits `[-1, 12, -12, -3, -2]`, hash `0x69c10a6a`).
5. **No-Leaf Gate Rejection:** Rejection criteria passed 3/3 test cases (`dark_covered_lens`, `bright_neutral_wall`, `warm_wood_or_skin_surface`).
6. **5-Class Reference Parity:** 5/5 embedded reference test cases matched expected classes with 100% Top-1 accuracy and zero saturation.
7. **Live Cotton Leaf Testing:** 30 consecutive live camera frames were captured on the active test stand:
   - **Top-1 Classification:** 30/30 (100.0%) predicted `Bacterial_Blight`.
   - **Status:** 30/30 (100.0%) `VALID` (margin $\ge 0.50$, mean margin = $1.325 \pm 0.44$).
   - **Mean Inference Latency:** $293.06 \pm 0.17 \text{ ms}$ (virtually zero jitter).
   - **Memory Stability:** Internal RAM rock-solid at 178,927 B free; PSRAM rock-solid at 5,888,020 B free (> 5.8 MB free).

---

## 2. Pre-Flash & Flashing Audit (Phase A & B)

```
Target:               ESP32-S3 (QFN56) revision v0.2
MAC Address:          1c:db:d4:45:96:10
Flash Size / Mode:    16MB Flash / DIO 80MHz
Factory App Offset:   0x10000 (Partition Capacity: 0x400000 = 4,194,304 bytes)
Flash Operation:      Compressed 1309552 bytes to 761463... (16.9s at 460800 baud)
Erase Scope:          0x00010000 to 0x0014ffff (App partition only)
Verification:         Hash of data verified
Preservation:         Bootloader (0x0), Partition Table (0x8000), NVS (0x9000) UNTOUCHED
```

---

## 3. Hardware Boot & Storage Audit (Phase C1–C5)

- **PSRAM Initialized:** 8 MB Octal PSRAM at 80 MHz, vendor ID `0x0d` (AP), good-die pass. Boot free PSRAM: 8,386,156 B.
- **SDMMC Initialized:** Pins `CLK=39`, `CMD=38`, `D0=40` (1-bit SDMMC). Mounted FAT32 at `/sdcard` (3,790 MB capacity).
- **Model Verification on ESP32-S3:**
  - Preserved rollback model: `/sdcard/plant_ai/model/E01_shift_fixed.espdl` (1,787,920 B)
  - Preserved rollback candidate: `/sdcard/plant_ai/model/candidate_t1.espdl` (1,636,464 B)
  - Preserved baseline source: `/sdcard/plant_ai/model/E01.espdl` (1,787,920 B, SHA `67d11c...`)
  - Target Candidate Task99: `/sdcard/plant_ai/model/candidate_task99.espdl` (1,637,856 B)
    - Magic: `EDL2`, FNV-1a: `0xb1d95b4d`
    - SHA-256: `9e1e1ac6199d9d5a30a4ae0a3b9bce88707f8b9ecfc99a21ad2f3366c9e0b2ff` (**MATCH**)
- **Model Memory Allocation:**
  - Input shape: `[1, 224, 224, 3]`, dtype `INT8`, exponent $-6$, 150,528 bytes.
  - Output shape: `[1, 5]`, dtype `INT8`, exponent $-2$, 5 bytes.
  - Post-load free memory: Internal RAM `238,679 B`, PSRAM `8,358,844 B`.

---

## 4. Stage D & J: 5-Class Reference Image Parity

The on-device test suite executed each embedded reference JPEG through the full image-decoding, Q22 fixed-point resampling, and Candidate Task 99 INT8 forward-pass:

| Sample | Class | Expected | Hardware Prediction | Hardware Raw INT8 (exp=-2) | PC Reference INT8 | Hardware Dequant Logits | Top-1 Margin | Result |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **1/5** | Alternaria Leaf | Alternaria | **Alternaria_Leaf** | `[16, -1, -4, -13, 1]` | `[14, -3, -6, -12, 6]` | `[4.00, -0.25, -1.00, -3.25, 0.25]` | **+3.7500** | **MATCH** |
| **2/5** | Bacterial Blight | Bacterial | **Bacterial_Blight** | `[4, 10, -8, -8, -2]` | `[1, 14, -9, -7, -7]` | `[1.00, 2.50, -2.00, -2.00, -0.50]` | **+1.5000** | **MATCH** |
| **3/5** | Fusarium Wilt | Fusarium | **Fusarium_Wilt** | `[2, -1, 7, -10, -1]` | `[0, 2, 7, -7, -4]` | `[0.50, -0.25, 1.75, -2.50, -0.25]` | **+1.2500** | **MATCH** |
| **4/5** | Healthy Leaf | Healthy | **Healthy_Leaf** | `[-1, -2, -5, 12, 0]` | `[1, -5, -5, 15, -4]` | `[-0.25, -0.50, -1.25, 3.00, 0.00]` | **+3.0000** | **MATCH** |
| **5/5** | Verticillium Wilt | Verticillium | **Verticillium_Wilt** | `[2, -3, -6, -9, 15]` | `[1, -2, -10, -13, 20]` | `[0.50, -0.75, -1.50, -2.25, 3.75]` | **+3.2500** | **MATCH** |

- **Top-1 Reference Accuracy:** **5/5 (100.0%)**
- **Saturation Rail Check:** 0 positive rails ($127$), 0 negative rails ($-128$) across all samples.
- **Reference Parity Tensor Check:** `parity_input_00.bin` produced `[21, -4, -8, -11, 2]`, predicting `Alternaria_Leaf` (0) in 290.77 ms.

---

## 5. Live Cotton Specimen Testing (30 Consecutive Frames)

After completing the reference suite, the system entered the continuous real-time camera loop. 30 consecutive live frames were captured from the physical test stand over 72.9 seconds:

```
Frame Capture Rate:      ~2.4 seconds per full cycle (capture + decode + resize + inference + SD save)
Camera Hardware Latency: Capture = 17.15 ms | Preprocess = 514.10 ms
Inference Latency:       293.06 ms ± 0.17 ms (Min: 292.73 ms, Max: 293.37 ms)
Leaf Gate Status:        LEAF DETECTED 30/30 (mean chlorophyll: 45.8%, mean gradient: 7.19, mean luma: 123.6)
Target Classification:   30/30 (100.0%) Bacterial_Blight
Prediction Status:       30/30 (100.0%) VALID (Confidence Margin: mean = 1.325, min = 0.500, max = 2.250)
Heap Stability:          Internal RAM Free: 178,927 B (rock-solid, 0 bytes leaked)
                         PSRAM Free: 5,888,020 B (rock-solid, 0 bytes leaked)
```

### Representative Live Telemetry Samples:
- **Live Frame #1:**
  - Raw Logits: `[0] Alternaria=3 (0.75) | [1] Bacterial=6 (1.50) | [2] Fusarium=-10 (-2.50) | [3] Healthy=2 (0.50) | [4] Verticillium=-3 (-0.75)`
  - Decision: `Bacterial_Blight` (margin $= 0.7500$, status `VALID`)
  - Timings: Capture $27.16\text{ ms}$, Preprocess $514.01\text{ ms}$, Inference $292.88\text{ ms}$
- **Live Frame #15:**
  - Raw Logits: `[0] Alternaria=3 (0.75) | [1] Bacterial=6 (1.50) | [2] Fusarium=-9 (-2.25) | [3] Healthy=3 (0.75) | [4] Verticillium=-4 (-1.00)`
  - Decision: `Bacterial_Blight` (margin $= 0.7500$, status `VALID`)
  - Timings: Capture $17.15\text{ ms}$, Preprocess $514.12\text{ ms}$, Inference $293.01\text{ ms}$
- **Live Frame #30:**
  - Raw Logits: `[0] Alternaria=2 (0.50) | [1] Bacterial=9 (2.25) | [2] Fusarium=-10 (-2.50) | [3] Healthy=0 (0.00) | [4] Verticillium=-5 (-1.25)`
  - Decision: `Bacterial_Blight` (margin $= 1.7500$, status `VALID`)
  - Timings: Capture $17.27\text{ ms}$, Preprocess $514.27\text{ ms}$, Inference $292.73\text{ ms}$

---

## 6. Candidate Comparison Matrix

| Attribute / Metric | Candidate T1 Baseline | Candidate Task 99 (Live Hardware) | Delta / Assessment |
| :--- | :--- | :--- | :--- |
| **Checkpoint Basis** | Original MobileNetV3-Small (959 train) | Task 98 Fine-Tuned (1,314 train) | Expanded field dataset |
| **Model Binary Size** | 1,636,464 B | 1,637,856 B | +1,392 B |
| **Inference Latency** | 290–294 ms | 292.7–293.4 ms | Parity (~293 ms) |
| **Input Exponent** | $-6$ | $-6$ | Identical ($2^{-6}$) |
| **Output Exponent** | $-2$ | $-2$ | Identical ($2^{-2}$) |
| **Internal RAM Free** | 178,927 B | 178,927 B | Perfect parity |
| **PSRAM Free** | 5.86 MB | 5.88 MB | +20 KB free |
| **Embedded Ref Top-1** | 5/5 (100.0%) | 5/5 (100.0%) | 100% Agreement |
| **Live Specimen Consistency** | Varied on field textures | 30/30 (100.0%) Bacterial Blight | Consistent, stable margins |

---

## 7. Artifacts Preserved & Available for Rollback

- **Task 84 Candidate T1 Firmware:** `firmware/esp32/espdl_inference_task84_t1/build/espdl_inference.bin` (Intact)
- **Candidate T1 Model on SD Card:** `/sdcard/plant_ai/model/candidate_t1.espdl` (Intact)
- **E01 Shift-Fixed Model on SD Card:** `/sdcard/plant_ai/model/E01_shift_fixed.espdl` (Intact)
- **Task 100B Live Execution Log:** `task100b_live_30frames.log`
- **Task 100B Frame Telemetry Data:** `task100b_live_30frames.json`
- **Task 100B Full Boot Log:** `task100b_full_boot_run.log`
