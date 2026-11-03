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
void camera_driver_release_fb(camera_fb_t* fb);

// Status
bool camera_driver_is_initialized(void);

#ifdef __cplusplus
}
#endif
