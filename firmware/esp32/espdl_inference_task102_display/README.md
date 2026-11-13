# Standalone ST7789 + HR2046 TFT Touchscreen Bring-Up Firmware (Task 102)

## 1. Overview
This is a standalone, isolated ESP-IDF v5.5.6 firmware project designed to verify and test the 2.4-inch SPI TFT Touchscreen connected to the Keyestudio MB0184 ESP32-S3 CAM development board.

## 2. Hardware Specifications
- **MCU:** ESP32-S3-WROOM-1-N16R8 (16MB Quad SPI Flash, 8MB Octal PSRAM)
- **TFT Display:** 2.4-inch SPI TFT LCD (240x320 native, oriented in 320x240 landscape)
- **Display Controller:** Sitronix ST7789V
- **Touch Controller:** HR2046 / XPT2046 4-wire resistive touch ADC
- **Interface:** Shared Hardware SPI (`SPI2_HOST` / FSPI) with dedicated Chip Selects

## 3. Verified GPIO Pin Connections

| Display Pin | Function | ESP32-S3 GPIO | Notes |
| :--- | :--- | :--- | :--- |
| **VCC** | Power | **3.3V / 5V** | 3.3V directly, or 5V if module has onboard 3.3V LDO |
| **GND** | Ground | **GND** | Common ground |
| **SCK / T_CLK** | SPI Clock | **GPIO 21** | Shared SPI clock (20 MHz display, 2 MHz touch) |
| **MOSI / T_DIN** | SPI Data Out | **GPIO 1** | Shared SPI Master Out |
| **MISO / T_DO** | SPI Data In | **GPIO 14** | Shared SPI Master In |
| **CS** | Display CS | **GPIO 42** | Active LOW display select |
| **DC** | Display D/C | **GPIO 2** | HIGH = Data, LOW = Command |
| **RESET** | Display Reset | **GPIO 41** | Active LOW hardware reset |
| **LED** | Backlight | **GPIO 47** | Configurable via `LCD_BCKL_ENABLE_CTRL` |
| **T_CS** | Touch CS | **GPIO 48** | Active LOW touch select |
| **T_IRQ** | Touch Pen IRQ | **GPIO 3** | Active LOW interrupt with internal pull-up |

## 4. Building the Project
Use the dedicated batch script or ESP-IDF tools:
```powershell
cmd.exe /c "call build_task102.bat"
```
Or with ESP-IDF environment:
```powershell
idf.py build
```
