# Task 102: Backlight Enabled Rebuild Report

**Status:** COMPLETED & REBUILT (READY FOR AUTHORIZATION)  
**Execution Timestamp:** 2026-11-12T17:50:00+05:30  
**Target Hardware:** ESP32-S3 CAM MB0184 + 2.4-inch SPI ST7789 TFT (V1.3 PCB)  
**Target Port:** `COM27`  
**Modified File (Only):** `firmware/esp32/espdl_inference_task102_display/main/display_config.h`  
**Firmware Binary Path:** `firmware/esp32/espdl_inference_task102_display/build/espdl_inference_task102_display.bin`  
- Binary Size: `246,848 bytes` (`0x3c440`)  
- App Partition Free Space: `3,947,456 bytes (94.1% free headroom)`  
- SHA-256: `2e7213d55b758c7d1be4e715a4af0f92ca803aaf57152c741b5e10e87e23a3c0`  

---

## 1. Targeted Backlight Modification Summary

In strict accordance with Step 1 instructions:
- **File Modified:** [`firmware/esp32/espdl_inference_task102_display/main/display_config.h`](file:///D:/Student%20Projects/Plant_Disease_Identifier%20-loacal/firmware/esp32/espdl_inference_task102_display/main/display_config.h#L37-L38)
- **Settings Applied:**
  ```c
  #define LCD_BCKL_ON_LEVEL      1            /* 1 = Active HIGH, 0 = Active LOW */
  #define LCD_BCKL_ENABLE_CTRL   1            /* 1 = Driven by GPIO, 0 = Disabled/Safely High-Z */
  ```
- **Execution Order Confirmation:**
  In [`main/main.c`](file:///D:/Student%20Projects/Plant_Disease_Identifier%20-loacal/firmware/esp32/espdl_inference_task102_display/main/main.c#L44-L72), `display_backlight_init(true)` executes at **Step 2** (immediately after SPI bus initialization and before panel setup and `display_run_color_bar_test()`). When called, `gpio_config()` sets `GPIO 47` as an output and `gpio_set_level(GPIO_NUM_47, 1)` pulls `GPIO 47` HIGH ($3.3\text{V}$) to saturate the confirmed onboard `Q1` NPN transistor via base resistor `R6`.

---

## 2. Preservation & Isolation Verification

- **Task 100A Baseline:** `firmware/esp32/espdl_inference_task100a` (**UNTOUCHED**, SHA-256: `4d2aa5e2...`).
- **Task 84 / Task 77 Baselines:** (**UNTOUCHED**).
- **Quantized Models & SD Card Files:** Candidate Task 99 INT8, Candidate T1, and E01 (**UNTOUCHED**).
- **Physical ESP32-S3 Hardware:** `COM27` (**UNTOUCHED - NO FLASHING EXECUTED**).
- **GPIO Mapping Invariance:** All other pin definitions (`SCK=21`, `MOSI=1`, `MISO=14`, `TFT_CS=42`, `DC=2`, `RST=41`, `TOUCH_CS=48`, `TOUCH_IRQ=3`) remain identical.

---

## 3. Rebuild Verification & Binary Details

- **Toolchain:** ESP-IDF v5.5.6 (GCC 14.2.0, Python 3.11.2, Ninja).
- **Compilation Output:** Exit code `0` (clean build).
- **Memory Footprint:**
  - Flash Image: `246,848 bytes` (takes only 5.9% of the 4MB app partition).
  - Static DIRAM: `67,379 bytes` (19.7% used, **274,381 bytes free internal RAM**).
  - Dynamic PSRAM: 8 MB completely free.

---

## 4. Prepared Application-Only Flash Command (Preview)

When authorized, the exact flash command to execute is:

```cmd
D:\Espressif\python_env\idf5.5_py3.11_env\Scripts\python.exe -m esptool --chip esp32s3 --port COM27 -b 460800 write_flash 0x10000 firmware/esp32/espdl_inference_task102_display/build/espdl_inference_task102_display.bin
```

- **Offset:** `0x10000` (Factory app slot only).
- **Safety Invariant:** Bootloader (`0x0`), partition table (`0x8000`), NVS (`0x9000`), and full-chip erase are **strictly excluded**.
