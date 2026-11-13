#pragma once
#include <stdint.h>
#include <stddef.h>

typedef enum {
    LANG_EN = 0,
    LANG_HI = 1,
    LANG_MR = 2,
    LANG_COUNT = 3
} i18n_lang_t;

typedef enum {
    STR_APP_TITLE = 0,
    STR_SUBTITLE_ID = 1,
    STR_CROP_COTTON = 2,
    STR_CROP_TOMATO = 3,
    STR_CROP_CHILLI = 4,
    STR_CROP_SOYBEAN = 5,
    STR_COMING_SOON = 6,
    STR_READY = 7,
    STR_NAV_HOME = 8,
    STR_NAV_HISTORY = 9,
    STR_NAV_STATS = 10,
    STR_NAV_SETTINGS = 11,
    STR_MENU_TREATMENT = 12,
    STR_MENU_LIGHTING = 13,
    STR_SELECT_MODE = 14,
    STR_MODE_STANDARD = 15,
    STR_MODE_PRECISION = 16,
    STR_MODE_LOWLIGHT = 17,
    STR_MODE_BATCH = 18,
    STR_TAB_DIAGNOSIS = 19,
    STR_TAB_TREATMENT = 20,
    STR_TAB_DETAILS = 21,
    STR_BTN_SCAN_AGAIN = 22,
    STR_BTN_HOME = 23,
    STR_BTN_RETRY = 24,
    STR_BTN_CANCEL = 25,
    STR_BTN_BACK = 26,
    STR_BTN_START_SCAN = 27,
    STR_DIS_ALTERNARIA = 28,
    STR_DIS_BACTERIAL = 29,
    STR_DIS_FUSARIUM = 30,
    STR_DIS_HEALTHY = 31,
    STR_DIS_VERTICILLIUM = 32,
    STR_DIS_UNCERTAIN = 33,
    STR_NO_LEAF = 34,
    STR_POOR_QUALITY = 35,
    STR_TREAT_UNAVAILABLE = 36,
    STR_AI_DISCLAIMER = 37,
    STR_LANG_EN = 38,
    STR_LANG_HI = 39,
    STR_LANG_MR = 40,
    STR_LANGUAGE = 41,
    STR_BRIGHTNESS = 42,
    STR_SCANNING = 43,
    STR_PROCESSING = 44,
    STR_EMPTY_HISTORY = 45,
    STR_MODEL_NOT_AVAIL = 46,
    STR_ABOUT_TITLE = 47,
    STR_LOADING_MODEL = 48,
    STR_MODEL_VERIFIED = 49,
    STR_LED_NOT_FITTED = 50,
    STR_PREVIEW = 51,
    STR_LIGHTING_AUTO = 52,
    STR_LIGHTING_MANUAL = 53,
    STR_BATCH_SUMMARY = 54,
    STR_NEXT_LEAF = 55,
    STR_FINISH_BATCH = 56,
    STR_STATS_TITLE = 57,
    STR_TOTAL_SCANS = 58,
    STR_HEALTHY_COUNT = 59,
    STR_COUNT = 60
} i18n_str_id_t;

typedef struct {
    uint32_t offset;
    uint16_t width;
    uint8_t height;
} i18n_bitmap_strip_t;

extern const char * const kI18nUtf8[LANG_COUNT][STR_COUNT];
extern const i18n_bitmap_strip_t kI18nDevaStrips[2][STR_COUNT];
extern const uint8_t kI18nDevaBitmapData[];
extern const size_t kI18nDevaBitmapDataSize;
