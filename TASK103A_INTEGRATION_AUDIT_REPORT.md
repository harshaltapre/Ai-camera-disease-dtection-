# TASK 103A: Camera + ESP-DL + TFT Integration Audit & Engineering Plan (Corrected Rev 2.0.0)

**Document Version:** 2.0.0 (AUDIT CORRECTION & FORMAL AUDIT RESOLUTION)  
**Status:** AUDIT & PLANNING ONLY — NO CODE MODIFIED, NO FIRMWARE FLASHED, NO HARDWARE RESET  
**Target Hardware:** Keyestudio MB0184 ESP32-S3 CAM (ESP32-S3-WROOM-1, 8MB Octal PSRAM, 16MB Flash)  
**Peripherals:** OV3660 DVP Camera, 1-bit SDMMC MicroSD, 2.4" ST7789 SPI TFT (320x240 Landscape), HR2046 Resistive Touch  
**Target Firmware Location:** `firmware/esp32/espdl_inference_task103_integrated/`  
**Reference Implementations:**  
- AI Inference & Camera: `firmware/esp32/espdl_inference_task100a/`  
- Display & Touchscreen: `firmware/esp32/espdl_inference_task102_display/`  
- Active INT8 Model: `model_deployment/task99_int8/candidate_task99.espdl`

---

## 1. Audit Corrections & Discrepancy Resolutions

This section directly addresses each item identified during engineering review:

### 1.1 Resolution 1: Model Integrity & Cryptographic Hash Verification

An apparent discrepancy was noted between the hash recorded in the initial audit report and the string quoted during review:
- **Review Prompt Quoted Hash:** `9e1eac619d9d5a30a4ae0a3b9bce88707f8b9ecfc99a21ad2f3366c9e0b2ff` (Length: **62 hexadecimal characters**)
- **Calculated SHA-256 of `candidate_task99.espdl`:** `9e1e1ac6199d9d5a30a4ae0a3b9bce88707f8b9ecfc99a21ad2f3366c9e0b2ff` (Length: **64 hexadecimal characters**)

#### Mathematical & Empirical Verification
1. A standard SHA-256 digest is $256\text{ bits} = 32\text{ bytes} = 64\text{ hexadecimal characters}$. A 62-character string is mathematically invalid as a SHA-256 digest.
2. Character-by-character alignment proves that the 62-character string had two typographical character omissions:
   ```
   Quoted string (62): 9 e 1 e   a c 6 1 9   d 9 d 5 a 3 0 a 4 a e 0 a 3 b 9 b c e 8 8 7 0 7 f 8 b 9 e c f c 9 9 a 2 1 a d 2 f 3 3 6 6 c 9 e 0 b 2 f f
   File hash     (64): 9 e 1 e 1 a c 6 1 9 9 d 9 d 5 a 3 0 a 4 a e 0 a 3 b 9 b c e 8 8 7 0 7 f 8 b 9 e c f c 9 9 a 2 1 a d 2 f 3 3 6 6 c 9 e 0 b 2 f f
                                ^         ^
   Omitted nibbles:             1         9
   ```
3. Verification against the authoritative Task 99 inception artifact (`model_deployment/task99_int8/task99_int8_audit_results.json`):
   ```json
   "selected_candidate": "Task99_TQT_eq508",
   "artifacts": {
     "espdl_path": "model_deployment\\task99_int8\\candidate_task99.espdl",
     "espdl_sha256": "9e1e1ac6199d9d5a30a4ae0a3b9bce88707f8b9ecfc99a21ad2f3366c9e0b2ff",
     "espdl_bytes": 1637856
   }
   ```
4. Physical file check on disk:
   - File Size: **1,637,856 bytes** (exact match to Task 99, 100A, and 100B).
   - Magic Header: `EDL2` (`0x45, 0x44, 0x4C, 0x32`).
   - Actual SHA-256: `9e1e1ac6199d9d5a30a4ae0a3b9bce88707f8b9ecfc99a21ad2f3366c9e0b2ff` (**100% cryptographic match**).
   - **Conclusion:** The model file is completely authentic, verified, and untouched.

---

### 1.2 Resolution 2: Touchscreen Dependency & Hardware Abstraction Isolation

