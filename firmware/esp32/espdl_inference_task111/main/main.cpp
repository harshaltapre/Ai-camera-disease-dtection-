/**
 * @file main.cpp
 * @brief Task 105 PlantCare AI — Multi-Crop Multilingual Material Design 3 UI
 *
 * Cooperative single-core finite state machine preserving the verified Task103B
 * OV3660 camera, Pillow-compatible preprocessing, Stage D leaf gate, and
 * Candidate Task99 INT8 ESP-DL inference pipeline.
 */

#include "app_state.h"
#include "crop_registry.h"
#include "treatment_kb.h"
#include "i18n.h"
#include "precision_scan.h"
#include "history_stats.h"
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
#include <dirent.h>
#include <unistd.h>
#include <ctime>

static const char *TAG = "plantcare_t111";

#define PLANTCARE_TASK111_FIRMWARE_ID "PLANTCARE_TASK111_UNIFIED"
#define RUN_DISPLAY_ONLY_DIAGNOSTIC 0

#if RUN_DISPLAY_ONLY_DIAGNOSTIC
static void run_display_only_diagnostic(void)
{
    ESP_LOGI(TAG, "=========================================================");
    ESP_LOGI(TAG, "  FIRMWARE: %s", PLANTCARE_TASK111_FIRMWARE_ID);
    ESP_LOGI(TAG, "  STAGE 1: ISOLATED DISPLAY-ONLY DIAGNOSTIC SUITE");
    ESP_LOGI(TAG, "=========================================================");

    /* Record initial memory */
    ESP_LOGI(TAG, "Initial Memory: Free Internal Heap = %u bytes, Free PSRAM = %u bytes",
             (unsigned)heap_caps_get_free_size(MALLOC_CAP_INTERNAL),
             (unsigned)heap_caps_get_free_size(MALLOC_CAP_SPIRAM));

    /* Initialize SPI bus and ST7789 display panel */
    esp_err_t err = display_spi_bus_init();
    ESP_LOGI(TAG, "SPI Bus Init: %s (code 0x%X)", esp_err_to_name(err), err);

    err = display_panel_init();
    ESP_LOGI(TAG, "ST7789 Panel Init: %s (code 0x%X)", esp_err_to_name(err), err);

    err = display_backlight_init(true);
    display_backlight_set_brightness(100);
    ESP_LOGI(TAG, "Backlight Init: %s (100%% brightness)", esp_err_to_name(err));

    /* Test 1: Solid RED Screen */
    ESP_LOGI(TAG, "--- TEST 1: Solid RED Screen (0xF800) ---");
    err = display_clear(COLOR_RED);
    ESP_LOGI(TAG, "TEST 1 Result: %s, Free Heap: %u, Free PSRAM: %u",
             esp_err_to_name(err),
             (unsigned)heap_caps_get_free_size(MALLOC_CAP_INTERNAL),
             (unsigned)heap_caps_get_free_size(MALLOC_CAP_SPIRAM));
    vTaskDelay(pdMS_TO_TICKS(2500));

    /* Test 2: Solid GREEN Screen */
    ESP_LOGI(TAG, "--- TEST 2: Solid GREEN Screen (0x07E0) ---");
    err = display_clear(COLOR_GREEN);
    ESP_LOGI(TAG, "TEST 2 Result: %s, Free Heap: %u, Free PSRAM: %u",
             esp_err_to_name(err),
             (unsigned)heap_caps_get_free_size(MALLOC_CAP_INTERNAL),
             (unsigned)heap_caps_get_free_size(MALLOC_CAP_SPIRAM));
    vTaskDelay(pdMS_TO_TICKS(2500));

    /* Test 3: Solid BLUE Screen */
    ESP_LOGI(TAG, "--- TEST 3: Solid BLUE Screen (0x001F) ---");
    err = display_clear(COLOR_BLUE);
    ESP_LOGI(TAG, "TEST 3 Result: %s, Free Heap: %u, Free PSRAM: %u",
             esp_err_to_name(err),
             (unsigned)heap_caps_get_free_size(MALLOC_CAP_INTERNAL),
             (unsigned)heap_caps_get_free_size(MALLOC_CAP_SPIRAM));
    vTaskDelay(pdMS_TO_TICKS(2500));

    /* Test 4: Solid BLACK Screen */
    ESP_LOGI(TAG, "--- TEST 4: Solid BLACK Screen (0x0000) ---");
    err = display_clear(COLOR_BLACK);
    ESP_LOGI(TAG, "TEST 4 Result: %s, Free Heap: %u, Free PSRAM: %u",
             esp_err_to_name(err),
             (unsigned)heap_caps_get_free_size(MALLOC_CAP_INTERNAL),
             (unsigned)heap_caps_get_free_size(MALLOC_CAP_SPIRAM));
    vTaskDelay(pdMS_TO_TICKS(2500));

    /* Test 5: Solid WHITE Screen */
    ESP_LOGI(TAG, "--- TEST 5: Solid WHITE Screen (0xFFFF) ---");
    err = display_clear(COLOR_WHITE);
    ESP_LOGI(TAG, "TEST 5 Result: %s, Free Heap: %u, Free PSRAM: %u",
             esp_err_to_name(err),
             (unsigned)heap_caps_get_free_size(MALLOC_CAP_INTERNAL),
             (unsigned)heap_caps_get_free_size(MALLOC_CAP_SPIRAM));
    vTaskDelay(pdMS_TO_TICKS(2500));

    /* Test 6: Color Bars (8 vertical bars across 320x240) */
    ESP_LOGI(TAG, "--- TEST 6: SMPTE Color Bars (8 Vertical Stripes) ---");
    const uint16_t bar_colors[8] = {
        COLOR_WHITE,    // White
        COLOR_YELLOW,   // Yellow
        COLOR_CYAN,     // Cyan
        COLOR_GREEN,    // Green
        COLOR_MAGENTA,  // Magenta
        COLOR_RED,      // Red
        COLOR_BLUE,     // Blue
        COLOR_BLACK     // Black
    };
    display_begin_frame();
    for (int i = 0; i < 8; i++) {
        int x_start = i * 40;
        int x_end = (i == 7) ? 319 : (x_start + 39);
        display_fill_rect(x_start, 0, x_end, 239, bar_colors[i]);
    }
    err = display_end_frame();
    ESP_LOGI(TAG, "TEST 6 Result: %s (Frame Flushed), Free Heap: %u, Free PSRAM: %u",
             esp_err_to_name(err),
             (unsigned)heap_caps_get_free_size(MALLOC_CAP_INTERNAL),
             (unsigned)heap_caps_get_free_size(MALLOC_CAP_SPIRAM));
    vTaskDelay(pdMS_TO_TICKS(4000));

    /* Test 7: Test Grid with Coordinates and Text */
    ESP_LOGI(TAG, "--- TEST 7: Test Grid & Alignment Markers ---");
    display_begin_frame();
    display_clear(COLOR_BLACK);
    // Draw grid lines every 20 pixels
    for (int x = 0; x < 320; x += 20) {
        display_fill_rect(x, 0, x, 239, COLOR_DARKGREY);
    }
    for (int y = 0; y < 240; y += 20) {
        display_fill_rect(0, y, 319, y, COLOR_DARKGREY);
    }
    // Outer border
    display_fill_rect(0, 0, 319, 1, COLOR_WHITE);
    display_fill_rect(0, 238, 319, 239, COLOR_WHITE);
    display_fill_rect(0, 0, 1, 239, COLOR_WHITE);
    display_fill_rect(318, 0, 319, 239, COLOR_WHITE);

    // Text labels
    ui_draw_string(6, 6, "(0,0)", COLOR_GREEN, COLOR_BLACK, 1);
    ui_draw_string(250, 6, "(319,0)", COLOR_GREEN, COLOR_BLACK, 1);
    ui_draw_string(6, 224, "(0,239)", COLOR_GREEN, COLOR_BLACK, 1);
    ui_draw_string(234, 224, "(319,239)", COLOR_GREEN, COLOR_BLACK, 1);

    ui_draw_string(40, 70, "PLANTCARE TASK111", COLOR_WHITE, COLOR_BLACK, 2);
    ui_draw_string(40, 95, "DISPLAY DIAGNOSTIC", COLOR_CYAN, COLOR_BLACK, 2);
    ui_draw_string(48, 130, "ST7789 320x240 RGB565", COLOR_YELLOW, COLOR_BLACK, 1);
    ui_draw_string(48, 145, "SPI: 20MHz | DMA: OK", COLOR_GREENYELLOW, COLOR_BLACK, 1);
    ui_draw_string(48, 160, "PSRAM Backbuffer: OK", COLOR_ORANGE, COLOR_BLACK, 1);

    err = display_end_frame();
    ESP_LOGI(TAG, "TEST 7 Result: %s (Grid & Text Drawn), Free Heap: %u, Free PSRAM: %u",
             esp_err_to_name(err),
             (unsigned)heap_caps_get_free_size(MALLOC_CAP_INTERNAL),
             (unsigned)heap_caps_get_free_size(MALLOC_CAP_SPIRAM));
    vTaskDelay(pdMS_TO_TICKS(5000));

    /* Test 8: Continuous Refresh Test with Live Frame Counter & Heartbeat */
    ESP_LOGI(TAG, "--- TEST 8: Continuous Display Refresh & Heartbeat Test ---");
    uint32_t frame_count = 0;
    uint32_t start_time = (uint32_t)(esp_timer_get_time() / 1000000ULL);

    while (1) {
        display_begin_frame();
        // Background card
        ui_draw_rect(20, 185, 300, 215, COLOR_FIGMA_FOREST);

        uint32_t elapsed = (uint32_t)(esp_timer_get_time() / 1000000ULL) - start_time;
        char stats_buf[48];
        snprintf(stats_buf, sizeof(stats_buf), "Up: %02um:%02us | Frm: %u | FPS: %.1f",
                 (unsigned)(elapsed / 60), (unsigned)(elapsed % 60),
                 (unsigned)frame_count,
                 elapsed > 0 ? (float)frame_count / elapsed : 0.0f);
        ui_draw_string(26, 195, stats_buf, COLOR_WHITE, COLOR_FIGMA_FOREST, 1);

        // Blinking heartbeat indicator
        uint16_t hb_color = (frame_count % 2 == 0) ? COLOR_GREEN : COLOR_RED;
        display_fill_rect(280, 192, 292, 204, hb_color);

        err = display_end_frame();
        frame_count++;

        if (frame_count % 50 == 0 || frame_count == 1) {
            ESP_LOGI(TAG, "[TEST 8 REFRESH] Frame=%u, Elapsed=%us, Result=%s, FreeHeap=%u, FreePSRAM=%u",
                     (unsigned)frame_count, (unsigned)elapsed, esp_err_to_name(err),
                     (unsigned)heap_caps_get_free_size(MALLOC_CAP_INTERNAL),
                     (unsigned)heap_caps_get_free_size(MALLOC_CAP_SPIRAM));
        }

        vTaskDelay(pdMS_TO_TICKS(100)); // ~10 FPS refresh
    }
}
#endif

