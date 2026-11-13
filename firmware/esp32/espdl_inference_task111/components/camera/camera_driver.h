/**
 * Camera Driver for ESP-IDF
 * OV3660 camera initialization and capture
 * Based on verified camera_capture implementation
 */

#pragma once

#include "esp_err.h"
#include "esp_camera.h"

#ifdef __cplusplus
extern "C" {
#endif

// Camera initialization
esp_err_t camera_driver_init(void);
void camera_driver_deinit(void);

// Capture operations
esp_err_t camera_driver_capture(camera_fb_t** fb);
esp_err_t camera_driver_capture_copy(uint8_t **jpeg_out,
                                     size_t *jpeg_len_out,
                                     uint32_t *width_out,
                                     uint32_t *height_out,
                                     uint32_t *capture_ms_out,
                                     int *fb_get_failures_out);
void camera_driver_release_fb(camera_fb_t* fb);

// Sensor control (used by the camera stability stress test)
esp_err_t camera_driver_set_quality(int quality);

// Status
bool camera_driver_is_initialized(void);

#ifdef __cplusplus
}
#endif
