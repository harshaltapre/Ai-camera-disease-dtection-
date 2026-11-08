idf_component_register(
    SRCS "diag_main.cpp"
    INCLUDE_DIRS "."
    REQUIRES espressif__esp-dl storage esp_timer fatfs sdmmc mbedtls
)
