/**
 * @file main.cpp
 * @brief Task 103 Integrated Cotton Leaf Disease Identification System
 *
 * Standalone cooperative single-core finite state machine combining:
 * - OV3660 camera capture (SVGA JPEG)
 * - Pillow-compatible separable bilinear preprocessing to 224x224 RGB888
 * - Stage D pre-classifier leaf-presence validation gate
 * - Task 99 INT8 quantized ESP-DL model inference
 * - ST7789 320x240 landscape TFT display UI (9 discrete states)
 * - HR2046 resistive touchscreen HAL with serial console hotkey fallback
 * - MicroSD rolling inspection audit logging
 */

#include "app_state.h"
#include "camera_driver.h"
#include "storage_manager.h"
#include "preprocessing.h"
#include "dl_model_base.hpp"
#include "display_driver.h"
#include "touch_driver.h"
#include "ui_events.h"
#include "ui_render.h"

#include "esp_camera.h"
#include "esp_heap_caps.h"
#include "esp_log.h"
#include "esp_system.h"
#include "esp_timer.h"
#include "nvs_flash.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "mbedtls/sha256.h"

#include <cmath>
#include <cstdio>
#include <cstring>
#include <inttypes.h>
#include <sys/stat.h>

static const char *TAG = "task103_main";

/* Authoritative Task 99 Model Constants */
static const char *kModelPath = "/sdcard/plant_ai/model/candidate_task99.espdl";
static const char *kExpectedModelSha256 = "9e1e1ac6199d9d5a30a4ae0a3b9bce88707f8b9ecfc99a21ad2f3366c9e0b2ff";
static const long kExpectedModelBytes = 1637856L;

/* Directory and Rolling Log Paths */
static const char *kBaseDir   = "/sdcard/plant_ai";
static const char *kImagesDir = "/sdcard/plant_ai/images";
static const char *kLogsDir   = "/sdcard/plant_ai/logs";
static const int kRollingSlots = 20;

const char *kClassNames[NUM_CLASSES] = {
    "Alternaria_Leaf",
    "Bacterial_Blight",
    "Fusarium_Wilt",
    "Healthy_Leaf",
    "Verticillium_Wilt"
};

/* Global Persistent Staging Buffer for Model Input */
static int8_t *g_input_staging_buffer = NULL;
static size_t g_input_staging_size = 0;

/* Global Runtime State Variables */
static app_state_t g_current_state = STATE_BOOT_SELFTEST;
static dl::Model *g_model = NULL;
static prediction_data_t g_pred_data = {};
static rejection_data_t g_rej_data = {};
static error_data_t g_error_data = {};
static boot_selftest_t g_boot_diag = {};
static int g_rolling_index = 0;

/* Helper: Verify Model File via Streaming SHA-256 */
static bool verify_model_integrity(const char *path, char *out_hash_str)
{
    FILE *f = fopen(path, "rb");
    if (!f) {
        ESP_LOGE(TAG, "Cannot open model file: %s", path);
        return false;
    }

    struct stat st;
    if (fstat(fileno(f), &st) != 0 || st.st_size != kExpectedModelBytes) {
        ESP_LOGE(TAG, "Model size mismatch: %ld (expected %ld)", (long)st.st_size, kExpectedModelBytes);
        fclose(f);
        return false;
    }

    /* Check magic header */
    uint8_t magic[4];
    if (fread(magic, 1, 4, f) != 4 || memcmp(magic, "EDL2", 4) != 0) {
        ESP_LOGE(TAG, "Invalid model magic header: %.4s", magic);
        fclose(f);
        return false;
    }
    fseek(f, 0, SEEK_SET);

    mbedtls_sha256_context ctx;
    mbedtls_sha256_init(&ctx);
    mbedtls_sha256_starts(&ctx, 0);

    uint8_t buf[1024];
    size_t r;
    while ((r = fread(buf, 1, sizeof(buf), f)) > 0) {
        mbedtls_sha256_update(&ctx, buf, r);
    }
    fclose(f);

    uint8_t digest[32];
    mbedtls_sha256_finish(&ctx, digest);
    mbedtls_sha256_free(&ctx);

    for (int i = 0; i < 32; i++) {
        sprintf(out_hash_str + (i * 2), "%02x", digest[i]);
    }
    out_hash_str[64] = '\0';

    bool match = (strcasecmp(out_hash_str, kExpectedModelSha256) == 0);
    if (!match) {
        ESP_LOGE(TAG, "Model SHA256 mismatch: %s != %s", out_hash_str, kExpectedModelSha256);
    }
    return match;
}