1. **Current Status of Task 102:**
   - **5-Point Calibration:** Empirically measured. Extrapolated edge constants: `x_min=170, x_max=3874, y_min=231, y_max=3834, swap_xy=true, invert_x=true, invert_y=true`.
   - **Target 3 (Bottom-Left) Repeat Measurement:** Completed (45 samples across 3 runs confirmed raw stability with 150 ms debounce).
   - **3x3 Physical Grid Verification:** **INCOMPLETE / PENDING.** The initial grid run encountered a UI clipping bug in `display_test.c` (header banner at $Y \in [24, 54]$ overwrote top-row targets). The code fix was compiled, but the physical 9-point verification on live hardware has not yet been executed.
2. **Definitive Assessment:**
   - **Touchscreen input is NOT production-ready.**
   - It is a known blocking dependency for standalone interactive deployment.
3. **Decoupled Architecture (Touch Hardware Abstraction Layer - Touch HAL):**
   - In accordance with the engineering principle: *Do not combine unresolved touchscreen hardware debugging with camera, preprocessing, and AI inference integration.*
   - In Task 103, touch input will be isolated completely behind an abstract UI Event API:
     ```c
     typedef enum {
         UI_EVENT_NONE = 0,
         UI_EVENT_SCAN_CLICKED,
         UI_EVENT_RETRY_CLICKED,
         UI_EVENT_HOME_CLICKED,
         UI_EVENT_RESTART_CLICKED
     } ui_event_t;
     
     ui_event_t ui_poll_events(void);
     ```
   - Calibration values and raw ADC sampling will remain encapsulated in `touch_driver.c` and can be adjusted independently without modifying the UI state machine or application logic.
   - **Dual-Mode Input Support:** During Task 103 bringup, `ui_poll_events()` will simultaneously accept serial console commands (`'s'` for scan, `'r'` for retry, `'h'` for home) alongside touch hit testing. This ensures camera, preprocessing, and AI inference can be validated on hardware even if touchscreen calibration is undergoing separate tuning.

---

### 1.3 Resolution 3: Latency Budget Arithmetic & Measured vs Estimated Categorization

The latency figures are itemized into measured ground-truth from physical runs vs. projected UI estimates:

| Pipeline Stage | Timing | Category | Measurement Source & Context |
| :--- | :---: | :---: | :--- |
| **OV3660 Camera Capture (SVGA JPEG)** | **35.1 ms** | **MEASURED** | Average over 30 physical frame captures on ESP32-S3 (Task 100B). |
| **JPEG Decoding (800x600 to RGB888)** | **220.4 ms** | **MEASURED** | Average hardware decompression time in PSRAM (Task 100B). |
| **Bilinear Resize (to 224x224 RGB888)** | **138.2 ms** | **MEASURED** | Average Pillow-compatible fixed-point bilinear pass (Task 100B). |
| **Leaf Gate & Quantization** | **52.9 ms** | **MEASURED** | Combined Stage D chlorophyll/foliage gate + INT8 quant (Task 100B). |
| **ESP-DL INT8 Single-Core Inference** | **293.4 ms** | **MEASURED** | Hardware SIMD inference of Task 99 model (Task 100B). |
| **SUBTOTAL: CORE INFERENCE PIPELINE** | **740.0 ms** | **MEASURED** | **Ground-truth physical execution latency: 740.0 ms.** |
| | | | |
| **Thumbnail Generation (112x112 RGB565)** | **6.5 ms** | *ESTIMATE* | Projected integer $2\times$ decimation from 224x224 RGB888 in PSRAM. |
| **ST7789 TFT Result Screen Blit** | **42.0 ms** | *ESTIMATE* | Projected 20 MHz SPI DMA blit of 112x112 thumbnail ($25\text{ KB}$) + UI text. |
| **SUBTOTAL: SCAN-TO-DISPLAY DIAGNOSIS**| **788.5 ms** | *PROJECTED* | **Total time from user SCAN tap to TFT result display.** |
| | | | |
| **SD Card Roll Log Write (JPEG + JSON)** | **45.0 ms** | *ESTIMATE* | Optional background inspection logging over 20 MHz 1-bit SDMMC. |
| **TOTAL END-TO-END PIPELINE (WITH SD)**| **833.5 ms** | *PROJECTED* | **Full pipeline including non-volatile SD audit logging.** |