/* Two-Stage Cotton AI Models on MicroSD */
static const char *kGateModelPath = "/sdcard/plant_ai/model/gate_binary_robust_espdl_int8.espdl";
static const char *kExpectedGateSha256 = "5aa6b57149059da7c60f48f477623c44cf1c296c46bf36b86777b34bc1e8bd38";
static const long kExpectedGateBytes = 2332304L;
static const float kCottonGateThreshold = 0.430f;

/* Authoritative Candidate Task 99 Cotton INT8 Model */
static const char *kModelPath = "/sdcard/plant_ai/model/candidate_task99.espdl";
static const char *kExpectedModelSha256 = "9e1e1ac6199d9d5a30a4ae0a3b9bce88707f8b9ecfc99a21ad2f3366c9e0b2ff";
static const long kExpectedModelBytes = 1637856L;

static const char *kBaseDir         = "/sdcard/plant_ai";
static const char *kRecordsDir      = "/sdcard/plant_ai/records";
static const char *kRecordImagesDir = "/sdcard/plant_ai/records/images";
static const char *kImagesDir       = "/sdcard/plant_ai/images";
static const char *kLogsDir         = "/sdcard/plant_ai/logs";

static const char *kCottonClasses[5] = {
    "Alternaria Leaf",
    "Bacterial Blight",
    "Fusarium Wilt",
    "Healthy Leaf",
    "Verticillium Wilt"
};

/* Persistent Model Input Staging Buffer */
static int8_t *g_input_staging_buffer = NULL;
static size_t g_input_staging_size = 0;

/* Cooperative Application State */
static app_state_t g_state = STATE_BOOT;
static dl::Model *g_gate_model = NULL;
static dl::Model *g_model = NULL;
static crop_id_t g_selected_crop = CROP_COTTON;
static scan_mode_t g_scan_mode = SCAN_MODE_STANDARD;
static result_tab_t g_result_tab = RESULT_TAB_DIAGNOSIS;

static boot_diagnostics_t g_boot_diag = {};
static prediction_data_t g_pred_data = {};
static rejection_data_t g_rej_data = {};
static error_data_t g_error_data = {};
static history_view_t g_history_view = {};
static stats_summary_t g_stats = {};
static batch_session_t g_batch = {};
static lighting_state_t g_light = {};
static settings_info_t g_settings = {};
static treatment_entry_t g_active_treat = {};
static precision_session_t g_prec = {};

static crop_id_t g_tg_crop = CROP_COTTON;
static int g_tg_disease_idx = 0;

static float compute_softmax_confidence(const float *logits, int num_classes, int best_idx)
{
    if (!logits || num_classes <= 0 || best_idx < 0 || best_idx >= num_classes) return 0.0f;
    float max_val = logits[0];
    for (int i = 1; i < num_classes; i++) {
        if (logits[i] > max_val) max_val = logits[i];
    }
    float sum_exp = 0.0f;
    for (int i = 0; i < num_classes; i++) {
        sum_exp += expf(logits[i] - max_val);
    }
    if (sum_exp <= 0.0f) return 0.0f;
    return (expf(logits[best_idx] - max_val) / sum_exp) * 100.0f;
}

static void log_memory_watermark(const char *stage)
{
    size_t int_free = esp_get_free_internal_heap_size();
    size_t int_min  = heap_caps_get_minimum_free_size(MALLOC_CAP_INTERNAL);
    size_t int_blk  = heap_caps_get_largest_free_block(MALLOC_CAP_INTERNAL);
    size_t ps_free  = heap_caps_get_free_size(MALLOC_CAP_SPIRAM);
    size_t ps_min   = heap_caps_get_minimum_free_size(MALLOC_CAP_SPIRAM);
    UBaseType_t stk = uxTaskGetStackHighWaterMark(NULL);
    ESP_LOGI(TAG, "[MEM %s] int_free=%u min=%u blk=%u | ps_free=%u min=%u | stack_hwm=%u",
             stage ? stage : "?",
             (unsigned)int_free, (unsigned)int_min, (unsigned)int_blk,
             (unsigned)ps_free, (unsigned)ps_min, (unsigned)stk);
}

static bool verify_model_integrity(const char *path, long expected_bytes, const char *expected_sha256, char *out_hash_str)
{
    FILE *f = fopen(path, "rb");
    if (!f) {
        ESP_LOGE(TAG, "Cannot open model file: %s", path);
        return false;
    }

    struct stat st;
    if (fstat(fileno(f), &st) != 0 || st.st_size != expected_bytes) {
        ESP_LOGE(TAG, "Model size mismatch: %ld (expected %ld)", (long)st.st_size, expected_bytes);
        fclose(f);
        return false;
    }

    uint8_t magic[4];
    if (fread(magic, 1, 4, f) != 4 || memcmp(magic, "EDL2", 4) != 0) {
        ESP_LOGE(TAG, "Invalid model magic header");
        fclose(f);
        return false;
    }
    fseek(f, 0, SEEK_SET);

    mbedtls_sha256_context ctx;
    mbedtls_sha256_init(&ctx);
    mbedtls_sha256_starts(&ctx, 0);

    uint8_t buf[1024];
    size_t r;
    uint32_t chunks = 0;
    while ((r = fread(buf, 1, sizeof(buf), f)) > 0) {
        mbedtls_sha256_update(&ctx, buf, r);
        if ((++chunks % 64) == 0) {
            vTaskDelay(pdMS_TO_TICKS(1));
        }
    }
    fclose(f);

    uint8_t digest[32];
    mbedtls_sha256_finish(&ctx, digest);
    mbedtls_sha256_free(&ctx);

    for (int i = 0; i < 32; i++) {
        sprintf(out_hash_str + (i * 2), "%02x", digest[i]);
    }
    out_hash_str[64] = '\0';

    bool match = (strcasecmp(out_hash_str, expected_sha256) == 0);
    if (!match) {
        ESP_LOGE(TAG, "SHA-256 mismatch for %s: %s (expected %s)", path, out_hash_str, expected_sha256);
    } else {
        ESP_LOGI(TAG, "Model verified: %s (SHA-256: %s)", path, out_hash_str);
    }
    return match;
}

static uint8_t *s_captured_jpeg = NULL;
static size_t s_captured_jpeg_len = 0;

static void free_captured_jpeg(void)
{
    if (s_captured_jpeg) {
        heap_caps_free(s_captured_jpeg);
        s_captured_jpeg = NULL;
        s_captured_jpeg_len = 0;
    }
}

static void ensure_storage_directories(void)
{
    mkdir(kBaseDir, 0777);
    mkdir(kRecordsDir, 0777);
    mkdir(kRecordImagesDir, 0777);
    mkdir(kImagesDir, 0777);
    mkdir(kLogsDir, 0777);
}

static uint32_t get_next_record_id(void)
{
    uint32_t max_id = 0;
    DIR *dir = opendir(kRecordsDir);
    if (dir) {
        struct dirent *ent;
        while ((ent = readdir(dir)) != NULL) {
            if (strncmp(ent->d_name, "rec_", 4) == 0 && strstr(ent->d_name, ".json")) {
                uint32_t id = (uint32_t)strtoul(ent->d_name + 4, NULL, 10);
                if (id > max_id) max_id = id;
            }
        }
        closedir(dir);
    }

    DIR *dir_leg = opendir(kLogsDir);
    if (dir_leg) {
        struct dirent *ent;
        while ((ent = readdir(dir_leg)) != NULL) {
            if (strncmp(ent->d_name, "insp_", 5) == 0 && strstr(ent->d_name, ".json")) {
                uint32_t id = (uint32_t)strtoul(ent->d_name + 5, NULL, 10);
                if (id > max_id) max_id = id;
            }
        }
        closedir(dir_leg);
    }

    return max_id + 1;
}

#include "wifi_manager.h"
#include "mini_keyboard.h"

static keyboard_state_t g_wifi_kb;
static char s_selected_ssid[WIFI_SSID_MAX_LEN + 1] = {0};

static void update_settings_info(void)
{
    g_settings.language = i18n_get_lang();
    g_settings.backlight_pct = display_backlight_get_brightness();
    g_settings.touch_calibrated = true;
    g_settings.sd_mounted = storage_manager_is_mounted();
    g_settings.sd_total_mb = (uint32_t)(storage_manager_get_total_space() / (1024ULL * 1024ULL));
    g_settings.sd_free_mb = (uint32_t)(storage_manager_get_free_space() / (1024ULL * 1024ULL));
    g_settings.total_logs = g_stats.total_inspections;
    g_settings.total_images = g_stats.total_inspections;
    g_settings.camera_ok = g_boot_diag.camera_ok;
    g_settings.model_ok = g_boot_diag.model_ok;
    g_settings.firmware_version = "PlantCare-t111-v1";
    g_settings.model_version = "task99-w8a8-int8";
    g_settings.int_free = esp_get_free_internal_heap_size();
    g_settings.int_min = heap_caps_get_minimum_free_size(MALLOC_CAP_INTERNAL);
    g_settings.int_largest_blk = heap_caps_get_largest_free_block(MALLOC_CAP_INTERNAL);
    g_settings.ps_free = heap_caps_get_free_size(MALLOC_CAP_SPIRAM);
    g_settings.ps_min = heap_caps_get_minimum_free_size(MALLOC_CAP_SPIRAM);
    g_settings.reset_reason = (int)esp_reset_reason();
    g_settings.uptime_sec = (uint32_t)(esp_timer_get_time() / 1000000ULL);
}

