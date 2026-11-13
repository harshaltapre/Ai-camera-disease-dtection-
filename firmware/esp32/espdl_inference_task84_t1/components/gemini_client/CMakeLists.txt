idf_component_register(
    SRCS "gemini_client.c"
    INCLUDE_DIRS "."
    REQUIRES esp_http_client esp-tls nvs_flash
)
