#include "ui_events.h"
#include "touch_driver.h"
#include "esp_log.h"
#include <stdio.h>
#include <unistd.h>
#include <fcntl.h>

static const char *TAG = "ui_events";

typedef struct {
    uint16_t x0;
    uint16_t y0;
    uint16_t x1;
    uint16_t y1;
} ui_rect_t;

/* Bottom Navigation Bar (4 tabs across y = 204..239) */
static const ui_rect_t kRectNavHome     = {  0, 204,  79, 239};
static const ui_rect_t kRectNavHistory  = { 80, 204, 159, 239};
static const ui_rect_t kRectNavStats    = {160, 204, 239, 239};
static const ui_rect_t kRectNavSettings = {240, 204, 319, 239};

/* Home Crop Cards (2x2) & Quick Links */
static const ui_rect_t kRectCropCotton  = { 12,  50, 156,  96};
static const ui_rect_t kRectCropTomato  = {164,  50, 308,  96};
static const ui_rect_t kRectCropChilli  = { 12, 102, 156, 148};
static const ui_rect_t kRectCropSoybean = {164, 102, 308, 148};
static const ui_rect_t kRectHomeTreat   = { 12, 154, 156, 196};
static const ui_rect_t kRectHomeCamLed  = {164, 154, 308, 196};

/* Mode Select Screen (2x2 + bottom bar) */
static const ui_rect_t kRectModeStd     = { 12,  38, 156, 112};
static const ui_rect_t kRectModePrec    = {164,  38, 308, 112};
static const ui_rect_t kRectModeLowLt   = { 12, 120, 156, 190};
static const ui_rect_t kRectModeBatch   = {164, 120, 308, 190};

/* Camera & Lighting Screen */
static const ui_rect_t kRectLedToggle   = {136,  78, 218, 106};
static const ui_rect_t kRectLightAuto   = {224,  78, 304, 106};
static const ui_rect_t kRectLed25       = {136, 114, 175, 142};
static const ui_rect_t kRectLed50       = {179, 114, 218, 142};
static const ui_rect_t kRectLed75       = {222, 114, 261, 142};
static const ui_rect_t kRectLed100      = {265, 114, 304, 142};
static const ui_rect_t kRectCamPreview  = {136, 150, 304, 186};

/* Scan Cancel */
static const ui_rect_t kRectScanCancel  = {180, 192, 304, 232};

/* Result 3-Tab Strip */
static const ui_rect_t kRectTabDiag     = {  8,  34, 108,  62};
static const ui_rect_t kRectTabTreat    = {110,  34, 210,  62};
static const ui_rect_t kRectTabDetails  = {212,  34, 312,  62};

/* Shared Bottom Dual Action Buttons (Result / Reject / Mode / Lighting / Detail / TG / About) */
static const ui_rect_t kRectBtnLeft     = { 12, 192, 154, 232};
static const ui_rect_t kRectBtnRight    = {166, 192, 308, 232};

/* History Pagination, Filters & 3 Cards */
static const ui_rect_t kRectHistPrev    = {196,   4, 252,  30};
static const ui_rect_t kRectHistNext    = {258,   4, 314,  30};
static const ui_rect_t kRectHistFiltC   = { 12,  34, 154,  58};
static const ui_rect_t kRectHistFiltD   = {166,  34, 308,  58};
static const ui_rect_t kRectHistItem0   = { 12,  62, 308, 100};
static const ui_rect_t kRectHistItem1   = { 12, 104, 308, 142};
static const ui_rect_t kRectHistItem2   = { 12, 146, 308, 184};

/* Treatment Guide Crop Pills & Next Disease */
static const ui_rect_t kRectTgNext      = {240,   4, 312,  30};
static const ui_rect_t kRectTgCotton    = { 12,  36,  83,  62};
static const ui_rect_t kRectTgTomato    = { 87,  36, 158,  62};
static const ui_rect_t kRectTgChilli    = {162,  36, 233,  62};
static const ui_rect_t kRectTgSoybean   = {237,  36, 308,  62};

/* Settings Language & Brightness Pills + About */
static const ui_rect_t kRectLangEn      = { 16,  48, 108,  76};
static const ui_rect_t kRectLangHi      = {114,  48, 206,  76};
static const ui_rect_t kRectLangMr      = {212,  48, 304,  76};
static const ui_rect_t kRectBright25    = { 16,  92,  84, 120};
static const ui_rect_t kRectBright50    = { 89,  92, 157, 120};
static const ui_rect_t kRectBright75    = {162,  92, 230, 120};
static const ui_rect_t kRectBright100   = {235,  92, 304, 120};
static const ui_rect_t kRectTextDiagBtn = {110, 166, 204, 192};
static const ui_rect_t kRectAboutBtn    = {210, 166, 304, 192};

/* Error Screen Restart Button */
static const ui_rect_t kRectErrorRestart = {60, 190, 260, 232};

static inline bool point_in_rect(uint16_t x, uint16_t y, const ui_rect_t *r)
{
    return (x >= r->x0 && x <= r->x1 && y >= r->y0 && y <= r->y1);
}