static bool load_history_detail_thumbnail(const history_entry_t *entry)
{
    g_pred_data.thumbnail_valid = false;
    if (!entry) return false;

    char img_path[128];
    if (entry->image_path[0] != '\0') {
        strncpy(img_path, entry->image_path, sizeof(img_path) - 1);
        img_path[sizeof(img_path) - 1] = '\0';
    } else {
        snprintf(img_path, sizeof(img_path), "%s/insp_%03u.jpg", kImagesDir, (unsigned)entry->slot_id);
    }

    uint8_t *jpg_buf = NULL;
    size_t jpg_sz = 0;
    if (storage_manager_read_file(img_path, &jpg_buf, &jpg_sz) != ESP_OK || !jpg_buf) {
        return false;
    }

    uint8_t *rgb_full = NULL;
    int w = 0, h = 0;
    esp_err_t dec_err = preprocessing_decode_jpeg(jpg_buf, jpg_sz, &rgb_full, &w, &h);
    free(jpg_buf);
    if (dec_err != ESP_OK || !rgb_full) {
        if (rgb_full) preprocessing_free_rgb(rgb_full);
        return false;
    }

    uint8_t *rgb_224 = (uint8_t *)heap_caps_malloc(224 * 224 * 3, MALLOC_CAP_SPIRAM);
    if (!rgb_224) {
        preprocessing_free_rgb(rgb_full);
        return false;
    }

    if (preprocessing_resize_rgb(rgb_full, w, h, rgb_224, 224, 224) == ESP_OK) {
        ui_generate_thumbnail(rgb_224, g_pred_data.thumbnail);
        g_pred_data.thumbnail_valid = true;
    }

    heap_caps_free(rgb_224);
    preprocessing_free_rgb(rgb_full);
    return g_pred_data.thumbnail_valid;
}

static bool save_diagnosis_record_atomic(prediction_data_t *pred, const uint8_t *jpeg_buf, size_t jpeg_len)
{
    if (!pred) return false;

    if (!storage_manager_is_mounted()) {
        snprintf(pred->save_feedback, sizeof(pred->save_feedback), "SD Card Missing");
        pred->sd_saved = false;
        pred->is_saving = false;
        return false;
    }

    if (!jpeg_buf || jpeg_len == 0) {
        snprintf(pred->save_feedback, sizeof(pred->save_feedback), "No Image Buffer");
        pred->sd_saved = false;
        pred->is_saving = false;
        return false;
    }

    uint64_t free_bytes = storage_manager_get_free_space();
    if (free_bytes < 1024ULL * 1024ULL) {
        snprintf(pred->save_feedback, sizeof(pred->save_feedback), "Storage Full");
        pred->sd_saved = false;
        pred->is_saving = false;
        return false;
    }

    ensure_storage_directories();

    uint32_t rec_id = get_next_record_id();
    char img_path[128];
    char json_path[128];
    char img_filename[32];
    char scan_id[24];

    snprintf(scan_id, sizeof(scan_id), "REC_%06lu", (unsigned long)rec_id);
    snprintf(img_filename, sizeof(img_filename), "img_%06lu.jpg", (unsigned long)rec_id);
    snprintf(img_path, sizeof(img_path), "%s/%s", kRecordImagesDir, img_filename);
    snprintf(json_path, sizeof(json_path), "%s/rec_%06lu.json", kRecordsDir, (unsigned long)rec_id);

    /* Phase 1: Save JPEG leaf image */
    esp_err_t err_img = storage_manager_save_file(img_path, jpeg_buf, jpeg_len);
    if (err_img != ESP_OK) {
        ESP_LOGE(TAG, "Failed to save image to %s (err=0x%x)", img_path, err_img);
        snprintf(pred->save_feedback, sizeof(pred->save_feedback), "JPEG Write Error");
        pred->sd_saved = false;
        pred->is_saving = false;
        return false;
    }

    /* Verify JPEG file size on SD */
    struct stat img_st;
    if (stat(img_path, &img_st) != 0 || img_st.st_size <= 0) {
        ESP_LOGE(TAG, "JPEG validation failed on %s", img_path);
        unlink(img_path);
        snprintf(pred->save_feedback, sizeof(pred->save_feedback), "JPEG Verify Fail");
        pred->sd_saved = false;
        pred->is_saving = false;
        return false;
    }

    /* Phase 2: Format & save JSON diagnosis record */
    time_t now = time(NULL);
    char time_str[32] = "N/A (No RTC)";
    if (now > 1700000000) {
        struct tm timeinfo;
        localtime_r(&now, &timeinfo);
        strftime(time_str, sizeof(time_str), "%Y-%m-%d %H:%M:%S", &timeinfo);
    }

    const char *mstr = (pred->mode == SCAN_MODE_PRECISION) ? "Precision" :
                       (pred->mode == SCAN_MODE_LOW_LIGHT) ? "Low-Light" :
                       (pred->mode == SCAN_MODE_BATCH)     ? "Batch" : "Standard";

    const char *status_str = pred->is_uncertain ? "uncertain" : "confirmed";

    char json_buf[640];
    int jlen = snprintf(
        json_buf, sizeof(json_buf),
        "{\n"
        "  \"scan_id\": \"%s\",\n"
        "  \"numeric_id\": %lu,\n"
        "  \"timestamp\": \"%s\",\n"
        "  \"crop\": \"Cotton\",\n"
        "  \"scan_mode\": \"%s\",\n"
        "  \"predicted_disease\": \"%s\",\n"
        "  \"confidence_pct\": %.2f,\n"
        "  \"cotton_gate_prob\": %.4f,\n"
        "  \"model_version\": \"Task99-INT8-TwoStage-v111\",\n"
        "  \"image_filename\": \"%s\",\n"
        "  \"image_path\": \"%s\",\n"
        "  \"diagnosis_status\": \"%s\",\n"
        "  \"is_healthy\": %d,\n"
        "  \"is_uncertain\": %d,\n"
        "  \"total_ms\": %u,\n"
        "  \"capture_ms\": %u,\n"
        "  \"prep_ms\": %u,\n"
        "  \"gate_ms\": %u,\n"
        "  \"inference_ms\": %u,\n"
        "  \"mean_luma\": %.1f,\n"
        "  \"spatial_gradient\": %.2f\n"
        "}\n",
        scan_id,
        (unsigned long)rec_id,
        time_str,
        mstr,
        pred->class_name,
        pred->confidence_pct,
        pred->cotton_gate_prob,
        img_filename,
        img_path,
        status_str,
        pred->is_healthy ? 1 : 0,
        pred->is_uncertain ? 1 : 0,
        (unsigned)pred->total_time_ms,
        (unsigned)pred->capture_time_ms,
        (unsigned)pred->prep_time_ms,
        (unsigned)pred->gate_inference_time_ms,
        (unsigned)pred->inference_time_ms,
        pred->mean_luma,
        pred->spatial_gradient
    );

    if (jlen <= 0 || (size_t)jlen >= sizeof(json_buf)) {
        unlink(img_path);
        snprintf(pred->save_feedback, sizeof(pred->save_feedback), "JSON Format Err");
        pred->sd_saved = false;
        pred->is_saving = false;
        return false;
    }

    esp_err_t err_json = storage_manager_save_file(json_path, (const uint8_t *)json_buf, (size_t)jlen);
    if (err_json != ESP_OK) {
        ESP_LOGE(TAG, "Failed to save JSON to %s - rolling back image", json_path);
        unlink(img_path);
        snprintf(pred->save_feedback, sizeof(pred->save_feedback), "JSON Write Error");
        pred->sd_saved = false;
        pred->is_saving = false;
        return false;
    }

    struct stat json_st;
    if (stat(json_path, &json_st) != 0 || json_st.st_size <= 0) {
        ESP_LOGE(TAG, "JSON validation failed on %s - unlinking both", json_path);
        unlink(img_path);
        unlink(json_path);
        snprintf(pred->save_feedback, sizeof(pred->save_feedback), "JSON Verify Fail");
        pred->sd_saved = false;
        pred->is_saving = false;
        return false;
    }

    /* Save succeeded */
    pred->inspection_id = rec_id;
    pred->sd_saved = true;
    pred->is_saving = false;
    strncpy(pred->saved_id_str, scan_id, sizeof(pred->saved_id_str) - 1);
    pred->saved_id_str[sizeof(pred->saved_id_str) - 1] = '\0';
    strncpy(pred->saved_image_path, img_path, sizeof(pred->saved_image_path) - 1);
    pred->saved_image_path[sizeof(pred->saved_image_path) - 1] = '\0';
    strncpy(pred->saved_json_path, json_path, sizeof(pred->saved_json_path) - 1);
    pred->saved_json_path[sizeof(pred->saved_json_path) - 1] = '\0';
    snprintf(pred->save_feedback, sizeof(pred->save_feedback), "Saved Successfully");

    history_stats_invalidate_cache();
    history_stats_refresh(&g_history_view, &g_stats);
    return true;
}

__attribute__((unused)) static bool save_rejected_inspection_record(const rejection_data_t *rej, const uint8_t *jpeg_buf, size_t jpeg_len, uint32_t *out_rec_id)
{
    if (!rej || !jpeg_buf || jpeg_len == 0 || !storage_manager_is_mounted()) return false;
    ensure_storage_directories();

    uint32_t rec_id = get_next_record_id();
    char img_path[128];
    char json_path[128];
    char img_filename[32];
    char scan_id[24];

    snprintf(scan_id, sizeof(scan_id), "REC_%06lu", (unsigned long)rec_id);
    snprintf(img_filename, sizeof(img_filename), "img_%06lu.jpg", (unsigned long)rec_id);
    snprintf(img_path, sizeof(img_path), "%s/%s", kRecordImagesDir, img_filename);
    snprintf(json_path, sizeof(json_path), "%s/rec_%06lu.json", kRecordsDir, (unsigned long)rec_id);

    if (storage_manager_save_file(img_path, jpeg_buf, jpeg_len) != ESP_OK) return false;

    char json_buf[512];
    int jlen = snprintf(
        json_buf, sizeof(json_buf),
        "{\n"
        "  \"scan_id\": \"%s\",\n"
        "  \"numeric_id\": %lu,\n"
        "  \"timestamp\": \"N/A (No RTC)\",\n"
        "  \"crop\": \"Unknown\",\n"
        "  \"scan_mode\": \"Standard\",\n"
        "  \"predicted_disease\": \"%s\",\n"
        "  \"confidence_pct\": 0.0,\n"
        "  \"cotton_gate_prob\": %.4f,\n"
        "  \"model_version\": \"Task99-INT8-TwoStage-v111\",\n"
        "  \"image_filename\": \"%s\",\n"
        "  \"image_path\": \"%s\",\n"
        "  \"diagnosis_status\": \"rejected\",\n"
        "  \"reject_reason\": \"%s\",\n"
        "  \"is_healthy\": 0,\n"
        "  \"is_uncertain\": 1,\n"
        "  \"total_ms\": 0\n"
        "}\n",
        scan_id,
        (unsigned long)rec_id,
        rej->reject_title ? rej->reject_title : "Rejected",
        rej->cotton_gate_prob,
        img_filename,
        img_path,
        rej->reject_reason ? rej->reject_reason : "Specimen Rejected"
    );

    if (jlen <= 0 || storage_manager_save_file(json_path, (const uint8_t *)json_buf, (size_t)jlen) != ESP_OK) {
        unlink(img_path);
        return false;
    }

    if (out_rec_id) *out_rec_id = rec_id;
    history_stats_invalidate_cache();
    history_stats_refresh(&g_history_view, &g_stats);
    return true;
}

