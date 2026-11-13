#include "ui_events.h"
#include "touch_driver.h"
#include "esp_log.h"
#include <stdio.h>
#include <unistd.h>
#include <fcntl.h>

static const char *TAG = "ui_events";

/* Half-open rectangle [x, x+w), [y, y+h) per Figma Engineering Contract */
typedef struct {
    uint16_t x;
    uint16_t y;
    uint16_t w;
    uint16_t h;
} ui_rect_t;

static inline bool point_in_rect(uint16_t px, uint16_t py, const ui_rect_t *r)
{
    return (px >= r->x && px < (uint16_t)(r->x + r->w) &&
            py >= r->y && py < (uint16_t)(r->y + r->h));
}

/* Shared Figma Footer Navigation Bar (y = 200..240) */
static const ui_rect_t kRectFooterBack   = {  8, 200,  76, 40};
static const ui_rect_t kRectFooterCenter = { 88, 200, 140, 40};
static const ui_rect_t kRectFooterHome   = {236, 200,  76, 40};

/* Figma Home Screen (2:226) */
static const ui_rect_t kRectHomeNewScan  = { 12,  86, 296, 40};
static const ui_rect_t kRectHomeHistory  = { 12, 134, 144, 40};
static const ui_rect_t kRectHomeStats    = {164, 134, 144, 40};
static const ui_rect_t kRectHomeGuide    = {  8, 192,  96, 40};
static const ui_rect_t kRectHomeApps     = {112, 192,  96, 40};
static const ui_rect_t kRectHomeSettings = {216, 192,  96, 40};

/* Standard 2-row and 3-row Figma List Cards (x=12, w=296, h=44) */
static const ui_rect_t kRectRow62  = { 12,  62, 296, 44};
static const ui_rect_t kRectRow106 = { 12, 106, 296, 44};
static const ui_rect_t kRectRow150 = { 12, 150, 296, 44};
static const ui_rect_t kRectRow66  = { 12,  66, 296, 44};
static const ui_rect_t kRectRow112 = { 12, 112, 296, 44};
static const ui_rect_t kRectRow114 = { 12, 114, 296, 44};

/* Scanner Screen (2:325) */
static const ui_rect_t kRectScanCropBtn    = {204,  64, 104, 40};
static const ui_rect_t kRectScanModeBtn    = {204, 112, 104, 40};
static const ui_rect_t kRectScanPreviewBtn = {204, 158, 104, 30};

/* Scan Modes Sub-buttons */
static const ui_rect_t kRectModePrecBtn  = { 12, 164,  93, 30};
static const ui_rect_t kRectModeLowLtBtn = {112, 164,  93, 30};
static const ui_rect_t kRectModeBatchBtn = {212, 164,  96, 30};

/* Diagnosis / Result Action Row (2:557) */
static const ui_rect_t kRectDiagGuide   = { 12, 152,  92, 40};
static const ui_rect_t kRectDiagSave    = {116, 152,  88, 40};
static const ui_rect_t kRectDiagNewScan = {216, 152,  92, 40};

/* Display Brightness Buttons */
static const ui_rect_t kRectBright25  = { 12, 84, 70, 40};
static const ui_rect_t kRectBright50  = { 87, 84, 70, 40};
static const ui_rect_t kRectBright75  = {162, 84, 70, 40};
static const ui_rect_t kRectBright100 = {237, 84, 71, 40};

/* Wi-Fi Subpage Buttons */
static const ui_rect_t kRectWifiToggle = { 12,  64, 144, 32};
static const ui_rect_t kRectWifiHidden = {164,  64, 144, 32};
static const ui_rect_t kRectWifiRow0   = { 12, 104, 296, 44};
static const ui_rect_t kRectWifiRow1   = { 12, 150, 296, 44};

/* Storage Actions */
static const ui_rect_t kRectStorageClear   = { 12, 162, 296, 32};
static const ui_rect_t kRectConfirmCancel  = { 12, 150, 143, 40};
static const ui_rect_t kRectConfirmDelete  = {166, 150, 142, 40};

/* Calibration Cancel Button (3:7705) */
static const ui_rect_t kRectCalCancel = { 88, 152, 144, 40};

static char s_last_kb_char = 0;
static keyboard_state_t *s_active_kb = NULL;
static uint8_t s_settings_page = 0;
static bool s_touch_was_pressed = false;

