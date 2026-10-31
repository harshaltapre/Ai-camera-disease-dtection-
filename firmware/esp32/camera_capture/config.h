/**
 * Configuration for Plant Disease Identification System ESP32 Firmware
 * Keyestudio MB0184 ESP32-S3 CAM with OV3660
 */

#ifndef CONFIG_H
#define CONFIG_H

// ============================================================
// CAMERA CONFIGURATION (OV3660) - VERIFIED PINS
// ============================================================

#define CAMERA_MODEL_OV3660

// Camera Pin Mapping (Verified for Keyestudio MB0184)
#define PWDN_GPIO_NUM     -1
#define RESET_GPIO_NUM    -1
#define XCLK_GPIO_NUM     15
#define SIOD_GPIO_NUM     4
#define SIOC_GPIO_NUM     5

#define Y9_GPIO_NUM       16
#define Y8_GPIO_NUM       17
#define Y7_GPIO_NUM       18
#define Y6_GPIO_NUM       12
#define Y5_GPIO_NUM       10
#define Y4_GPIO_NUM       8
#define Y3_GPIO_NUM       9
#define Y2_GPIO_NUM       11

#define VSYNC_GPIO_NUM    6
#define HREF_GPIO_NUM     7
#define PCLK_GPIO_NUM     13

// Camera Settings
#define CAMERA_PIXEL_FORMAT PIXFORMAT_JPEG
#define CAMERA_FRAME_SIZE   FRAMESIZE_SVGA  // 800x600
#define CAMERA_JPEG_QUALITY 10             // 0-31, lower is better quality
#define CAMERA_FB_COUNT     2              // Number of frame buffers
#define CAMERA_XCLK_FREQ    20000000       // 20 MHz

// ============================================================
// SD CARD CONFIGURATION - VERIFIED PINS
// ============================================================

// SD Card Pin Mapping (Verified from Keyestudio documentation)
// CLK = GPIO 39
// CMD = GPIO 38
// DATA0 = GPIO 40
// Uses SD_MMC 1-bit mode with explicit setPins() call before begin()
#define SD_CLK_GPIO 39
#define SD_CMD_GPIO 38
#define SD_D0_GPIO 40
#define SD_MOUNT_POINT "/sdcard"
#define SD_USE_1BIT_MODE true

// SD Card Settings
#define SD_MAX_FILE_SIZE    (5 * 1024 * 1024)  // 5 MB max per image
#define SD_MIN_FREE_SPACE   (10 * 1024 * 1024) // 10 MB minimum free space

// ============================================================
// BUTTON CONFIGURATION - GPIO TBD
// ============================================================

// WARNING: Button GPIO must be selected from available pins
// Available GPIOs: 14, 19, 20, 21, 35-42 (subject to board-specific routing)
// DO NOT use onboard RESET or BOOT buttons for capture
// This GPIO must be confirmed by user before implementation

// Button GPIO - Example using GPIO 14 (user should confirm available GPIO)
// Available candidates: 14, 19, 20, 21, 35, 36, 37, 41, 42
#define BUTTON_GPIO_NUM    14  // UPDATE WITH CONFIRMED GPIO

// Button Settings
#define BUTTON_DEBOUNCE_MS    50
#define BUTTON_LONG_PRESS_MS  1000  // 1 second for long press

// ============================================================
// WI-FI CONFIGURATION
// ============================================================

#define WIFI_SSID "Harshal"
#define WIFI_PASSWORD "harshal27"
#define WIFI_TIMEOUT_MS 30000  // 30 seconds
#define WIFI_RECONNECT_INTERVAL_MS 5000  // 5 seconds

// ============================================================
// API CONFIGURATION
// ============================================================

#define SERVER_URL "http://10.148.78.218:8000"  // Update with your laptop IP
#define DEVICE_TOKEN "test_token_12345" // Must match server .env
#define API_TIMEOUT_MS 60000  // 60 seconds
#define STATUS_POLL_INTERVAL_MS 2000  // 2 seconds

// ============================================================
// DEVICE CONFIGURATION
// ============================================================

#define DEVICE_ID "ESP32-001"

// ============================================================
// CAPTURE CONFIGURATION
// ============================================================

#define DEFAULT_SEQUENCE_COUNT    5
#define DEFAULT_SEQUENCE_DELAY_MS 2000  // 2 seconds between captures
#define MAX_SEQUENCE_COUNT       10
#define MIN_SEQUENCE_COUNT       1

// ============================================================
// INSPECTION CONFIGURATION
// ============================================================

#define INSPECTION_ID_LENGTH  32  // Length of inspection ID string
#define MAX_IMAGES_PER_INSPECTION 10

// ============================================================
// SERIAL MONITOR CONFIGURATION
// ============================================================

#define SERIAL_BAUD_RATE 115200

// ============================================================
// DISPLAY CONFIGURATION
// ============================================================

// Display abstraction - will use Serial Monitor mock until TFT is added
#define USE_SERIAL_DISPLAY true
#define USE_TFT_DISPLAY false

// ============================================================
// DEBUGGING
// ============================================================

#define DEBUG_MODE true
#define VERBOSE_DEBUG false

#endif // CONFIG_H
