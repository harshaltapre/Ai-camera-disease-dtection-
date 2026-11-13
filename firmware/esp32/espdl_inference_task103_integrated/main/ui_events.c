#include "ui_events.h"
#include "touch_driver.h"
#include "esp_log.h"
#include <stdio.h>
#include <unistd.h>
#include <fcntl.h>
#include "esp_vfs_dev.h"

static const char *TAG = "ui_events";

/* Button Hitbox Definitions (X_min, Y_min, X_max, Y_max) */
typedef struct {
    uint16_t x0;
    uint16_t y0;
    uint16_t x1;
    uint16_t y1;
} ui_rect_t;

/* Home Screen SCAN Button */
static const ui_rect_t kRectHomeScan = {40, 110, 280, 180};

/* Result / No-Leaf / Retry Screen Action Buttons */
static const ui_rect_t kRectActionRetry = {12, 185, 150, 230};
static const ui_rect_t kRectActionHome  = {170, 185, 308, 230};

/* Error Screen Restart Button */
static const ui_rect_t kRectErrorRestart = {60, 185, 260, 230};

static inline bool point_in_rect(uint16_t x, uint16_t y, const ui_rect_t *r)
{
    return (x >= r->x0 && x <= r->x1 && y >= r->y0 && y <= r->y1);
}

esp_err_t ui_events_init(void)
{
    /* Set stdin to non-blocking so getchar() returns immediately if no key pressed */
    int flags = fcntl(fileno(stdin), F_GETFL);
    flags |= O_NONBLOCK;
    fcntl(fileno(stdin), F_SETFL, flags);

    ESP_LOGI(TAG, "UI Event subsystem initialized: Non-blocking console hotkeys & Touch HAL active");
    ESP_LOGI(TAG, "Console Hotkeys: 'S'=Scan, 'R'=Retry, 'H'=Home, 'Q'=Restart");
    return ESP_OK;
}

ui_event_t ui_poll_events(app_state_t current_state)
{
    /* 1. Poll Serial Console Hotkeys (Primary fallback during hardware bringup) */
    int c = getchar();
    if (c != EOF) {
        if (c == 's' || c == 'S') {
            ESP_LOGI(TAG, "Console Hotkey detected: SCAN ('%c')", (char)c);
            return UI_EVENT_SCAN_CLICKED;
        } else if (c == 'r' || c == 'R') {
            ESP_LOGI(TAG, "Console Hotkey detected: RETRY ('%c')", (char)c);
            return UI_EVENT_RETRY_CLICKED;
        } else if (c == 'h' || c == 'H') {
            ESP_LOGI(TAG, "Console Hotkey detected: HOME ('%c')", (char)c);
            return UI_EVENT_HOME_CLICKED;
        } else if (c == 'q' || c == 'Q') {
            ESP_LOGI(TAG, "Console Hotkey detected: RESTART ('%c')", (char)c);
            return UI_EVENT_RESTART_CLICKED;
        }
    }

    /* 2. Poll Touchscreen Input (HR2046 HAL) */
    if (touch_is_pressed()) {
        touch_point_t pt;
        esp_err_t ret = touch_read_point(&pt);
        if (ret == ESP_OK && pt.is_pressed) {
            ESP_LOGD(TAG, "Touch point read: (%u, %u) in state %d", pt.x, pt.y, (int)current_state);

            switch (current_state) {
                case STATE_HOME:
                    if (point_in_rect(pt.x, pt.y, &kRectHomeScan)) {
                        ESP_LOGI(TAG, "Touch Hit: SCAN LEAF at (%u, %u)", pt.x, pt.y);
                        return UI_EVENT_SCAN_CLICKED;
                    }
                    break;

                case STATE_RESULT_DISEASE:
                case STATE_RESULT_HEALTHY:
                case STATE_NO_LEAF:
                case STATE_RETRY_IMAGE:
                    if (point_in_rect(pt.x, pt.y, &kRectActionRetry)) {
                        ESP_LOGI(TAG, "Touch Hit: RETRY/SCAN AGAIN at (%u, %u)", pt.x, pt.y);
                        return UI_EVENT_RETRY_CLICKED;
                    } else if (point_in_rect(pt.x, pt.y, &kRectActionHome)) {
                        ESP_LOGI(TAG, "Touch Hit: HOME at (%u, %u)", pt.x, pt.y);
                        return UI_EVENT_HOME_CLICKED;
                    }
                    break;

                case STATE_ERROR:
                    if (point_in_rect(pt.x, pt.y, &kRectErrorRestart)) {
                        ESP_LOGI(TAG, "Touch Hit: RESTART at (%u, %u)", pt.x, pt.y);
                        return UI_EVENT_RESTART_CLICKED;
                    }
                    break;

                default:
                    /* Touch ignored during active capture/processing */
                    break;
            }
        }
    }

    return UI_EVENT_NONE;
}
