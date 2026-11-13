#pragma once

#include <stdint.h>
#include <stdbool.h>
#include "esp_err.h"

#ifdef __cplusplus
extern "C" {
#endif

#define WIFI_MAX_SAVED_NETWORKS 4
#define WIFI_MAX_SCAN_RESULTS   8
#define WIFI_SSID_MAX_LEN       32
#define WIFI_PASS_MAX_LEN       64

typedef enum {
    WIFI_STATE_DISABLED = 0,
    WIFI_STATE_DISCONNECTED,
    WIFI_STATE_SCANNING,
    WIFI_STATE_CONNECTING,
    WIFI_STATE_CONNECTED,
    WIFI_STATE_FAILED
} wifi_manager_state_t;

typedef enum {
    WIFI_SCAN_IDLE = 0,
    WIFI_SCAN_RUNNING,
    WIFI_SCAN_COMPLETED,
    WIFI_SCAN_FAILED
} wifi_scan_state_t;

typedef struct {
    char ssid[WIFI_SSID_MAX_LEN + 1];
    char password[WIFI_PASS_MAX_LEN + 1];
    uint8_t priority;
    bool in_use;
} wifi_saved_network_t;

typedef struct {
    char ssid[WIFI_SSID_MAX_LEN + 1];
    int8_t rssi;
    uint8_t authmode;
    uint8_t signal_quality; /* 0..100% */
} wifi_scan_result_t;

typedef struct {
    bool enabled;
    wifi_manager_state_t state;
    wifi_scan_state_t scan_state;
    char connected_ssid[WIFI_SSID_MAX_LEN + 1];
    int8_t connected_rssi;
    char ip_addr_str[16];
    char last_error[32];    /* Meaningful error description */
    uint8_t disconnect_reason;
    int saved_count;
    wifi_saved_network_t saved[WIFI_MAX_SAVED_NETWORKS];
    int scan_count;
    wifi_scan_result_t scan_results[WIFI_MAX_SCAN_RESULTS];
} wifi_manager_status_t;

esp_err_t wifi_manager_init(void);
esp_err_t wifi_manager_set_enabled(bool enable);
bool wifi_manager_is_enabled(void);
wifi_manager_state_t wifi_manager_get_state(void);
wifi_scan_state_t wifi_manager_get_scan_state(void);
const wifi_manager_status_t *wifi_manager_get_status(void);

esp_err_t wifi_manager_start_scan(void);
bool wifi_manager_has_new_scan_results(void);
void wifi_manager_clear_scan_flag(void);

const char *wifi_manager_get_auth_str(uint8_t authmode);
int wifi_manager_get_signal_bars(int8_t rssi);
const char *wifi_manager_get_state_str(wifi_manager_state_t state);

esp_err_t wifi_manager_save_network(const char *ssid, const char *password, uint8_t priority);
esp_err_t wifi_manager_delete_network(int index);
esp_err_t wifi_manager_forget_all(void);
esp_err_t wifi_manager_connect_saved(int index);
esp_err_t wifi_manager_connect_manual(const char *ssid, const char *password);
void wifi_manager_disconnect(void);

#ifdef __cplusplus
}
#endif
