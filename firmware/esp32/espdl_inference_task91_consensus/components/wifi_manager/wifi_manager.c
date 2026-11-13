#include "wifi_manager.h"

#include "esp_event.h"
#include "esp_log.h"
#include "esp_netif.h"
#include "esp_wifi.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "nvs.h"
#include "nvs_flash.h"
#include <string.h>

static const char *TAG = "wifi_manager";
static const char *kNvsNamespace = "connectivity";
static const char *kSsidKey = "wifi_ssid";
static const char *kPasswordKey = "wifi_password";

static volatile wifi_manager_state_t s_state = WIFI_MANAGER_DISCONNECTED;
static volatile bool s_has_credentials = false;
static bool s_initialized = false;
static esp_event_handler_instance_t s_any_id;
static esp_event_handler_instance_t s_got_ip;

static esp_err_t read_credentials(char *ssid, size_t ssid_size,
                                  char *password, size_t password_size)
{
    nvs_handle_t handle;
    esp_err_t err = nvs_open(kNvsNamespace, NVS_READONLY, &handle);
    if (err != ESP_OK) {
        return err;
    }

    size_t stored_ssid_size = ssid_size;
    size_t stored_password_size = password_size;
    err = nvs_get_str(handle, kSsidKey, ssid, &stored_ssid_size);
    if (err == ESP_OK) {
        err = nvs_get_str(handle, kPasswordKey, password, &stored_password_size);
    }
    nvs_close(handle);
    return err;
}

static void wifi_event_handler(void *arg, esp_event_base_t event_base,
                               int32_t event_id, void *event_data)
{
    (void)arg;
    (void)event_data;
    if (event_base == WIFI_EVENT && event_id == WIFI_EVENT_STA_START) {
        s_state = WIFI_MANAGER_CONNECTING;
        esp_wifi_connect();
    } else if (event_base == WIFI_EVENT && event_id == WIFI_EVENT_STA_DISCONNECTED) {
        s_state = s_has_credentials ? WIFI_MANAGER_CONNECTING : WIFI_MANAGER_DISCONNECTED;
    } else if (event_base == IP_EVENT && event_id == IP_EVENT_STA_GOT_IP) {
        s_state = WIFI_MANAGER_CONNECTED;
    }
}

static void reconnect_task(void *arg)
{
    (void)arg;
    for (;;) {
        if (s_initialized && s_has_credentials &&
            s_state != WIFI_MANAGER_CONNECTED && s_state != WIFI_MANAGER_CONNECTING) {
            s_state = WIFI_MANAGER_CONNECTING;
            esp_err_t err = esp_wifi_connect();
            if (err != ESP_OK && err != ESP_ERR_WIFI_CONN) {
                s_state = WIFI_MANAGER_FAILED;
            }
        }
        vTaskDelay(pdMS_TO_TICKS(5000));
    }
}

