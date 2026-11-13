#pragma once

#include "esp_err.h"
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

esp_err_t gemini_client_set_api_key(const char *api_key);
esp_err_t gemini_client_clear_api_key(void);
bool gemini_client_is_configured(void);

/*
 * Explicit caller-controlled request using Google's documented
 * /v1beta/models/{model}:generateContent endpoint. The model name and JSON
 * request are supplied by the caller; this component does not choose either.
 * The response is copied to response_out and the HTTP status is returned.
 */
esp_err_t gemini_client_generate_content(const char *model,
                                         const char *request_json,
                                         char *response_out,
                                         size_t response_capacity,
                                         int *http_status_out);

#ifdef __cplusplus
}
#endif
