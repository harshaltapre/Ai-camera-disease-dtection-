#include "gemini_client.h"

#include "esp_crt_bundle.h"
#include "esp_http_client.h"
#include "nvs.h"
#include "string.h"

static const char *kNvsNamespace = "connectivity";
static const char *kApiKey = "gemini_api_key";

typedef struct {
    char *buffer;
    size_t capacity;
    size_t length;
} response_context_t;

static esp_err_t response_handler(esp_http_client_event_t *event)
{
    response_context_t *context = (response_context_t *)event->user_data;
    if (event->event_id != HTTP_EVENT_ON_DATA || !context || !event->data ||
        context->length >= context->capacity - 1) {
        return ESP_OK;
    }

    size_t available = context->capacity - 1 - context->length;
    size_t copy_length = event->data_len < available ? (size_t)event->data_len : available;
    memcpy(context->buffer + context->length, event->data, copy_length);
    context->length += copy_length;
    context->buffer[context->length] = '\0';
    return ESP_OK;
}

static esp_err_t read_api_key(char *out, size_t capacity)
{
    nvs_handle_t handle;
    esp_err_t err = nvs_open(kNvsNamespace, NVS_READONLY, &handle);
    if (err != ESP_OK) {
        return err;
    }
    size_t size = capacity;
    err = nvs_get_str(handle, kApiKey, out, &size);
    nvs_close(handle);
    return err;
}

esp_err_t gemini_client_set_api_key(const char *api_key)
{
    if (!api_key || api_key[0] == '\0' || strlen(api_key) >= 256) {
        return ESP_ERR_INVALID_ARG;
    }
    nvs_handle_t handle;
    esp_err_t err = nvs_open(kNvsNamespace, NVS_READWRITE, &handle);
    if (err != ESP_OK) {
        return err;
    }
    err = nvs_set_str(handle, kApiKey, api_key);
    if (err == ESP_OK) {
        err = nvs_commit(handle);
    }
    nvs_close(handle);
    return err;
}

esp_err_t gemini_client_clear_api_key(void)
{
    nvs_handle_t handle;
    esp_err_t err = nvs_open(kNvsNamespace, NVS_READWRITE, &handle);
    if (err != ESP_OK) {
        return err;
    }
    nvs_erase_key(handle, kApiKey);
    err = nvs_commit(handle);
    nvs_close(handle);
    return err;
}

bool gemini_client_is_configured(void)
{
    char key[256];
    return read_api_key(key, sizeof(key)) == ESP_OK && key[0] != '\0';
}

esp_err_t gemini_client_generate_content(const char *model,
                                         const char *request_json,
                                         char *response_out,
                                         size_t response_capacity,
                                         int *http_status_out)
{
    if (!model || !request_json || !response_out || response_capacity < 2) {
        return ESP_ERR_INVALID_ARG;
    }
    for (const char *p = model; *p; ++p) {
        if (!(('a' <= *p && *p <= 'z') || ('A' <= *p && *p <= 'Z') ||
              ('0' <= *p && *p <= '9') || *p == '-' || *p == '_' || *p == '.')) {
            return ESP_ERR_INVALID_ARG;
        }
    }

    char api_key[256] = {};
    esp_err_t err = read_api_key(api_key, sizeof(api_key));
    if (err != ESP_OK) {
        return err;
    }

    char url[256];
    int written = snprintf(url, sizeof(url),
                           "https://generativelanguage.googleapis.com/v1beta/models/%s:generateContent",
                           model);
    if (written < 0 || (size_t)written >= sizeof(url)) {
        return ESP_ERR_INVALID_ARG;
    }

    response_context_t response = {
        .buffer = response_out,
        .capacity = response_capacity,
        .length = 0,
    };
    response_out[0] = '\0';
    esp_http_client_config_t config = {
        .url = url,
        .timeout_ms = 10000,
        .crt_bundle_attach = esp_crt_bundle_attach,
        .event_handler = response_handler,
        .user_data = &response,
    };
    esp_http_client_handle_t client = esp_http_client_init(&config);
    if (!client) {
        return ESP_ERR_NO_MEM;
    }
    err = esp_http_client_set_method(client, HTTP_METHOD_POST);
    if (err == ESP_OK) {
        err = esp_http_client_set_header(client, "Content-Type", "application/json");
    }
    if (err == ESP_OK) {
        err = esp_http_client_set_header(client, "x-goog-api-key", api_key);
    }
    if (err == ESP_OK) {
        err = esp_http_client_set_post_field(client, request_json, strlen(request_json));
    }
    if (err == ESP_OK) {
        err = esp_http_client_perform(client);
    }
    if (err == ESP_OK) {
        if (http_status_out) {
            *http_status_out = esp_http_client_get_status_code(client);
        }
    }
    esp_http_client_cleanup(client);
    memset(api_key, 0, sizeof(api_key));
    return err;
}
