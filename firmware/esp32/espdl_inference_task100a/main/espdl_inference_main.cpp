#include "camera_driver.h"
#include "storage_manager.h"
#include "config_console.h"
#include "wifi_manager.h"
#include "gemini_client.h"
#include "nvs_flash.h"
#include "preprocessing.h"
#include "prediction_record.h"
#include "embedded_val_jpegs.h"
#include "dl_model_base.hpp"
#include "esp_camera.h"
#include "esp_heap_caps.h"
#include "esp_log.h"
#include "esp_rom_sys.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "mbedtls/sha256.h"

#include <cmath>
#include <cstdio>
#include <cstring>
#include <inttypes.h>
#include <map>
#include <string>
#include <sys/stat.h>
#include <vector>

static const char *TAG = "espdl_inference";

// Task 100A Isolated Experimental Model Path for Candidate Task99
static constexpr const char *kPreservedShiftFixedPath =
    "/sdcard/plant_ai/model/E01_shift_fixed.espdl";
static constexpr const char *kPreservedCandidateT1Path =
    "/sdcard/plant_ai/model/candidate_t1.espdl";
static constexpr const char *kOriginalE01SourcePath =
    "/sdcard/plant_ai/model/E01.espdl";
static constexpr const char *kOriginalE01ExpectedSha256 =
    "67d11c623764317510b07081400027acd852d732ab13d4328790fc288af170b5";
static constexpr long kOriginalE01ExpectedBytes = 1787920L;

static constexpr const char *kModelPath =
    "/sdcard/plant_ai/model/candidate_task99.espdl";
static constexpr const char *kExpectedModelSha256 =
    "9e1e1ac6199d9d5a30a4ae0a3b9bce88707f8b9ecfc99a21ad2f3366c9e0b2ff";
static constexpr long kExpectedModelBytes = 1637856L;

static constexpr const char *kTestDir = "/sdcard/plant_ai/test";
static constexpr const char *kImagesDir = "plant_ai/images";
static constexpr const char *kResultsDir = "plant_ai/results";

static constexpr int kStageBCaptureCount = 10;
static constexpr int kStageEDeterminismRuns = 3;
static constexpr int kMaxCaptureDecodeAttempts = 3;
static constexpr int kRollingStorageSlots = 20;
static constexpr uint32_t kLoopIntervalMs = 500;

// Immutable staging buffer in PSRAM used to restore model->get_input() before every inference
static int8_t *g_input_staging_buffer = NULL;
static size_t g_input_staging_size = 0;

static size_t g_min_free_internal = SIZE_MAX;
static size_t g_min_free_psram = SIZE_MAX;