*Correction note:* The previous report quoted an estimated sum of 793 ms without clearly distinguishing the measured 740.0 ms core inference pipeline from the projected 48.5 ms display blitting stages.

---

### 1.4 Resolution 4: Byte-Level Memory & PSRAM Headroom Reconciliation

To resolve unit discrepancies (MiB vs MB) and provide byte-level reconciliation against the physical 8 MB Octal PSRAM:
- **Total Physical Octal PSRAM:** $8\text{ MiB} = 8 \times 1,024 \times 1,024 = \mathbf{8,388,608\text{ bytes}}$ (8.388 MB decimal).
- **Total Physical Internal SRAM:** $512\text{ KiB} = 512 \times 1,024 = \mathbf{524,288\text{ bytes}}$ (0.524 MB decimal).
- **Measured Boot Free PSRAM (Task 100B):** $\mathbf{8,358,844\text{ bytes}}$ ($8.16\text{ MiB}$ / $8.36\text{ MB}$). The 29,764 bytes difference represents FreeRTOS heap manager structures.
- **Measured Boot Free Internal SRAM (Task 100B):** $\mathbf{238,679\text{ bytes}}$ ($233.1\text{ KiB}$ / $0.239\text{ MB}$).

#### Exact Byte-Level Memory Map during Task 103 Operation

| Arena | Buffer / Component | Exact Bytes | KiB (Binary) | MB (Decimal) | Allocation Lifecycle |
| :--- | :--- | :---: | :---: | :---: | :--- |
| **Internal SRAM** | ST7789 DMA Line Buffer ($320 \times 16 \times 2$) | 10,240 | 10.0 KiB | 0.010 MB | Persistent (DMA internal RAM) |
| **Internal SRAM** | FreeRTOS Task Stacks & OS Context | ~45,000 | ~43.9 KiB | ~0.045 MB | Persistent |
| **Internal SRAM** | Driver Contexts & Static Globals | ~18,000 | ~17.6 KiB | ~0.018 MB | Persistent |
| **Internal SRAM** | **Remaining Free Internal SRAM** | **~165,439** | **~161.6 KiB** | **~0.165 MB** | **Safe Operating Margin** |
| | | | | | |
| **Octal PSRAM** | `candidate_task99.espdl` Model File | 1,637,856 | 1,599.5 KiB | 1.638 MB | Persistent in PSRAM |
| **Octal PSRAM** | Input Staging Buffer ($224 \times 224 \times 3$) | 150,528 | 147.0 KiB | 0.151 MB | Persistent in PSRAM |
| **Octal PSRAM** | OV3660 Camera Framebuffer (SVGA JPEG) | 262,144 | 256.0 KiB | 0.262 MB | Persistent in PSRAM |
| **Octal PSRAM** | ESP-DL Working Arena / Tensors | ~420,296 | ~410.4 KiB | ~0.420 MB | Persistent during inference |
| **Octal PSRAM** | **Baseline Steady-State PSRAM Allocated** | **2,470,824** | **2,412.9 KiB** | **2.471 MB** | **Steady-State Total** |
| **Octal PSRAM** | **Baseline Free PSRAM (Steady State)** | **5,888,020** | **5,750.0 KiB** | **5.888 MB** | **Measured in Task 100B** |
| | | | | | |
| **Octal PSRAM (Peak)**| JPEG Decoded RGB888 ($800 \times 600 \times 3$) | 1,440,000 | 1,406.3 KiB | 1.440 MB | Transient (freed post-resize) |
| **Octal PSRAM (Peak)**| Bilinear Resized RGB888 ($224 \times 224 \times 3$) | 150,528 | 147.0 KiB | 0.151 MB | Transient (freed post-gate) |
| **Octal PSRAM (Peak)**| TFT Thumbnail RGB565 ($112 \times 112 \times 2$) | 25,088 | 24.5 KiB | 0.025 MB | Transient (freed post-blit) |
| **Octal PSRAM (Peak)**| **Peak Dynamic PSRAM Allocated** | **4,086,440** | **3,990.7 KiB** | **4.086 MB** | **Maximum Coexistent Load** |
| **Octal PSRAM (Peak)**| **Minimum Free PSRAM Headroom at Peak**| **4,272,404** | **4,172.3 KiB** | **4.272 MB** | **>50.9% Free Headroom** |

