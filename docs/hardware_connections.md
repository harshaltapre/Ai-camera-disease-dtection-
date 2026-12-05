# Hardware Connections - Plant Disease Identification System

## ESP32-S3-CAM Keyestudio MB0184 Board

### Board Identification

**Model:** Keyestudio MB0184 ESP32-S3 CAM Development Board
**Reference:** [Keyestudio MB0184 Documentation](https://docs.keyestudio.com/projects/MB0184/en/latest/docs/MB0184%20ESP32-S3%20CAM%20Development%20Board.html)

### Module Specifications

**ESP32-S3-WROOM-1-N16R8**
- Flash: 16 MB
- PSRAM: 8 MB OPI
- Package: Module with onboard antenna
- Documentation: [ESP32-S3-WROOM-1 Datasheet](https://www.espressif.com/sites/default/files/documentation/esp32-s3-wroom-1_datasheet_en.pdf)

### Board Features
- OV3660 camera (verified ribbon marking)
- Onboard TF/microSD card slot
- USB-UART Type-C connector (for programming and Serial Monitor)
- USB-OTG Type-C connector
- Built-in BOOT button (for boot mode, NOT for capture)
- Built-in RESET button (for restart, NOT for capture)
- External push button required for capture operations

### Camera Pin Mapping (Verified)

The OV3660 camera is connected using the following GPIO pins. These mappings are verified for MB0184-style ESP32-S3-CAM boards.

| Camera Signal | GPIO | Function |
|--------------|------|----------|
| SIOD         | 4    | I2C Data (SDA) |
| SIOC         | 5    | I2C Clock (SCL) |
| VSYNC        | 6    | Vertical Sync |
| HREF         | 7    | Horizontal Reference |
| XCLK         | 15   | System Clock Output |
| Y9           | 16   | Data Bit 9 |
| Y8           | 17   | Data Bit 8 |
| Y7           | 18   | Data Bit 7 |
| Y6           | 12   | Data Bit 6 |
| Y5           | 10   | Data Bit 5 |
| Y4           | 8    | Data Bit 4 |
| Y3           | 9    | Data Bit 3 |
| Y2           | 11   | Data Bit 2 |
| PCLK         | 13   | Pixel Clock |
| PWDN         | -1   | Power Down (not connected) |
| RESET        | -1   | Reset (not connected) |

**Camera Configuration Code:**
```cpp
camera_config_t config;
config.ledc_channel = LEDC_CHANNEL_0;
config.ledc_timer = LEDC_TIMER_0;
config.pin_d0 = Y2_GPIO_NUM;       // 11
config.pin_d1 = Y3_GPIO_NUM;       // 9
config.pin_d2 = Y4_GPIO_NUM;       // 8
config.pin_d3 = Y5_GPIO_NUM;       // 10
config.pin_d4 = Y6_GPIO_NUM;       // 12
config.pin_d5 = Y7_GPIO_NUM;       // 18
config.pin_d6 = Y8_GPIO_NUM;       // 17
config.pin_d7 = Y9_GPIO_NUM;       // 16
config.pin_xclk = XCLK_GPIO_NUM;   // 15
config.pin_pclk = PCLK_GPIO_NUM;   // 13
config.pin_vsync = VSYNC_GPIO_NUM; // 6
config.pin_href = HREF_GPIO_NUM;   // 7
config.pin_sscb = SIOC_GPIO_NUM;   // 5
config.pin_sscc = SIOD_GPIO_NUM;   // 4
config.pin_pwdn = PWDN_GPIO_NUM;   // -1
config.pin_reset = RESET_GPIO_NUM; // -1
config.xclk_freq_hz = 20000000;
config.pixel_format = PIXFORMAT_JPEG;
config.frame_size = FRAMESIZE_SVGA;
config.jpeg_quality = 10;
config.fb_count = 2;
```

### Onboard microSD Card Slot

**Status: VERIFIED** (from Keyestudio MB0184 documentation)

The Keyestudio MB0184 board includes an onboard microSD card slot with verified pin assignments published in the official documentation.

**Verified SD Card Pin Mapping:**

| SD Signal | ESP32-S3 GPIO | Notes |
|-----------|---------------|-------|
| CMD       | GPIO 38       | Command line |
| CLK       | GPIO 39       | Clock |
| DATA0     | GPIO 40       | Data line (1-bit mode) |

**Interface:** SD_MMC 1-bit mode
**File System:** FAT32 (recommended by Keyestudio)
**Note:** Cards larger than 64 GB may need different formatting

**SD Configuration Code:**
```cpp
// SD_MMC 1-bit mode configuration for Keyestudio MB0184
// MUST call setPins() BEFORE begin() - pin order: CLK, CMD, DATA0
if (!SD_MMC.setPins(39, 38, 40)) {
  Serial.println("ERROR: SD pin configuration failed");
  return false;
}
if (!SD_MMC.begin("/sdcard", true, false)) {
  Serial.println("ERROR: SD card mount failed");
  return false;
}
// Third argument (false) disables automatic formatting
```

**Phase 1A Correction:**
- Added explicit SD_MMC.setPins(39, 38, 40) call before SD_MMC.begin()
- Changed SD_MMC.begin() to disable auto-formatting (third argument false)
- Firmware now prevents file overwrites
- Added image validation and file write verification

**Important Notes:**
- Use the onboard SD interface - do not purchase an external SD module
- Do not automatically format the card when initialization fails
- Use FAT32-formatted card for initial testing
- Check available SD capacity before writing
- Handle write errors gracefully

### Push Button

**Status: PENDING GPIO SELECTION**

**IMPORTANT:** The board has two built-in buttons (BOOT and RESET), but these must NOT be used for capture:
- **RESET button**: Restarts the controller - do not use for capture
- **BOOT button**: Associated with boot-mode circuitry - not safe for general-purpose capture

**External Capture Button Required:**
A separate external push button must be connected to the ESP32 for capture operations:
- Short press: Manual single image capture
- Long press: Automatic capture sequence

**Button Pin Assignment: PENDING**

The button GPIO must be:
- Not used by camera (GPIOs 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 15, 16, 17, 18)
- Not used by SD card (GPIOs 38, 39, 40)
- Available on accessible pin header
- Compatible with internal pull-up/pull-down resistors

**Available GPIOs (candidates for button):**
- GPIO 14, 19, 20, 21, 35-42 (subject to board-specific routing)
- Must verify which GPIOs are exposed on the MB0184 pin header
- Action required: Confirm available GPIO from board documentation or user selection

**Button Debouncing:**
- Hardware: RC filter (optional)
- Software: Debounce timer in firmware
- Typical debounce delay: 50-200ms

**Button Wiring Options:**
1. Active-low with internal pull-up (recommended)
   - Button connects GPIO to GND
   - Default state: HIGH
   - Pressed state: LOW
2. Active-high with internal pull-down
   - Button connects GPIO to 3.3V
   - Default state: LOW
   - Pressed state: HIGH

**Action Required:**
- Select GPIO for button (after SD pins verified)
- Decide on active-low or active-high configuration
- Update this document with button pin and wiring

### TFT Display

**Status: NOT PURCHASED**

The TFT display has not been purchased yet. The firmware will use a display abstraction layer to allow the exact TFT model to be added later without rewriting camera or networking code.

**Display Requirements:**
- Resolution: 240x320 or similar (common for ESP32 projects)
- Interface: SPI (preferred) or I2C
- Controller: ILI9341, ST7789, or similar (widely supported)
- Backlight: PWM-controllable (optional)
- Voltage: 3.3V compatible

**Common TFT Options:**
1. ILI9341 (240x320, SPI) - Widely available, well-supported
2. ST7789 (240x240 or 240x320, SPI) - Modern alternative
3. SSD1306 (128x64, I2C) - OLED, smaller resolution

**TFT Pin Assignment: PENDING**

The TFT pins must be:
- Not used by camera
- Not used by SD card
- Not used by button
- Available on accessible pin header
- Compatible with SPI/I2C interface

**Display Abstraction Strategy:**
```cpp
// Display interface - abstracted to support multiple TFT models
class DisplayInterface {
public:
    virtual void init() = 0;
    virtual void clear() = 0;
    virtual void print(const char* text) = 0;
    virtual void drawBitmap(...) = 0;
    // ... other display methods
};

// Concrete implementation for specific TFT
class TFT_ILI9341 : public DisplayInterface {
    // ILI9341-specific implementation
};

// Mock implementation for Serial Monitor during development
class SerialDisplay : public DisplayInterface {
    // Serial Monitor implementation
};
```

**Action Required:**
- Select TFT model and purchase
- Determine pin assignments (avoiding conflicts)
- Install Arduino library for chosen TFT
- Update this document with TFT specifications and pins

### Power Supply

**Voltage Requirements:**
- ESP32-S3: 3.3V (typically 500mA peak)
- Camera module: 3.3V (150-200mA)
- SD card: 3.3V (50-100mA during write)
- TFT display: 3.3V (50-150mA depending on backlight)
- Total estimated: ~1A peak during camera capture + TFT backlight

**Power Options:**
1. USB 5V with onboard voltage regulator (recommended for development)
2. External 5V power supply with buck converter to 3.3V
3. Li-ion battery with boost/buck converter (for field use)

**Power Sequencing:**
- Camera should be initialized after ESP32 boot
- TFT backlight can be controlled via PWM for power saving
- Consider sleep modes for battery operation

### Antenna

**Type:** Onboard PCB antenna (ESP32-S3-WROOM-1)
- Frequency: 2.4 GHz
- Supported by module
- No external antenna required (unless range is insufficient)

**Wi-Fi Mode:**
- Station mode (connect to existing Wi-Fi network)
- Access Point mode (optional, for direct connection to laptop)
- Mode configurable via firmware constants

### USB Interface

**Port:** USB-C (ESP32-S3 native USB)
- Function: Programming, Serial Monitor, power
- Baud rate: 115200 (standard for Serial Monitor)
- Driver: ESP32-S3 USB CDC (native, no external driver needed)

### Reserved GPIOs

**Do Not Use:**
- GPIO 0: Boot mode selection (strapping pin)
- GPIO 45: Strapping pin (some modules)
- GPIO 46: Strapping pin (some modules)
- GPIO 1/2: USB D-/D+ (native USB)
- GPIO 48: Flash PSRAM (internal)
- GPIO 47: Flash PSRAM (internal)

**Camera GPIOs (already assigned):**
- 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 15, 16, 17, 18

**SD Card GPIOs (already assigned):**
- 38, 39, 40

**Available GPIOs (for button, TFT - after verification):**
- GPIO 14, 19, 20, 21, 35-42 (subject to board-specific routing)
- Check board documentation for actual exposed pins
- GPIO 41, 42 may be used by internal circuits

## Arduino IDE Configuration

### Board Selection

**Board:** ESP32S3 Dev Module (or matching specific board)
**Partition Scheme:** Default 8MB with spiffs (or 16MB if available)
**CPU Frequency:** 240 MHz
**PSRAM:** OPI PSRAM (enabled)
**Flash Mode:** QIO or QSPI (per board)
**Flash Size:** 16MB
**Arduino Core:** Latest stable ESP32 Arduino Core

### Required Libraries

1. **esp_camera** - Camera driver (included with ESP32 Arduino Core)
2. **SD_MMC** - SD card support (included with ESP32 Arduino Core)
3. **WiFi** - Wi-Fi connectivity (included with ESP32 Arduino Core)
4. **HTTPClient** - HTTP client (included with ESP32 Arduino Core)
5. **ArduinoJson** - JSON parsing (install via Library Manager)
6. **TFT library** - To be selected based on TFT model (Phase 8)

### Library Installation

```bash
# Via Arduino IDE Library Manager
# Search and install:
# - ESP32 Camera Driver (usually pre-installed)
# - ArduinoJson by Benoit Blanchon
# - TFT library (specific to model chosen)
```

## Hardware Verification Checklist

Before proceeding with firmware implementation:

- [x] Obtain ESP32-S3-CAM board schematic or back-of-board photograph
- [x] Verify SD card GPIO pin assignments (CMD=38, CLK=39, DATA0=40)
- [x] Check for conflicts between camera and SD card pins (no conflicts)
- [ ] Select and purchase TFT display
- [ ] Determine TFT GPIO pin assignments
- [ ] Verify button GPIO pin selection (from available GPIOs)
- [ ] Confirm power supply capacity
- [ ] Test camera initialization with OV3660
- [ ] Test SD card read/write with verified pins
- [ ] Install required Arduino libraries
- [ ] Configure Arduino IDE for ESP32-S3-WROOM-1-N16R8

## Verified Display, Touch & Enclosure LED Pin Assignments (Final Implementation)

### 2.4" ST7789 SPI TFT + HR2046 Touch (`SPI2_HOST` Shared Bus)

| Signal | ESP32-S3 GPIO | Notes |
|---|---|---|
| `SCK` / `T_CLK` | **GPIO 21** | Shared SPI2 clock (`20 MHz` Display, `2 MHz` Touch) |
| `MOSI` / `T_DIN` | **GPIO 1** | Shared SPI2 MOSI |
| `MISO` / `T_DO` | **GPIO 14** | Shared SPI2 MISO |
| `TFT_CS` | **GPIO 42** | Display Chip Select (Active LOW) |
| `TFT_DC` | **GPIO 2** | Display Data / Command |
| `TFT_RST` | **GPIO 41** | Display Hardware Reset (Active LOW) |
| `TFT_BCKL` | **GPIO 47** | PWM Backlight Control (Active HIGH) |
| `T_CS` | **GPIO 48** | HR2046 Touch Chip Select (Active LOW) |
| `T_IRQ` | **GPIO 3** | HR2046 Pen Interrupt (Active LOW, internal pull-up; `PENIRQ` armed at boot) |

### Automated Enclosure LED Strip (`GPIO 45` + BC547 NPN Switch)

| Connection | Detail |
|---|---|
| **ESP32-S3 GPIO 45 → Base** | `1 kΩ` series resistor (Brown–Black–Red) to BC547 Base (middle pin) |
| **Base → GND** | Optional `10 kΩ` pull-down resistor (ensures `GPIO 45` stays `LOW` at reset so `VDD_SPI = 3.3V`) |
| **BC547 Emitter** | Common `GND` |
| **BC547 Collector** | LED strip negative (`−`); LED strip positive (`+`) to 5V/VCC |
| **Firmware Behavior** | Initialized `OFF` at boot; turns `ON` before capture (`100 ms` settle) in Standard/Precision/Low-Light/Batch scans and turns `OFF` upon completion, rejection, or cancel. *(Note: BC547 max continuous current is `100 mA`; use a 2N2222A or logic-level N-MOSFET for higher-current strips.)* |

## References

- [ESP32-S3-WROOM-1 Datasheet](https://www.espressif.com/sites/default/files/documentation/esp32-s3-wroom-1_datasheet_en.pdf)
- [ESP32 Camera Driver README](https://github.com/espressif/esp32-camera/blob/master/README.md)
- [SD_MMC Library README](https://github.com/espressif/arduino-esp32/blob/master/libraries/SD_MMC/README.md)
- [Arduino ESP32 Troubleshooting](https://docs.espressif.com/projects/arduino-esp32/en/latest/troubleshooting.html)
- [OV3660 Datasheet](https://www.ovt.com/products/sensors/OV3660)

## Notes

- This document will be updated as hardware details are verified
- All pin assignments must be confirmed before final firmware implementation
- Display abstraction allows TFT to be added in Phase 8 without redesign
- Firmware Phase 2 will use placeholder Serial Monitor display until TFT is ready
