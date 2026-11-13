#pragma once

#include <stdint.h>
#include <stdbool.h>
#include "crop_registry.h"
#include "i18n.h"
#include "treatment_kb.h"
#include "precision_scan.h"
#include "wifi_manager.h"
#include "mini_keyboard.h"

#ifdef __cplusplus
extern "C" {
#endif

typedef enum {
    STATE_BOOT = 0,
    STATE_HOME,
    STATE_CROP_LOAD,
    STATE_MODE_SELECT,
    STATE_CAMERA_LIGHTING,
    STATE_CAPTURING,
    STATE_PROCESSING,
    STATE_RESULT,
    STATE_BATCH_SUMMARY,
    STATE_REJECT,
    STATE_HISTORY,
    STATE_HISTORY_DETAIL,
    STATE_STATS,
    STATE_TREATMENT_GUIDE,
    STATE_SETTINGS_HUB,
    STATE_SETTINGS_WIFI,
    STATE_SETTINGS_WIFI_KEYBOARD,
    STATE_SETTINGS_DISPLAY,
    STATE_SETTINGS_LANG,
    STATE_SETTINGS_CAMERA,
    STATE_SETTINGS_STORAGE,
    STATE_SETTINGS_STORAGE_CONFIRM,
    STATE_SETTINGS_MODEL,
    STATE_SETTINGS_DIAG,
    STATE_SETTINGS_TOUCH_TEST,
    STATE_TOUCH_CAL,
    STATE_MAIN_NAV,
    STATE_NOTIFICATIONS,
    STATE_STATS_DIST,
    STATE_ABOUT,
    STATE_TEXT_DIAG,
    STATE_ERROR
} app_state_t;

typedef enum {
    SCAN_MODE_STANDARD = 0,
    SCAN_MODE_PRECISION = 1,
    SCAN_MODE_LOW_LIGHT = 2,
    SCAN_MODE_BATCH = 3
} scan_mode_t;

typedef enum {
    RESULT_TAB_DIAGNOSIS = 0,
    RESULT_TAB_TREATMENT = 1,
    RESULT_TAB_DETAILS   = 2
} result_tab_t;

typedef enum {
    UI_EVENT_NONE = 0,
    /* Bottom Nav */
    UI_EVENT_NAV_HOME,
    UI_EVENT_NAV_HISTORY,
    UI_EVENT_NAV_STATS,
    UI_EVENT_NAV_SETTINGS,
    UI_EVENT_NAV_APPS,
    UI_EVENT_NAV_GUIDE,
    UI_EVENT_OPEN_NOTIFICATIONS,
    UI_EVENT_BACK,

    /* Home Screen */
    UI_EVENT_CROP_COTTON,
    UI_EVENT_CROP_TOMATO,
    UI_EVENT_CROP_CHILLI,
    UI_EVENT_CROP_SOYBEAN,
    UI_EVENT_OPEN_TREATMENT_GUIDE,
    UI_EVENT_OPEN_CAMERA_LIGHTING,

    /* Mode Select */
    UI_EVENT_MODE_STANDARD,
    UI_EVENT_MODE_PRECISION,
    UI_EVENT_MODE_LOWLIGHT,
    UI_EVENT_MODE_BATCH,
    UI_EVENT_START_SCAN,

    /* Camera & Lighting */
    UI_EVENT_LED_TOGGLE,
    UI_EVENT_LIGHTING_AUTO_TOGGLE,
    UI_EVENT_LED_SLIDER_25,
    UI_EVENT_LED_SLIDER_50,
    UI_EVENT_LED_SLIDER_75,
    UI_EVENT_LED_SLIDER_100,
    UI_EVENT_CAMERA_PREVIEW,

    /* Scan & Result Actions */
    UI_EVENT_CANCEL_CLICKED,
    UI_EVENT_TAB_DIAGNOSIS,
    UI_EVENT_TAB_TREATMENT,
    UI_EVENT_TAB_DETAILS,
    UI_EVENT_SCAN_AGAIN,
    UI_EVENT_HOME_CLICKED,
    UI_EVENT_RETRY_CLICKED,
    UI_EVENT_BATCH_NEXT,
    UI_EVENT_BATCH_FINISH,

    /* History */
    UI_EVENT_HIST_PREV,
    UI_EVENT_HIST_NEXT,
    UI_EVENT_HIST_FILTER_CROP,
    UI_EVENT_HIST_FILTER_DISEASE,
    UI_EVENT_HIST_ITEM_0,
    UI_EVENT_HIST_ITEM_1,
    UI_EVENT_HIST_ITEM_2,

    /* Treatment Guide */
    UI_EVENT_TG_COTTON,
    UI_EVENT_TG_TOMATO,
    UI_EVENT_TG_CHILLI,
    UI_EVENT_TG_SOYBEAN,
    UI_EVENT_TG_NEXT_DISEASE,

    /* Settings Hub Category Navigation */
    UI_EVENT_SET_CAT_WIFI,
    UI_EVENT_SET_CAT_DISPLAY,
    UI_EVENT_SET_CAT_LANG,
    UI_EVENT_SET_CAT_CAMERA,
    UI_EVENT_SET_CAT_STORAGE,
    UI_EVENT_SET_CAT_MODEL,
    UI_EVENT_SET_CAT_DIAG,
    UI_EVENT_SET_CAT_TOUCH,
    UI_EVENT_SET_CAT_ABOUT,
    UI_EVENT_SETTINGS_NEXT,
    UI_EVENT_SETTINGS_PREV,
    UI_EVENT_STATS_DIST,
    UI_EVENT_SAVE_RESULT,
    UI_EVENT_START_CAL,
    UI_EVENT_CAL_CANCEL,

    /* Wi-Fi Settings Subpage */
    UI_EVENT_WIFI_TOGGLE_ENABLE,
    UI_EVENT_WIFI_SCAN_CLICKED,
    UI_EVENT_WIFI_RESCAN,
    UI_EVENT_WIFI_ADD_NETWORK,
    UI_EVENT_WIFI_MANUAL_SSID,
    UI_EVENT_WIFI_SCAN_ITEM_0,
    UI_EVENT_WIFI_SCAN_ITEM_1,
    UI_EVENT_WIFI_SCAN_ITEM_2,
    UI_EVENT_WIFI_SCAN_ITEM_3,
    UI_EVENT_WIFI_SAVED_0,
    UI_EVENT_WIFI_SAVED_1,
    UI_EVENT_WIFI_SAVED_2,
    UI_EVENT_WIFI_SAVED_3,
    UI_EVENT_WIFI_FORGET_ALL,

    /* Wi-Fi Keyboard Actions */
    UI_EVENT_KB_CHAR_CLICKED,
    UI_EVENT_KB_BACKSPACE,
    UI_EVENT_KB_CLEAR,
    UI_EVENT_KB_TOGGLE_SHIFT,
    UI_EVENT_KB_TOGGLE_MODE,
    UI_EVENT_KB_TOGGLE_NUM,
    UI_EVENT_KB_TOGGLE_SYM,
    UI_EVENT_KB_TOGGLE_MASK,
    UI_EVENT_KB_CONFIRM,
    UI_EVENT_KB_CANCEL,

    /* Display Settings Subpage */
    UI_EVENT_BRIGHT_25,
    UI_EVENT_BRIGHT_50,
    UI_EVENT_BRIGHT_75,
    UI_EVENT_BRIGHT_100,

    /* Language Settings Subpage */
    UI_EVENT_LANG_EN,
    UI_EVENT_LANG_HI,
    UI_EVENT_LANG_MR,

    /* Storage Settings Subpage */
    UI_EVENT_STORAGE_CLEAR_CONFIRM_PROMPT,
    UI_EVENT_STORAGE_CLEAR_EXECUTE,
    UI_EVENT_STORAGE_CLEAR_CANCEL,

    /* Touch Test Screen */
    UI_EVENT_TOUCH_TEST_CLEAR,

    /* General / Diagnostics */
    UI_EVENT_OPEN_TEXT_DIAG,
    UI_EVENT_RESTART_CLICKED
} ui_event_t;

typedef struct {
    bool sd_ok;
    bool model_ok;
    bool gate_model_ok;
    bool camera_ok;
    bool touch_ok;
    bool system_ready;
    size_t free_psram_kb;
    size_t free_internal_kb;
} boot_diagnostics_t;

typedef struct {
    crop_id_t crop;
    scan_mode_t mode;
    int predicted_class;
    char class_name[32];
    bool is_healthy;
    bool is_uncertain;
    float confidence_pct;
    float logits[5];
    uint16_t thumbnail[112 * 112];
    bool thumbnail_valid;
    uint32_t capture_time_ms;
    uint32_t prep_time_ms;
    uint32_t gate_inference_time_ms;
    uint32_t inference_time_ms;
    uint32_t total_time_ms;
    uint32_t inspection_id;
    bool sd_saved;
    char saved_image_path[80];
    char saved_json_path[80];
    char saved_id_str[24];
    char save_feedback[32];
    bool is_saving;
    float mean_luma;
    float spatial_gradient;
    float cotton_gate_prob;
    int precision_accepted;
    int precision_total;
    int precision_agree;
} prediction_data_t;

typedef struct {
    const char *reject_title;
    const char *reject_reason;
    const char *guidance_message;
    bool is_no_leaf;
    bool is_non_cotton;
    bool is_low_light;
    bool is_uncertain;
    float cotton_gate_prob;
    float chlorophyll_ratio;
    float foliage_ratio;
    float spatial_gradient;
    float mean_luma;
    float top_confidence;
    float logit_margin;
    float entropy;
} rejection_data_t;

#define HISTORY_MAX_ITEMS 32
typedef struct {
    uint32_t slot_id;
    crop_id_t crop;
    scan_mode_t mode;
    char class_name[28];
    float confidence_pct;
    uint32_t total_ms;
    bool is_healthy;
    bool is_uncertain;
    bool image_exists;
    char timestamp_str[24];
    char image_path[128];
    char scan_id_str[24];
} history_entry_t;

typedef struct {
    history_entry_t entries[HISTORY_MAX_ITEMS];
    int total_count;
    int filtered_indices[HISTORY_MAX_ITEMS];
    int filtered_count;
    int current_page;
    int selected_index;
    int filter_crop;    /* -1 = All, or crop_id_t */
    int filter_disease; /* -1 = All, or class index */
} history_view_t;

typedef struct {
    int total_inspections;
    int crop_counts[CROP_COUNT];
    int cotton_disease_counts[5]; /* 5 Cotton classes */
    int healthy_count;
    int uncertain_count;
    char last_class_name[28];
    float last_confidence_pct;
} stats_summary_t;

#define BATCH_MAX_ITEMS 16
typedef struct {
    bool active;
    crop_id_t crop;
    int total_scanned;
    int valid_count;
    int rejected_count;
    int class_counts[5];
    uint32_t slot_ids[BATCH_MAX_ITEMS];
    int last_classes[BATCH_MAX_ITEMS];
    float last_confs[BATCH_MAX_ITEMS];
} batch_session_t;

typedef struct {
    bool led_hw_fitted;      /* Hardware-honest: false on MB0184 */
    bool led_on;
    bool auto_lighting;
    uint8_t manual_brightness_pct;
    bool camera_ok;
    bool preview_valid;
    float preview_luma;
    float preview_gradient;
} lighting_state_t;

typedef struct {
    i18n_lang_t language;
    uint8_t backlight_pct;
    bool touch_calibrated;
    bool sd_mounted;
    uint32_t sd_total_mb;
    uint32_t sd_free_mb;
    int total_logs;
    int total_images;
    bool camera_ok;
    bool model_ok;
    const char *firmware_version;
    const char *model_version;
    size_t int_free;
    size_t int_min;
    size_t int_largest_blk;
    size_t ps_free;
    size_t ps_min;
    int reset_reason;
    uint32_t uptime_sec;
    uint8_t settings_page;   /* 0, 1, 2 for Settings 1/3 .. 3/3 */
    uint8_t cal_step;        /* 0..4 for 5-point touch calibration */
} settings_info_t;

typedef struct {
    const char *error_title;
    const char *error_detail;
} error_data_t;

#ifdef __cplusplus
}
#endif
