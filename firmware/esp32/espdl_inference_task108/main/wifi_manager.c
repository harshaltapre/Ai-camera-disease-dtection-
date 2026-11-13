#include "wifi_manager.h"
#include <string.h>
#include <stdlib.h>
#include "esp_log.h"
#include "esp_wifi.h"
#include "esp_event.h"
#include "esp_netif.h"
#include "nvs_flash.h"
#include "nvs.h"

static const char *TAG = "wifi_mgr";
static const char *NVS_NAMESPACE = "plantcare_wifi";

static wifi_manager_status_t s_status = {0};
static esp_netif_t *s_sta_netif = NULL;
static bool s_wifi_inited = false;
static bool s_sta_started = false;
static bool s_new_scan_results = false;
static int s_retry_count = 0;
#define MAX_RETRY_COUNT 3

static void load_saved_networks(void)
{
    nvs_handle_t h;
    esp_err_t err = nvs_open(NVS_NAMESPACE, NVS_READONLY, &h);
    if (err != ESP_OK) {
        ESP_LOGI(TAG, "No saved Wi-Fi profiles in NVS");
        return;
    }

    uint8_t count = 0;
    nvs_get_u8(h, "count", &count);
    if (count > WIFI_MAX_SAVED_NETWORKS) count = WIFI_MAX_SAVED_NETWORKS;
    s_status.saved_count = count;

    for (int i = 0; i < count; i++) {
        char key_s[16], key_p[16], key_pr[16];
        snprintf(key_s, sizeof(key_s), "ssid_%d", i);
        snprintf(key_p, sizeof(key_p), "pass_%d", i);
        snprintf(key_pr, sizeof(key_pr), "prio_%d", i);

        size_t len_s = sizeof(s_status.saved[i].ssid);
        size_t len_p = sizeof(s_status.saved[i].password);
        nvs_get_str(h, key_s, s_status.saved[i].ssid, &len_s);
        nvs_get_str(h, key_p, s_status.saved[i].password, &len_p);
        nvs_get_u8(h, key_pr, &s_status.saved[i].priority);
        s_status.saved[i].in_use = true;
    }
    nvs_close(h);
    ESP_LOGI(TAG, "Loaded %d Wi-Fi networks from NVS", s_status.saved_count);
}

static void sync_saved_networks_to_nvs(void)
{
    nvs_handle_t h;
    esp_err_t err = nvs_open(NVS_NAMESPACE, NVS_READWRITE, &h);
    if (err != ESP_OK) return;

    nvs_erase_all(h);
    nvs_set_u8(h, "count", (uint8_t)s_status.saved_count);
    for (int i = 0; i < s_status.saved_count; i++) {
        char key_s[16], key_p[16], key_pr[16];
        snprintf(key_s, sizeof(key_s), "ssid_%d", i);
        snprintf(key_p, sizeof(key_p), "pass_%d", i);
        snprintf(key_pr, sizeof(key_pr), "prio_%d", i);
        nvs_set_str(h, key_s, s_status.saved[i].ssid);
        nvs_set_str(h, key_p, s_status.saved[i].password);
        nvs_set_u8(h, key_pr, s_status.saved[i].priority);
    }
    nvs_commit(h);
    nvs_close(h);
}

static int compare_ap_rssi(const void *a, const void *b)
{
    const wifi_scan_result_t *ap_a = (const wifi_scan_result_t *)a;
    const wifi_scan_result_t *ap_b = (const wifi_scan_result_t *)b;
    return (ap_b->rssi - ap_a->rssi); // Descending order
}