static void ensure_storage_directories(void)
{
    mkdir(kBaseDir, 0777);
    mkdir(kImagesDir, 0777);
    mkdir(kLogsDir, 0777);
}

/* Helper: Save Rolling Inspection Record */
static void save_inspection_record(int slot_id, const uint8_t *jpeg_data, size_t jpeg_len)
{
    if (!storage_manager_is_mounted() || !jpeg_data || jpeg_len == 0) {
        g_pred_data.log_saved = false;
        return;
    }

    int ret_img = snprintf(g_pred_data.log_filepath, sizeof(g_pred_data.log_filepath),
                           "%s/insp_%03d.jpg", kImagesDir, slot_id % kRollingSlots);
    if (ret_img < 0 || (size_t)ret_img >= sizeof(g_pred_data.log_filepath)) {
        ESP_LOGE(TAG, "Image path buffer truncated (needed %d bytes)", ret_img);
        g_pred_data.log_saved = false;
        return;
    }

    esp_err_t err = storage_manager_save_file(g_pred_data.log_filepath, jpeg_data, jpeg_len);
    g_pred_data.log_saved = (err == ESP_OK);

    /* Also write companion JSON record */
    char json_path[128];
    int ret_json = snprintf(json_path, sizeof(json_path), "%s/insp_%03d.json", kLogsDir, slot_id % kRollingSlots);
    if (ret_json < 0 || (size_t)ret_json >= sizeof(json_path)) {
        ESP_LOGE(TAG, "JSON path buffer truncated (needed %d bytes)", ret_json);
        return;
    }

    FILE *fj = fopen(json_path, "w");
    if (fj) {
        fprintf(fj, "{\n");
        fprintf(fj, "  \"slot\": %d,\n", slot_id);
        fprintf(fj, "  \"predicted_class\": \"%s\",\n", g_pred_data.predicted_class_name);
        fprintf(fj, "  \"model_score\": %.4f,\n", g_pred_data.top1_score);
        fprintf(fj, "  \"logit_margin\": %.4f,\n", g_pred_data.logit_margin);
        fprintf(fj, "  \"latencies_ms\": {\"capture\": %u, \"prep\": %u, \"inference\": %u, \"total\": %u}\n",
                (unsigned)g_pred_data.capture_time_ms,
                (unsigned)g_pred_data.prep_time_ms,
                (unsigned)g_pred_data.inference_time_ms,
                (unsigned)g_pred_data.total_time_ms);
        fprintf(fj, "}\n");
        fclose(fj);
        ESP_LOGI(TAG, "Saved companion JSON log to %s", json_path);
    } else {
        ESP_LOGE(TAG, "Failed to open companion JSON log for writing: %s", json_path);
    }
}