esp_err_t ui_events_init(void)
{
    int flags = fcntl(fileno(stdin), F_GETFL);
    flags |= O_NONBLOCK;
    fcntl(fileno(stdin), F_SETFL, flags);
    ESP_LOGI(TAG, "PlantCare AI Figma UI Event subsystem initialized");
    return ESP_OK;
}

void ui_events_set_active_keyboard(keyboard_state_t *kb)
{
    s_active_kb = kb;
}

void ui_events_set_settings_page(uint8_t page)
{
    s_settings_page = page % 3;
}

char ui_events_get_last_kb_char(void)
{
    char c = s_last_kb_char;
    s_last_kb_char = 0;
    return c;
}

static ui_event_t handle_keyboard_touch(uint16_t x, uint16_t y)
{
    int key_idx = keyboard_hit_test(x, y);
    if (key_idx < 0) return UI_EVENT_NONE;

    if (s_active_kb) {
        s_active_kb->pressed_key_idx = key_idx;
    }

    int total_keys = 0;
    const keyboard_key_def_t *keys = keyboard_get_key_defs(&total_keys);
    const keyboard_key_def_t *k = &keys[key_idx];
    keyboard_mode_t mode = s_active_kb ? s_active_kb->mode : KB_MODE_LOWER;

    switch (k->type) {
        case KB_KEY_CHAR:
            if (mode == KB_MODE_UPPER) s_last_kb_char = k->char_upper;
            else if (mode == KB_MODE_NUMERIC) s_last_kb_char = k->char_num;
            else if (mode == KB_MODE_SYMBOLS) s_last_kb_char = k->char_sym;
            else s_last_kb_char = k->char_lower;
            return UI_EVENT_KB_CHAR_CLICKED;

        case KB_KEY_SHIFT:     return UI_EVENT_KB_TOGGLE_SHIFT;
        case KB_KEY_BACKSPACE: return UI_EVENT_KB_BACKSPACE;
        case KB_KEY_SPACE:
            s_last_kb_char = ' ';
            return UI_EVENT_KB_CHAR_CLICKED;
        case KB_KEY_CLEAR:     return UI_EVENT_KB_CLEAR;
        case KB_KEY_MODE_NUM:  return UI_EVENT_KB_TOGGLE_NUM;
        case KB_KEY_MODE_SYM:  return UI_EVENT_KB_TOGGLE_SYM;
        case KB_KEY_CONFIRM:   return UI_EVENT_KB_CONFIRM;
        case KB_KEY_CANCEL:    return UI_EVENT_KB_CANCEL;
        case KB_KEY_TOGGLE_MASK: return UI_EVENT_KB_TOGGLE_MASK;
        default:               return UI_EVENT_NONE;
    }
}

