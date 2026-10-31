/**
 * Configuration - phase1a_camera_sd archive copy
 * ARCHIVE NOTE: Preserved from phase1a_camera_sd/ during Phase 1B consolidation.
 */

#ifndef CONFIG_H
#define CONFIG_H

#define CAMERA_MODEL_OV3660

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

#define CAMERA_PIXEL_FORMAT PIXFORMAT_JPEG
#define CAMERA_FRAME_SIZE   FRAMESIZE_SVGA
#define CAMERA_JPEG_QUALITY 10
#define CAMERA_FB_COUNT     2
#define CAMERA_XCLK_FREQ    20000000

#define SD_CLK_GPIO 39
#define SD_CMD_GPIO 38
#define SD_D0_GPIO 40
#define SD_MOUNT_POINT "/sdcard"
#define SD_USE_1BIT_MODE true
#define SD_MAX_FILE_SIZE    (5 * 1024 * 1024)
#define SD_MIN_FREE_SPACE   (10 * 1024 * 1024)

#define BUTTON_GPIO_NUM    14
#define BUTTON_DEBOUNCE_MS    50
#define BUTTON_LONG_PRESS_MS  1000

#define WIFI_SSID "YOUR_WIFI_SSID"
#define WIFI_PASSWORD "YOUR_WIFI_PASSWORD"
#define WIFI_TIMEOUT_MS 30000
#define WIFI_RECONNECT_INTERVAL_MS 5000

#define SERVER_URL "http://192.168.1.100:8000"
#define DEVICE_TOKEN "your_device_token_here"
#define API_TIMEOUT_MS 30000
#define STATUS_POLL_INTERVAL_MS 2000

#define DEVICE_ID "ESP32-001"
#define DEFAULT_SEQUENCE_COUNT    5
#define DEFAULT_SEQUENCE_DELAY_MS 2000
#define MAX_SEQUENCE_COUNT       10
#define MIN_SEQUENCE_COUNT       1
#define INSPECTION_ID_LENGTH  32
#define MAX_IMAGES_PER_INSPECTION 10
#define SERIAL_BAUD_RATE 115200
#define USE_SERIAL_DISPLAY true
#define USE_TFT_DISPLAY false
#define DEBUG_MODE true
#define VERBOSE_DEBUG false

#endif // CONFIG_H
