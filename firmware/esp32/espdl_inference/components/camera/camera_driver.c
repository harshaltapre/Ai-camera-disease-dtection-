/**
 * Camera Driver Implementation for ESP-IDF
 * OV3660 camera initialization and capture
 * Based on verified camera_capture implementation
 */

#include "camera_driver.h"
#include "esp_heap_caps.h"
#include "esp_log.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include <string.h>

static const char *TAG = "camera_driver";

// Keyestudio MB0184 ESP32-S3 CAM, OV3660 (verified from camera_capture)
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

// JPEG frame buffer per frame. The camera component's default for SVGA is
// width*height/5 = 96,000 B, which detailed 800x600 q10 frames can exceed.
// The HAL then aborts the frame with "FB-OVF" and fb_get times out.
// 256 KB leaves ample headroom while costing only 256 KB of PSRAM for 1 frame.
static const size_t kJpegFrameBufferSize = 256 * 1024;

esp_err_t camera_driver_init(void)
{
    if (s_initialized) {
        ESP_LOGW(TAG, "Camera already initialized");
        return ESP_OK;
    }

    ESP_LOGI(TAG, "Initializing OV3660 camera");
    ESP_LOGI(TAG, "Pins: SIOD=%d SIOC=%d VSYNC=%d HREF=%d XCLK=%d PCLK=%d PWDN=%d RESET=%d",
             kPinSiod, kPinSioc, kPinVsync, kPinHref, kPinXclk, kPinPclk, kPinPwdn, kPinReset);
    ESP_LOGI(TAG, "Data pins: D0/Y2=%d D1/Y3=%d D2/Y4=%d D3/Y5=%d D4/Y6=%d D5/Y7=%d D6/Y8=%d D7/Y9=%d",
             kPinD0, kPinD1, kPinD2, kPinD3, kPinD4, kPinD5, kPinD6, kPinD7);
    ESP_LOGI(TAG, "Config: SVGA 800x600, JPEG quality 10, %zu-byte JPEG buffers, "
                  "1 PSRAM frame buffer, GRAB_LATEST, XCLK 20 MHz",
             kJpegFrameBufferSize);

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
        .fb_count = 1,
        .fb_location = CAMERA_FB_IN_PSRAM,
        // Latest frame is preferred because preprocessing can take hundreds of
        // milliseconds; stale queued frames are dropped instead of delivered.
        .grab_mode = CAMERA_GRAB_LATEST,
        .sccb_i2c_port = 0,
        .jpeg_buffer_size = kJpegFrameBufferSize,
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

    ESP_LOGI(TAG, "OV3660 camera initialized successfully");
    return ESP_OK;
}

void camera_driver_deinit(void)
{
    if (s_initialized) {
        esp_camera_deinit();
        s_initialized = false;
        ESP_LOGI(TAG, "Camera deinitialized");
    }
}

esp_err_t camera_driver_capture(camera_fb_t** fb)
{
    if (!s_initialized) {
        ESP_LOGE(TAG, "Capture requested before camera init");
        return ESP_ERR_INVALID_STATE;
    }

    if (!fb) {
        ESP_LOGE(TAG, "Invalid frame buffer pointer");
        return ESP_ERR_INVALID_ARG;
    }

    camera_fb_t* captured_fb = NULL;
    const int max_attempts = 3;
    int64_t start_us = esp_timer_get_time();

    for (int attempt = 1; attempt <= max_attempts && captured_fb == NULL; ++attempt) {
        captured_fb = esp_camera_fb_get();
        if (captured_fb == NULL) {
            ESP_LOGW(TAG, "Frame capture attempt %d/%d failed", attempt, max_attempts);
            vTaskDelay(pdMS_TO_TICKS(100));
        }
    }

    int64_t elapsed_us = esp_timer_get_time() - start_us;

    if (captured_fb == NULL || captured_fb->buf == NULL || captured_fb->len == 0) {
        ESP_LOGE(TAG, "Frame capture failed after %d attempts", max_attempts);
        if (captured_fb) {
            esp_camera_fb_return(captured_fb);
        }
        return ESP_FAIL;
    }

    ESP_LOGI(TAG, "Frame captured in %.2f ms", elapsed_us / 1000.0f);
    ESP_LOGI(TAG, "Image width: %u", (unsigned)captured_fb->width);
    ESP_LOGI(TAG, "Image height: %u", (unsigned)captured_fb->height);
    ESP_LOGI(TAG, "Pixel format: %d (JPEG=%d)", (int)captured_fb->format, (int)PIXFORMAT_JPEG);
    ESP_LOGI(TAG, "Frame buffer length: %u bytes", (unsigned)captured_fb->len);

    if (captured_fb->format == PIXFORMAT_JPEG && captured_fb->len >= 2) {
        bool valid_soi = captured_fb->buf[0] == 0xFF && captured_fb->buf[1] == 0xD8;
        ESP_LOGI(TAG, "JPEG signature: 0x%02x 0x%02x (%s)",
                 captured_fb->buf[0], captured_fb->buf[1], valid_soi ? "valid SOI" : "unexpected");
    }

    *fb = captured_fb;
    return ESP_OK;
}

