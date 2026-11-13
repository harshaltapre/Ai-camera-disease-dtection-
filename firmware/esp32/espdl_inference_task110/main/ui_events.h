#ifndef UI_EVENTS_H
#define UI_EVENTS_H

#include "app_state.h"
#include "esp_err.h"

#ifdef __cplusplus
extern "C" {
#endif

esp_err_t ui_events_init(void);
ui_event_t ui_poll_events(app_state_t current_state);
void ui_events_set_active_keyboard(keyboard_state_t *kb);
void ui_events_set_settings_page(uint8_t page);
char ui_events_get_last_kb_char(void);

#ifdef __cplusplus
}
#endif

#endif // UI_EVENTS_H