static void wifi_event_handler(void *arg, esp_event_base_t event_base,
                               int32_t event_id, void *event_data)
{
    if (event_base == WIFI_EVENT && event_id == WIFI_EVENT_STA_START) {
        ESP_LOGI(TAG, "WIFI_EVENT_STA_START");
        s_sta_started = true;
        s_status.state = WIFI_STATE_DISCONNECTED;
    } else if (event_base == WIFI_EVENT && event_id == WIFI_EVENT_STA_STOP) {
        ESP_LOGI(TAG, "WIFI_EVENT_STA_STOP");
        s_sta_started = false;
        s_status.state = WIFI_STATE_DISABLED;
    } else if (event_base == WIFI_EVENT && event_id == WIFI_EVENT_STA_DISCONNECTED) {
        ESP_LOGI(TAG, "WIFI_EVENT_STA_DISCONNECTED");
        s_status.connected_ssid[0] = '\0';
        s_status.connected_rssi = 0;
        s_status.ip_addr_str[0] = '\0';
        if (s_status.state == WIFI_STATE_CONNECTING) {
            if (++s_retry_count < MAX_RETRY_COUNT) {
                esp_wifi_connect();
            } else {
                s_status.state = WIFI_STATE_FAILED;
                ESP_LOGW(TAG, "Wi-Fi connection failed after %d retries", MAX_RETRY_COUNT);
            }
        } else {
            s_status.state = WIFI_STATE_DISCONNECTED;
        }
    } else if (event_base == IP_EVENT && event_id == IP_EVENT_STA_GOT_IP) {
        ip_event_got_ip_t *event = (ip_event_got_ip_t *)event_data;
        snprintf(s_status.ip_addr_str, sizeof(s_status.ip_addr_str),
                 IPSTR, IP2STR(&event->ip_info.ip));
        s_status.state = WIFI_STATE_CONNECTED;
        s_retry_count = 0;
        ESP_LOGI(TAG, "Connected! IP Address: %s", s_status.ip_addr_str);
    } else if (event_base == WIFI_EVENT && event_id == WIFI_EVENT_SCAN_DONE) {
        uint16_t ap_count = 0;
        esp_wifi_scan_get_ap_num(&ap_count);
        ESP_LOGI(TAG, "WIFI_EVENT_SCAN_DONE: %d raw APs detected", ap_count);

        if (ap_count > 0) {
            uint16_t max_fetch = (ap_count > 20) ? 20 : ap_count;
            wifi_ap_record_t *ap_list = (wifi_ap_record_t *)malloc(sizeof(wifi_ap_record_t) * max_fetch);
            if (ap_list) {
                esp_wifi_scan_get_ap_records(&max_fetch, ap_list);
                
                int valid_count = 0;
                for (int i = 0; i < max_fetch && valid_count < WIFI_MAX_SCAN_RESULTS; i++) {
                    if (ap_list[i].ssid[0] == '\0') continue; // Skip hidden/empty

                    /* Avoid duplicate SSIDs */
                    bool dup = false;
                    for (int j = 0; j < valid_count; j++) {
                        if (strcmp(s_status.scan_results[j].ssid, (char *)ap_list[i].ssid) == 0) {
                            dup = true;
                            if (ap_list[i].rssi > s_status.scan_results[j].rssi) {
                                s_status.scan_results[j].rssi = ap_list[i].rssi;
                            }
                            break;
                        }
                    }
                    if (dup) continue;

                    strncpy(s_status.scan_results[valid_count].ssid, (char *)ap_list[i].ssid, WIFI_SSID_MAX_LEN);
                    s_status.scan_results[valid_count].ssid[WIFI_SSID_MAX_LEN] = '\0';
                    s_status.scan_results[valid_count].rssi = ap_list[i].rssi;
                    s_status.scan_results[valid_count].authmode = (uint8_t)ap_list[i].authmode;

                    int qual = (ap_list[i].rssi + 100) * 2;
                    if (qual < 0) qual = 0;
                    if (qual > 100) qual = 100;
                    s_status.scan_results[valid_count].signal_quality = (uint8_t)qual;

                    valid_count++;
                }
                free(ap_list);

                /* Sort valid_count by RSSI descending (strongest first) */
                if (valid_count > 1) {
                    qsort(s_status.scan_results, valid_count, sizeof(wifi_scan_result_t), compare_ap_rssi);
                }
                s_status.scan_count = valid_count;
            } else {
                s_status.scan_count = 0;
            }
        } else {
            s_status.scan_count = 0;
        }

        s_status.scan_state = WIFI_SCAN_COMPLETED;
        if (s_status.state == WIFI_STATE_SCANNING) {
            s_status.state = (s_status.connected_ssid[0] != '\0') ? WIFI_STATE_CONNECTED : WIFI_STATE_DISCONNECTED;
        }
        s_new_scan_results = true;
        ESP_LOGI(TAG, "Wi-Fi scan sorted & completed, %d unique APs ready", s_status.scan_count);
    }
}

esp_err_t wifi_manager_init(void)
{
    if (s_wifi_inited) return ESP_OK;

    load_saved_networks();
    s_status.enabled = false;
    s_status.state = WIFI_STATE_DISABLED;
    s_status.scan_state = WIFI_SCAN_IDLE;
    s_status.scan_count = 0;

    ESP_LOGI(TAG, "Wi-Fi manager initialized (Station Mode, Disabled by default)");
    s_wifi_inited = true;
    return ESP_OK;
}