extern "C" void app_main(void)
{
    ESP_LOGI(TAG, "==========================================================");
    ESP_LOGI(TAG, "Starting Task 103 Integrated Cotton Disease Handheld System");
    ESP_LOGI(TAG, "==========================================================");

    /* 1. Initialize NVS */
    esp_err_t nvs_err = nvs_flash_init();
    if (nvs_err == ESP_ERR_NVS_NO_FREE_PAGES || nvs_err == ESP_ERR_NVS_NEW_VERSION_FOUND) {
        ESP_LOGW(TAG, "NVS maintenance notice (continuing without erase)");
    }

    /* 2. Initialize Display and Backlight immediately to provide visual feedback */
    esp_err_t disp_err = display_panel_init();
    display_backlight_init(true);
    ui_render_init();

    /* 3. Initialize Touch Controller HAL & UI Events */
    esp_err_t touch_err = touch_driver_init();
    ui_events_init();

    /* 4. Prepare Self-Test Diagnostic Record */
    g_boot_diag.internal_free = heap_caps_get_free_size(MALLOC_CAP_INTERNAL);
    g_boot_diag.internal_ram_ok = (g_boot_diag.internal_free > 100 * 1024);

    g_boot_diag.psram_free = heap_caps_get_free_size(MALLOC_CAP_SPIRAM);
    g_boot_diag.psram_ok = (g_boot_diag.psram_free > 4 * 1024 * 1024);

    g_boot_diag.display_ok = (disp_err == ESP_OK);
    g_boot_diag.touch_ok = (touch_err == ESP_OK);
    g_boot_diag.status_msg = "Mounting MicroSD & verifying model...";

    /* Display Screen 1: Boot Self-Test */
    ui_render_screen_boot_selftest(&g_boot_diag);
    vTaskDelay(pdMS_TO_TICKS(100));

    /* 5. Initialize MicroSD Card */
    esp_err_t sd_err = storage_manager_init();
    g_boot_diag.sdcard_ok = (sd_err == ESP_OK);
    if (!g_boot_diag.sdcard_ok) {
        ESP_LOGE(TAG, "SD Card initialization failed!");
        g_error_data.error_title = "SD CARD MOUNT FAILED";
        g_error_data.error_detail = "Cannot read /sdcard. Check FAT32 format.";
        g_error_data.error_code = 0x105;
        g_current_state = STATE_ERROR;
        ui_render_screen_error(&g_error_data);
    } else {
        ensure_storage_directories();

        /* 6. Verify Model Cryptographic Integrity */
        g_boot_diag.model_ok = verify_model_integrity(kModelPath, g_boot_diag.model_hash);
        if (!g_boot_diag.model_ok) {
            ESP_LOGE(TAG, "Model integrity check failed!");
            g_error_data.error_title = "MODEL SHA256 CORRUPT";
            g_error_data.error_detail = "candidate_task99.espdl hash mismatch.";
            g_error_data.error_code = 0x106;
            g_current_state = STATE_ERROR;
            ui_render_screen_error(&g_error_data);
        } else {
            /* 7. Load Model into PSRAM */
            ESP_LOGI(TAG, "Loading ESP-DL model from %s...", kModelPath);
            g_model = new dl::Model(kModelPath, fbs::MODEL_LOCATION_IN_SDCARD);
            if (!g_model || !g_model->get_input() || !g_model->get_output()) {
                ESP_LOGE(TAG, "Failed to instantiate dl::Model in PSRAM");
                g_error_data.error_title = "ESP-DL ALLOCATION ERROR";
                g_error_data.error_detail = "Failed to allocate tensor arena in PSRAM.";
                g_error_data.error_code = 0x107;
                g_current_state = STATE_ERROR;
                ui_render_screen_error(&g_error_data);
            } else {
                /* Allocate input staging buffer in PSRAM */
                g_input_staging_size = (size_t)g_model->get_input()->get_bytes();
                g_input_staging_buffer = (int8_t *)heap_caps_malloc(
                    g_input_staging_size, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
                if (!g_input_staging_buffer) {
                    g_input_staging_buffer = (int8_t *)malloc(g_input_staging_size);
                }

                /* 8. Initialize OV3660 Camera */
                g_boot_diag.status_msg = "Initializing OV3660 camera sensor...";
                ui_render_screen_boot_selftest(&g_boot_diag);
                esp_err_t cam_err = camera_driver_init();
                g_boot_diag.camera_ok = (cam_err == ESP_OK);

                if (!g_boot_diag.camera_ok) {
                    ESP_LOGE(TAG, "Camera initialization failed!");
                    g_error_data.error_title = "CAMERA INIT FAILED";
                    g_error_data.error_detail = "OV3660 DVP sensor not detected.";
                    g_error_data.error_code = 0x108;
                    g_current_state = STATE_ERROR;
                    ui_render_screen_error(&g_error_data);
                } else {
                    g_boot_diag.status_msg = "All subsystems ready! Entering Home...";
                    ui_render_screen_boot_selftest(&g_boot_diag);
                    vTaskDelay(pdMS_TO_TICKS(1200)); /* Allow operator to see self-test results */
                    g_current_state = STATE_HOME;
                    ui_render_screen_home();
                }
            }
        }
    }

    /* Master Cooperative Single-Core Finite State Machine */
    ESP_LOGI(TAG, "Entering master cooperative UI state machine loop");
    while (true) {
        ui_event_t event = ui_poll_events(g_current_state);

        switch (g_current_state) {
            case STATE_HOME:
                if (event == UI_EVENT_SCAN_CLICKED) {
                    ESP_LOGI(TAG, "Event: SCAN LEAF triggered -> transition to STATE_CAPTURING");
                    g_current_state = STATE_CAPTURING;
                    ui_render_screen_capturing();
                    vTaskDelay(pdMS_TO_TICKS(50));
                }
                break;

            case STATE_CAPTURING: {
                int64_t t_cap_start = esp_timer_get_time();
                camera_fb_t *fb = NULL;

                /* Flush stale frame */
                camera_fb_t *stale_fb = esp_camera_fb_get();
                if (stale_fb) {
                    esp_camera_fb_return(stale_fb);
                }

                esp_err_t cap_err = camera_driver_capture(&fb);
                int64_t t_cap_elapsed = esp_timer_get_time() - t_cap_start;
                g_pred_data.capture_time_ms = (uint32_t)(t_cap_elapsed / 1000);

                if (cap_err != ESP_OK || !fb || !fb->buf || fb->len == 0) {
                    ESP_LOGW(TAG, "Frame capture failed!");
                    if (fb) esp_camera_fb_return(fb);
                    g_rej_data.reject_reason = "CAMERA_CAPTURE_TIMEOUT";
                    g_current_state = STATE_RETRY_IMAGE;
                    ui_render_screen_retry_image(&g_rej_data);
                    break;
                }

                /* Allocate PSRAM copy of JPEG to free camera hardware buffer immediately */
                uint8_t *jpeg_copy = (uint8_t *)heap_caps_malloc(fb->len, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
                size_t jpeg_len = fb->len;
                if (jpeg_copy) {
                    memcpy(jpeg_copy, fb->buf, fb->len);
                }
                esp_camera_fb_return(fb);
                fb = NULL;

                if (!jpeg_copy) {
                    ESP_LOGE(TAG, "Out of PSRAM for JPEG copy!");
                    g_rej_data.reject_reason = "OUT_OF_PSRAM_MEMORY";
                    g_current_state = STATE_RETRY_IMAGE;
                    ui_render_screen_retry_image(&g_rej_data);
                    break;
                }

                /* Transition to Processing */
                g_current_state = STATE_PROCESSING;
                ui_render_screen_processing("Decoding JPEG & Resizing...", 35);
                vTaskDelay(pdMS_TO_TICKS(20));

                /* Preprocess Frame */
                int64_t t_prep_start = esp_timer_get_time();
                uint8_t *resized_rgb = NULL;
                int decoded_w = 0, decoded_h = 0;
                preprocessing_timings_t prep_timings = {};

                const int input_exp = g_model->get_input()->get_exponent();
                esp_err_t prep_err = preprocessing_run(jpeg_copy, jpeg_len, input_exp, 0,
                                                       g_input_staging_buffer,
                                                       &resized_rgb,
                                                       &decoded_w, &decoded_h,
                                                       &prep_timings);

                if (prep_err != ESP_OK || !resized_rgb) {
                    ESP_LOGW(TAG, "Preprocessing failed!");
                    heap_caps_free(jpeg_copy);
                    if (resized_rgb) preprocessing_free_rgb(resized_rgb);
                    g_rej_data.reject_reason = "JPEG_DECODE_ERROR";
                    g_current_state = STATE_RETRY_IMAGE;
                    ui_render_screen_retry_image(&g_rej_data);
                    break;
                }

                /* Generate 112x112 Thumbnail from 224x224 RGB888 */
                ui_generate_thumbnail(resized_rgb, g_pred_data.thumbnail);
                g_pred_data.thumbnail_valid = true;

                ui_render_screen_processing("Validating Leaf Tissue Presence...", 65);

                /* Stage D Leaf-Presence Gate Validation */
                preprocessing_leaf_metrics_t leaf_metrics = {};
                preprocessing_detect_leaf(resized_rgb, PREPROCESS_INPUT_WIDTH, PREPROCESS_INPUT_HEIGHT, &leaf_metrics);

                /* Free 224x224 resized buffer immediately */
                preprocessing_free_rgb(resized_rgb);
                resized_rgb = NULL;

                int64_t t_prep_elapsed = esp_timer_get_time() - t_prep_start;
                g_pred_data.prep_time_ms = (uint32_t)(t_prep_elapsed / 1000);

                if (!leaf_metrics.leaf_detected) {
                    ESP_LOGW(TAG, "Leaf Gate Rejected: %s", leaf_metrics.reject_reason);
                    g_rej_data.reject_reason = leaf_metrics.reject_reason;
                    g_rej_data.chlorophyll_ratio = leaf_metrics.chlorophyll_ratio;
                    g_rej_data.foliage_ratio = leaf_metrics.foliage_ratio;
                    g_rej_data.spatial_gradient = leaf_metrics.spatial_gradient;
                    g_rej_data.mean_luma = leaf_metrics.mean_luma;

                    heap_caps_free(jpeg_copy);

                    if (leaf_metrics.mean_luma < 15.0f || leaf_metrics.mean_luma > 248.0f || leaf_metrics.spatial_gradient < 3.0f) {
                        g_current_state = STATE_RETRY_IMAGE;
                        ui_render_screen_retry_image(&g_rej_data);
                    } else {
                        g_current_state = STATE_NO_LEAF;
                        ui_render_screen_no_leaf(&g_rej_data);
                    }
                    break;
                }

                /* Leaf Passed Gate -> Run INT8 Model Inference */
                ui_render_screen_processing("Running INT8 ESP-DL Classifier...", 90);

                /* Restore staging buffer into model input tensor */
                dl::TensorBase *input_tensor = g_model->get_input();
                memcpy(input_tensor->get_element_ptr(), g_input_staging_buffer, g_input_staging_size);

                int64_t t_inf_start = esp_timer_get_time();
                g_model->run(dl::RUNTIME_MODE_SINGLE_CORE);
                int64_t t_inf_elapsed = esp_timer_get_time() - t_inf_start;
                g_pred_data.inference_time_ms = (uint32_t)(t_inf_elapsed / 1000);
                g_pred_data.total_time_ms = g_pred_data.capture_time_ms + g_pred_data.prep_time_ms + g_pred_data.inference_time_ms;

                /* Dequantize Output Logits */
                dl::TensorBase *output_tensor = g_model->get_output();
                const int8_t *out_ptr = (const int8_t *)output_tensor->get_element_ptr();
                const int out_exp = output_tensor->get_exponent();
                float scale = powf(2.0f, out_exp);

                int best_idx = 0;
                float best_val = -1e9f;
                float second_val = -1e9f;

                for (int i = 0; i < NUM_CLASSES; i++) {
                    g_pred_data.raw_logits[i] = out_ptr[i];
                    g_pred_data.dequantized_logits[i] = out_ptr[i] * scale;
                    if (g_pred_data.dequantized_logits[i] > best_val) {
                        second_val = best_val;
                        best_val = g_pred_data.dequantized_logits[i];
                        best_idx = i;
                    } else if (g_pred_data.dequantized_logits[i] > second_val) {
                        second_val = g_pred_data.dequantized_logits[i];
                    }
                }

                g_pred_data.predicted_class_idx = best_idx;
                g_pred_data.predicted_class_name = kClassNames[best_idx];
                g_pred_data.is_healthy = (best_idx == 3); /* Healthy_Leaf is class 3 */
                g_pred_data.top1_score = best_val;
                g_pred_data.top2_score = second_val;
                g_pred_data.logit_margin = best_val - second_val;

                /* Save rolling inspection image & log to SD card */
                save_inspection_record(g_rolling_index++, jpeg_copy, jpeg_len);
                heap_caps_free(jpeg_copy);
                jpeg_copy = NULL;

                /* Transition to Result Screen */
                if (g_pred_data.is_healthy) {
                    g_current_state = STATE_RESULT_HEALTHY;
                    ui_render_screen_result_healthy(&g_pred_data);
                } else {
                    g_current_state = STATE_RESULT_DISEASE;
                    ui_render_screen_result_disease(&g_pred_data);
                }
                break;
            }

            case STATE_RESULT_DISEASE:
            case STATE_RESULT_HEALTHY:
            case STATE_NO_LEAF:
            case STATE_RETRY_IMAGE:
                if (event == UI_EVENT_RETRY_CLICKED) {
                    ESP_LOGI(TAG, "Event: RETRY / SCAN AGAIN -> transition to STATE_CAPTURING");
                    g_current_state = STATE_CAPTURING;
                    ui_render_screen_capturing();
                    vTaskDelay(pdMS_TO_TICKS(50));
                } else if (event == UI_EVENT_HOME_CLICKED) {
                    ESP_LOGI(TAG, "Event: HOME -> transition to STATE_HOME");
                    g_current_state = STATE_HOME;
                    ui_render_screen_home();
                }
                break;

            case STATE_ERROR:
                if (event == UI_EVENT_RESTART_CLICKED) {
                    ESP_LOGW(TAG, "Event: RESTART -> restarting ESP32");
                    vTaskDelay(pdMS_TO_TICKS(200));
                    esp_restart();
                }
                break;

            default:
                break;
        }

        /* Non-blocking yield to keep watchdog fed and CPU cool */
        vTaskDelay(pdMS_TO_TICKS(20));
    }
}
