/**
 * Storage Manager for ESP-IDF
 * SD card file operations for camera images
 * Based on verified camera_capture implementation
 */

#pragma once

#include "esp_err.h"
#include <stdbool.h>
#include <stddef.h>

#ifdef __cplusplus
extern "C" {
#endif

// SD card initialization
esp_err_t storage_manager_init(void);
void storage_manager_deinit(void);

// File operations
esp_err_t storage_manager_save_file(const char* filename, const uint8_t* data, size_t size);
esp_err_t storage_manager_save_jpeg(const char* filename, const uint8_t* data, size_t size);
esp_err_t storage_manager_read_file(const char* filename, uint8_t** out_data, size_t* out_size);
esp_err_t storage_manager_file_exists(const char* filename);
esp_err_t storage_manager_get_file_size(const char* filename, size_t* out_size);

// Capacity
uint64_t storage_manager_get_free_space(void);
uint64_t storage_manager_get_total_space(void);

// Status
bool storage_manager_is_mounted(void);

#ifdef __cplusplus
}
#endif
