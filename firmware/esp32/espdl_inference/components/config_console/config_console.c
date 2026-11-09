#include "config_console.h"

#include "gemini_client.h"
#include "wifi_manager.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include <stdio.h>
#include <string.h>

static const char *TAG = "config_console";

static void print_status(void)
{
    printf("STATUS WIFI=%s WIFI_CREDENTIALS=%s GEMINI=%s\n",
           wifi_manager_state_name(wifi_manager_get_state()),
           wifi_manager_has_credentials() ? "CONFIGURED" : "NOT_CONFIGURED",
           gemini_client_is_configured() ? "CONFIGURED" : "NOT_CONFIGURED");
}

static void console_task(void *arg)
{
    (void)arg;
    char line[320];
    printf("Configuration commands ready: WIFI STATUS|SET <ssid> <password>|CLEAR, "
           "GEMINI STATUS|SET <api_key>|CLEAR, STATUS\n");
    for (;;) {
        if (!fgets(line, sizeof(line), stdin)) {
            clearerr(stdin);
            vTaskDelay(pdMS_TO_TICKS(250));
            continue;
        }
        line[strcspn(line, "\r\n")] = '\0';

        char ssid[33];
        char password[65];
        char api_key[256];
        if (sscanf(line, "WIFI SET %32s %64s", ssid, password) == 2) {
            esp_err_t err = wifi_manager_set_credentials(ssid, password);
            printf("WIFI SET %s\n", err == ESP_OK ? "OK" : "FAILED");
        } else if (strcmp(line, "WIFI STATUS") == 0) {
            printf("WIFI STATUS=%s CREDENTIALS=%s\n",
                   wifi_manager_state_name(wifi_manager_get_state()),
                   wifi_manager_has_credentials() ? "CONFIGURED" : "NOT_CONFIGURED");
        } else if (strcmp(line, "WIFI CLEAR") == 0) {
            printf("WIFI CLEAR %s\n",
                   wifi_manager_clear_credentials() == ESP_OK ? "OK" : "FAILED");
        } else if (sscanf(line, "GEMINI SET %255s", api_key) == 1) {
            esp_err_t err = gemini_client_set_api_key(api_key);
            memset(api_key, 0, sizeof(api_key));
            printf("GEMINI SET %s\n", err == ESP_OK ? "OK" : "FAILED");
        } else if (strcmp(line, "GEMINI STATUS") == 0) {
            printf("GEMINI STATUS=%s\n",
                   gemini_client_is_configured() ? "CONFIGURED" : "NOT_CONFIGURED");
        } else if (strcmp(line, "GEMINI CLEAR") == 0) {
            printf("GEMINI CLEAR %s\n",
                   gemini_client_clear_api_key() == ESP_OK ? "OK" : "FAILED");
        } else if (strcmp(line, "STATUS") == 0) {
            print_status();
        } else {
            printf("ERROR unknown command; use STATUS for help\n");
        }
        memset(line, 0, sizeof(line));
    }
}

esp_err_t config_console_start(void)
{
    if (xTaskCreate(console_task, "config_console", 4096, NULL, 2, NULL) != pdPASS) {
        ESP_LOGE(TAG, "Failed to start serial configuration task");
        return ESP_ERR_NO_MEM;
    }
    return ESP_OK;
}