void camera_driver_release_fb(camera_fb_t* fb)
{
    if (fb) {
        esp_camera_fb_return(fb);
    }
}

/**
 * Grab a frame, copy the JPEG into caller-owned PSRAM, and return the camera
 * frame buffer immediately. This keeps the camera's buffer pool free during
 * the hundreds of milliseconds of JPEG decode/resize/quantize that follow.
 * The copy is validated as a complete JPEG (SOI ... EOI) before returning.
 */
esp_err_t camera_driver_capture_copy(uint8_t **jpeg_out,
                                     size_t *jpeg_len_out,
                                     uint32_t *width_out,
                                     uint32_t *height_out,
                                     uint32_t *capture_ms_out,
                                     int *fb_get_failures_out)
{
    if (!s_initialized) {
        ESP_LOGE(TAG, "Capture requested before camera init");
        return ESP_ERR_INVALID_STATE;
    }
    if (!jpeg_out || !jpeg_len_out) {
        ESP_LOGE(TAG, "Invalid output pointer");
        return ESP_ERR_INVALID_ARG;
    }

    *jpeg_out = NULL;
    *jpeg_len_out = 0;

    camera_fb_t *fb = NULL;
    int failures = 0;
    const int max_attempts = 3;
    const int64_t start_us = esp_timer_get_time();

    for (int attempt = 0; attempt < max_attempts && fb == NULL; ++attempt) {
        fb = esp_camera_fb_get();
        if (fb == NULL) {
            ++failures;
            ESP_LOGW(TAG, "Frame capture attempt %d/%d failed", attempt + 1, max_attempts);
            vTaskDelay(pdMS_TO_TICKS(100));
        }
    }

    if (fb == NULL || fb->buf == NULL || fb->len == 0) {
        if (fb) {
            esp_camera_fb_return(fb);
        }
        ESP_LOGE(TAG, "Frame capture failed after %d attempts", max_attempts);
        if (fb_get_failures_out) {
            *fb_get_failures_out = failures;
        }
        return ESP_FAIL;
    }

    if (fb->format != PIXFORMAT_JPEG) {
        ESP_LOGE(TAG, "Unexpected pixel format %d (expected JPEG)", (int)fb->format);
        esp_camera_fb_return(fb);
        return ESP_ERR_INVALID_STATE;
    }

    const size_t len = fb->len;
    uint8_t *copy = (uint8_t *)heap_caps_malloc(len, MALLOC_CAP_SPIRAM);
    if (!copy) {
        ESP_LOGE(TAG, "Failed to allocate %u-byte JPEG copy in PSRAM", (unsigned)len);
        esp_camera_fb_return(fb);
        return ESP_ERR_NO_MEM;
    }

    memcpy(copy, fb->buf, len);
    const uint32_t width = fb->width;
    const uint32_t height = fb->height;

    // Release the camera buffer before any validation or decoding work.
    esp_camera_fb_return(fb);

    const int64_t elapsed_us = esp_timer_get_time() - start_us;
    const bool valid = (len >= 4 &&
                        copy[0] == 0xFF && copy[1] == 0xD8 &&
                        copy[len - 2] == 0xFF && copy[len - 1] == 0xD9);
    if (!valid) {
        ESP_LOGE(TAG, "Captured JPEG is incomplete (len=%u, tail=%02x %02x)",
                 (unsigned)len,
                 len >= 2 ? copy[len - 2] : 0,
                 len >= 1 ? copy[len - 1] : 0);
        heap_caps_free(copy);
        return ESP_ERR_INVALID_RESPONSE;
    }

    *jpeg_out = copy;
    *jpeg_len_out = len;
    if (width_out) {
        *width_out = width;
    }
    if (height_out) {
        *height_out = height;
    }
    if (capture_ms_out) {
        *capture_ms_out = (uint32_t)(elapsed_us / 1000);
    }
    if (fb_get_failures_out) {
        *fb_get_failures_out = failures;
    }

    ESP_LOGI(TAG, "Captured %ux%u JPEG %u bytes in %.2f ms (fb_get failures=%d)",
             (unsigned)width,
             (unsigned)height,
             (unsigned)len,
             elapsed_us / 1000.0f,
             failures);
    return ESP_OK;
}

esp_err_t camera_driver_set_quality(int quality)
{
    if (!s_initialized) {
        return ESP_ERR_INVALID_STATE;
    }
    sensor_t *sensor = esp_camera_sensor_get();
    if (!sensor || !sensor->set_quality) {
        return ESP_ERR_NOT_SUPPORTED;
    }
    if (sensor->set_quality(sensor, quality) != 0) {
        ESP_LOGE(TAG, "Failed to set JPEG quality to %d", quality);
        return ESP_FAIL;
    }
    ESP_LOGI(TAG, "JPEG quality set to %d (sensor reports %d)",
             quality, sensor->status.quality);
    return ESP_OK;
}

bool camera_driver_is_initialized(void)
{
    return s_initialized;
}