static bool run_single_frame_capture_and_infer(float out_logits[5],
                                               uint8_t **out_jpeg, size_t *out_jpeg_len,
                                               uint32_t *out_cap_ms, uint32_t *out_prep_ms, uint32_t *out_inf_ms,
                                               preprocessing_leaf_metrics_t *out_leaf)
{
    uint8_t *jpeg_copy = NULL;
    size_t jpeg_len = 0;
    uint32_t cap_w = 0, cap_h = 0;
    int fb_fail = 0;
    uint32_t cap_ms = 0;

    if (camera_driver_capture_copy(&jpeg_copy, &jpeg_len, &cap_w, &cap_h, &cap_ms, &fb_fail) != ESP_OK || !jpeg_copy) {
        g_rej_data.reject_title = "CAMERA FAULT";
        g_rej_data.reject_reason = "Failed to capture frame from OV3660.";
        g_rej_data.guidance_message = "Check camera flex cable connection.";
        g_rej_data.is_no_leaf = false;
        g_rej_data.is_low_light = false;
        g_rej_data.is_non_cotton = false;
        g_rej_data.is_uncertain = false;
        return false;
    }

    int64_t t_prep0 = esp_timer_get_time();
    dl::TensorBase *input_tensor = g_model->get_input();
    uint8_t *resized_rgb = NULL;
    int dec_w = 0, dec_h = 0;
    preprocessing_timings_t timings = {};

    esp_err_t prep_err = preprocessing_run(
        jpeg_copy, jpeg_len,
        input_tensor->exponent, 0,
        g_input_staging_buffer, &resized_rgb,
        &dec_w, &dec_h, &timings
    );
    uint32_t prep_ms = (uint32_t)((esp_timer_get_time() - t_prep0) / 1000);

    if (prep_err != ESP_OK || !resized_rgb) {
        heap_caps_free(jpeg_copy);
        if (resized_rgb) preprocessing_free_rgb(resized_rgb);
        g_rej_data.reject_title = "DECODE ERROR";
        g_rej_data.reject_reason = "Failed to decompress captured JPEG.";
        g_rej_data.guidance_message = "Retrying capture...";
        g_rej_data.is_no_leaf = false;
        g_rej_data.is_low_light = false;
        g_rej_data.is_non_cotton = false;
        g_rej_data.is_uncertain = false;
        return false;
    }

    /* 4-Stage Image Validation: Stages 1 & 2 (Quality & Leaf Presence) */
    image_validation_result_t val_res = {};
    preprocessing_validate_stage1_and_2(resized_rgb, PREPROCESS_INPUT_WIDTH, PREPROCESS_INPUT_HEIGHT, &val_res);

    if (out_leaf) {
        out_leaf->leaf_detected = val_res.passed_stage2_leaf;
        out_leaf->chlorophyll_ratio = val_res.chlorophyll_ratio;
        out_leaf->foliage_ratio = val_res.foliage_ratio;
        out_leaf->spatial_gradient = val_res.spatial_gradient;
        out_leaf->mean_luma = val_res.mean_luma;
        out_leaf->reject_reason = val_res.reject_message;
    }

    if (!val_res.passed_stage1_quality || !val_res.passed_stage2_leaf) {
        heap_caps_free(jpeg_copy);
        preprocessing_free_rgb(resized_rgb);
        g_rej_data.reject_title = val_res.reject_title;
        g_rej_data.reject_reason = val_res.reject_message;
        g_rej_data.chlorophyll_ratio = val_res.chlorophyll_ratio;
        g_rej_data.foliage_ratio = val_res.foliage_ratio;
        g_rej_data.spatial_gradient = val_res.spatial_gradient;
        g_rej_data.mean_luma = val_res.mean_luma;
        g_rej_data.is_low_light = (!val_res.passed_stage1_quality);
        g_rej_data.is_no_leaf = (val_res.passed_stage1_quality && !val_res.passed_stage2_leaf);
        g_rej_data.is_non_cotton = false;
        g_rej_data.is_uncertain = false;
        g_rej_data.guidance_message = g_rej_data.is_low_light ? "Improve lighting or hold device steady." :
                                      "Ensure a real plant leaf fills the camera view.";
        return false;
    }

    ui_generate_thumbnail(resized_rgb, g_pred_data.thumbnail);
    g_pred_data.thumbnail_valid = true;
    preprocessing_free_rgb(resized_rgb);
    resized_rgb = NULL;

    /* Stage 2: Binary Cotton Identification Gate (MobileNetV2 Robust INT8) */
    memcpy(g_gate_model->get_input()->get_element_ptr(), g_input_staging_buffer, g_input_staging_size);
    int64_t t_gate0 = esp_timer_get_time();
    g_gate_model->run(dl::RUNTIME_MODE_SINGLE_CORE);
    uint32_t gate_ms = (uint32_t)((esp_timer_get_time() - t_gate0) / 1000);

    dl::TensorBase *gate_out = g_gate_model->get_output();
    const int8_t *raw_gate = (const int8_t *)gate_out->get_element_ptr();
    float gate_scale = powf(2.0f, (float)gate_out->exponent);
    float z_cotton = (float)raw_gate[0] * gate_scale;
    float z_other  = (float)raw_gate[1] * gate_scale;
    float max_z = (z_cotton > z_other) ? z_cotton : z_other;
    float exp_c = expf(z_cotton - max_z);
    float exp_o = expf(z_other - max_z);
    float p_cotton = exp_c / (exp_c + exp_o);

    g_pred_data.cotton_gate_prob = p_cotton;
    g_pred_data.gate_inference_time_ms = gate_ms;
    ESP_LOGI(TAG, "Gate Stage 2: z_cotton=%.2f z_other=%.2f p_cotton=%.4f (gate_ms=%lu)",
             z_cotton, z_other, p_cotton, (unsigned long)gate_ms);

    if (p_cotton < kCottonGateThreshold) {
        heap_caps_free(jpeg_copy);
        g_rej_data.reject_title = "SPECIMEN REJECTED";
        g_rej_data.reject_reason = (p_cotton < 0.20f) ? "Non-Cotton Specimen Detected" : "Uncertain Crop Identity";
        g_rej_data.guidance_message = "Only Cotton crop leaves are supported. Please scan a genuine cotton leaf.";
        g_rej_data.is_no_leaf = false;
        g_rej_data.is_low_light = false;
        g_rej_data.is_non_cotton = (p_cotton < 0.20f);
        g_rej_data.is_uncertain = (p_cotton >= 0.20f);
        g_rej_data.cotton_gate_prob = p_cotton;
        g_rej_data.chlorophyll_ratio = val_res.chlorophyll_ratio;
        g_rej_data.foliage_ratio = val_res.foliage_ratio;
        g_rej_data.spatial_gradient = val_res.spatial_gradient;
        g_rej_data.mean_luma = val_res.mean_luma;
        return false;
    }

    /* Stage 3: Task99 Cotton Disease Classifier (5-Class MobileNetV3 INT8) */
    memcpy(input_tensor->get_element_ptr(), g_input_staging_buffer, g_input_staging_size);
    int64_t t_inf0 = esp_timer_get_time();
    g_model->run(dl::RUNTIME_MODE_SINGLE_CORE);
    uint32_t inf_ms = (uint32_t)((esp_timer_get_time() - t_inf0) / 1000);

    dl::TensorBase *output_tensor = g_model->get_output();
    const int8_t *raw_out = (const int8_t *)output_tensor->get_element_ptr();
    float scale = powf(2.0f, (float)output_tensor->exponent);
    for (int i = 0; i < 5; i++) {
        out_logits[i] = (float)raw_out[i] * scale;
    }

    /* Stage 3: Cotton Identity & Open-Set Validation */
    preprocessing_validate_stage3_cotton(out_logits, val_res.spatial_gradient, &val_res);

    if (!val_res.passed_stage3_cotton) {
        heap_caps_free(jpeg_copy);
        g_rej_data.reject_title = val_res.reject_title;
        g_rej_data.reject_reason = val_res.reject_message;
        g_rej_data.chlorophyll_ratio = val_res.chlorophyll_ratio;
        g_rej_data.foliage_ratio = val_res.foliage_ratio;
        g_rej_data.spatial_gradient = val_res.spatial_gradient;
        g_rej_data.mean_luma = val_res.mean_luma;
        g_rej_data.top_confidence = val_res.top_confidence;
        g_rej_data.logit_margin = val_res.logit_margin;
        g_rej_data.entropy = val_res.shannon_entropy;
        g_rej_data.is_low_light = false;
        g_rej_data.is_no_leaf = false;
        g_rej_data.is_non_cotton = (val_res.reject_code == REJECT_NON_COTTON_LEAF_DETECTED);
        g_rej_data.is_uncertain = (val_res.reject_code == REJECT_UNCERTAIN_CROP_IDENTITY);
        g_rej_data.guidance_message = "Only Cotton crop leaves are supported by this model.";
        return false;
    }

    *out_jpeg = jpeg_copy;
    *out_jpeg_len = jpeg_len;
    if (out_cap_ms) *out_cap_ms = cap_ms;
    if (out_prep_ms) *out_prep_ms = prep_ms;
    if (out_inf_ms) *out_inf_ms = inf_ms;
    return true;
}

