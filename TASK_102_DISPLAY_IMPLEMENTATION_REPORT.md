# Task 102: Standalone ST7789 + HR2046 TFT Touchscreen Firmware Implementation Report

**Status:** COMPLETED & COMPILED  
**Execution Timestamp:** 2026-11-12T17:15:00+05:30  
**Target Hardware:** ESP32-S3 CAM MB0184 (Rev v0.2, 16MB Flash, 8MB Octal PSRAM)  
**TFT Display Module:** 2.4-inch SPI TFT LCD with Resistive Touch ($240 \times 320$ native)  
**Display Controller:** Sitronix ST7789V (native ESP-IDF `esp_lcd`)  
**Touch Controller:** HR2046 / XPT2046 (12-bit SPI resistive touch ADC)  
**Firmware Project Path:** `firmware/esp32/espdl_inference_task102_display`  
**Built Application Binary:** `build/espdl_inference_task102_display.bin`  
- Binary Size: `246,848 bytes` (`0x3c440`)  
- Factory App Partition: `4,194,304 bytes` (`0x400000`) -> **3,947,456 bytes (94.1%) free headroom**  
- SHA-256: `2e7213d55b758c7d1be4e715a4af0f92ca803aaf57152c741b5e10e87e23a3c0`  

---

## 1. Executive Summary

In strict accordance with Task 102 guidelines, an isolated, independently buildable ESP-IDF v5.5.6 firmware project was created to bring up and validate the 2.4-inch SPI TFT Touchscreen connected to the ESP32-S3 CAM MB0184 board:
1. **Zero Contamination / Preservation:** All existing production code (`espdl_inference_task100a`, Task 84, Task 77), Candidate Task 99 INT8 models, datasets, partition tables, and physical hardware (`COM27`) were **100% untouched**. No physical flashing or erasing was performed.
2. **Architecture:** Shared Hardware SPI (`SPI2_HOST` / FSPI) architecture with separate chip-select lines:
   - Display on `GPIO 42` (CS) at 20 MHz SPI DMA.
   - Touch controller on `GPIO 48` (CS) at 2 MHz SPI.
   - Zero pin collisions with the OV3660 camera (GPIO 4–13, 15–18) or 1-bit SDMMC bus (GPIO 38–40).
3. **Display Driver:** Implemented with native ESP-IDF v5.5.6 `esp_lcd` (`esp_lcd_new_panel_st7789`), configured for $320 \times 240$ landscape orientation (`swap_xy = true`, `mirror_y = true`, `invert_color = true`), RGB565 format, and DMA line-buffered rendering.
4. **Touch Driver:** Custom, robust native SPI driver for HR2046 / XPT2046 with 5-sample median noise filtering, active-LOW pen-down detection (`T_IRQ = GPIO 3`), and a configurable coordinate transformation pipeline.
5. **Diagnostics & Test Screens:** Full test sequence implemented including full-screen primary colors (Red, Green, Blue, White, Black), an 8-segment RGB color bar, an embedded 8x8 ASCII font engine, and a live interactive touch-coordinate crosshair test.
6. **Compilation Success:** Built cleanly with zero warnings or errors using ESP-IDF v5.5.6 toolchain (GCC 14.2.0, Ninja).

---

## 2. Project Directory Structure

```
firmware/esp32/espdl_inference_task102_display/
├── CMakeLists.txt                         # Root CMake configuration
├── sdkconfig.defaults                     # ESP32-S3 16MB flash, 8MB PSRAM, custom partition table
├── partitions.csv                         # 4MB factory app partition
├── dependencies.lock                      # Resolved component dependencies
├── README.md                              # Hardware wiring and build guide
├── build_task102.bat                      # Standalone Windows build script
├── size_task102.bat                       # Static memory report generator
└── main/
    ├── CMakeLists.txt                     # Component registration and dependencies
    ├── idf_component.yml                  # ESP-IDF component manager manifest (idf >= 5.3)
    ├── display_config.h                   # Pin allocations, clock speeds, color constants
    ├── display_driver.h                   # ST7789 display driver API
    ├── display_driver.c                   # esp_lcd ST7789 implementation & DMA rendering
    ├── touch_driver.h                     # HR2046 / XPT2046 touch controller API & calibration struct
    ├── touch_driver.c                     # Touch SPI read, median filtering & calibration
    ├── display_test.h                     # Color bars, diagnostic screen & font rendering API
    ├── display_test.c                     # Color bar test routines & embedded font matrix
    └── main.c                             # Main application entry point & interactive touch loop
```