esp_err_t wifi_manager_set_enabled(bool enable)
{
    if (!s_wifi_inited) wifi_manager_init();
    if (s_status.enabled == enable) return ESP_OK;

    if (enable) {
        if (!s_sta_netif) {
            esp_netif_init();
            esp_event_loop_create_default();
            s_sta_netif = esp_netif_create_default_wifi_sta();
        }

        wifi_init_config_t cfg = WIFI_INIT_CONFIG_DEFAULT();
        esp_wifi_init(&cfg);

        esp_event_handler_instance_register(WIFI_EVENT, ESP_EVENT_ANY_ID, &wifi_event_handler, NULL, NULL);
        esp_event_handler_instance_register(IP_EVENT, IP_EVENT_STA_GOT_IP, &wifi_event_handler, NULL, NULL);

        esp_wifi_set_mode(WIFI_MODE_STA);
        esp_wifi_start();

        s_status.enabled = true;
        s_status.state = WIFI_STATE_DISCONNECTED;
        s_status.scan_state = WIFI_SCAN_IDLE;
        ESP_LOGI(TAG, "Wi-Fi station subsystem enabled");

        /* Auto-connect highest priority network if available */
        if (s_status.saved_count > 0) {
            wifi_manager_connect_saved(0);
        }
    } else {
        s_status.enabled = false;
        s_status.state = WIFI_STATE_DISABLED;
        s_status.scan_state = WIFI_SCAN_IDLE;
        esp_wifi_stop();
        ESP_LOGI(TAG, "Wi-Fi station subsystem disabled");
    }
    return ESP_OK;
}

bool wifi_manager_is_enabled(void)
{
    return s_status.enabled;
}

wifi_manager_state_t wifi_manager_get_state(void)
{
    return s_status.state;
}

wifi_scan_state_t wifi_manager_get_scan_state(void)
{
    return s_status.scan_state;
}

const wifi_manager_status_t *wifi_manager_get_status(void)
{
    return &s_status;
}

esp_err_t wifi_manager_start_scan(void)
{
    if (s_status.scan_state == WIFI_SCAN_RUNNING) {
        ESP_LOGW(TAG, "Scan already in progress, ignoring request");
        return ESP_ERR_INVALID_STATE;
    }

    if (!s_status.enabled) {
        wifi_manager_set_enabled(true);
    }

    s_status.scan_state = WIFI_SCAN_RUNNING;
    s_status.scan_count = 0;
    s_new_scan_results = false;
    if (s_status.state != WIFI_STATE_CONNECTED && s_status.state != WIFI_STATE_CONNECTING) {
        s_status.state = WIFI_STATE_SCANNING;
    }

    wifi_scan_config_t scan_cfg = {
        .ssid = NULL,
        .bssid = NULL,
        .channel = 0,
        .show_hidden = false,
        .scan_type = WIFI_SCAN_TYPE_ACTIVE,
        .scan_time = { .active = { .min = 100, .max = 250 } }
    };

    esp_err_t err = esp_wifi_scan_start(&scan_cfg, false); // Asynchronous
    if (err != ESP_OK) {
        ESP_LOGE(TAG, "Failed to start Wi-Fi scan: %s", esp_err_to_name(err));
        s_status.scan_state = WIFI_SCAN_FAILED;
        if (s_status.state == WIFI_STATE_SCANNING) {
            s_status.state = WIFI_STATE_DISCONNECTED;
        }
        s_new_scan_results = true;
        return err;
    }

    ESP_LOGI(TAG, "Asynchronous Wi-Fi scan initiated");
    return ESP_OK;
}

bool wifi_manager_has_new_scan_results(void)
{
    return s_new_scan_results;
}

void wifi_manager_clear_scan_flag(void)
{
    s_new_scan_results = false;
}

const char *wifi_manager_get_auth_str(uint8_t authmode)
{
    switch ((wifi_auth_mode_t)authmode) {
        case WIFI_AUTH_OPEN:         return "OPEN";
        case WIFI_AUTH_WEP:          return "WEP";
        case WIFI_AUTH_WPA_PSK:      return "WPA";
        case WIFI_AUTH_WPA2_PSK:     return "WPA2";
        case WIFI_AUTH_WPA_WPA2_PSK: return "WPA/WPA2";
        case WIFI_AUTH_WPA3_PSK:     return "WPA3";
        case WIFI_AUTH_WPA2_WPA3_PSK:return "WPA2/WPA3";
        case WIFI_AUTH_WAPI_PSK:     return "WAPI";
        default:                     return "SECURE";
    }
}