static void capture_lighting_preview(void)
{
    uint8_t *jpeg_copy = NULL;
    size_t jpeg_len = 0;
    uint32_t w = 0, h = 0;
    int fail = 0;
    uint32_t ms = 0;
    if (camera_driver_capture_copy(&jpeg_copy, &jpeg_len, &w, &h, &ms, &fail) != ESP_OK || !jpeg_copy) {
        g_light.preview_valid = false;
        return;
    }
    uint8_t *rgb_full = NULL;
    int dw = 0, dh = 0;
    if (preprocessing_decode_jpeg(jpeg_copy, jpeg_len, &rgb_full, &dw, &dh) == ESP_OK && rgb_full) {
        uint8_t *rgb_224 = (uint8_t *)heap_caps_malloc(224 * 224 * 3, MALLOC_CAP_SPIRAM);
        if (rgb_224) {
            if (preprocessing_resize_rgb(rgb_full, dw, dh, rgb_224, 224, 224) == ESP_OK) {
                ui_generate_thumbnail(rgb_224, g_pred_data.thumbnail);
                preprocessing_leaf_metrics_t lm = {};
                preprocessing_detect_leaf(rgb_224, 224, 224, &lm);
                g_light.preview_luma = lm.mean_luma;
                g_light.preview_gradient = lm.spatial_gradient;
                g_light.preview_valid = true;
            }
            heap_caps_free(rgb_224);
        }
        preprocessing_free_rgb(rgb_full);
    }
    heap_caps_free(jpeg_copy);
}

