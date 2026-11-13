# Task 103 Integrated Cotton Leaf Disease Identification System

## Overview
This directory contains the complete integrated standalone firmware combining:
1. **OV3660 Camera Sensor**: SVGA JPEG capture ($800 \times 600$), quality 10, single PSRAM framebuffer.
2. **Pillow-Compatible Image Preprocessing**: High-quality integer separable bilinear resize to $224 \times 224$ RGB888.
3. **Stage D Leaf-Presence Gate**: Chlorophyll, foliage, texture gradient, and luma filtering preventing false inferences.
4. **Task 99 INT8 Quantized ESP-DL Model**: MobileNetV3-Small architecture running single-core INT8 hardware vector acceleration.
5. **ST7789 TFT Display (320x240 Landscape)**: Accelerated SPI DMA rendering with 9 discrete UI states.
6. **HR2046 Resistive Touchscreen & Serial Console HAL**: Abstracted UI event pipeline supporting both touch hit testing and serial hotkeys.
7. **MicroSD Rolling Inspection Logging**: FAT32 storage of captured JPEGs and JSON metadata over 1-bit SDMMC.

## System Architecture: 9 UI Screen States
- **Screen 1 (`STATE_BOOT_SELFTEST`)**: Hardware boot diagnostics (SRAM, PSRAM, SDMMC, Model Hash, Camera, Display, Touch).
- **Screen 2 (`STATE_HOME`)**: Standby screen with large "SCAN LEAF" button.
- **Screen 3 (`STATE_CAPTURING`)**: Shutter indicator during frame capture.
- **Screen 4 (`STATE_PROCESSING`)**: Visual progress bar for JPEG decode, resize, and INT8 inference.
- **Screen 5 (`STATE_RESULT_DISEASE`)**: Disease diagnosis screen with 112x112 leaf thumbnail, disease name, model score, latency, "SCAN AGAIN", and "HOME".
- **Screen 6 (`STATE_RESULT_HEALTHY`)**: Healthy foliage confirmation screen with 112x112 thumbnail, model score, latency, and controls.
- **Screen 7 (`STATE_NO_LEAF`)**: Attention screen showing gate reject reason (e.g. `INSUFFICIENT_LEAF_AREA`) and leaf alignment guide.
- **Screen 8 (`STATE_RETRY_IMAGE`)**: Image quality warning for overexposure, dark scene, or camera blur.
- **Screen 9 (`STATE_ERROR`)**: Fatal system fault screen (SD missing, model corrupt) with device restart control.

## Dual-Mode Input Support
The system consumes inputs via `ui_poll_events()`:
1. **Touchscreen**: Stylus or firm finger tap on on-screen button hitboxes.
2. **Serial Console Hotkeys**:
   - `S` or `s`: Trigger Scan (from Home).
   - `R` or `r`: Retry / Scan Again (from Result, No-Leaf, Retry screens).
   - `H` or `h`: Return to Home.
   - `Q` or `q`: Restart Device (from Error screen).

## Hardware Pinout
- **Shared SPI Bus (`SPI2_HOST`)**: SCK = GPIO 21, MOSI = GPIO 1, MISO = GPIO 14
- **Display Control**: CS = GPIO 42, DC = GPIO 2, RST = GPIO 41, Backlight = GPIO 47 (active-HIGH)
- **Touch Control**: CS = GPIO 48, IRQ = GPIO 3 (active-LOW pull-up)
- **OV3660 Camera**: D0–D7 (GPIO 11, 9, 8, 10, 12, 18, 17, 16), PCLK (13), VSYNC (6), HREF (7), XCLK (15), SIOD (4), SIOC (5)
- **MicroSD Slot**: CMD = GPIO 38, CLK = GPIO 39, D0 = GPIO 40
- **Serial Console**: TX = GPIO 43, RX = GPIO 44
