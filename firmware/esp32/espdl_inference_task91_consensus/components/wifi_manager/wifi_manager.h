#pragma once

#include "esp_err.h"
#include <stdbool.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef enum {
    WIFI_MANAGER_DISCONNECTED = 0,
    WIFI_MANAGER_CONNECTING,
    WIFI_MANAGER_CONNECTED,
    WIFI_MANAGER_FAILED,
} wifi_manager_state_t;

esp_err_t wifi_manager_init(void);
esp_err_t wifi_manager_set_credentials(const char *ssid, const char *password);
esp_err_t wifi_manager_clear_credentials(void);
bool wifi_manager_has_credentials(void);
wifi_manager_state_t wifi_manager_get_state(void);
const char *wifi_manager_state_name(wifi_manager_state_t state);
bool wifi_manager_is_connected(void);

#ifdef __cplusplus
}
#endif