*Reconciliation Summary:* Out of 8,388,608 bytes total capacity, peak memory demand is 4,086,440 bytes (48.7% utilized), leaving **4,272,404 bytes (51.3%) free headroom** under worst-case peak allocation. Steady-state idle free PSRAM is 5,888,020 bytes (70.2% free).

---

### 1.5 Resolution 5: Target Hardware Serial Port Status (COM27 vs COM13)

Hardware port enumeration was inspected via Windows Plug-and-Play Device Manager without sending any serial traffic or resetting the board:
- **COM27 History:** Assigned to external USB-to-UART bridge `WCH CH343` (`VID_1A86&PID_55D3`, Serial `5B3E133979`).
- **COM13 History:** Assigned to ESP32-S3 native USB-JTAG/Serial interface (`VID_303A&PID_1001`, Serial MAC `1c:db:d4:45:96:10`).
- **Current PnP State:** Neither COM13 nor COM27 is currently present on the system. The ESP32-S3 board is currently **physically unplugged or powered down**.
- **Action for Hardware Phase:** When connecting the board for deployment, verify whether connection is established via the native USB port (which binds to `COM13`) or the external CH343 UART adapter (which binds to `COM27`) using read-only device enumeration.

---

### 1.6 Resolution 6: Strict Project Preservation

- **Zero-Modification Guarantee:**
  - `firmware/esp32/espdl_inference_task100a/`: Completely untouched.
  - `firmware/esp32/espdl_inference_task102_display/`: Completely untouched.
  - `model_deployment/task99_int8/candidate_task99.espdl`: Completely untouched.
  - FP32 checkpoints, calibration raw logs, and documentation: Completely untouched.
  - Device flash, bootloader, partition table, and NVS: Unaltered.
- **Isolated Target:** All forthcoming integration code will be authored strictly in `firmware/esp32/espdl_inference_task103_integrated/`.

---

## 2. Hardware Pinout Allocation & Collision Verification

All 28 active GPIOs are partitioned with zero conflicts:

| GPIO | Function | Peripheral | Mode | Verification & Electrical Notes |
| :---: | :--- | :---: | :---: | :--- |
| **GPIO 1** | Shared SPI MOSI | `SPI2_HOST` | Master Out | Shared between ST7789 SDA & HR2046 DIN. |
| **GPIO 2** | LCD DC | ST7789 | Output | Data/Command select for ST7789. |
| **GPIO 3** | Touch IRQ (T_IRQ) | HR2046 | Input (Pull-Up) | Active-LOW touch interrupt. Monitored non-blocking. |
| **GPIO 4** | Camera SIOD (SDA) | OV3660 SCCB | Bidirectional | Camera I2C data bus (Port 0). |
| **GPIO 5** | Camera SIOC (SCL) | OV3660 SCCB | Output | Camera I2C clock bus (Port 0, 100 kHz). |
| **GPIO 6** | Camera VSYNC | OV3660 DVP | Input | Vertical frame sync from OV3660. |
| **GPIO 7** | Camera HREF | OV3660 DVP | Input | Horizontal line reference from OV3660. |
| **GPIO 8** | Camera D2 (Y4) | OV3660 DVP | Input | Parallel video data bit 2. |
| **GPIO 9** | Camera D1 (Y3) | OV3660 DVP | Input | Parallel video data bit 1. |
| **GPIO 10** | Camera D3 (Y5) | OV3660 DVP | Input | Parallel video data bit 3. |
| **GPIO 11** | Camera D0 (Y2) | OV3660 DVP | Input | Parallel video data bit 0. |
| **GPIO 12** | Camera D4 (Y6) | OV3660 DVP | Input | Parallel video data bit 4. |
| **GPIO 13** | Camera PCLK | OV3660 DVP | Input | Video pixel clock input to LCD/CAM GDMA. |
| **GPIO 14** | Shared SPI MISO | `SPI2_HOST` | Master In | HR2046 DO (Data Out). ST7789 does not drive MISO. |
| **GPIO 15** | Camera XCLK | OV3660 Master | Output | 20 MHz master reference clock generated by LEDC. |
| **GPIO 16** | Camera D7 (Y9) | OV3660 DVP | Input | Parallel video data bit 7 (MSB). |
| **GPIO 17** | Camera D6 (Y8) | OV3660 DVP | Input | Parallel video data bit 6. |
| **GPIO 18** | Camera D5 (Y7) | OV3660 DVP | Input | Parallel video data bit 5. |
| **GPIO 21** | Shared SPI SCK | `SPI2_HOST` | Master Out | Shared SPI clock (ST7789 at 20 MHz, HR2046 at 2 MHz). |
| **GPIO 38** | SDMMC CMD | SDMMC Host | Bidirectional | MicroSD command line with external pull-up. |
| **GPIO 39** | SDMMC CLK | SDMMC Host | Output | MicroSD 20 MHz clock line. |
| **GPIO 40** | SDMMC D0 | SDMMC Host | Bidirectional | MicroSD 1-bit data line with external pull-up. |
| **GPIO 41** | LCD RST | ST7789 | Output | Dedicated active-LOW hardware reset for TFT display. |
| **GPIO 42** | LCD CS | ST7789 | Output | Dedicated active-LOW Chip Select for ST7789. |
| **GPIO 43** | UART0 TXD | Console UART | Output | Serial logging to host PC. |
| **GPIO 44** | UART0 RXD | Console UART | Input | Serial interactive console / hotkey input. |
| **GPIO 47** | LCD BCKL | TFT Backlight | Output | Drives Q1 NPN base resistor. Active-HIGH. |
| **GPIO 48** | Touch CS (T_CS) | HR2046 | Output | Dedicated active-LOW Chip Select for HR2046. |

