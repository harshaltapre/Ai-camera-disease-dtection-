# Arduino IDE Setup Guide

This guide explains how to set up Arduino IDE for the Plant Disease Identification System firmware.

## Hardware

**Board:** Keyestudio MB0184 ESP32-S3-CAM
**Chip:** ESP32-S3-WROOM-1-N16R8
- Flash: 16 MB
- PSRAM: 8MB OPI
- Camera: OV3660 (800x600 JPEG)
- SD Card: Onboard microSD slot

## Arduino IDE Installation

1. Download and install Arduino IDE 2.x from https://www.arduino.cc/en/software
2. Open Arduino IDE

## ESP32 Board Installation

1. Open Arduino IDE
2. Go to **File > Preferences**
3. In "Additional Boards Manager URLs", add:
   ```
   https://raw.githubusercontent.com/espressif/arduino-esp32/gh-pages/package_esp32_index.json
   ```
4. Click OK
5. Go to **Tools > Board > Boards Manager**
6. Search for "esp32"
7. Install "esp32 by Espressif Systems" (version 2.0.11 or later)

## Board Configuration

For the Keyestudio MB0184 ESP32-S3-CAM:

1. **Tools > Board > esp32 > ESP32S3 Dev Module**
2. **Tools > Partition Scheme:** "Huge APP (3MB No OTA/1MB SPIFFS)"
3. **Tools > PSRAM:** "OPI PSRAM" (critical for camera and ML)
4. **Tools > Flash Mode:** "QIO 80MHz"
5. **Tools > Upload Mode:** "UART0 / Hardware CDC"
6. **Tools > USB Mode:** "Hardware CDC and JTAG"
7. **Tools > Port:** Select the COM port for your board

**Alternative Board Selection:**
Some users report better results with "ESP32S3 Camera Board" if available in your board package version.

## Required Libraries

Install these libraries through **Tools > Manage Libraries**:

### Core Libraries
- **ESP32Servo** (version 1.1.1 or later) - for servo control (if using pan/tilt)
- **SD_MMC** (built-in with ESP32 core) - for SD card access
- **WiFi** (built-in with ESP32 core) - for Wi-Fi connectivity
- **HTTPClient** (built-in with ESP32 core) - for HTTP requests

### Camera Driver
- **ESP32 Camera** (built-in with ESP32 core) - for OV3660 camera

### Machine Learning (Stage 3)
- **TensorFlow Lite for Microcontrollers** - to be installed after model training
  - Use Arduino-compatible TFLM library (TFLiteMicro_ArduinoESP32S3 or similar)
  - Installation instructions will be provided in Stage 3

### Optional Libraries
- **Adafruit GFX** - for TFT display (if display is added later)
- **Adafruit ILI9341** - for ILI9341 TFT display (if display is added later)

## Opening the Firmware

1. Navigate to `firmware/esp32/camera_capture/`
2. Open `camera_capture.ino` in Arduino IDE
3. Arduino IDE will automatically open all associated `.h` and `.cpp` files

## Configuration

Before compiling, edit `config.h`:

```cpp
// Wi-Fi credentials
#define WIFI_SSID "your_ssid"
#define WIFI_PASSWORD "your_password"

// Device ID
#define DEVICE_ID "ESP32-001"

// Optional: Server URL (for cloud sync, not required for local inference)
#define SERVER_URL "http://your-server-ip:8000"
```

## Compiling

1. Select the correct board and port as described above
2. Click **Verify** (checkmark icon) or press **Ctrl+R**
3. Wait for compilation to complete
4. Check for errors in the bottom console

**Expected compile time:** 30-60 seconds first time, faster on subsequent compiles

## Uploading to ESP32-S3

The Keyestudio MB0184 requires a specific upload procedure:

1. Hold the **BOOT/IO0** button on the board
2. Press and release the **RESET** button
3. Release the **BOOT/IO0** button
4. Click **Upload** (arrow icon) in Arduino IDE
5. Wait for upload to complete
6. Press **RESET** again to start the firmware

**Alternative (Auto-Reset):**
If your board supports auto-reset, you may be able to upload without button pressing. Try uploading first - if it fails, use the manual procedure above.

## Serial Monitor

1. Set baud rate to **115200** (defined in config.h as SERIAL_BAUD_RATE)
2. Click **Serial Monitor** icon (magnifying glass)
3. Select the correct COM port
4. Set line ending to "Both NL & CR"

## Troubleshooting

### Upload fails
- Ensure you're in download mode (BOOT button pressed)
- Try a different USB cable (data cable, not charge-only)
- Check the COM port is correct
- Try pressing BOOT and RESET in different sequences

### Compilation errors
- Verify ESP32 board package is installed
- Check board settings match above
- Ensure all required libraries are installed
- Check for syntax errors in modified code

### PSRAM errors
- Verify "OPI PSRAM" is selected in Tools > PSRAM
- Some boards may need "QSPI PSRAM" instead
- Check hardware documentation for your specific board

### Camera initialization fails
- Verify camera pin assignments in config.h
- Check OV3660 is properly connected
- Ensure PSRAM is enabled
- Try reducing camera resolution temporarily

### SD card not detected
- Verify SD card is formatted as FAT32
- Check SD card pins in config.h (CMD=38, CLK=39, DATA0=40)
- Ensure SD_MMC 1-bit mode is configured
- Try a different SD card

## Next Steps

After successful setup and compilation:

1. Test camera capture and SD storage (current firmware)
2. Complete model training in `model_training/`
3. Implement TFLM inference (Stage 3)
4. Deploy model to SD card (Stage 4)
5. Test complete inference pipeline

## Board Settings Summary

| Setting | Value |
|---------|-------|
| Board | ESP32S3 Dev Module |
| Partition Scheme | Huge APP (3MB No OTA/1MB SPIFFS) |
| PSRAM | OPI PSRAM |
| Flash Mode | QIO 80MHz |
| Upload Mode | UART0 / Hardware CDC |
| USB Mode | Hardware CDC and JTAG |
| CPU Frequency | 240MHz (default) |

## Library Versions (Verified)

| Library | Version | Notes |
|---------|---------|-------|
| esp32 | 2.0.11+ | Core board package |
| ESP32Servo | 1.1.1+ | Optional, for servos |
| TFLM | TBD | To be installed in Stage 3 |

## Additional Resources

- ESP32 Arduino Documentation: https://docs.espressif.com/projects/arduino-esp32/
- ESP32-S3 Camera Guide: https://github.com/espressif/esp32-camera
- TensorFlow Lite Micro: https://www.tensorflow.org/lite/microcontrollers
