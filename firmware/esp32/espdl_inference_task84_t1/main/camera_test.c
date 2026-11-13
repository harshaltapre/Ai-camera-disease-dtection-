#include "camera_test.h"

#include "driver/ledc.h"
#include "esp_camera.h"
#include "esp_log.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

static const char *TAG = "camera_test";

// Keyestudio MB0184 ESP32-S3 CAM, OV3660 (same mapping as the Arduino firmware)
static const int kPinPwdn = -1;
static const int kPinReset = -1;
static const int kPinXclk = 15;
static const int kPinSiod = 4;
static const int kPinSioc = 5;
static const int kPinD0 = 11; // Y2
static const int kPinD1 = 9;  // Y3
static const int kPinD2 = 8;  // Y4
static const int kPinD3 = 10; // Y5
static const int kPinD4 = 12; // Y6
static const int kPinD5 = 18; // Y7
static const int kPinD6 = 17; // Y8
static const int kPinD7 = 16; // Y9
static const int kPinVsync = 6;
static const int kPinHref = 7;
static const int kPinPclk = 13;

static bool s_initialized = false;

static const char *pixformat_name(pixformat_t format)
{
    switch (format) {
    case PIXFORMAT_RGB565:
        return "RGB565";
    case PIXFORMAT_YUV422:
        return "YUV422";
    case PIXFORMAT_YUV420:
        return "YUV420";
    case PIXFORMAT_GRAYSCALE:
        return "GRAYSCALE";
    case PIXFORMAT_JPEG:
        return "JPEG";
    case PIXFORMAT_RGB888:
        return "RGB888";
    case PIXFORMAT_RAW:
        return "RAW";
    case PIXFORMAT_RGB444:
        return "RGB444";
    case PIXFORMAT_RGB555:
        return "RGB555";
    case PIXFORMAT_RAW8:
        return "RAW8";
    default:
        return "UNKNOWN";
    }
}

esp_err_t camera_test_init(void)
{
    if (s_initialized) {
        return ESP_OK;
    }

    ESP_LOGI(TAG, "Initializing OV3660 camera");
    ESP_LOGI(TAG, "Pins: SIOD=%d SIOC=%d VSYNC=%d HREF=%d XCLK=%d PCLK=%d PWDN=%d RESET=%d",
             kPinSiod, kPinSioc, kPinVsync, kPinHref, kPinXclk, kPinPclk, kPinPwdn, kPinReset);
    ESP_LOGI(TAG, "Data pins: D0/Y2=%d D1/Y3=%d D2/Y4=%d D3/Y5=%d D4/Y6=%d D5/Y7=%d D6/Y8=%d D7/Y9=%d",
             kPinD0, kPinD1, kPinD2, kPinD3, kPinD4, kPinD5, kPinD6, kPinD7);
    ESP_LOGI(TAG, "Config: SVGA 800x600, JPEG quality 10, 2 PSRAM frame buffers, XCLK 20 MHz");

    camera_config_t config = {
        .pin_pwdn = kPinPwdn,
        .pin_reset = kPinReset,
        .pin_xclk = kPinXclk,
        .pin_sccb_sda = kPinSiod,
        .pin_sccb_scl = kPinSioc,
        .pin_d7 = kPinD7,
        .pin_d6 = kPinD6,
        .pin_d5 = kPinD5,
        .pin_d4 = kPinD4,
        .pin_d3 = kPinD3,
        .pin_d2 = kPinD2,
        .pin_d1 = kPinD1,
        .pin_d0 = kPinD0,
        .pin_vsync = kPinVsync,
        .pin_href = kPinHref,
        .pin_pclk = kPinPclk,
        .xclk_freq_hz = 20000000,
        .ledc_timer = LEDC_TIMER_0,
        .ledc_channel = LEDC_CHANNEL_0,
        .pixel_format = PIXFORMAT_JPEG,
        .frame_size = FRAMESIZE_SVGA,
        .jpeg_quality = 10,
        .fb_count = 2,
        .fb_location = CAMERA_FB_IN_PSRAM,
        .grab_mode = CAMERA_GRAB_WHEN_EMPTY,
        .sccb_i2c_port = 0,
        .jpeg_buffer_size = 0,
    };

    esp_err_t err = esp_camera_init(&config);
    if (err != ESP_OK) {
        ESP_LOGE(TAG, "Camera init failed: %s (0x%x)", esp_err_to_name(err), err);
        return err;
    }

    s_initialized = true;

    sensor_t *sensor = esp_camera_sensor_get();
    if (sensor) {
        ESP_LOGI(TAG, "Sensor PID: 0x%04x, framesize: %d, JPEG quality: %d",
                 (unsigned)sensor->id.PID,
                 sensor->status.framesize,
                 sensor->status.quality);
    } else {
        ESP_LOGW(TAG, "Sensor handle unavailable after init");
    }

    ESP_LOGI(TAG, "OV3660 camera initialized");
    return ESP_OK;
}

esp_err_t camera_test_capture_once(void)
{
    if (!s_initialized) {
        ESP_LOGE(TAG, "Capture requested before camera init");
        return ESP_ERR_INVALID_STATE;
    }

    camera_fb_t *fb = NULL;
    const int max_attempts = 3;
    int64_t start_us = esp_timer_get_time();

    for (int attempt = 1; attempt <= max_attempts && fb == NULL; ++attempt) {
        fb = esp_camera_fb_get();
        if (fb == NULL) {
            ESP_LOGW(TAG, "Frame capture attempt %d/%d failed", attempt, max_attempts);
            vTaskDelay(pdMS_TO_TICKS(100));
        }
    }

    int64_t elapsed_us = esp_timer_get_time() - start_us;

    if (fb == NULL || fb->buf == NULL || fb->len == 0) {
        ESP_LOGE(TAG, "Frame capture failed after %d attempts", max_attempts);
        if (fb) {
            esp_camera_fb_return(fb);
        }
        return ESP_FAIL;
    }

    ESP_LOGI(TAG, "Frame captured in %.2f ms", elapsed_us / 1000.0f);
    ESP_LOGI(TAG, "Image width: %u", (unsigned)fb->width);
    ESP_LOGI(TAG, "Image height: %u", (unsigned)fb->height);
    ESP_LOGI(TAG, "Pixel format: %s (%d)", pixformat_name(fb->format), (int)fb->format);
    ESP_LOGI(TAG, "Frame buffer length: %u bytes", (unsigned)fb->len);

    if (fb->format == PIXFORMAT_JPEG && fb->len >= 2) {
        bool valid_soi = fb->buf[0] == 0xFF && fb->buf[1] == 0xD8;
        ESP_LOGI(TAG, "JPEG signature: 0x%02x 0x%02x (%s)",
                 fb->buf[0], fb->buf[1], valid_soi ? "valid SOI" : "unexpected");
    }

    esp_camera_fb_return(fb);
    return ESP_OK;
}