- **Total Conflicts:** Exactly **0**.
- **DMA Architecture:** Camera uses LCD/CAM GDMA; ST7789 uses SPI GDMA; SDMMC uses internal host DMA. Completely independent.

---

## 3. UI State Machine & Screen Inventory (320x240 Landscape)

The UI comprises 9 discrete states executed cooperatively in `app_main`:
1. `STATE_BOOT_SELFTEST`: Visual hardware check (RAM, SD, Model, Camera, Display, Touch).
2. `STATE_HOME`: Standby screen with large $240 \times 70\text{ px}$ SCAN LEAF button.
3. `STATE_CAPTURING`: Acquisition shutter indicator.
4. `STATE_PROCESSING`: Preprocessing and INT8 inference progress bar.
5. `STATE_RESULT_DISEASE`: Crimson banner, $112 \times 112$ leaf thumbnail, disease diagnosis (`Alternaria_Leaf`, `Bacterial_Blight`, `Fusarium_Wilt`, `Verticillium_Wilt`), model raw score, latency, and controls.
6. `STATE_RESULT_HEALTHY`: Forest Green banner, $112 \times 112$ leaf thumbnail, "HEALTHY LEAF", model score, latency, and controls.
7. `STATE_NO_LEAF`: Amber banner, Stage D gate rejection reason, tips, retry.
8. `STATE_RETRY_IMAGE`: Warning screen for overexposed, dark, or blurry captures.
9. `STATE_ERROR`: Red fatal hardware/model fault screen with restart button.

---

## 4. Prerequisites & Revised Implementation Gate

Before Task 103B implementation begins, the following gates are established:

```mermaid
flowchart TD
    G1["Gate 1: Model Cryptographic Integrity<br/>(RESOLVED - 100% SHA256 Match)"] --> G2["Gate 2: Memory & Latency Budget<br/>(RESOLVED - Reconciled & Itemized)"]
    G2 --> G3["Gate 3: Touchscreen Isolation<br/>(RESOLVED - Touch HAL + Serial Dual-Mode)"]
    G3 --> G4["Gate 4: User Approval<br/>(Awaiting Review of Corrected Rev 2.0.0)"]
    G4 --> G5["Task 103B: Firmware Scaffolding & Implementation"]
```

### Immediate Next Steps upon Approval:
1. Initialize `firmware/esp32/espdl_inference_task103_integrated/` with clean build structure.
2. Port camera driver, storage manager, preprocessing library, and ESP-DL engine.
3. Integrate display driver and touch HAL with dual-mode serial fallback.
4. Build firmware and report binary size and SHA-256 (BUILD ONLY).
5. Await explicit flash authorization before touching the ESP32 hardware.