extern "C" void app_main(void)
{
    ESP_LOGI(TAG, "=== %s Starting ===", PLANTCARE_TASK111_FIRMWARE_ID);
    ESP_LOGI(TAG, "Reset reason: %d", (int)esp_reset_reason());
    log_memory_watermark("boot_start");
    nvs_flash_init();

#if RUN_DISPLAY_ONLY_DIAGNOSTIC
    run_display_only_diagnostic();
    return;
#endif

    nvs_flash_init();
    wifi_manager_init();
    history_stats_init();
    crop_registry_init();
    i18n_set_lang(LANG_EN);

    g_light.led_hw_fitted = false; /* Keyestudio MB0184 has no illumination LED GPIO */
    g_light.led_on = false;
    g_light.auto_lighting = true;
    g_light.manual_brightness_pct = 50;

    display_spi_bus_init();
    display_panel_init();
    touch_driver_init();
    ui_events_init();

    g_boot_diag.touch_ok = true;
    ui_render_screen_boot(&g_boot_diag);
    display_backlight_init(true);
    display_backlight_set_brightness(80);
    ui_render_boot_anim_step(10, "Mounting SD Card...");
    vTaskDelay(pdMS_TO_TICKS(600));

    g_boot_diag.sd_ok = (storage_manager_init() == ESP_OK);
    ui_render_screen_boot(&g_boot_diag);
    ui_render_boot_anim_step(35, "Verifying Cotton INT8 SHA-256...");
    vTaskDelay(pdMS_TO_TICKS(600));

    char gate_hash[65] = {0};
    char model_hash[65] = {0};
    if (g_boot_diag.sd_ok) {
        g_boot_diag.gate_model_ok = verify_model_integrity(kGateModelPath, kExpectedGateBytes, kExpectedGateSha256, gate_hash);
        g_boot_diag.model_ok = verify_model_integrity(kModelPath, kExpectedModelBytes, kExpectedModelSha256, model_hash);
    }
    if (g_boot_diag.gate_model_ok) {
        g_gate_model = new dl::Model(kGateModelPath, fbs::MODEL_LOCATION_IN_SDCARD);
        if (!g_gate_model || !g_gate_model->get_input() || !g_gate_model->get_output()) {
            ESP_LOGE(TAG, "Failed to initialize Gate model tensors");
            g_boot_diag.gate_model_ok = false;
        }
    }
    if (g_boot_diag.model_ok) {
        g_model = new dl::Model(kModelPath, fbs::MODEL_LOCATION_IN_SDCARD);
        if (!g_model || !g_model->get_input() || !g_model->get_output()) {
            ESP_LOGE(TAG, "Failed to initialize Task99 model tensors");
            g_boot_diag.model_ok = false;
        } else {
            g_input_staging_size = g_model->get_input()->get_bytes();
            g_input_staging_buffer = (int8_t *)heap_caps_malloc(g_input_staging_size, MALLOC_CAP_SPIRAM);
            if (!g_input_staging_buffer) g_boot_diag.model_ok = false;
        }
    }
    crop_registry_mark_active_loaded(g_boot_diag.model_ok && g_boot_diag.gate_model_ok,
                                     g_boot_diag.model_ok, g_boot_diag.model_ok);

    ui_render_screen_boot(&g_boot_diag);
    ui_render_boot_anim_step(65, "Initializing OV3660 Camera...");
    vTaskDelay(pdMS_TO_TICKS(600));

    g_boot_diag.camera_ok = (camera_driver_init() == ESP_OK);
    g_light.camera_ok = g_boot_diag.camera_ok;
    g_boot_diag.free_psram_kb = heap_caps_get_free_size(MALLOC_CAP_SPIRAM) / 1024;
    g_boot_diag.free_internal_kb = heap_caps_get_free_size(MALLOC_CAP_INTERNAL) / 1024;
    g_boot_diag.system_ready = (g_boot_diag.camera_ok && g_boot_diag.model_ok && g_boot_diag.gate_model_ok);

    if (g_boot_diag.sd_ok) {
        history_stats_refresh(&g_history_view, &g_stats);
    }

    ui_render_screen_boot(&g_boot_diag);
    for (int pct = 75; pct <= 100; pct += 5) {
        ui_render_boot_anim_step(pct, "Starting PlantCare AI...");
        vTaskDelay(pdMS_TO_TICKS(200));
    }

    ui_render_set_status_context(wifi_manager_get_status(), g_boot_diag.sd_ok);

    if (!g_boot_diag.camera_ok || !g_boot_diag.model_ok || !g_boot_diag.gate_model_ok) {
        g_error_data.error_title = (!g_boot_diag.gate_model_ok || !g_boot_diag.model_ok) ? "MODEL LOAD FAILED" : "CAMERA INIT FAILED";
        g_error_data.error_detail = (!g_boot_diag.gate_model_ok)
            ? "Check /sdcard/plant_ai/model/gate_binary_robust_espdl_int8.espdl"
            : (!g_boot_diag.model_ok)
            ? "Check /sdcard/plant_ai/model/candidate_task99.espdl"
            : "Check OV3660 camera ribbon and power.";
        g_state = STATE_ERROR;
        ui_render_screen_error(&g_error_data);
    } else {
        g_state = STATE_HOME;
        ui_render_screen_home(&g_boot_diag, &g_stats);
    }

    wifi_manager_state_t last_wifi_state = WIFI_STATE_DISABLED;
    bool last_wifi_en = false;
    ESP_LOGI(TAG, "Entering main UI loop (state=%d, int_free=%u, ps_free=%u)",
             (int)g_state,
             (unsigned)heap_caps_get_free_size(MALLOC_CAP_INTERNAL),
             (unsigned)heap_caps_get_free_size(MALLOC_CAP_SPIRAM));

    while (1) {
        const wifi_manager_status_t *ws_now = wifi_manager_get_status();
        ui_render_set_status_context(ws_now, g_boot_diag.sd_ok);
        if (g_state == STATE_SETTINGS_WIFI && wifi_manager_has_new_scan_results()) {
            wifi_manager_clear_scan_flag();
            ui_render_screen_settings_wifi(ws_now);
        } else if (ws_now && (ws_now->state != last_wifi_state || ws_now->enabled != last_wifi_en)) {
            if (g_state == STATE_SETTINGS_WIFI) {
                ui_render_screen_settings_wifi(ws_now);
            } else if (g_state != STATE_SETTINGS_WIFI_KEYBOARD && g_state != STATE_PROCESSING && g_state != STATE_TOUCH_CAL) {
                ui_render_status_bar("PlantCare AI");
            }
        }
        if (ws_now) {
            last_wifi_state = ws_now->state;
            last_wifi_en = ws_now->enabled;
        }

        ui_event_t ev = ui_poll_events(g_state);
        if (ev != UI_EVENT_NONE) {
            ESP_LOGI(TAG, "UI event=%d in state=%d", (int)ev, (int)g_state);
        }

        /* Shared Bottom Navigation */
        if (ev == UI_EVENT_HOME_CLICKED && g_state == STATE_RESULT && g_batch.active) {
            free_captured_jpeg();
            g_batch.active = false;
            g_state = STATE_BATCH_SUMMARY;
            ui_render_screen_batch_summary(&g_batch);
        } else if (ev == UI_EVENT_NAV_HOME || ev == UI_EVENT_HOME_CLICKED) {
            free_captured_jpeg();
            g_batch.active = false;
            g_state = STATE_HOME;
            ui_render_screen_home(&g_boot_diag, &g_stats);
        } else if (ev == UI_EVENT_NAV_HISTORY) {
            free_captured_jpeg();
            history_stats_refresh(&g_history_view, &g_stats);
            g_state = STATE_HISTORY;
            ui_render_screen_history(&g_history_view);
        } else if (ev == UI_EVENT_NAV_STATS) {
            free_captured_jpeg();
            history_stats_refresh(&g_history_view, &g_stats);
            g_state = STATE_STATS;
            ui_render_screen_stats(&g_stats);
        } else if (ev == UI_EVENT_NAV_SETTINGS) {
            free_captured_jpeg();
            update_settings_info();
            ui_events_set_settings_page(g_settings.settings_page);
            g_state = STATE_SETTINGS_HUB;
            ui_render_screen_settings_hub(&g_settings);
        } else if (ev == UI_EVENT_NAV_APPS) {
            free_captured_jpeg();
            g_state = STATE_MAIN_NAV;
            ui_render_screen_main_nav();
        } else if (ev == UI_EVENT_OPEN_NOTIFICATIONS) {
            g_state = STATE_NOTIFICATIONS;
            ui_render_screen_notifications(&g_boot_diag, wifi_manager_get_status());
        } else if (ev == UI_EVENT_OPEN_CAMERA_LIGHTING) {
            g_state = STATE_CAMERA_LIGHTING;
            ui_render_screen_camera_lighting(&g_light, g_pred_data.thumbnail, g_light.preview_valid);
        } else if (ev == UI_EVENT_OPEN_TREATMENT_GUIDE) {
            g_tg_crop = CROP_COTTON;
            g_tg_disease_idx = 0;
            treatment_kb_lookup(g_tg_crop, kCottonClasses[g_tg_disease_idx], i18n_get_lang(), &g_active_treat);
            g_state = STATE_TREATMENT_GUIDE;
            ui_render_screen_treatment_guide(g_tg_crop, g_tg_disease_idx, &g_active_treat);
        } else if (ev == UI_EVENT_SET_CAT_STORAGE) {
            update_settings_info();
            g_state = STATE_SETTINGS_STORAGE;
            ui_render_screen_settings_storage(&g_settings);
        } else if (ev == UI_EVENT_OPEN_TEXT_DIAG) {
            g_state = STATE_TEXT_DIAG;
            ui_render_screen_text_diag();
        } else {
            switch (g_state) {
                case STATE_HOME:
                    if (ev == UI_EVENT_CROP_COTTON || ev == UI_EVENT_CROP_TOMATO ||
                        ev == UI_EVENT_CROP_CHILLI || ev == UI_EVENT_CROP_SOYBEAN) {
                        g_selected_crop = (ev == UI_EVENT_CROP_COTTON) ? CROP_COTTON :
                                          (ev == UI_EVENT_CROP_TOMATO) ? CROP_TOMATO :
                                          (ev == UI_EVENT_CROP_CHILLI) ? CROP_CHILLI : CROP_SOYBEAN;
                        esp_err_t sel = crop_registry_select(g_selected_crop,
                                                             g_boot_diag.model_ok,
                                                             g_boot_diag.model_ok);
                        const crop_model_entry_t *cm = crop_registry_get(g_selected_crop);
                        if (sel == ESP_OK && crop_registry_can_run_inference(g_selected_crop)) {
                            g_state = STATE_MODE_SELECT;
                            ui_render_screen_mode_select(cm);
                        } else {
                            g_state = STATE_CROP_LOAD;
                            ui_render_screen_crop_load(cm);
                        }
                    } else if (ev == UI_EVENT_OPEN_TREATMENT_GUIDE) {
                        g_tg_crop = CROP_COTTON;
                        g_tg_disease_idx = 0;
                        treatment_kb_lookup(g_tg_crop, kCottonClasses[g_tg_disease_idx], i18n_get_lang(), &g_active_treat);
                        g_state = STATE_TREATMENT_GUIDE;
                        ui_render_screen_treatment_guide(g_tg_crop, g_tg_disease_idx, &g_active_treat);
                    } else if (ev == UI_EVENT_OPEN_CAMERA_LIGHTING) {
                        g_state = STATE_CAMERA_LIGHTING;
                        ui_render_screen_camera_lighting(&g_light, g_pred_data.thumbnail, g_light.preview_valid);
                    }
                    break;

                case STATE_MODE_SELECT:
                    if (ev == UI_EVENT_MODE_STANDARD || ev == UI_EVENT_MODE_PRECISION ||
                        ev == UI_EVENT_MODE_LOWLIGHT || ev == UI_EVENT_MODE_BATCH) {
                        g_scan_mode = (ev == UI_EVENT_MODE_PRECISION) ? SCAN_MODE_PRECISION :
                                      (ev == UI_EVENT_MODE_LOWLIGHT)  ? SCAN_MODE_LOW_LIGHT :
                                      (ev == UI_EVENT_MODE_BATCH)     ? SCAN_MODE_BATCH : SCAN_MODE_STANDARD;
                        if (g_scan_mode == SCAN_MODE_BATCH) {
                            memset(&g_batch, 0, sizeof(g_batch));
                            g_batch.active = true;
                            g_batch.crop = g_selected_crop;
                        }
                        g_state = STATE_CAPTURING;
                    } else if (ev == UI_EVENT_OPEN_CAMERA_LIGHTING) {
                        g_state = STATE_CAMERA_LIGHTING;
                        ui_render_screen_camera_lighting(&g_light, g_pred_data.thumbnail, g_light.preview_valid);
                    }
                    break;

                case STATE_CAMERA_LIGHTING:
                    if (ev == UI_EVENT_LED_TOGGLE) {
                        g_light.led_on = false; /* Hardware not fitted on MB0184 */
                        ui_render_screen_camera_lighting(&g_light, g_pred_data.thumbnail, g_light.preview_valid);
                    } else if (ev == UI_EVENT_LIGHTING_AUTO_TOGGLE) {
                        g_light.auto_lighting = !g_light.auto_lighting;
                        ui_render_screen_camera_lighting(&g_light, g_pred_data.thumbnail, g_light.preview_valid);
                    } else if (ev == UI_EVENT_LED_SLIDER_25 || ev == UI_EVENT_LED_SLIDER_50 ||
                               ev == UI_EVENT_LED_SLIDER_75 || ev == UI_EVENT_LED_SLIDER_100) {
                        g_light.manual_brightness_pct = (ev == UI_EVENT_LED_SLIDER_25) ? 25 :
                                                        (ev == UI_EVENT_LED_SLIDER_50) ? 50 :
                                                        (ev == UI_EVENT_LED_SLIDER_75) ? 75 : 100;
                        ui_render_screen_camera_lighting(&g_light, g_pred_data.thumbnail, g_light.preview_valid);
                    } else if (ev == UI_EVENT_CAMERA_PREVIEW) {
                        capture_lighting_preview();
                        ui_render_screen_camera_lighting(&g_light, g_pred_data.thumbnail, g_light.preview_valid);
                    } else if (ev == UI_EVENT_CROP_COTTON) {
                        g_state = STATE_CROP_LOAD;
                        ui_render_screen_crop_load(crop_registry_get(CROP_COTTON));
                    } else if (ev == UI_EVENT_MODE_STANDARD) {
                        g_state = STATE_MODE_SELECT;
                        ui_render_screen_mode_select(crop_registry_get(CROP_COTTON));
                    } else if (ev == UI_EVENT_START_SCAN) {
                        if (crop_registry_can_run_inference(g_selected_crop)) {
                            g_state = STATE_CAPTURING;
                        }
                    }
                    break;

                case STATE_CAPTURING: {
                    if (!crop_registry_can_run_inference(g_selected_crop)) {
                        g_state = STATE_HOME;
                        ui_render_screen_home(&g_boot_diag, &g_stats);
                        break;
                    }

                    memset(&g_pred_data, 0, sizeof(g_pred_data));
                    memset(&g_rej_data, 0, sizeof(g_rej_data));
                    g_pred_data.crop = g_selected_crop;
                    g_pred_data.mode = g_scan_mode;

                    if (g_scan_mode == SCAN_MODE_PRECISION) {
                        precision_scan_reset(&g_prec);
                        uint8_t *last_jpeg = NULL;
                        size_t last_len = 0;
                        preprocessing_leaf_metrics_t lm = {};
                        bool cancelled = false;

                        for (int f = 0; f < PRECISION_MAX_FRAMES; f++) {
                            char badge[20];
                            snprintf(badge, sizeof(badge), "Prec %d/5", f + 1);
                            ui_render_screen_processing("Capturing Frame...", (f * 20) + 10, badge,
                                                        g_pred_data.thumbnail, g_pred_data.thumbnail_valid, NULL);
                            if (ui_poll_events(STATE_PROCESSING) == UI_EVENT_CANCEL_CLICKED) {
                                cancelled = true;
                                break;
                            }

                            float logits[5] = {};
                            uint8_t *jbuf = NULL;
                            size_t jlen = 0;
                            uint32_t c_ms = 0, p_ms = 0, i_ms = 0;
                            if (run_single_frame_capture_and_infer(logits, &jbuf, &jlen, &c_ms, &p_ms, &i_ms, &lm)) {
                                precision_scan_add_frame(&g_prec, logits);
                                if (last_jpeg) heap_caps_free(last_jpeg);
                                last_jpeg = jbuf;
                                last_len = jlen;
                                g_pred_data.capture_time_ms += c_ms;
                                g_pred_data.prep_time_ms += p_ms;
                                g_pred_data.inference_time_ms += i_ms;
                                g_pred_data.mean_luma = lm.mean_luma;
                                g_pred_data.spatial_gradient = lm.spatial_gradient;
                            } else {
                                precision_scan_record_reject(&g_prec);
                            }
                            vTaskDelay(pdMS_TO_TICKS(10));
                        }
                        log_memory_watermark("post_precision");

                        if (cancelled) {
                            if (last_jpeg) heap_caps_free(last_jpeg);
                            g_state = STATE_HOME;
                            ui_render_screen_home(&g_boot_diag, &g_stats);
                            break;
                        }

                        if (g_prec.accepted_frames == 0) {
                            if (last_jpeg) heap_caps_free(last_jpeg);
                            g_state = STATE_REJECT;
                            ui_render_screen_reject(&g_rej_data);
                            break;
                        }

                        precision_scan_finalize(&g_prec);
                        g_pred_data.predicted_class = g_prec.consensus_class;
                        snprintf(g_pred_data.class_name, sizeof(g_pred_data.class_name), "%s",
                                 kCottonClasses[g_prec.consensus_class]);
                        g_pred_data.confidence_pct = g_prec.consensus_conf_pct;
                        g_pred_data.is_healthy = (g_prec.consensus_class == 3);
                        g_pred_data.is_uncertain = g_prec.uncertain;
                        g_pred_data.precision_accepted = g_prec.accepted_frames;
                        g_pred_data.precision_total = g_prec.total_captured;
                        g_pred_data.precision_agree = g_prec.agreement_count;
                        g_pred_data.total_time_ms = g_pred_data.capture_time_ms + g_pred_data.prep_time_ms + g_pred_data.inference_time_ms;
                        g_pred_data.sd_saved = false;
                        g_pred_data.is_saving = false;
                        g_pred_data.saved_id_str[0] = '\0';
                        g_pred_data.save_feedback[0] = '\0';
                        free_captured_jpeg();
                        s_captured_jpeg = last_jpeg;
                        s_captured_jpeg_len = last_len;
                    } else {
                        const char *badge = (g_scan_mode == SCAN_MODE_LOW_LIGHT) ? "Low-Light" :
                                            (g_scan_mode == SCAN_MODE_BATCH)     ? "Batch" : "Standard";
                        ui_render_screen_processing("Capturing & Analyzing...", 40, badge, NULL, false, NULL);

                        float logits[5] = {};
                        uint8_t *jbuf = NULL;
                        size_t jlen = 0;
                        preprocessing_leaf_metrics_t lm = {};
                        bool ok = run_single_frame_capture_and_infer(
                            logits, &jbuf, &jlen,
                            &g_pred_data.capture_time_ms,
                            &g_pred_data.prep_time_ms,
                            &g_pred_data.inference_time_ms,
                            &lm
                        );

                        if (!ok) {
                            if (g_scan_mode == SCAN_MODE_BATCH) {
                                g_batch.total_scanned++;
                                g_batch.rejected_count++;
                            }
                            g_state = STATE_REJECT;
                            ui_render_screen_reject(&g_rej_data);
                            break;
                        }

                        if (g_scan_mode == SCAN_MODE_LOW_LIGHT && lm.mean_luma < 35.0f) {
                            heap_caps_free(jbuf);
                            g_rej_data.reject_reason = "LOW_LIGHT_WARNING";
                            g_rej_data.is_low_light = true;
                            g_rej_data.is_no_leaf = false;
                            g_rej_data.mean_luma = lm.mean_luma;
                            g_rej_data.spatial_gradient = lm.spatial_gradient;
                            g_state = STATE_REJECT;
                            ui_render_screen_reject(&g_rej_data);
                            break;
                        }

                        int best = 0;
                        for (int i = 1; i < 5; i++) {
                            if (logits[i] > logits[best]) best = i;
                        }
                        memcpy(g_pred_data.logits, logits, sizeof(logits));
                        g_pred_data.predicted_class = best;
                        snprintf(g_pred_data.class_name, sizeof(g_pred_data.class_name), "%s", kCottonClasses[best]);
                        g_pred_data.confidence_pct = compute_softmax_confidence(logits, 5, best);
                        g_pred_data.is_healthy = (best == 3);
                        g_pred_data.is_uncertain = (g_pred_data.confidence_pct < 55.0f);
                        g_pred_data.mean_luma = lm.mean_luma;
                        g_pred_data.spatial_gradient = lm.spatial_gradient;
                        g_pred_data.total_time_ms = g_pred_data.capture_time_ms + g_pred_data.prep_time_ms + g_pred_data.inference_time_ms;
                        g_pred_data.sd_saved = false;
                        g_pred_data.is_saving = false;
                        g_pred_data.saved_id_str[0] = '\0';
                        g_pred_data.save_feedback[0] = '\0';
                        free_captured_jpeg();
                        s_captured_jpeg = jbuf;
                        s_captured_jpeg_len = jlen;

                        if (g_scan_mode == SCAN_MODE_BATCH) {
                            history_stats_record_batch(&g_batch, &g_pred_data);
                        }
                    }

                    history_stats_refresh(&g_history_view, &g_stats);
                    treatment_kb_lookup(g_pred_data.crop, g_pred_data.class_name, i18n_get_lang(), &g_active_treat);
                    g_result_tab = RESULT_TAB_DIAGNOSIS;
                    g_state = STATE_RESULT;
                    ui_render_screen_result(&g_pred_data, &g_active_treat, g_result_tab, g_batch.active);
                    break;
                }

                case STATE_RESULT:
                    if (ev == UI_EVENT_TAB_DIAGNOSIS) {
                        g_result_tab = RESULT_TAB_DIAGNOSIS;
                        ui_render_screen_result(&g_pred_data, &g_active_treat, g_result_tab, g_batch.active);
                    } else if (ev == UI_EVENT_TAB_TREATMENT) {
                        g_result_tab = RESULT_TAB_TREATMENT;
                        ui_render_screen_result(&g_pred_data, &g_active_treat, g_result_tab, g_batch.active);
                    } else if (ev == UI_EVENT_TAB_DETAILS) {
                        g_result_tab = RESULT_TAB_DETAILS;
                        ui_render_screen_result(&g_pred_data, &g_active_treat, g_result_tab, g_batch.active);
                    } else if (ev == UI_EVENT_SAVE_RESULT) {
                        if (!g_pred_data.sd_saved && !g_pred_data.is_saving) {
                            g_pred_data.is_saving = true;
                            ui_render_screen_result(&g_pred_data, &g_active_treat, g_result_tab, g_batch.active);

                            bool ok = save_diagnosis_record_atomic(&g_pred_data, s_captured_jpeg, s_captured_jpeg_len);
                            if (ok) {
                                ESP_LOGI(TAG, "Diagnosis record successfully saved: %s", g_pred_data.saved_id_str);
                            } else {
                                ESP_LOGE(TAG, "Diagnosis record save failed: %s", g_pred_data.save_feedback);
                            }
                            ui_render_screen_result(&g_pred_data, &g_active_treat, g_result_tab, g_batch.active);
                        }
                    } else if (ev == UI_EVENT_SCAN_AGAIN) {
                        free_captured_jpeg();
                        if (g_batch.active) {
                            /* Next Leaf in Batch */
                            g_state = STATE_CAPTURING;
                        } else {
                            g_state = STATE_CAPTURING;
                        }
                    }
                    /* Note: Right button on Batch Result emits UI_EVENT_HOME_CLICKED -> handle Batch Finish */
                    break;

                case STATE_BATCH_SUMMARY:
                    if (ev == UI_EVENT_SCAN_AGAIN) {
                        memset(&g_batch, 0, sizeof(g_batch));
                        g_batch.active = true;
                        g_batch.crop = g_selected_crop;
                        g_state = STATE_CAPTURING;
                    }
                    break;

                case STATE_REJECT:
                    if (ev == UI_EVENT_RETRY_CLICKED) {
                        g_state = STATE_CAPTURING;
                    }
                    break;

                case STATE_HISTORY: {
                    int total_pages = (g_history_view.filtered_count + 1) / 2;
                    if (total_pages < 1) total_pages = 1;
                    if (ev == UI_EVENT_HIST_PREV && g_history_view.current_page > 0) {
                        g_history_view.current_page--;
                        ui_render_screen_history(&g_history_view);
                    } else if (ev == UI_EVENT_HIST_NEXT) {
                        g_history_view.current_page = (g_history_view.current_page + 1) % total_pages;
                        ui_render_screen_history(&g_history_view);
                    } else if (ev == UI_EVENT_HIST_FILTER_CROP) {
                        g_history_view.filter_crop = (g_history_view.filter_crop >= (int)CROP_COUNT - 1) ? -1 : g_history_view.filter_crop + 1;
                        history_stats_apply_filter(&g_history_view);
                        ui_render_screen_history(&g_history_view);
                    } else if (ev == UI_EVENT_HIST_FILTER_DISEASE) {
                        g_history_view.filter_disease = (g_history_view.filter_disease >= 4) ? -1 : g_history_view.filter_disease + 1;
                        history_stats_apply_filter(&g_history_view);
                        ui_render_screen_history(&g_history_view);
                    } else if (ev == UI_EVENT_HIST_ITEM_0 || ev == UI_EVENT_HIST_ITEM_1) {
                        int row = (ev == UI_EVENT_HIST_ITEM_0) ? 0 : 1;
                        int fidx = g_history_view.current_page * 2 + row;
                        if (fidx < g_history_view.filtered_count) {
                            int eidx = g_history_view.filtered_indices[fidx];
                            g_history_view.selected_index = eidx;
                            const history_entry_t *e = &g_history_view.entries[eidx];
                            bool ok = e->image_exists ? load_history_detail_thumbnail(e) : false;
                            g_state = STATE_HISTORY_DETAIL;
                            ui_render_screen_history_detail(e, g_pred_data.thumbnail, ok);
                        }
                    }
                    break;
                }

                case STATE_TREATMENT_GUIDE:
                    if (ev == UI_EVENT_TG_COTTON || ev == UI_EVENT_TG_TOMATO ||
                        ev == UI_EVENT_TG_CHILLI || ev == UI_EVENT_TG_SOYBEAN) {
                        g_tg_crop = (ev == UI_EVENT_TG_COTTON) ? CROP_COTTON :
                                    (ev == UI_EVENT_TG_TOMATO) ? CROP_TOMATO :
                                    (ev == UI_EVENT_TG_CHILLI) ? CROP_CHILLI : CROP_SOYBEAN;
                        g_tg_disease_idx = 0;
                        treatment_kb_lookup(g_tg_crop, kCottonClasses[g_tg_disease_idx], i18n_get_lang(), &g_active_treat);
                        ui_render_screen_treatment_guide(g_tg_crop, g_tg_disease_idx, &g_active_treat);
                    } else if (ev == UI_EVENT_TG_NEXT_DISEASE) {
                        g_tg_disease_idx = (g_tg_disease_idx + 1) % 5;
                        treatment_kb_lookup(g_tg_crop, kCottonClasses[g_tg_disease_idx], i18n_get_lang(), &g_active_treat);
                        ui_render_screen_treatment_guide(g_tg_crop, g_tg_disease_idx, &g_active_treat);
                    }
                    break;

                case STATE_SETTINGS_HUB:
                    if (ev == UI_EVENT_SET_CAT_WIFI) {
                        g_state = STATE_SETTINGS_WIFI;
                        ui_render_screen_settings_wifi(wifi_manager_get_status());
                    } else if (ev == UI_EVENT_SET_CAT_DISPLAY) {
                        g_state = STATE_SETTINGS_DISPLAY;
                        update_settings_info();
                        ui_render_screen_settings_display(&g_settings);
                    } else if (ev == UI_EVENT_SET_CAT_LANG) {
                        g_state = STATE_SETTINGS_LANG;
                        update_settings_info();
                        ui_render_screen_settings_lang(&g_settings);
                    } else if (ev == UI_EVENT_SET_CAT_CAMERA) {
                        g_state = STATE_SETTINGS_CAMERA;
                        update_settings_info();
                        ui_render_screen_settings_camera(&g_settings, &g_light);
                    } else if (ev == UI_EVENT_SET_CAT_STORAGE) {
                        g_state = STATE_SETTINGS_STORAGE;
                        update_settings_info();
                        ui_render_screen_settings_storage(&g_settings);
                    } else if (ev == UI_EVENT_SET_CAT_MODEL) {
                        g_state = STATE_SETTINGS_MODEL;
                        update_settings_info();
                        ui_render_screen_settings_model(&g_settings);
                    } else if (ev == UI_EVENT_SET_CAT_DIAG) {
                        g_state = STATE_SETTINGS_DIAG;
                        update_settings_info();
                        ui_render_screen_settings_diag(&g_settings);
                    } else if (ev == UI_EVENT_SET_CAT_TOUCH) {
                        g_state = STATE_SETTINGS_TOUCH_TEST;
                        ui_render_screen_settings_touch_test(0, 0, false);
                    } else if (ev == UI_EVENT_SET_CAT_ABOUT) {
                        g_state = STATE_ABOUT;
                        update_settings_info();
                        ui_render_screen_about(&g_settings);
                    } else if (ev == UI_EVENT_SETTINGS_NEXT) {
                        g_settings.settings_page = (g_settings.settings_page + 1) % 3;
                        ui_events_set_settings_page(g_settings.settings_page);
                        ui_render_screen_settings_hub(&g_settings);
                    } else if (ev == UI_EVENT_SETTINGS_PREV) {
                        g_settings.settings_page = (g_settings.settings_page + 2) % 3;
                        ui_events_set_settings_page(g_settings.settings_page);
                        ui_render_screen_settings_hub(&g_settings);
                    }
                    break;

                case STATE_STATS:
                    if (ev == UI_EVENT_STATS_DIST) {
                        g_state = STATE_STATS_DIST;
                        ui_render_screen_stats_dist(&g_stats);
                    }
                    break;

                case STATE_SETTINGS_WIFI:
                    if (ev == UI_EVENT_WIFI_TOGGLE_ENABLE) {
                        bool en = wifi_manager_is_enabled();
                        wifi_manager_set_enabled(!en);
                        ui_render_screen_settings_wifi(wifi_manager_get_status());
                    } else if (ev == UI_EVENT_WIFI_RESCAN || ev == UI_EVENT_WIFI_SCAN_CLICKED) {
                        wifi_manager_start_scan();
                        ui_render_screen_settings_wifi(wifi_manager_get_status());
                    } else if (ev == UI_EVENT_WIFI_ADD_NETWORK) {
                        s_selected_ssid[0] = '\0';
                        keyboard_init(&g_wifi_kb, "Enter Wi-Fi SSID", false);
                        ui_events_set_active_keyboard(&g_wifi_kb);
                        g_state = STATE_SETTINGS_WIFI_KEYBOARD;
                        ui_render_screen_settings_wifi_keyboard(&g_wifi_kb);
                    } else if (ev == UI_EVENT_WIFI_SCAN_ITEM_0 || ev == UI_EVENT_WIFI_SCAN_ITEM_1 ||
                               ev == UI_EVENT_WIFI_SCAN_ITEM_2 || ev == UI_EVENT_WIFI_SCAN_ITEM_3) {
                        int idx = (ev == UI_EVENT_WIFI_SCAN_ITEM_0) ? 0 : (ev == UI_EVENT_WIFI_SCAN_ITEM_1) ? 1 :
                                  (ev == UI_EVENT_WIFI_SCAN_ITEM_2) ? 2 : 3;
                        const wifi_manager_status_t *ws = wifi_manager_get_status();
                        if (idx < ws->scan_count) {
                            strncpy(s_selected_ssid, ws->scan_results[idx].ssid, sizeof(s_selected_ssid) - 1);
                            s_selected_ssid[sizeof(s_selected_ssid) - 1] = '\0';
                            keyboard_init(&g_wifi_kb, "Enter Wi-Fi Password", true);
                            ui_events_set_active_keyboard(&g_wifi_kb);
                            g_state = STATE_SETTINGS_WIFI_KEYBOARD;
                            ui_render_screen_settings_wifi_keyboard(&g_wifi_kb);
                        }
                    } else if (ev == UI_EVENT_WIFI_SAVED_0 || ev == UI_EVENT_WIFI_SAVED_1 ||
                               ev == UI_EVENT_WIFI_SAVED_2 || ev == UI_EVENT_WIFI_SAVED_3) {
                        int idx = (ev == UI_EVENT_WIFI_SAVED_0) ? 0 : (ev == UI_EVENT_WIFI_SAVED_1) ? 1 :
                                  (ev == UI_EVENT_WIFI_SAVED_2) ? 2 : 3;
                        wifi_manager_connect_saved(idx);
                        ui_render_screen_settings_wifi(wifi_manager_get_status());
                    } else if (ev == UI_EVENT_NAV_SETTINGS) {
                        g_state = STATE_SETTINGS_HUB;
                        update_settings_info();
                        ui_render_screen_settings_hub(&g_settings);
                    }
                    break;

                case STATE_SETTINGS_WIFI_KEYBOARD:
                    if (ev == UI_EVENT_KB_CHAR_CLICKED) {
                        char c = ui_events_get_last_kb_char();
                        if (c) keyboard_append_char(&g_wifi_kb, c);
                        ui_render_keyboard_input_only(&g_wifi_kb);
                    } else if (ev == UI_EVENT_KB_BACKSPACE) {
                        keyboard_backspace(&g_wifi_kb);
                        ui_render_keyboard_input_only(&g_wifi_kb);
                    } else if (ev == UI_EVENT_KB_CLEAR) {
                        keyboard_clear(&g_wifi_kb);
                        ui_render_keyboard_input_only(&g_wifi_kb);
                    } else if (ev == UI_EVENT_KB_TOGGLE_SHIFT) {
                        keyboard_toggle_shift(&g_wifi_kb);
                        ui_render_screen_settings_wifi_keyboard(&g_wifi_kb);
                    } else if (ev == UI_EVENT_KB_TOGGLE_NUM) {
                        keyboard_toggle_numeric(&g_wifi_kb);
                        ui_render_screen_settings_wifi_keyboard(&g_wifi_kb);
                    } else if (ev == UI_EVENT_KB_TOGGLE_SYM) {
                        keyboard_toggle_symbols(&g_wifi_kb);
                        ui_render_screen_settings_wifi_keyboard(&g_wifi_kb);
                    } else if (ev == UI_EVENT_KB_TOGGLE_MASK) {
                        keyboard_toggle_mask(&g_wifi_kb);
                        ui_render_keyboard_input_only(&g_wifi_kb);
                    } else if (ev == UI_EVENT_KB_CONFIRM) {
                        if (!g_wifi_kb.is_password) {
                            /* Done SSID, now enter Password */
                            strncpy(s_selected_ssid, g_wifi_kb.target_str, sizeof(s_selected_ssid) - 1);
                            s_selected_ssid[sizeof(s_selected_ssid) - 1] = '\0';
                            keyboard_init(&g_wifi_kb, "Enter Wi-Fi Password", true);
                            ui_render_screen_settings_wifi_keyboard(&g_wifi_kb);
                        } else {
                            /* Save credentials to NVS and connect */
                            const char *ssid = s_selected_ssid[0] ? s_selected_ssid : "Default";
                            if (s_selected_ssid[0] != '\0') {
                                wifi_manager_save_network(s_selected_ssid, g_wifi_kb.target_str, 1);
                            }
                            wifi_manager_connect_manual(ssid, g_wifi_kb.target_str);
                            ui_events_set_active_keyboard(NULL);
                            g_state = STATE_SETTINGS_WIFI;
                            ui_render_screen_settings_wifi(wifi_manager_get_status());
                        }
                    } else if (ev == UI_EVENT_KB_CANCEL) {
                        ui_events_set_active_keyboard(NULL);
                        g_state = STATE_SETTINGS_WIFI;
                        ui_render_screen_settings_wifi(wifi_manager_get_status());
                    }
                    break;

                case STATE_SETTINGS_DISPLAY:
                    if (ev == UI_EVENT_BRIGHT_25 || ev == UI_EVENT_BRIGHT_50 ||
                        ev == UI_EVENT_BRIGHT_75 || ev == UI_EVENT_BRIGHT_100) {
                        uint8_t pct = (ev == UI_EVENT_BRIGHT_25) ? 25 :
                                      (ev == UI_EVENT_BRIGHT_50) ? 50 :
                                      (ev == UI_EVENT_BRIGHT_75) ? 75 : 100;
                        display_backlight_set_brightness(pct);
                        update_settings_info();
                        ui_render_screen_settings_display(&g_settings);
                    } else if (ev == UI_EVENT_NAV_SETTINGS) {
                        g_state = STATE_SETTINGS_HUB;
                        update_settings_info();
                        ui_render_screen_settings_hub(&g_settings);
                    }
                    break;

                case STATE_SETTINGS_LANG:
                    if (ev == UI_EVENT_LANG_EN || ev == UI_EVENT_LANG_HI || ev == UI_EVENT_LANG_MR) {
                        i18n_set_lang(ev == UI_EVENT_LANG_HI ? LANG_HI : (ev == UI_EVENT_LANG_MR ? LANG_MR : LANG_EN));
                        update_settings_info();
                        ui_render_screen_settings_lang(&g_settings);
                    } else if (ev == UI_EVENT_NAV_SETTINGS) {
                        g_state = STATE_SETTINGS_HUB;
                        update_settings_info();
                        ui_render_screen_settings_hub(&g_settings);
                    }
                    break;

                case STATE_SETTINGS_STORAGE:
                    if (ev == UI_EVENT_STORAGE_CLEAR_CONFIRM_PROMPT) {
                        g_state = STATE_SETTINGS_STORAGE_CONFIRM;
                        ui_render_screen_settings_storage_confirm(&g_settings);
                    } else if (ev == UI_EVENT_NAV_SETTINGS) {
                        g_state = STATE_SETTINGS_HUB;
                        update_settings_info();
                        ui_render_screen_settings_hub(&g_settings);
                    }
                    break;

                case STATE_SETTINGS_STORAGE_CONFIRM:
                    if (ev == UI_EVENT_STORAGE_CLEAR_CANCEL) {
                        g_state = STATE_SETTINGS_STORAGE;
                        ui_render_screen_settings_storage(&g_settings);
                    } else if (ev == UI_EVENT_STORAGE_CLEAR_EXECUTE) {
                        history_stats_invalidate_cache();
                        history_stats_refresh(&g_history_view, &g_stats);
                        update_settings_info();
                        g_state = STATE_SETTINGS_STORAGE;
                        ui_render_screen_settings_storage(&g_settings);
                    }
                    break;

                case STATE_SETTINGS_CAMERA:
                case STATE_SETTINGS_MODEL:
                case STATE_SETTINGS_DIAG:
                case STATE_SETTINGS_TOUCH_TEST:
                    if (ev == UI_EVENT_START_CAL) {
                        g_settings.cal_step = 0;
                        g_state = STATE_TOUCH_CAL;
                        ui_render_screen_touch_cal(0, false);
                    } else if (ev == UI_EVENT_TOUCH_TEST_CLEAR) {
                        ui_render_screen_settings_touch_test(0, 0, false);
                    }
                    break;

                case STATE_TOUCH_CAL:
                    if (ev == UI_EVENT_CAL_CANCEL) {
                        g_state = STATE_SETTINGS_TOUCH_TEST;
                        ui_render_screen_settings_touch_test(0, 0, false);
                    }
                    break;

                case STATE_ABOUT:
                case STATE_TEXT_DIAG:
                    break;

                case STATE_ERROR:
                    if (ev == UI_EVENT_RESTART_CLICKED) {
                        esp_restart();
                    }
                    break;

                default:
                    break;
            }
        }

        vTaskDelay(pdMS_TO_TICKS(20));
    }
}
