#ifndef UI_EVENTS_H
#define UI_EVENTS_H

#include "app_state.h"
#include "esp_err.h"

#ifdef __cplusplus
extern "C" {
#endif

/**
 * @brief Initialize UI event subsystem (configures non-blocking console UART & touch HAL)
 *
 * @return esp_err_t ESP_OK on success
 */
esp_err_t ui_events_init(void);

/**
 * @brief Poll for user input events (non-blocking)
 *
 * Checks both:
 * 1. Serial console hotkeys ('s'=Scan, 'r'=Retry, 'h'=Home, 'q'=Restart)
 * 2. Touchscreen hitboxes mapped to active state buttons
 *
 * @param current_state Currently displayed UI screen state
 * @return ui_event_t Abstracted UI event or UI_EVENT_NONE
 */
ui_event_t ui_poll_events(app_state_t current_state);

#ifdef __cplusplus
}
#endif

#endif // UI_EVENTS_H