---

## 3. Verified GPIO Allocation & Conflict Analysis

| Signal | Display Pin | ESP32-S3 GPIO | Function / Electrical Properties | Conflict Audit |
| :--- | :--- | :--- | :--- | :--- |
| **SCK** | SCK / T_CLK | **GPIO 21** | Shared SPI Clock (20 MHz display, 2 MHz touch) | Free (No collision) |
| **MOSI** | MOSI / T_DIN | **GPIO 1** | Shared SPI Master Out / Slave In | Free (No collision) |
| **MISO** | MISO / T_DO | **GPIO 14** | Shared SPI Master In / Slave Out | Free (No collision) |
| **TFT CS** | CS | **GPIO 42** | ST7789 Dedicated Chip Select (Active LOW) | Free (No collision) |
| **TFT DC** | DC | **GPIO 2** | ST7789 Data / Command Selection | Free (No collision) |
| **TFT RST**| RESET | **GPIO 41** | ST7789 Hardware Reset (Active LOW) | Free (No collision) |
| **TFT LED**| LED | **GPIO 47** | Backlight Control (Configurable in `display_config.h`) | Free (See Section 5) |
| **TOUCH CS**| T_CS | **GPIO 48** | HR2046 Dedicated Chip Select (Active LOW) | Free (No collision) |
| **TOUCH IRQ**| T_IRQ | **GPIO 3** | Touch Pen-Down Interrupt (Active LOW, internal pull-up) | Free (No collision) |
| **VCC** | VCC | **3.3V / 5V** | Power rail (module has onboard 3.3V LDO regulator) | System Power |
| **GND** | GND | **GND** | Common Ground | System Ground |

### Hardware Collision Check:
- **OV3660 Camera:** GPIOs `4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 15, 16, 17, 18` -> **0 conflicts**.
- **SDMMC 1-Bit Slot:** GPIOs `38, 39, 40` -> **0 conflicts**.
- **Octal PSRAM / Flash:** GPIOs `26-37` -> **0 conflicts**.
- **Console UART (`COM27`):** GPIOs `43, 44` -> **0 conflicts**.

---

## 4. Software Implementation Details

### A. Display Driver (`display_driver.c`)
- Uses ESP-IDF native `esp_lcd_new_panel_st7789()` and `esp_lcd_new_panel_io_spi()`.
- Conservative SPI Clock: **20 MHz** (well within ST7789 SPI write cycle specs).
- Landscape Geometry ($320 \times 240$):
  ```c
  esp_lcd_panel_swap_xy(s_panel_handle, true);
  esp_lcd_panel_mirror(s_panel_handle, false, true);
  esp_lcd_panel_invert_color(s_panel_handle, true);
  ```
- DMA Acceleration: 16-line DMA-capable buffer (`s_line_buffer`) allocated via `MALLOC_CAP_DMA | MALLOC_CAP_INTERNAL`. Full-screen fills and UI rendering execute in rapid chunks without large PSRAM or internal heap overhead.

### B. Touch Driver (`touch_driver.c`)
- Communicates directly over the shared `SPI2_HOST` via `spi_bus_add_device()` using dedicated `GPIO 48` CS.
- Clock Speed: **2 MHz** (maximum rated speed for standard XPT2046/HR2046 touch ADCs).
- Reads 12-bit differential ADC coordinates for X (`0xD0`) and Y (`0x90`).
- **Median Filter:** Captures 5 consecutive ADC samples and selects the median to reject analog electrical noise from the camera/display backlight PWM.
- **Calibration Structure:**
  ```c
  typedef struct {
      uint16_t x_min;     // default: 200
      uint16_t x_max;     // default: 3800
      uint16_t y_min;     // default: 200
      uint16_t y_max;     // default: 3800
      bool swap_xy;       // true (landscape alignment)
      bool invert_x;      // true
      bool invert_y;      // false
  } touch_calibration_t;
  ```