esp_err_t wifi_manager_init(void)
{
    if (s_initialized) {
        return ESP_OK;
    }

    char ssid[33] = {};
    char password[65] = {};
    esp_err_t credentials_err =
        read_credentials(ssid, sizeof(ssid), password, sizeof(password));
    s_has_credentials = credentials_err == ESP_OK && ssid[0] != '\0';

    esp_err_t err = esp_netif_init();
    if (err != ESP_OK && err != ESP_ERR_INVALID_STATE) {
        return err;
    }
    err = esp_event_loop_create_default();
    if (err != ESP_OK && err != ESP_ERR_INVALID_STATE) {
        return err;
    }
    esp_netif_create_default_wifi_sta();

    wifi_init_config_t init_config = WIFI_INIT_CONFIG_DEFAULT();
    err = esp_wifi_init(&init_config);
    if (err != ESP_OK) {
        return err;
    }
    err = esp_event_handler_instance_register(WIFI_EVENT, ESP_EVENT_ANY_ID,
                                              &wifi_event_handler, NULL, &s_any_id);
    if (err != ESP_OK) {
        return err;
    }
    err = esp_event_handler_instance_register(IP_EVENT, IP_EVENT_STA_GOT_IP,
                                              &wifi_event_handler, NULL, &s_got_ip);
    if (err != ESP_OK) {
        return err;
    }

    if (s_has_credentials) {
        wifi_config_t config = {};
        memcpy(config.sta.ssid, ssid, strlen(ssid));
        memcpy(config.sta.password, password, strlen(password));
        config.sta.threshold.authmode = WIFI_AUTH_OPEN;
        err = esp_wifi_set_mode(WIFI_MODE_STA);
        if (err == ESP_OK) {
            err = esp_wifi_set_config(WIFI_IF_STA, &config);
        }
        if (err == ESP_OK) {
            err = esp_wifi_start();
        }
        if (err != ESP_OK) {
            s_state = WIFI_MANAGER_FAILED;
            return err;
        }
        s_state = WIFI_MANAGER_CONNECTING;
    } else {
        s_state = WIFI_MANAGER_DISCONNECTED;
    }

    s_initialized = true;
    if (xTaskCreate(reconnect_task, "wifi_reconnect", 3072, NULL, 3, NULL) != pdPASS) {
        return ESP_ERR_NO_MEM;
    }
    ESP_LOGI(TAG, "Wi-Fi manager initialized (credentials=%s)",
             s_has_credentials ? "configured" : "not configured");
    return ESP_OK;
}

esp_err_t wifi_manager_set_credentials(const char *ssid, const char *password)
{
    if (!ssid || !password || ssid[0] == '\0' ||
        strlen(ssid) > 32 || strlen(password) > 64) {
        return ESP_ERR_INVALID_ARG;
    }

    nvs_handle_t handle;
    esp_err_t err = nvs_open(kNvsNamespace, NVS_READWRITE, &handle);
    if (err != ESP_OK) {
        return err;
    }
    err = nvs_set_str(handle, kSsidKey, ssid);
    if (err == ESP_OK) {
        err = nvs_set_str(handle, kPasswordKey, password);
    }
    if (err == ESP_OK) {
        err = nvs_commit(handle);
    }
    nvs_close(handle);
    if (err != ESP_OK) {
        return err;
    }

    s_has_credentials = true;
    if (s_initialized) {
        wifi_config_t config = {};
        memcpy(config.sta.ssid, ssid, strlen(ssid));
        memcpy(config.sta.password, password, strlen(password));
        config.sta.threshold.authmode = WIFI_AUTH_OPEN;
        err = esp_wifi_set_mode(WIFI_MODE_STA);
        if (err == ESP_OK) {
            err = esp_wifi_set_config(WIFI_IF_STA, &config);
        }
        if (err == ESP_OK) {
            err = esp_wifi_start();
        }
        if (err == ESP_OK) {
            s_state = WIFI_MANAGER_CONNECTING;
        }
    }
    return err;
}

esp_err_t wifi_manager_clear_credentials(void)
{
    nvs_handle_t handle;
    esp_err_t err = nvs_open(kNvsNamespace, NVS_READWRITE, &handle);
    if (err != ESP_OK) {
        return err;
    }
    nvs_erase_key(handle, kSsidKey);
    nvs_erase_key(handle, kPasswordKey);
    err = nvs_commit(handle);
    nvs_close(handle);
    if (err != ESP_OK) {
        return err;
    }
    s_has_credentials = false;
    s_state = WIFI_MANAGER_DISCONNECTED;
    if (s_initialized) {
        esp_wifi_disconnect();
        esp_wifi_stop();
    }
    return ESP_OK;
}

bool wifi_manager_has_credentials(void)
{
    return s_has_credentials;
}

wifi_manager_state_t wifi_manager_get_state(void)
{
    return s_state;
}

const char *wifi_manager_state_name(wifi_manager_state_t state)
{
    switch (state) {
    case WIFI_MANAGER_CONNECTING: return "CONNECTING";
    case WIFI_MANAGER_CONNECTED: return "CONNECTED";
    case WIFI_MANAGER_FAILED: return "FAILED";
    default: return "DISCONNECTED";
    }
}

bool wifi_manager_is_connected(void)
{
    return s_state == WIFI_MANAGER_CONNECTED;
}