static void update_memory_watermarks(size_t *out_internal, size_t *out_psram)
{
    const size_t free_internal = heap_caps_get_free_size(MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
    const size_t free_psram = heap_caps_get_free_size(MALLOC_CAP_SPIRAM);
    if (free_internal < g_min_free_internal) {
        g_min_free_internal = free_internal;
    }
    if (free_psram < g_min_free_psram) {
        g_min_free_psram = free_psram;
    }
    if (out_internal) *out_internal = free_internal;
    if (out_psram) *out_psram = free_psram;
}

static void log_memory(const char *stage)
{
    size_t free_internal = 0;
    size_t free_psram = 0;
    update_memory_watermarks(&free_internal, &free_psram);
    ESP_LOGI(TAG, "%s: free internal=%u B (min=%u B), free PSRAM=%u B (min=%u B)",
             stage,
             (unsigned)free_internal,
             (unsigned)g_min_free_internal,
             (unsigned)free_psram,
             (unsigned)g_min_free_psram);
}

static void log_tensors(const char *role, const std::map<std::string, dl::TensorBase *> &tensors)
{
    for (const auto &entry : tensors) {
        dl::TensorBase *tensor = entry.second;
        if (!tensor) continue;
        ESP_LOGI(TAG, "%s '%s': shape=%s dtype=%s exponent=%d bytes=%d",
                 role,
                 entry.first.c_str(),
                 dl::vector_to_string(tensor->get_shape()).c_str(),
                 tensor->get_dtype_string(),
                 tensor->get_exponent(),
                 tensor->get_bytes());
    }
}

static bool compute_file_sha256(const char *path, char hex_out[65], uint32_t *fnv_out)
{
    FILE *f = fopen(path, "rb");
    if (!f) {
        return false;
    }

    uint8_t *buf = (uint8_t *)heap_caps_malloc(16384, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
    if (!buf) {
        buf = (uint8_t *)malloc(4096);
    }
    const size_t buf_cap = buf ? 4096 : 0;
    if (!buf) {
        fclose(f);
        return false;
    }

    mbedtls_sha256_context ctx;
    mbedtls_sha256_init(&ctx);
    mbedtls_sha256_starts(&ctx, 0);

    uint32_t fnv = 2166136261u;
    size_t n = 0;
    while ((n = fread(buf, 1, buf_cap, f)) > 0) {
        mbedtls_sha256_update(&ctx, buf, n);
        for (size_t i = 0; i < n; i++) {
            fnv ^= buf[i];
            fnv *= 16777619u;
        }
    }
    fclose(f);
    free(buf);

    uint8_t digest[32];
    mbedtls_sha256_finish(&ctx, digest);
    mbedtls_sha256_free(&ctx);

    for (int i = 0; i < 32; i++) {
        snprintf(hex_out + i * 2, 3, "%02x", digest[i]);
    }
    hex_out[64] = '\0';
    if (fnv_out) {
        *fnv_out = fnv;
    }
    return true;
}

static bool copy_file_sdcard(const char *src_path, const char *dst_path)
{
    FILE *src = fopen(src_path, "rb");
    if (!src) return false;
    FILE *dst = fopen(dst_path, "wb");
    if (!dst) {
        fclose(src);
        return false;
    }
    uint8_t *buf = (uint8_t *)heap_caps_malloc(16384, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
    const size_t cap = buf ? 16384 : 0;
    bool ok = (buf != NULL);
    size_t n = 0;
    while (ok && (n = fread(buf, 1, cap, src)) > 0) {
        if (fwrite(buf, 1, n, dst) != n) {
            ok = false;
        }
    }
    if (buf) free(buf);
    fclose(dst);
    fclose(src);
    return ok;
}

static bool verify_model_file(void)
{
    struct stat st_pres = {};
    if (stat(kPreservedShiftFixedPath, &st_pres) == 0) {
        ESP_LOGI(TAG, "Preserved shift-fixed model intact: %s (%ld bytes)",
                 kPreservedShiftFixedPath, (long)st_pres.st_size);
    }

    struct stat st_t1 = {};
    if (stat(kPreservedCandidateT1Path, &st_t1) == 0) {
        ESP_LOGI(TAG, "Preserved Candidate T1 model intact: %s (%ld bytes)",
                 kPreservedCandidateT1Path, (long)st_t1.st_size);
    }

    struct stat st_src = {};
    if (stat(kOriginalE01SourcePath, &st_src) == 0) {
        char src_sha[65] = {};
        uint32_t src_fnv = 0;
        if (compute_file_sha256(kOriginalE01SourcePath, src_sha, &src_fnv)) {
            ESP_LOGI(TAG, "Preserved production E01 source intact: %s (%ld bytes) SHA-256=%s",
                     kOriginalE01SourcePath, (long)st_src.st_size, src_sha);
            if (strcmp(src_sha, kOriginalE01ExpectedSha256) != 0) {
                ESP_LOGW(TAG, "Production E01 hash differs from expected %s", kOriginalE01ExpectedSha256);
            }
        }
    } else {
        ESP_LOGI(TAG, "Production E01 source path not present: %s", kOriginalE01SourcePath);
    }

    struct stat st = {};
    if (stat(kModelPath, &st) != 0) {
        ESP_LOGE(TAG, "Candidate Task99 model file not found on SD card: %s", kModelPath);
        return false;
    }
    ESP_LOGI(TAG, "Candidate Task99 model file found: %s (%ld bytes)", kModelPath, (long)st.st_size);
    if ((long)st.st_size != kExpectedModelBytes) {
        ESP_LOGE(TAG, "Candidate Task99 size mismatch! Found %ld bytes, expected %ld bytes",
                 (long)st.st_size, kExpectedModelBytes);
        return false;
    }

    FILE *f = fopen(kModelPath, "rb");
    if (!f) {
        ESP_LOGE(TAG, "Cannot open %s", kModelPath);
        return false;
    }
    char magic[5] = {};
    const size_t r = fread(magic, 1, 4, f);
    fclose(f);
    if (r != 4 || strcmp(magic, "EDL2") != 0) {
        ESP_LOGE(TAG, "Invalid model magic '%s' (expected 'EDL2')", magic);
        return false;
    }

    char sha_hex[65] = {};
    uint32_t fnv_hash = 0;
    if (!compute_file_sha256(kModelPath, sha_hex, &fnv_hash)) {
        ESP_LOGE(TAG, "Failed to compute SHA-256 of %s", kModelPath);
        return false;
    }

    ESP_LOGI(TAG, "Candidate Task99 magic: '%s', FNV-1a: 0x%08x", magic, (unsigned)fnv_hash);
    ESP_LOGI(TAG, "Candidate Task99 SHA-256: %s", sha_hex);
    if (strcmp(sha_hex, kExpectedModelSha256) != 0) {
        ESP_LOGE(TAG, "Candidate Task99 SHA-256 mismatch! Expected: %s", kExpectedModelSha256);
        return false;
    }
    ESP_LOGI(TAG, "Candidate Task99 model successfully verified (%s)", kModelPath);
    return true;
}

static void ensure_directories(void)
{
    struct stat st = {};
    if (stat("/sdcard/plant_ai", &st) != 0) {
        mkdir("/sdcard/plant_ai", 0775);
    }
    if (stat(kTestDir, &st) != 0) {
        mkdir(kTestDir, 0775);
    }
    if (stat("/sdcard/plant_ai/images", &st) != 0) {
        mkdir("/sdcard/plant_ai/images", 0775);
    }
    if (stat("/sdcard/plant_ai/results", &st) != 0) {
        mkdir("/sdcard/plant_ai/results", 0775);
    }
}

static bool save_inspection_result(int inspection_id,
                                   const char *image_filename,
                                   const char *predicted_class,
                                   const int8_t *raw_outputs,
                                   const float *dequantized_outputs,
                                   int output_exponent,
                                   uint32_t capture_ms,
                                   uint32_t prep_ms,
                                   uint32_t inference_ms,
                                   const char *status,
                                   const PredictionSummary *prediction = NULL,
                                   const char *error_msg = NULL)
{
    char json_filename[64];
    snprintf(json_filename, sizeof(json_filename),
             "%s/inspection_%03d.json", kResultsDir, inspection_id);

    const long long timestamp_us = esp_timer_get_time();
    const InspectionRecord record = {
        inspection_id,
        image_filename,
        timestamp_us,
        predicted_class,
        status,
        raw_outputs,
        dequantized_outputs,
        output_exponent,
        prediction,
        error_msg,
        capture_ms,
        prep_ms,
        inference_ms,
    };

    char json_buffer[1536];
    size_t json_len = 0;
    const char *fail_stage = NULL;
    if (!build_inspection_json(json_buffer, sizeof(json_buffer), &json_len,
                               record, &fail_stage)) {
        ESP_LOGE(TAG, "JSON record not written (%s)", fail_stage ? fail_stage : "overflow");
        return false;
    }

    return storage_manager_save_file(json_filename,
                                     (const uint8_t *)json_buffer,
                                     json_len) == ESP_OK;
}

static bool capture_jpeg_copy_psram(uint8_t **jpeg_out,
                                    size_t *jpeg_len_out,
                                    int *width_out,
                                    int *height_out,
                                    int64_t *capture_us_out)
{
    *jpeg_out = NULL;
    *jpeg_len_out = 0;

    const int64_t t0 = esp_timer_get_time();
    camera_fb_t *fb = NULL;
    if (camera_driver_capture(&fb) != ESP_OK || !fb || !fb->buf || fb->len < 4) {
        if (fb) camera_driver_release_fb(fb);
        return false;
    }
    const int64_t elapsed_us = esp_timer_get_time() - t0;

    uint8_t *copy = (uint8_t *)heap_caps_malloc(fb->len, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
    if (!copy) {
        camera_driver_release_fb(fb);
        return false;
    }

    memcpy(copy, fb->buf, fb->len);
    *jpeg_out = copy;
    *jpeg_len_out = fb->len;
    if (width_out) *width_out = fb->width;
    if (height_out) *height_out = fb->height;
    if (capture_us_out) *capture_us_out = elapsed_us;

    camera_driver_release_fb(fb);
    return true;
}

static void compute_logit_margin(const float dequantized[5],
                                 int max_idx,
                                 float *top1_out,
                                 float *top2_out,
                                 float *margin_out)
{
    const float top1 = dequantized[max_idx];
    float top2 = -1e9f;
    for (int i = 0; i < 5; i++) {
        if (i != max_idx && dequantized[i] > top2) {
            top2 = dequantized[i];
        }
    }
    if (top1_out) *top1_out = top1;
    if (top2_out) *top2_out = top2;
    if (margin_out) *margin_out = top1 - top2;
}

// ============================================================================
// Stage B: Physical OV3660 Camera Validation
// ============================================================================
static bool run_stage_b_camera_validation(uint8_t **sample_jpeg_out, size_t *sample_jpeg_len_out)
{
    ESP_LOGI(TAG, "========================================");
    ESP_LOGI(TAG, "STAGE B: Physical OV3660 Camera Validation (%d captures)", kStageBCaptureCount);
    ESP_LOGI(TAG, "========================================");

    sensor_t *s = esp_camera_sensor_get();
    if (!s) {
        ESP_LOGE(TAG, "STAGE B FAIL: esp_camera_sensor_get() returned NULL");
        return false;
    }
    ESP_LOGI(TAG, "OV3660 Sensor Verified: PID=0x%04x VER=0x%02x MIDH=0x%02x MIDL=0x%02x",
             s->id.PID, s->id.VER, s->id.MIDH, s->id.MIDL);

    int valid_captures = 0;
    size_t min_bytes = SIZE_MAX;
    size_t max_bytes = 0;
    int64_t total_capture_us = 0;

    for (int i = 0; i < kStageBCaptureCount; i++) {
        uint8_t *jpeg = NULL;
        size_t jpeg_len = 0;
        int fb_w = 0, fb_h = 0;
        int64_t cap_us = 0;

        if (!capture_jpeg_copy_psram(&jpeg, &jpeg_len, &fb_w, &fb_h, &cap_us)) {
            ESP_LOGE(TAG, "Stage B capture %d/%d FAILED", i + 1, kStageBCaptureCount);
            continue;
        }

        const bool soi_ok = (jpeg[0] == 0xFF && jpeg[1] == 0xD8);
        const bool eoi_ok = (jpeg[jpeg_len - 2] == 0xFF && jpeg[jpeg_len - 1] == 0xD9);

        uint8_t *rgb = NULL;
        int dec_w = 0, dec_h = 0;
        const esp_err_t dec_err = preprocessing_decode_jpeg(jpeg, jpeg_len, &rgb, &dec_w, &dec_h);
        preprocessing_free_rgb(rgb);

        if (soi_ok && eoi_ok && dec_err == ESP_OK && dec_w == 800 && dec_h == 600) {
            valid_captures++;
            if (jpeg_len < min_bytes) min_bytes = jpeg_len;
            if (jpeg_len > max_bytes) max_bytes = jpeg_len;
            total_capture_us += cap_us;

            ESP_LOGI(TAG, "Stage B [%2d/%d]: PASS len=%u B dim=%dx%d SOI=0xFFD8 EOI=0xFFD9 capture=%.2f ms",
                     i + 1, kStageBCaptureCount, (unsigned)jpeg_len, dec_w, dec_h, cap_us / 1000.0);

            if (sample_jpeg_out && !*sample_jpeg_out) {
                *sample_jpeg_out = jpeg;
                *sample_jpeg_len_out = jpeg_len;
                jpeg = NULL;
            }
        } else {
            ESP_LOGE(TAG, "Stage B [%2d/%d]: FAIL len=%u soi=%d eoi=%d dec=%s (%dx%d)",
                     i + 1, kStageBCaptureCount, (unsigned)jpeg_len,
                     (int)soi_ok, (int)eoi_ok, esp_err_to_name(dec_err), dec_w, dec_h);
        }

        if (jpeg) {
            heap_caps_free(jpeg);
        }
    }

    log_memory("after Stage B");
    const bool passed = (valid_captures == kStageBCaptureCount);
    ESP_LOGI(TAG, "STAGE_B_CAMERA_VALIDATION: %s (%d/%d valid, size=%u..%u B, avg_cap=%.2f ms)",
             passed ? "PASS" : "FAIL",
             valid_captures, kStageBCaptureCount,
             (unsigned)(min_bytes == SIZE_MAX ? 0 : min_bytes),
             (unsigned)max_bytes,
             valid_captures > 0 ? (total_capture_us / 1000.0 / valid_captures) : 0.0);
    return passed;
}

// ============================================================================
// Stage C & Stage E: Live Camera Preprocessing & Determinism Validation
// ============================================================================
static bool run_stage_c_and_e_validation(dl::Model *model,
                                         const uint8_t *live_jpeg,
                                         size_t live_jpeg_len)
{
    ESP_LOGI(TAG, "========================================");
    ESP_LOGI(TAG, "STAGE C & E: Live Camera Preprocessing & Determinism Validation");
    ESP_LOGI(TAG, "========================================");

    dl::TensorBase *input = model->get_input();
    dl::TensorBase *output = model->get_output();
    if (!input || !output) {
        ESP_LOGE(TAG, "Model input/output tensor missing");
        return false;
    }

    const int input_exponent = input->get_exponent();
    const int32_t input_zero_point = 0;
    const int tensor_bytes = input->get_bytes();
    int8_t *tensor_data = static_cast<int8_t *>(input->get_element_ptr());

    uint8_t *resized_rgb = NULL;
    int decoded_w = 0, decoded_h = 0;
    preprocessing_timings_t timings = {};

    const esp_err_t prep_err = preprocessing_run(live_jpeg,
                                                 live_jpeg_len,
                                                 input_exponent,
                                                 input_zero_point,
                                                 g_input_staging_buffer,
                                                 &resized_rgb,
                                                 &decoded_w,
                                                 &decoded_h,
                                                 &timings);
    if (prep_err != ESP_OK || !resized_rgb) {
        ESP_LOGE(TAG, "STAGE_C_PREPROCESSING_VALIDATION: FAIL (%s)", esp_err_to_name(prep_err));
        preprocessing_free_rgb(resized_rgb);
        return false;
    }

    preprocessing_leaf_metrics_t live_leaf = {};
    preprocessing_detect_leaf(resized_rgb, PREPROCESS_INPUT_WIDTH, PREPROCESS_INPUT_HEIGHT, &live_leaf);
    preprocessing_free_rgb(resized_rgb);
    resized_rgb = NULL;

    preprocessing_tensor_stats_t stats = {};
    preprocessing_tensor_stats(g_input_staging_buffer, (size_t)tensor_bytes, &stats);
    const uint32_t expected_staging_hash =
        preprocessing_tensor_hash(g_input_staging_buffer, (size_t)tensor_bytes);

    ESP_LOGI(TAG, "Stage C: decoded=%dx%d -> resized=%dx%dx3, exp=%d, zp=%d, bytes=%d",
             decoded_w, decoded_h, PREPROCESS_INPUT_WIDTH, PREPROCESS_INPUT_HEIGHT,
             input_exponent, (int)input_zero_point, tensor_bytes);
    ESP_LOGI(TAG, "Stage C: INT8 stats min=%d max=%d mean=%.2f std=%.2f hash=0x%08x "
                  "(decode=%.2f ms, resize=%.2f ms, quant=%.2f ms, total=%.2f ms)",
             (int)stats.min_value, (int)stats.max_value, stats.mean, stats.stddev,
             (unsigned)expected_staging_hash,
             timings.decode_us / 1000.0, timings.resize_us / 1000.0,
             timings.quantize_us / 1000.0, timings.total_us / 1000.0);
    ESP_LOGI(TAG, "Stage C Live Frame Leaf Gate: leaf_detected=%s (reason=%s, chloro=%.1f%%, foliage=%.1f%%, grad=%.2f, luma=%.1f)",
             live_leaf.leaf_detected ? "TRUE" : "FALSE",
             live_leaf.reject_reason,
             live_leaf.chlorophyll_ratio * 100.0f,
             live_leaf.foliage_ratio * 100.0f,
             live_leaf.spatial_gradient,
             live_leaf.mean_luma);
    ESP_LOGI(TAG, "STAGE_C_PREPROCESSING_VALIDATION: PASS");

    int8_t ref_out[5] = {};
    bool deterministic = true;

    for (int run = 0; run < kStageEDeterminismRuns; run++) {
        memcpy(tensor_data, g_input_staging_buffer, g_input_staging_size);
        const uint32_t staging_hash = preprocessing_tensor_hash(g_input_staging_buffer, g_input_staging_size);
        const uint32_t tensor_hash = preprocessing_tensor_hash(tensor_data, g_input_staging_size);
        if (staging_hash != expected_staging_hash || tensor_hash != expected_staging_hash) {
            ESP_LOGE(TAG, "Stage E run %d: staging restore hash mismatch!", run + 1);
            return false;
        }

        const int64_t t0 = esp_timer_get_time();
        model->run(dl::RUNTIME_MODE_SINGLE_CORE);
        const int64_t inf_us = esp_timer_get_time() - t0;

        const int8_t *out_ptr = static_cast<const int8_t *>(output->get_element_ptr());
        if (run == 0) {
            memcpy(ref_out, out_ptr, 5);
        } else if (memcmp(ref_out, out_ptr, 5) != 0) {
            deterministic = false;
        }

        ESP_LOGI(TAG, "Stage E Determinism Run %d/%d: out=[%d, %d, %d, %d, %d] exp=%d time=%.2f ms restore_hash=0x%08x",
                 run + 1, kStageEDeterminismRuns,
                 (int)out_ptr[0], (int)out_ptr[1], (int)out_ptr[2], (int)out_ptr[3], (int)out_ptr[4],
                 output->get_exponent(), inf_us / 1000.0, (unsigned)tensor_hash);
    }

    ESP_LOGI(TAG, "STAGE_E_CAMERA_INFERENCE_VALIDATION: %s (deterministic=%s across %d runs)",
             deterministic ? "PASS" : "FAIL",
             deterministic ? "TRUE" : "FALSE",
             kStageEDeterminismRuns);
    return deterministic;
}

// ============================================================================
// Stage D & Stage J: On-Device No-Leaf Gate & All-5-Class Verification Suite
// ============================================================================
static void run_stage_d_and_j_verification_suite(dl::Model *model)
{
    ESP_LOGI(TAG, "========================================");
    ESP_LOGI(TAG, "STAGE D & J: On-Device No-Leaf Gate & 5-Class Disease Verification");
    ESP_LOGI(TAG, "========================================");

    dl::TensorBase *input = model->get_input();
    dl::TensorBase *output = model->get_output();
    const int input_exponent = input->get_exponent();
    const int32_t input_zero_point = 0;
    int8_t *tensor_data = static_cast<int8_t *>(input->get_element_ptr());

    // 1. Verify No-Leaf rejection on synthetic non-leaf RGB888 scenes (dark, white wall, wood/skin tone)
    uint8_t *test_rgb = (uint8_t *)heap_caps_malloc(PREPROCESS_INPUT_ELEMENTS, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
    if (test_rgb) {
        struct NonLeafCase {
            const char *name;
            uint8_t r, g, b;
            uint8_t noise_amp;
        };
        const NonLeafCase non_leaf_cases[3] = {
            {"dark_covered_lens", 5, 5, 5, 2},
            {"bright_neutral_wall", 220, 220, 220, 8},
            {"warm_wood_or_skin_surface", 175, 125, 85, 18},
        };
        int non_leaf_rejected = 0;
        for (int c = 0; c < 3; c++) {
            for (int y = 0; y < PREPROCESS_INPUT_HEIGHT; y++) {
                for (int x = 0; x < PREPROCESS_INPUT_WIDTH; x++) {
                    const int idx = (y * PREPROCESS_INPUT_WIDTH + x) * 3;
                    const int delta = ((x * 7 + y * 13) % (2 * non_leaf_cases[c].noise_amp + 1)) - non_leaf_cases[c].noise_amp;
                    const int r = std::min(255, std::max(0, (int)non_leaf_cases[c].r + delta));
                    const int g = std::min(255, std::max(0, (int)non_leaf_cases[c].g + delta));
                    const int b = std::min(255, std::max(0, (int)non_leaf_cases[c].b + delta));
                    test_rgb[idx + 0] = (uint8_t)r;
                    test_rgb[idx + 1] = (uint8_t)g;
                    test_rgb[idx + 2] = (uint8_t)b;
                }
            }
            preprocessing_leaf_metrics_t m = {};
            preprocessing_detect_leaf(test_rgb, PREPROCESS_INPUT_WIDTH, PREPROCESS_INPUT_HEIGHT, &m);
            if (!m.leaf_detected) {
                non_leaf_rejected++;
            }
            printf("\n------------------------------------\n");
            printf("[Stage D Non-Leaf Test: %s]\n", non_leaf_cases[c].name);
            printf("Result: %s (reason=%s, chloro=%.1f%%, foliage=%.1f%%, grad=%.2f, luma=%.1f)\n",
                   m.leaf_detected ? "LEAF DETECTED (UNEXPECTED)" : "NO LEAF DETECTED",
                   m.reject_reason,
                   m.chlorophyll_ratio * 100.0f,
                   m.foliage_ratio * 100.0f,
                   m.spatial_gradient,
                   m.mean_luma);
            printf("------------------------------------\n");
        }
        heap_caps_free(test_rgb);
        ESP_LOGI(TAG, "STAGE_D_NO_LEAF_REJECTION: %s (%d/3 non-leaf scenes rejected)",
                 non_leaf_rejected == 3 ? "PASS" : "FAIL", non_leaf_rejected);
    }

    // 2. Verify all 5 cotton leaf disease classes through the full on-device JPEG -> RGB -> Leaf Gate -> INT8 -> ESP-DL pipeline
    struct SdValSample {
        int class_idx;
        const char *class_name;
        const char *filename;
        const char *sd_rel_path;
        int8_t pc_ref_int8[5];
    };
    static const SdValSample kSdValSamples[5] = {
        {0, "Alternaria_Leaf",   "val_00031.jpg", "plant_ai/test/val_class_0_Alternaria_Leaf.jpg",   {14, -3, -6, -12, 6}},
        {1, "Bacterial_Blight",  "val_01307.jpg", "plant_ai/test/val_class_1_Bacterial_Blight.jpg",  {1, 14, -9, -7, -7}},
        {2, "Fusarium_Wilt",     "val_00897.jpg", "plant_ai/test/val_class_2_Fusarium_Wilt.jpg",     {0, 2, 7, -7, -4}},
        {3, "Healthy_Leaf",      "val_00794.jpg", "plant_ai/test/val_class_3_Healthy_Leaf.jpg",      {1, -5, -5, 15, -4}},
        {4, "Verticillium_Wilt", "val_00179.jpg", "plant_ai/test/val_class_4_Verticillium_Wilt.jpg", {1, -2, -10, -13, 20}},
    };

    int leaf_detected_count = 0;
    int correct_class_count = 0;

    for (int i = 0; i < 5; i++) {
        const SdValSample &sample = kSdValSamples[i];

        uint8_t *sample_data = NULL;
        size_t sample_len = 0;
        bool need_free_sample = false;
        if (storage_manager_read_file(sample.sd_rel_path, &sample_data, &sample_len) == ESP_OK && sample_data) {
            need_free_sample = true;
        } else {
            ESP_LOGW(TAG, "SD test file %s not found; using embedded flash validation JPEG (%s)",
                     sample.sd_rel_path, kEmbeddedValJpegs[i].filename);
            sample_data = (uint8_t *)kEmbeddedValJpegs[i].data;
            sample_len = kEmbeddedValJpegs[i].len;
            need_free_sample = false;
        }

        uint8_t *resized_rgb = NULL;
        int dec_w = 0, dec_h = 0;
        preprocessing_timings_t timings = {};

        const int64_t prep_t0 = esp_timer_get_time();
        const esp_err_t prep_err = preprocessing_run(sample_data,
                                                     sample_len,
                                                     input_exponent,
                                                     input_zero_point,
                                                     g_input_staging_buffer,
                                                     &resized_rgb,
                                                     &dec_w,
                                                     &dec_h,
                                                     &timings);
        const int64_t prep_us = esp_timer_get_time() - prep_t0;
        if (need_free_sample && sample_data) {
            free(sample_data);
        }

        if (prep_err != ESP_OK || !resized_rgb) {
            ESP_LOGE(TAG, "Class %d (%s) preprocessing failed: %s",
                     sample.class_idx, sample.class_name, esp_err_to_name(prep_err));
            preprocessing_free_rgb(resized_rgb);
            continue;
        }

        preprocessing_leaf_metrics_t leaf_m = {};
        preprocessing_detect_leaf(resized_rgb, PREPROCESS_INPUT_WIDTH, PREPROCESS_INPUT_HEIGHT, &leaf_m);
        preprocessing_free_rgb(resized_rgb);
        resized_rgb = NULL;

        if (leaf_m.leaf_detected) {
            leaf_detected_count++;
        }

        // Restore input tensor from immutable staging buffer before inference
        memcpy(tensor_data, g_input_staging_buffer, g_input_staging_size);
        const uint32_t staging_hash = preprocessing_tensor_hash(g_input_staging_buffer, g_input_staging_size);
        const uint32_t tensor_hash = preprocessing_tensor_hash(tensor_data, g_input_staging_size);
        if (staging_hash != tensor_hash) {
            ESP_LOGE(TAG, "Input staging restore failed on class %d", sample.class_idx);
            continue;
        }

        const int64_t inf_t0 = esp_timer_get_time();
        model->run(dl::RUNTIME_MODE_SINGLE_CORE);
        const int64_t inf_us = esp_timer_get_time() - inf_t0;

        const int8_t *out_data = static_cast<const int8_t *>(output->get_element_ptr());
        const int out_exp = output->get_exponent();
        float deq[5];
        for (int k = 0; k < 5; k++) {
            deq[k] = out_data[k] * powf(2.0f, out_exp);
        }

        const PredictionSummary pred = summarize_prediction(out_data);
        const char *pred_name = kClassNames[pred.max_idx];
        const char *pred_status = (pred.tie_count > 1) ? kStatusAmbiguous : kStatusValid;
        float top1_l = 0, top2_l = 0, margin_l = 0;
        compute_logit_margin(deq, pred.max_idx, &top1_l, &top2_l, &margin_l);

        const bool match = (pred.max_idx == sample.class_idx);
        if (match) {
            correct_class_count++;
        }

        printf("\n====================================\n");
        printf("ON-DEVICE 5-CLASS VERIFICATION [Sample %d/5: %s (%s)]\n",
               i + 1, sample.class_name, sample.filename);
        printf("Leaf Gate         : %s (chloro=%.1f%%, foliage=%.1f%%, grad=%.2f)\n",
               leaf_m.leaf_detected ? "LEAF DETECTED" : "NO LEAF DETECTED",
               leaf_m.chlorophyll_ratio * 100.0f,
               leaf_m.foliage_ratio * 100.0f,
               leaf_m.spatial_gradient);
        printf("Predicted Disease : %s (Expected: %s -> %s)\n",
               pred_name, sample.class_name, match ? "MATCH" : "MISMATCH");
        printf("Raw INT8 Output   : [%d, %d, %d, %d, %d] (exp=%d) | PC Ref: [%d, %d, %d, %d, %d]\n",
               (int)out_data[0], (int)out_data[1], (int)out_data[2], (int)out_data[3], (int)out_data[4],
               out_exp,
               (int)sample.pc_ref_int8[0], (int)sample.pc_ref_int8[1], (int)sample.pc_ref_int8[2],
               (int)sample.pc_ref_int8[3], (int)sample.pc_ref_int8[4]);
        printf("Dequantized Out   : [%.4f, %.4f, %.4f, %.4f, %.4f]\n",
               deq[0], deq[1], deq[2], deq[3], deq[4]);
        int pos_rail_cnt = 0, neg_rail_cnt = 0;
        for (int k = 0; k < 5; k++) {
            if (out_data[k] == 127) pos_rail_cnt++;
            if (out_data[k] == -128) neg_rail_cnt++;
        }
        printf("Saturation & Marg : status=%s | pos_rail_127=%d | neg_rail_-128=%d | top1=%.4f | top2=%.4f | margin=%.4f\n",
               pred_status, pos_rail_cnt, neg_rail_cnt, top1_l, top2_l, margin_l);
        printf("Timings           : Preprocess=%.2f ms | Inference=%.2f ms\n",
               prep_us / 1000.0, inf_us / 1000.0);
        printf("====================================\n");

        vTaskDelay(pdMS_TO_TICKS(20));
    }

    // Also run binary parity input parity_input_00.bin (val_00002.jpg, Class 0) if present on SD card
    uint8_t *parity_bin = NULL;
    size_t parity_len = 0;
    if (storage_manager_read_file("plant_ai/test/parity_input_00.bin", &parity_bin, &parity_len) == ESP_OK &&
        parity_bin && parity_len == g_input_staging_size) {
        memcpy(g_input_staging_buffer, parity_bin, g_input_staging_size);
        free(parity_bin);
        memcpy(tensor_data, g_input_staging_buffer, g_input_staging_size);
        const int64_t t0 = esp_timer_get_time();
        model->run(dl::RUNTIME_MODE_SINGLE_CORE);
        const int64_t p_us = esp_timer_get_time() - t0;
        const int8_t *p_out = static_cast<const int8_t *>(output->get_element_ptr());
        const PredictionSummary p_pred = summarize_prediction(p_out);
        ESP_LOGI(TAG, "Parity Input 00 (val_00002.jpg, Alternaria_Leaf): device_int8=[%d, %d, %d, %d, %d] "
                      "pred=%s (%d) time=%.2f ms",
                 (int)p_out[0], (int)p_out[1], (int)p_out[2], (int)p_out[3], (int)p_out[4],
                 kClassNames[p_pred.max_idx], p_pred.max_idx, p_us / 1000.0);
    } else if (parity_bin) {
        free(parity_bin);
    }

    ESP_LOGI(TAG, "STAGE_J_FIVE_CLASS_ON_DEVICE_VERIFICATION: leaf_gate=%d/5 class_match=%d/5",
             leaf_detected_count, correct_class_count);
}

// ============================================================================
// Main Entry Point: Hardware Init + Validation + Continuous Real-Time Loop
// ============================================================================
extern "C" void app_main(void)
{
    ESP_LOGI(TAG, "========================================");
    ESP_LOGI(TAG, "Cotton Leaf Disease Identification System (ESP32-S3 + OV3660 + ESP-DL)");
    ESP_LOGI(TAG, "========================================");
    log_memory("boot");

    // 1. Initialize NVS, optional async Wi-Fi, and non-blocking serial config console
    esp_err_t nvs_err = nvs_flash_init();
    if (nvs_err == ESP_ERR_NVS_NO_FREE_PAGES ||
        nvs_err == ESP_ERR_NVS_NEW_VERSION_FOUND) {
        ESP_LOGW(TAG, "NVS requires maintenance; continuing without erasing NVS");
    } else if (nvs_err == ESP_OK) {
        if (wifi_manager_init() != ESP_OK) {
            ESP_LOGW(TAG, "Wi-Fi manager unavailable; standalone local inference active");
        }
        if (config_console_start() != ESP_OK) {
            ESP_LOGW(TAG, "Serial configuration console unavailable");
        }
    }

    // 2. Verify PSRAM
    const size_t psram_free_boot = heap_caps_get_free_size(MALLOC_CAP_SPIRAM);
    const bool psram_ready = (psram_free_boot > 4 * 1024 * 1024);

    // 3. Initialize SD Card & Verify Production Model (E01_shift_fixed.espdl)
    const bool sd_ready = (storage_manager_init() == ESP_OK);
    if (!sd_ready) {
        printf("ERROR: SD CARD FAILED TO MOUNT\n");
        while (true) { vTaskDelay(pdMS_TO_TICKS(1000)); }
    }
    ensure_directories();

    if (!verify_model_file()) {
        printf("ERROR: EXPERIMENTAL MODEL VERIFICATION FAILED (%s)\n", kModelPath);
        while (true) { vTaskDelay(pdMS_TO_TICKS(1000)); }
    }

    // 4. Load Candidate Task99 ESP-DL Model
    log_memory("before model load");
    const int64_t load_start_us = esp_timer_get_time();
    dl::Model *model = new dl::Model(kModelPath, fbs::MODEL_LOCATION_IN_SDCARD);
    if (!model || !model->get_input() || !model->get_output()) {
        printf("ERROR: ESP-DL MODEL LOAD FAILED\n");
        while (true) { vTaskDelay(pdMS_TO_TICKS(1000)); }
    }
    const float model_load_ms = (esp_timer_get_time() - load_start_us) / 1000.0f;
    ESP_LOGI(TAG, "Loaded %s in %.2f ms", kModelPath, model_load_ms);
    log_tensors("input", model->get_inputs());
    log_tensors("output", model->get_outputs());

    dl::TensorBase *input = model->get_input();
    dl::TensorBase *output = model->get_output();
    const int input_exponent = input->get_exponent();
    const int32_t input_zero_point = 0;
    int8_t *tensor_data = static_cast<int8_t *>(input->get_element_ptr());

    g_input_staging_size = (size_t)input->get_bytes();
    g_input_staging_buffer = (int8_t *)heap_caps_malloc(
        g_input_staging_size, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
    if (!g_input_staging_buffer) {
        g_input_staging_buffer = (int8_t *)heap_caps_malloc(
            g_input_staging_size, MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
    }
    if (!g_input_staging_buffer || g_input_staging_size != PREPROCESS_INPUT_ELEMENTS) {
        printf("ERROR: STAGING BUFFER ALLOCATION FAILED\n");
        while (true) { vTaskDelay(pdMS_TO_TICKS(1000)); }
    }
    log_memory("after model + staging alloc");

    // 5. Initialize OV3660 Camera
    const bool camera_ready = (camera_driver_init() == ESP_OK);
    if (!camera_ready) {
        printf("ERROR: CAMERA INITIALIZATION FAILED\n");
        while (true) { vTaskDelay(pdMS_TO_TICKS(1000)); }
    }
    log_memory("after camera init");

    // Print required startup banner
    printf("\n====================================\n");
    printf("COTTON LEAF DETECTION SYSTEM\n");
    printf("Camera: %s\n", camera_ready ? "READY" : "FAILED");
    printf("PSRAM: %s\n", psram_ready ? "READY" : "FAILED");
    printf("SD CARD: %s\n", sd_ready ? "READY" : "FAILED");
    printf("ESP-DL MODEL: LOADED (%s)\n", kModelPath);
    printf("====================================\n\n");

    // 6. Execute Stage B (Physical Camera Validation) & Stage C/E (Live Preprocessing + Determinism)
    uint8_t *stage_b_sample_jpeg = NULL;
    size_t stage_b_sample_len = 0;
    run_stage_b_camera_validation(&stage_b_sample_jpeg, &stage_b_sample_len);
    if (stage_b_sample_jpeg && stage_b_sample_len > 0) {
        run_stage_c_and_e_validation(model, stage_b_sample_jpeg, stage_b_sample_len);
        heap_caps_free(stage_b_sample_jpeg);
        stage_b_sample_jpeg = NULL;
    }

    // 7. Execute Stage D & J On-Device No-Leaf & 5-Class Verification Suite
    run_stage_d_and_j_verification_suite(model);

    // 8. Stage F & G: Continuous Real-Time Camera Capture, Leaf Detection & Classification Loop
    ESP_LOGI(TAG, "Entering continuous real-time cotton leaf disease identification loop...");
    uint32_t frame_counter = 0;
    int rolling_slot = 0;

    while (true) {
        frame_counter++;

        uint8_t *jpeg_copy = NULL;
        size_t jpeg_len = 0;
        int fb_w = 0, fb_h = 0;
        int64_t capture_us = 0;

        bool captured_and_decoded = false;
        uint8_t *resized_rgb = NULL;
        int decoded_w = 0, decoded_h = 0;
        preprocessing_timings_t prep_timings = {};
        int64_t prep_us = 0;

        for (int attempt = 1; attempt <= kMaxCaptureDecodeAttempts; attempt++) {
            if (!capture_jpeg_copy_psram(&jpeg_copy, &jpeg_len, &fb_w, &fb_h, &capture_us)) {
                vTaskDelay(pdMS_TO_TICKS(50));
                continue;
            }

            const int64_t prep_t0 = esp_timer_get_time();
            const esp_err_t prep_err = preprocessing_run(jpeg_copy,
                                                         jpeg_len,
                                                         input_exponent,
                                                         input_zero_point,
                                                         g_input_staging_buffer,
                                                         &resized_rgb,
                                                         &decoded_w,
                                                         &decoded_h,
                                                         &prep_timings);
            prep_us = esp_timer_get_time() - prep_t0;

            if (prep_err == ESP_OK && resized_rgb) {
                captured_and_decoded = true;
                break;
            }

            preprocessing_free_rgb(resized_rgb);
            resized_rgb = NULL;
            heap_caps_free(jpeg_copy);
            jpeg_copy = NULL;
        }

        if (!captured_and_decoded) {
            printf("\n[Frame #%lu] Camera: CAPTURE/DECODE RETRY FAILED\n", (unsigned long)frame_counter);
            vTaskDelay(pdMS_TO_TICKS(kLoopIntervalMs));
            continue;
        }

        // Evaluate Stage D Leaf-Presence Gate on the 224x224 RGB888 image
        preprocessing_leaf_metrics_t leaf_metrics = {};
        preprocessing_detect_leaf(resized_rgb, PREPROCESS_INPUT_WIDTH, PREPROCESS_INPUT_HEIGHT, &leaf_metrics);
        preprocessing_free_rgb(resized_rgb);
        resized_rgb = NULL;

        size_t free_int = 0, free_psram = 0;
        update_memory_watermarks(&free_int, &free_psram);

        if (!leaf_metrics.leaf_detected) {
            heap_caps_free(jpeg_copy);
            jpeg_copy = NULL;

            printf("\n====================================\n");
            printf("COTTON LEAF DETECTION SYSTEM [Live Frame #%lu]\n", (unsigned long)frame_counter);
            printf("Camera: READY | PSRAM: READY | SD CARD: READY | ESP-DL MODEL: LOADED\n");
            printf("NO LEAF DETECTED\n");
            printf("Gate Metrics   : reason=%s | chloro=%.1f%% (ctr=%.1f%%) | foliage=%.1f%% (ctr=%.1f%%) | grad=%.2f | luma=%.1f\n",
                   leaf_metrics.reject_reason,
                   leaf_metrics.chlorophyll_ratio * 100.0f,
                   leaf_metrics.center_chlorophyll_ratio * 100.0f,
                   leaf_metrics.foliage_ratio * 100.0f,
                   leaf_metrics.center_foliage_ratio * 100.0f,
                   leaf_metrics.spatial_gradient,
                   leaf_metrics.mean_luma);
            printf("Timings        : Capture=%.1f ms | Preprocess=%.1f ms\n",
                   capture_us / 1000.0, prep_us / 1000.0);
            printf("Memory         : internal=%u B (min=%u B) | psram=%u B (min=%u B)\n",
                   (unsigned)free_int, (unsigned)g_min_free_internal,
                   (unsigned)free_psram, (unsigned)g_min_free_psram);
            printf("====================================\n");

            vTaskDelay(pdMS_TO_TICKS(kLoopIntervalMs));
            continue;
        }

        // Leaf IS detected -> Restore input tensor from immutable staging buffer and run ESP-DL inference
        memcpy(tensor_data, g_input_staging_buffer, g_input_staging_size);
        const uint32_t staging_hash = preprocessing_tensor_hash(g_input_staging_buffer, g_input_staging_size);
        const uint32_t tensor_hash = preprocessing_tensor_hash(tensor_data, g_input_staging_size);
        if (staging_hash != tensor_hash) {
            printf("ERROR: INPUT STAGING BUFFER RESTORE MISMATCH (0x%08x != 0x%08x)\n",
                   (unsigned)staging_hash, (unsigned)tensor_hash);
            heap_caps_free(jpeg_copy);
            vTaskDelay(pdMS_TO_TICKS(kLoopIntervalMs));
            continue;
        }

        const int64_t inf_start_us = esp_timer_get_time();
        model->run(dl::RUNTIME_MODE_SINGLE_CORE);
        const int64_t inference_us = esp_timer_get_time() - inf_start_us;

        const int8_t *output_data = static_cast<const int8_t *>(output->get_element_ptr());
        const int output_exponent = output->get_exponent();
        float dequantized[5];
        for (int i = 0; i < 5; i++) {
            dequantized[i] = output_data[i] * powf(2.0f, output_exponent);
        }

        const PredictionSummary prediction = summarize_prediction(output_data);
        const char *predicted_class = kClassNames[prediction.max_idx];
        const char *prediction_status = (prediction.tie_count > 1) ? kStatusAmbiguous : kStatusValid;
        float top1_logit = 0.0f, top2_logit = 0.0f, logit_margin = 0.0f;
        compute_logit_margin(dequantized, prediction.max_idx, &top1_logit, &top2_logit, &logit_margin);

        // Save rolling inspection image & JSON record on SD card
        const int slot_id = rolling_slot % kRollingStorageSlots;
        rolling_slot++;
        char image_filename[64];
        snprintf(image_filename, sizeof(image_filename), "%s/inspection_%03d.jpg", kImagesDir, slot_id);
        storage_manager_save_file(image_filename, jpeg_copy, jpeg_len);
        heap_caps_free(jpeg_copy);
        jpeg_copy = NULL;

        save_inspection_result(slot_id,
                               image_filename,
                               predicted_class,
                               output_data,
                               dequantized,
                               output_exponent,
                               (uint32_t)(capture_us / 1000),
                               (uint32_t)(prep_us / 1000),
                               (uint32_t)(inference_us / 1000),
                               prediction_status,
                               &prediction);

        update_memory_watermarks(&free_int, &free_psram);
        const wifi_manager_state_t wifi_st = wifi_manager_get_state();

        printf("\n====================================\n");
        printf("COTTON LEAF DETECTION SYSTEM [Live Frame #%lu]\n", (unsigned long)frame_counter);
        printf("Camera: READY | PSRAM: READY | SD CARD: READY | ESP-DL MODEL: LOADED\n");
        printf("LEAF DETECTED (chloro=%.1f%%, foliage=%.1f%%, grad=%.2f, luma=%.1f)\n",
               leaf_metrics.chlorophyll_ratio * 100.0f,
               leaf_metrics.foliage_ratio * 100.0f,
               leaf_metrics.spatial_gradient,
               leaf_metrics.mean_luma);
        printf("Predicted Disease : %s\n", predicted_class);
        printf("Prediction Status : %s (raw_int8=%d, dequant_logit=%.4f, top1_top2_margin=%.4f)\n",
               prediction_status, (int)prediction.max_val, top1_logit, logit_margin);
        printf("Class Outputs     : [0] Alternaria=%d (%.2f) | [1] Bacterial=%d (%.2f) | [2] Fusarium=%d (%.2f) | [3] Healthy=%d (%.2f) | [4] Verticillium=%d (%.2f)\n",
               (int)output_data[0], dequantized[0],
               (int)output_data[1], dequantized[1],
               (int)output_data[2], dequantized[2],
               (int)output_data[3], dequantized[3],
               (int)output_data[4], dequantized[4]);
        printf("Inference Time    : %.2f ms (Capture: %.2f ms, Preprocess: %.2f ms)\n",
               inference_us / 1000.0, capture_us / 1000.0, prep_us / 1000.0);
        printf("Connectivity      : Wi-Fi=%s | Mode=Standalone Local Primary\n",
               wifi_manager_state_name(wifi_st));
        printf("Memory            : internal=%u B (min=%u B) | psram=%u B (min=%u B)\n",
               (unsigned)free_int, (unsigned)g_min_free_internal,
               (unsigned)free_psram, (unsigned)g_min_free_psram);
        printf("====================================\n");

        vTaskDelay(pdMS_TO_TICKS(kLoopIntervalMs));
    }
}