int wifi_manager_get_signal_bars(int8_t rssi)
{
    if (rssi >= -60) return 4;
    if (rssi >= -70) return 3;
    if (rssi >= -80) return 2;
    return 1;
}

esp_err_t wifi_manager_save_network(const char *ssid, const char *password, uint8_t priority)
{
    if (!ssid || ssid[0] == '\0') return ESP_ERR_INVALID_ARG;

    int idx = -1;
    for (int i = 0; i < s_status.saved_count; i++) {
        if (strcmp(s_status.saved[i].ssid, ssid) == 0) {
            idx = i;
            break;
        }
    }

    if (idx < 0) {
        if (s_status.saved_count >= WIFI_MAX_SAVED_NETWORKS) {
            return ESP_ERR_NO_MEM;
        }
        idx = s_status.saved_count++;
    }

    strncpy(s_status.saved[idx].ssid, ssid, WIFI_SSID_MAX_LEN);
    s_status.saved[idx].ssid[WIFI_SSID_MAX_LEN] = '\0';
    if (password) {
        strncpy(s_status.saved[idx].password, password, WIFI_PASS_MAX_LEN);
        s_status.saved[idx].password[WIFI_PASS_MAX_LEN] = '\0';
    } else {
        s_status.saved[idx].password[0] = '\0';
    }
    s_status.saved[idx].priority = priority;
    s_status.saved[idx].in_use = true;

    sync_saved_networks_to_nvs();
    ESP_LOGI(TAG, "Saved network '%s' (prio %d)", ssid, priority);
    return ESP_OK;
}

esp_err_t wifi_manager_delete_network(int index)
{
    if (index < 0 || index >= s_status.saved_count) return ESP_ERR_INVALID_ARG;

    for (int i = index; i < s_status.saved_count - 1; i++) {
        s_status.saved[i] = s_status.saved[i + 1];
    }
    s_status.saved_count--;
    memset(&s_status.saved[s_status.saved_count], 0, sizeof(wifi_saved_network_t));

    sync_saved_networks_to_nvs();
    return ESP_OK;
}

esp_err_t wifi_manager_forget_all(void)
{
    s_status.saved_count = 0;
    memset(s_status.saved, 0, sizeof(s_status.saved));
    sync_saved_networks_to_nvs();
    return ESP_OK;
}

esp_err_t wifi_manager_connect_saved(int index)
{
    if (index < 0 || index >= s_status.saved_count) return ESP_ERR_INVALID_ARG;
    return wifi_manager_connect_manual(s_status.saved[index].ssid, s_status.saved[index].password);
}

esp_err_t wifi_manager_connect_manual(const char *ssid, const char *password)
{
    if (!ssid || ssid[0] == '\0') return ESP_ERR_INVALID_ARG;
    if (!s_status.enabled) {
        wifi_manager_set_enabled(true);
    }

    wifi_config_t wifi_config = {0};
    strncpy((char *)wifi_config.sta.ssid, ssid, sizeof(wifi_config.sta.ssid));
    if (password) {
        strncpy((char *)wifi_config.sta.password, password, sizeof(wifi_config.sta.password));
    }
    wifi_config.sta.threshold.authmode = (password && password[0] != '\0') ? WIFI_AUTH_WPA2_PSK : WIFI_AUTH_OPEN;
    wifi_config.sta.pmf_cfg.capable = true;
    wifi_config.sta.pmf_cfg.required = false;

    esp_wifi_disconnect();
    esp_wifi_set_config(WIFI_IF_STA, &wifi_config);
    s_retry_count = 0;
    s_status.state = WIFI_STATE_CONNECTING;
    strncpy(s_status.connected_ssid, ssid, WIFI_SSID_MAX_LEN);
    s_status.connected_ssid[WIFI_SSID_MAX_LEN] = '\0';

    ESP_LOGI(TAG, "Connecting to Wi-Fi SSID '%s'...", ssid);
    return esp_wifi_connect();
}

void wifi_manager_disconnect(void)
{
    esp_wifi_disconnect();
    s_status.state = WIFI_STATE_DISCONNECTED;
    s_status.connected_ssid[0] = '\0';
    s_status.connected_rssi = 0;
    s_status.ip_addr_str[0] = '\0';
}