esp_err_t ui_events_init(void)
{
    int flags = fcntl(fileno(stdin), F_GETFL);
    flags |= O_NONBLOCK;
    fcntl(fileno(stdin), F_SETFL, flags);
    ESP_LOGI(TAG, "PlantCare AI UI Event subsystem initialized");
    return ESP_OK;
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
    }

    if (touch_is_pressed()) {
        touch_point_t pt;
        if (touch_read_point(&pt) == ESP_OK && pt.is_pressed) {
            /* Shared Bottom Navigation Bar */
            if (current_state == STATE_HOME ||
                current_state == STATE_HISTORY ||
                current_state == STATE_STATS ||
                current_state == STATE_SETTINGS) {
                if (point_in_rect(pt.x, pt.y, &kRectNavHome))     return UI_EVENT_NAV_HOME;
                if (point_in_rect(pt.x, pt.y, &kRectNavHistory))  return UI_EVENT_NAV_HISTORY;
                if (point_in_rect(pt.x, pt.y, &kRectNavStats))    return UI_EVENT_NAV_STATS;
                if (point_in_rect(pt.x, pt.y, &kRectNavSettings)) return UI_EVENT_NAV_SETTINGS;
            }

            switch (current_state) {
                case STATE_HOME:
                    if (point_in_rect(pt.x, pt.y, &kRectCropCotton))  return UI_EVENT_CROP_COTTON;
                    if (point_in_rect(pt.x, pt.y, &kRectCropTomato))  return UI_EVENT_CROP_TOMATO;
                    if (point_in_rect(pt.x, pt.y, &kRectCropChilli))  return UI_EVENT_CROP_CHILLI;
                    if (point_in_rect(pt.x, pt.y, &kRectCropSoybean)) return UI_EVENT_CROP_SOYBEAN;
                    if (point_in_rect(pt.x, pt.y, &kRectHomeTreat))   return UI_EVENT_OPEN_TREATMENT_GUIDE;
                    if (point_in_rect(pt.x, pt.y, &kRectHomeCamLed))  return UI_EVENT_OPEN_CAMERA_LIGHTING;
                    break;

                case STATE_CROP_LOAD:
                    if (point_in_rect(pt.x, pt.y, &kRectBtnLeft) ||
                        point_in_rect(pt.x, pt.y, &kRectBtnRight)) {
                        return UI_EVENT_HOME_CLICKED;
                    }
                    break;

                case STATE_MODE_SELECT:
                    if (point_in_rect(pt.x, pt.y, &kRectModeStd))   return UI_EVENT_MODE_STANDARD;
                    if (point_in_rect(pt.x, pt.y, &kRectModePrec))  return UI_EVENT_MODE_PRECISION;
                    if (point_in_rect(pt.x, pt.y, &kRectModeLowLt)) return UI_EVENT_MODE_LOWLIGHT;
                    if (point_in_rect(pt.x, pt.y, &kRectModeBatch)) return UI_EVENT_MODE_BATCH;
                    if (point_in_rect(pt.x, pt.y, &kRectBtnLeft))   return UI_EVENT_HOME_CLICKED;
                    if (point_in_rect(pt.x, pt.y, &kRectBtnRight))  return UI_EVENT_OPEN_CAMERA_LIGHTING;
                    break;

                case STATE_CAMERA_LIGHTING:
                    if (point_in_rect(pt.x, pt.y, &kRectLedToggle))  return UI_EVENT_LED_TOGGLE;
                    if (point_in_rect(pt.x, pt.y, &kRectLightAuto))  return UI_EVENT_LIGHTING_AUTO_TOGGLE;
                    if (point_in_rect(pt.x, pt.y, &kRectLed25))      return UI_EVENT_LED_SLIDER_25;
                    if (point_in_rect(pt.x, pt.y, &kRectLed50))      return UI_EVENT_LED_SLIDER_50;
                    if (point_in_rect(pt.x, pt.y, &kRectLed75))      return UI_EVENT_LED_SLIDER_75;
                    if (point_in_rect(pt.x, pt.y, &kRectLed100))     return UI_EVENT_LED_SLIDER_100;
                    if (point_in_rect(pt.x, pt.y, &kRectCamPreview)) return UI_EVENT_CAMERA_PREVIEW;
                    if (point_in_rect(pt.x, pt.y, &kRectBtnLeft))    return UI_EVENT_HOME_CLICKED;
                    if (point_in_rect(pt.x, pt.y, &kRectBtnRight))   return UI_EVENT_START_SCAN;
                    break;

                case STATE_CAPTURING:
                case STATE_PROCESSING:
                    if (point_in_rect(pt.x, pt.y, &kRectScanCancel)) return UI_EVENT_CANCEL_CLICKED;
                    break;

                case STATE_RESULT:
                    if (point_in_rect(pt.x, pt.y, &kRectTabDiag))    return UI_EVENT_TAB_DIAGNOSIS;
                    if (point_in_rect(pt.x, pt.y, &kRectTabTreat))   return UI_EVENT_TAB_TREATMENT;
                    if (point_in_rect(pt.x, pt.y, &kRectTabDetails)) return UI_EVENT_TAB_DETAILS;
                    if (point_in_rect(pt.x, pt.y, &kRectBtnLeft))    return UI_EVENT_SCAN_AGAIN;
                    if (point_in_rect(pt.x, pt.y, &kRectBtnRight))   return UI_EVENT_HOME_CLICKED;
                    break;

                case STATE_BATCH_SUMMARY:
                    if (point_in_rect(pt.x, pt.y, &kRectBtnLeft))  return UI_EVENT_SCAN_AGAIN;
                    if (point_in_rect(pt.x, pt.y, &kRectBtnRight)) return UI_EVENT_HOME_CLICKED;
                    break;

                case STATE_REJECT:
                    if (point_in_rect(pt.x, pt.y, &kRectBtnLeft))  return UI_EVENT_RETRY_CLICKED;
                    if (point_in_rect(pt.x, pt.y, &kRectBtnRight)) return UI_EVENT_HOME_CLICKED;
                    break;

                case STATE_HISTORY:
                    if (point_in_rect(pt.x, pt.y, &kRectHistPrev))  return UI_EVENT_HIST_PREV;
                    if (point_in_rect(pt.x, pt.y, &kRectHistNext))  return UI_EVENT_HIST_NEXT;
                    if (point_in_rect(pt.x, pt.y, &kRectHistFiltC)) return UI_EVENT_HIST_FILTER_CROP;
                    if (point_in_rect(pt.x, pt.y, &kRectHistFiltD)) return UI_EVENT_HIST_FILTER_DISEASE;
                    if (point_in_rect(pt.x, pt.y, &kRectHistItem0)) return UI_EVENT_HIST_ITEM_0;
                    if (point_in_rect(pt.x, pt.y, &kRectHistItem1)) return UI_EVENT_HIST_ITEM_1;
                    if (point_in_rect(pt.x, pt.y, &kRectHistItem2)) return UI_EVENT_HIST_ITEM_2;
                    break;

                case STATE_HISTORY_DETAIL:
                    if (point_in_rect(pt.x, pt.y, &kRectBtnLeft))  return UI_EVENT_NAV_HISTORY;
                    if (point_in_rect(pt.x, pt.y, &kRectBtnRight)) return UI_EVENT_HOME_CLICKED;
                    break;

                case STATE_TREATMENT_GUIDE:
                    if (point_in_rect(pt.x, pt.y, &kRectTgNext))    return UI_EVENT_TG_NEXT_DISEASE;
                    if (point_in_rect(pt.x, pt.y, &kRectTgCotton))  return UI_EVENT_TG_COTTON;
                    if (point_in_rect(pt.x, pt.y, &kRectTgTomato))  return UI_EVENT_TG_TOMATO;
                    if (point_in_rect(pt.x, pt.y, &kRectTgChilli))  return UI_EVENT_TG_CHILLI;
                    if (point_in_rect(pt.x, pt.y, &kRectTgSoybean)) return UI_EVENT_TG_SOYBEAN;
                    if (point_in_rect(pt.x, pt.y, &kRectBtnRight) ||
                        point_in_rect(pt.x, pt.y, &kRectBtnLeft)) {
                        return UI_EVENT_HOME_CLICKED;
                    }
                    break;

                case STATE_SETTINGS:
                    if (point_in_rect(pt.x, pt.y, &kRectLangEn))    return UI_EVENT_LANG_EN;
                    if (point_in_rect(pt.x, pt.y, &kRectLangHi))    return UI_EVENT_LANG_HI;
                    if (point_in_rect(pt.x, pt.y, &kRectLangMr))    return UI_EVENT_LANG_MR;
                    if (point_in_rect(pt.x, pt.y, &kRectBright25))  return UI_EVENT_BRIGHT_25;
                    if (point_in_rect(pt.x, pt.y, &kRectBright50))  return UI_EVENT_BRIGHT_50;
                    if (point_in_rect(pt.x, pt.y, &kRectBright75))  return UI_EVENT_BRIGHT_75;
                    if (point_in_rect(pt.x, pt.y, &kRectBright100)) return UI_EVENT_BRIGHT_100;
                    if (point_in_rect(pt.x, pt.y, &kRectTextDiagBtn)) return UI_EVENT_OPEN_TEXT_DIAG;
                    if (point_in_rect(pt.x, pt.y, &kRectAboutBtn))     return UI_EVENT_OPEN_ABOUT;
                    break;

                case STATE_ABOUT:
                case STATE_TEXT_DIAG:
                    if (point_in_rect(pt.x, pt.y, &kRectBtnLeft))  return UI_EVENT_NAV_SETTINGS;
                    if (point_in_rect(pt.x, pt.y, &kRectBtnRight)) return UI_EVENT_HOME_CLICKED;
                    break;

                case STATE_ERROR:
                    if (point_in_rect(pt.x, pt.y, &kRectErrorRestart)) return UI_EVENT_RESTART_CLICKED;
                    break;

                default:
                    break;
            }
        }
    }

    return UI_EVENT_NONE;
}
