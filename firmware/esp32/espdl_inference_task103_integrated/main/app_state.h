#ifndef APP_STATE_H
#define APP_STATE_H

#include <stdint.h>
#include <stdbool.h>
#include <stddef.h>

#ifdef __cplusplus
extern "C" {
#endif

#define NUM_CLASSES 5
#define THUMBNAIL_WIDTH  112
#define THUMBNAIL_HEIGHT 112

extern const char *kClassNames[NUM_CLASSES];

/**
 * @brief Discrete Application / UI States
 */
typedef enum {
    STATE_BOOT_SELFTEST = 1,  /* Screen 1: Startup & Hardware Self-Test */
    STATE_HOME          = 2,  /* Screen 2: Home Screen Standby (with Scan button) */
    STATE_CAPTURING     = 3,  /* Screen 3: Camera Capture Shutter screen */
    STATE_PROCESSING    = 4,  /* Screen 4: Preprocessing & Inference progress screen */
    STATE_RESULT_DISEASE= 5,  /* Screen 5: Disease Prediction Result screen */
    STATE_RESULT_HEALTHY= 6,  /* Screen 6: Healthy Leaf Result screen */
    STATE_NO_LEAF       = 7,  /* Screen 7: No Leaf Detected screen */
    STATE_RETRY_IMAGE   = 8,  /* Screen 8: Poor Image Quality / Lighting Retry screen */
    STATE_ERROR         = 9,  /* Screen 9: Hardware / Model Fatal Error screen */
} app_state_t;

/**
 * @brief High-Level User Input Events (Abstracted across Touch & Serial Hotkeys)
 */
typedef enum {
    UI_EVENT_NONE = 0,
    UI_EVENT_SCAN_CLICKED,
    UI_EVENT_RETRY_CLICKED,
    UI_EVENT_HOME_CLICKED,
    UI_EVENT_RESTART_CLICKED,
} ui_event_t;

/**
 * @brief Boot hardware self-test diagnostic record
 */
typedef struct {
    bool psram_ok;
    size_t psram_free;
    bool internal_ram_ok;
    size_t internal_free;
    bool sdcard_ok;
    bool model_ok;
    char model_hash[65];
    bool camera_ok;
    bool display_ok;
    bool touch_ok;
    const char *status_msg;
} boot_selftest_t;

/**
 * @brief Prediction result structure
 */
typedef struct {
    int predicted_class_idx;
    const char *predicted_class_name;
    bool is_healthy;
    int8_t raw_logits[NUM_CLASSES];
    float dequantized_logits[NUM_CLASSES];
    float top1_score;        /* Model score (clearly labeled as uncalibrated raw score) */
    float top2_score;
    float logit_margin;
    uint32_t capture_time_ms;
    uint32_t prep_time_ms;
    uint32_t inference_time_ms;
    uint32_t total_time_ms;
    uint16_t thumbnail[THUMBNAIL_WIDTH * THUMBNAIL_HEIGHT]; /* 112x112 RGB565 */
    bool thumbnail_valid;
    char log_filepath[64];
    bool log_saved;
} prediction_data_t;

/**
 * @brief Gate rejection data (No leaf or poor image quality)
 */
typedef struct {
    const char *reject_reason;
    float chlorophyll_ratio;
    float foliage_ratio;
    float spatial_gradient;
    float mean_luma;
} rejection_data_t;

/**
 * @brief Error diagnostic record
 */
typedef struct {
    const char *error_title;
    const char *error_detail;
    uint32_t error_code;
} error_data_t;

#ifdef __cplusplus
}
#endif

#endif // APP_STATE_H