### C. Display Diagnostic Engine (`display_test.c`)
- **Automated Color-Bar Sequence:** Renders full-screen Red $\to$ Green $\to$ Blue $\to$ White $\to$ Black (500 ms delay each).
- **Static Diagnostic Screen:**
  - Header: `COTTON DISEASE IDENTIFICATION` in green banner.
  - Subtitle: `ESP32-S3 DISPLAY TEST`.
  - Specs Card: Displays resolution (`320x240`), controller (`ST7789`), touch IC (`HR2046`), framework (`ESP-IDF v5.5.6`).
  - Color Bar: 8 color blocks (White, Yellow, Cyan, Green, Magenta, Red, Blue, Black).
  - Embedded Font: Fast, zero-dependency embedded $8 \times 8$ ASCII font with scaling factor ($1\times, 2\times$).
- **Interactive Touch Feedback:** Displays real-time touch counter, screen $(X, Y)$, raw ADC values, and draws dynamic crosshairs on touch coordinates.

---

## 5. Backlight Electrical & Circuit Assessment

In accordance with safety guidelines:
1. **Current Risk:** Directly sinking/sourcing 50–100 mA backlight LED current from an ESP32-S3 GPIO pin (maximum absolute rating $40\text{ mA}$) can permanently damage the silicon.
2. **Onboard Circuitry:** Most 2.4" red modules include an onboard NPN transistor (e.g., `J3Y` / `S8050`) or a series resistor (`R9` / $10\Omega - 33\Omega$) connected to the `LED` pin.
3. **Safety Implementation in `display_config.h`:**
   ```c
   #define LCD_BCKL_ON_LEVEL      1   /* 1 = Active HIGH, 0 = Active LOW */
   #define LCD_BCKL_ENABLE_CTRL   1   /* 1 = Driven by GPIO, 0 = Ignored */
   ```
   If the physical hardware ties the `LED` pin directly to 3.3V or through an external transistor driver, setting `LCD_BCKL_ENABLE_CTRL 0` disables GPIO 47 driving safely without modifying application code.

---

## 6. Build & Static Memory Analysis

The build was executed via `build_task102.bat` using ESP-IDF v5.5.6 and Python 3.11:

### Link Summary:
```
Target:                               esp32s3
Binary Output:                        build/espdl_inference_task102_display.bin
Binary Size:                          246,848 bytes (0x3c440)
App Partition Capacity:               4,194,304 bytes (4 MiB)
App Partition Free Space:             3,947,456 bytes (94.1% FREE)
Bootloader Binary Size:               20,464 bytes (38% free)
```

### Static Memory Section Usage (`idf.py size`):
```
Memory Section        Used [bytes]    Used [%]    Remain [bytes]    Total [bytes]
---------------------------------------------------------------------------------
Flash Code (.text)         110,684           -                 -                -
Flash Data (.rodata)        55,420           -                 -                -
DIRAM (.text + .data)       67,379      19.72%           274,381          341,760
DIRAM (.bss)                13,256       3.88%           328,504          341,760
Internal RAM Free:         274,381 bytes (80.28% free headroom)
Octal PSRAM Allocated:           0 bytes (static) - 8 MB available for dynamic buffers
```

---

## 7. Verification Status & Next Physical Hardware Steps

| Checkpoint | Status | Assessment |
| :--- | :--- | :--- |
| **Separate Task 102 project created** | **PASS** | `firmware/esp32/espdl_inference_task102_display` |
| **Existing models & firmware untouched**| **PASS** | Task 100A, Task 84, models, datasets 100% intact |
| **No flashing / COM27 interaction** | **PASS** | 0 physical flash or reset operations performed |
| **ST7789 driver implementation** | **PASS** | Native `esp_lcd` SPI panel driver with DMA |
| **HR2046 touch driver implementation** | **PASS** | Median-filtered 12-bit SPI touch ADC driver |
| **Diagnostic test screen & font** | **PASS** | Color-bars, spec card, and touch crosshairs |
| **ESP-IDF v5.5.6 Clean Compilation** | **PASS** | Exit code 0, binary 246 KB (94% free app partition) |

### When Ready for Physical Deployment:
1. Verify physical jumper wire seating on the MB0184 header against the pin table.
2. Flash the Task 102 application binary to `0x10000` on `COM27`.
3. Inspect the display for backlight illumination, color bar sequence, and diagnostic text.
4. Touch the display surface with a stylus to verify HR2046 coordinate readings on UART and screen.