ui_event_t ui_poll_events(app_state_t current_state)
{
    int c = getchar();
    if (c != EOF) {
        if (c == 's' || c == 'S') return UI_EVENT_CROP_COTTON;
        if (c == 'r' || c == 'R') return UI_EVENT_RETRY_CLICKED;
        if (c == 'h' || c == 'H') return UI_EVENT_HOME_CLICKED;
        if (c == 'q' || c == 'Q') return UI_EVENT_RESTART_CLICKED;
        if (c == 'c' || c == 'C') return UI_EVENT_CANCEL_CLICKED;
        if (c == 'd' || c == 'D') return UI_EVENT_OPEN_TEXT_DIAG;
        if (c == 'w' || c == 'W') return UI_EVENT_SAVE_RESULT;
        if (c == '1') return UI_EVENT_MODE_STANDARD;
        if (c == '2') return UI_EVENT_MODE_PRECISION;
        if (c == '3') return UI_EVENT_MODE_LOWLIGHT;
        if (c == '4') return UI_EVENT_MODE_BATCH;
        if (c == ' ' || c == '\n' || c == '\r') return UI_EVENT_START_SCAN;
    }

    if (touch_is_pressed()) {
        touch_point_t pt = {0};
        esp_err_t terr = touch_read_point(&pt);
        if (terr == ESP_OK && pt.is_pressed) {
            if (s_touch_was_pressed) {
                return UI_EVENT_NONE; /* Debounce until release across all screens */
            }
            s_touch_was_pressed = true;
            ESP_LOGI(TAG, "Touch press: x=%u y=%u (raw_x=%u raw_y=%u) state=%d",
                     pt.x, pt.y, pt.raw_x, pt.raw_y, (int)current_state);

            if (current_state == STATE_SETTINGS_WIFI_KEYBOARD) {
                if (pt.y < 24 && pt.x < 90) {
                    return UI_EVENT_KB_CANCEL; /* Top-left "< Cancel" in status bar */
                }
                return handle_keyboard_touch(pt.x, pt.y);
            }

            if (current_state == STATE_TOUCH_CAL) {
                if (point_in_rect(pt.x, pt.y, &kRectCalCancel)) {
                    return UI_EVENT_CAL_CANCEL;
                }
                return UI_EVENT_NONE;
            }

            switch (current_state) {
                case STATE_HOME:
                    if (point_in_rect(pt.x, pt.y, &kRectHomeNewScan))  return UI_EVENT_OPEN_CAMERA_LIGHTING;
                    if (point_in_rect(pt.x, pt.y, &kRectHomeHistory))  return UI_EVENT_NAV_HISTORY;
                    if (point_in_rect(pt.x, pt.y, &kRectHomeStats))    return UI_EVENT_NAV_STATS;
                    if (point_in_rect(pt.x, pt.y, &kRectHomeGuide))    return UI_EVENT_OPEN_TREATMENT_GUIDE;
                    if (point_in_rect(pt.x, pt.y, &kRectHomeApps))     return UI_EVENT_NAV_APPS;
                    if (point_in_rect(pt.x, pt.y, &kRectHomeSettings)) return UI_EVENT_NAV_SETTINGS;
                    break;

                case STATE_MAIN_NAV:
                    if (point_in_rect(pt.x, pt.y, &kRectRow66))        return UI_EVENT_OPEN_TREATMENT_GUIDE;
                    if (point_in_rect(pt.x, pt.y, &kRectRow112))       return UI_EVENT_SET_CAT_STORAGE;
                    if (point_in_rect(pt.x, pt.y, &kRectFooterCenter)) return UI_EVENT_OPEN_NOTIFICATIONS;
                    if (point_in_rect(pt.x, pt.y, &kRectFooterBack) ||
                        point_in_rect(pt.x, pt.y, &kRectFooterHome))   return UI_EVENT_HOME_CLICKED;
                    break;

                case STATE_NOTIFICATIONS:
                    if (point_in_rect(pt.x, pt.y, &kRectFooterBack))   return UI_EVENT_NAV_APPS;
                    if (point_in_rect(pt.x, pt.y, &kRectFooterHome))   return UI_EVENT_HOME_CLICKED;
                    break;

                case STATE_CROP_LOAD:
                    if (point_in_rect(pt.x, pt.y, &kRectRow66))        return UI_EVENT_OPEN_CAMERA_LIGHTING;
                    if (point_in_rect(pt.x, pt.y, &kRectFooterBack))   return UI_EVENT_OPEN_CAMERA_LIGHTING;
                    if (point_in_rect(pt.x, pt.y, &kRectFooterHome))   return UI_EVENT_HOME_CLICKED;
                    break;

                case STATE_MODE_SELECT:
                    if (point_in_rect(pt.x, pt.y, &kRectRow66))        return UI_EVENT_MODE_STANDARD;
                    if (point_in_rect(pt.x, pt.y, &kRectModePrecBtn))  return UI_EVENT_MODE_PRECISION;
                    if (point_in_rect(pt.x, pt.y, &kRectModeLowLtBtn)) return UI_EVENT_MODE_LOWLIGHT;
                    if (point_in_rect(pt.x, pt.y, &kRectModeBatchBtn)) return UI_EVENT_MODE_BATCH;
                    if (point_in_rect(pt.x, pt.y, &kRectFooterCenter) ||
                        point_in_rect(pt.x, pt.y, &kRectFooterBack))   return UI_EVENT_OPEN_CAMERA_LIGHTING;
                    if (point_in_rect(pt.x, pt.y, &kRectFooterHome))   return UI_EVENT_HOME_CLICKED;
                    break;

                case STATE_CAMERA_LIGHTING:
                    if (point_in_rect(pt.x, pt.y, &kRectScanCropBtn))    return UI_EVENT_CROP_COTTON;
                    if (point_in_rect(pt.x, pt.y, &kRectScanModeBtn))    return UI_EVENT_MODE_STANDARD;
                    if (point_in_rect(pt.x, pt.y, &kRectScanPreviewBtn)) return UI_EVENT_CAMERA_PREVIEW;
                    if (point_in_rect(pt.x, pt.y, &kRectFooterCenter))   return UI_EVENT_START_SCAN;
                    if (point_in_rect(pt.x, pt.y, &kRectFooterBack) ||
                        point_in_rect(pt.x, pt.y, &kRectFooterHome))     return UI_EVENT_HOME_CLICKED;
                    break;

                case STATE_CAPTURING:
                case STATE_PROCESSING:
                    if (point_in_rect(pt.x, pt.y, &kRectFooterCenter) ||
                        point_in_rect(pt.x, pt.y, &kRectFooterBack))   return UI_EVENT_CANCEL_CLICKED;
                    if (point_in_rect(pt.x, pt.y, &kRectFooterHome))   return UI_EVENT_HOME_CLICKED;
                    break;

                case STATE_RESULT:
                    if (point_in_rect(pt.x, pt.y, &kRectDiagGuide))    return UI_EVENT_TAB_TREATMENT;
                    if (point_in_rect(pt.x, pt.y, &kRectDiagSave))     return UI_EVENT_SAVE_RESULT;
                    if (point_in_rect(pt.x, pt.y, &kRectDiagNewScan))  return UI_EVENT_SCAN_AGAIN;
                    if (point_in_rect(pt.x, pt.y, &kRectFooterBack))   return UI_EVENT_TAB_DIAGNOSIS;
                    if (point_in_rect(pt.x, pt.y, &kRectFooterHome))   return UI_EVENT_HOME_CLICKED;
                    break;

                case STATE_BATCH_SUMMARY:
                    if (point_in_rect(pt.x, pt.y, &kRectFooterCenter)) return UI_EVENT_SCAN_AGAIN;
                    if (point_in_rect(pt.x, pt.y, &kRectFooterBack) ||
                        point_in_rect(pt.x, pt.y, &kRectFooterHome))   return UI_EVENT_HOME_CLICKED;
                    break;

                case STATE_REJECT:
                    if (point_in_rect(pt.x, pt.y, &kRectFooterCenter)) return UI_EVENT_RETRY_CLICKED;
                    if (point_in_rect(pt.x, pt.y, &kRectFooterBack))   return UI_EVENT_OPEN_CAMERA_LIGHTING;
                    if (point_in_rect(pt.x, pt.y, &kRectFooterHome))   return UI_EVENT_HOME_CLICKED;
                    break;

                case STATE_HISTORY:
                    if (point_in_rect(pt.x, pt.y, &kRectRow66))        return UI_EVENT_HIST_ITEM_0;
                    if (point_in_rect(pt.x, pt.y, &kRectRow114))       return UI_EVENT_HIST_ITEM_1;
                    if (point_in_rect(pt.x, pt.y, &kRectFooterCenter)) return UI_EVENT_HIST_FILTER_DISEASE;
                    if (point_in_rect(pt.x, pt.y, &kRectFooterBack))   return UI_EVENT_HIST_NEXT;
                    if (point_in_rect(pt.x, pt.y, &kRectFooterHome))   return UI_EVENT_HOME_CLICKED;
                    break;

                case STATE_HISTORY_DETAIL:
                    if (point_in_rect(pt.x, pt.y, &kRectFooterBack))   return UI_EVENT_NAV_HISTORY;
                    if (point_in_rect(pt.x, pt.y, &kRectFooterHome))   return UI_EVENT_HOME_CLICKED;
                    break;

                case STATE_STATS:
                    if (point_in_rect(pt.x, pt.y, &kRectFooterCenter)) return UI_EVENT_STATS_DIST;
                    if (point_in_rect(pt.x, pt.y, &kRectFooterBack) ||
                        point_in_rect(pt.x, pt.y, &kRectFooterHome))   return UI_EVENT_HOME_CLICKED;
                    break;

                case STATE_STATS_DIST:
                    if (point_in_rect(pt.x, pt.y, &kRectFooterBack))   return UI_EVENT_NAV_STATS;
                    if (point_in_rect(pt.x, pt.y, &kRectFooterHome))   return UI_EVENT_HOME_CLICKED;
                    break;

                case STATE_TREATMENT_GUIDE:
                    if (point_in_rect(pt.x, pt.y, &kRectFooterCenter)) return UI_EVENT_TG_NEXT_DISEASE;
                    if (point_in_rect(pt.x, pt.y, &kRectFooterBack) ||
                        point_in_rect(pt.x, pt.y, &kRectFooterHome))   return UI_EVENT_HOME_CLICKED;
                    break;

                case STATE_SETTINGS_HUB:
                    if (s_settings_page == 0) {
                        if (point_in_rect(pt.x, pt.y, &kRectRow62))  return UI_EVENT_SET_CAT_WIFI;
                        if (point_in_rect(pt.x, pt.y, &kRectRow106)) return UI_EVENT_SET_CAT_DISPLAY;
                        if (point_in_rect(pt.x, pt.y, &kRectRow150)) return UI_EVENT_SET_CAT_LANG;
                        if (point_in_rect(pt.x, pt.y, &kRectFooterCenter)) return UI_EVENT_SETTINGS_NEXT;
                        if (point_in_rect(pt.x, pt.y, &kRectFooterBack) ||
                            point_in_rect(pt.x, pt.y, &kRectFooterHome)) return UI_EVENT_HOME_CLICKED;
                    } else if (s_settings_page == 1) {
                        if (point_in_rect(pt.x, pt.y, &kRectRow62))  return UI_EVENT_SET_CAT_CAMERA;
                        if (point_in_rect(pt.x, pt.y, &kRectRow106)) return UI_EVENT_SET_CAT_MODEL;
                        if (point_in_rect(pt.x, pt.y, &kRectRow150)) return UI_EVENT_SET_CAT_STORAGE;
                        if (point_in_rect(pt.x, pt.y, &kRectFooterCenter)) return UI_EVENT_SETTINGS_NEXT;
                        if (point_in_rect(pt.x, pt.y, &kRectFooterBack))   return UI_EVENT_SETTINGS_PREV;
                        if (point_in_rect(pt.x, pt.y, &kRectFooterHome))   return UI_EVENT_HOME_CLICKED;
                    } else {
                        if (point_in_rect(pt.x, pt.y, &kRectRow62))  return UI_EVENT_SET_CAT_DIAG;
                        if (point_in_rect(pt.x, pt.y, &kRectRow106)) return UI_EVENT_SET_CAT_TOUCH;
                        if (point_in_rect(pt.x, pt.y, &kRectRow150)) return UI_EVENT_SET_CAT_ABOUT;
                        if (point_in_rect(pt.x, pt.y, &kRectFooterCenter)) return UI_EVENT_SETTINGS_NEXT;
                        if (point_in_rect(pt.x, pt.y, &kRectFooterBack))   return UI_EVENT_SETTINGS_PREV;
                        if (point_in_rect(pt.x, pt.y, &kRectFooterHome))   return UI_EVENT_HOME_CLICKED;
                    }
                    break;

                case STATE_SETTINGS_WIFI:
                    if (point_in_rect(pt.x, pt.y, &kRectWifiToggle))   return UI_EVENT_WIFI_TOGGLE_ENABLE;
                    if (point_in_rect(pt.x, pt.y, &kRectWifiHidden))   return UI_EVENT_WIFI_ADD_NETWORK;
                    if (point_in_rect(pt.x, pt.y, &kRectWifiRow0))     return UI_EVENT_WIFI_SCAN_ITEM_0;
                    if (point_in_rect(pt.x, pt.y, &kRectWifiRow1))     return UI_EVENT_WIFI_SCAN_ITEM_1;
                    if (point_in_rect(pt.x, pt.y, &kRectFooterCenter)) return UI_EVENT_WIFI_RESCAN;
                    if (point_in_rect(pt.x, pt.y, &kRectFooterBack))   return UI_EVENT_NAV_SETTINGS;
                    if (point_in_rect(pt.x, pt.y, &kRectFooterHome))   return UI_EVENT_HOME_CLICKED;
                    break;

                case STATE_SETTINGS_DISPLAY:
                    if (point_in_rect(pt.x, pt.y, &kRectBright25))     return UI_EVENT_BRIGHT_25;
                    if (point_in_rect(pt.x, pt.y, &kRectBright50))     return UI_EVENT_BRIGHT_50;
                    if (point_in_rect(pt.x, pt.y, &kRectBright75))     return UI_EVENT_BRIGHT_75;
                    if (point_in_rect(pt.x, pt.y, &kRectBright100))    return UI_EVENT_BRIGHT_100;
                    if (point_in_rect(pt.x, pt.y, &kRectFooterBack))   return UI_EVENT_NAV_SETTINGS;
                    if (point_in_rect(pt.x, pt.y, &kRectFooterHome))   return UI_EVENT_HOME_CLICKED;
                    break;

                case STATE_SETTINGS_LANG:
                    if (point_in_rect(pt.x, pt.y, &kRectRow62))        return UI_EVENT_LANG_EN;
                    if (point_in_rect(pt.x, pt.y, &kRectRow106))       return UI_EVENT_LANG_HI;
                    if (point_in_rect(pt.x, pt.y, &kRectRow150))       return UI_EVENT_LANG_MR;
                    if (point_in_rect(pt.x, pt.y, &kRectFooterBack))   return UI_EVENT_NAV_SETTINGS;
                    if (point_in_rect(pt.x, pt.y, &kRectFooterHome))   return UI_EVENT_HOME_CLICKED;
                    break;

                case STATE_SETTINGS_STORAGE:
                    if (point_in_rect(pt.x, pt.y, &kRectStorageClear)) return UI_EVENT_STORAGE_CLEAR_CONFIRM_PROMPT;
                    if (point_in_rect(pt.x, pt.y, &kRectFooterBack))   return UI_EVENT_NAV_SETTINGS;
                    if (point_in_rect(pt.x, pt.y, &kRectFooterHome))   return UI_EVENT_HOME_CLICKED;
                    break;

                case STATE_SETTINGS_STORAGE_CONFIRM:
                    if (point_in_rect(pt.x, pt.y, &kRectConfirmCancel)) return UI_EVENT_STORAGE_CLEAR_CANCEL;
                    if (point_in_rect(pt.x, pt.y, &kRectConfirmDelete)) return UI_EVENT_STORAGE_CLEAR_EXECUTE;
                    if (point_in_rect(pt.x, pt.y, &kRectFooterBack))    return UI_EVENT_STORAGE_CLEAR_CANCEL;
                    if (point_in_rect(pt.x, pt.y, &kRectFooterHome))    return UI_EVENT_HOME_CLICKED;
                    break;

                case STATE_SETTINGS_CAMERA:
                    if (point_in_rect(pt.x, pt.y, &kRectFooterCenter)) return UI_EVENT_OPEN_CAMERA_LIGHTING;
                    if (point_in_rect(pt.x, pt.y, &kRectFooterBack))   return UI_EVENT_NAV_SETTINGS;
                    if (point_in_rect(pt.x, pt.y, &kRectFooterHome))   return UI_EVENT_HOME_CLICKED;
                    break;

                case STATE_SETTINGS_MODEL:
                case STATE_SETTINGS_DIAG:
                case STATE_ABOUT:
                case STATE_TEXT_DIAG:
                    if (point_in_rect(pt.x, pt.y, &kRectFooterBack))   return UI_EVENT_NAV_SETTINGS;
                    if (point_in_rect(pt.x, pt.y, &kRectFooterHome))   return UI_EVENT_HOME_CLICKED;
                    break;

                case STATE_SETTINGS_TOUCH_TEST:
                    if (point_in_rect(pt.x, pt.y, &kRectFooterCenter)) return UI_EVENT_START_CAL;
                    if (point_in_rect(pt.x, pt.y, &kRectFooterBack))   return UI_EVENT_NAV_SETTINGS;
                    if (point_in_rect(pt.x, pt.y, &kRectFooterHome))   return UI_EVENT_HOME_CLICKED;
                    break;

                case STATE_ERROR:
                    if (point_in_rect(pt.x, pt.y, &kRectFooterCenter)) return UI_EVENT_RESTART_CLICKED;
                    break;

                default:
                    break;
            }
        } else {
            static uint32_t s_err_cnt = 0;
            if ((s_err_cnt++ % 25) == 0) {
                ESP_LOGW(TAG, "Touch IRQ active but touch_read_point failed: %s (raw_x=%u raw_y=%u)",
                         esp_err_to_name(terr), pt.raw_x, pt.raw_y);
            }
            s_touch_was_pressed = false;
        }
    } else {
        s_touch_was_pressed = false;
        if (s_active_kb) {
            s_active_kb->pressed_key_idx = -1;
        }
    }

    return UI_EVENT_NONE;
}
