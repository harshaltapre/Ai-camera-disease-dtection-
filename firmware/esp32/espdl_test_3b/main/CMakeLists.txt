idf_component_register(
    SRCS "test_main.cpp"
    INCLUDE_DIRS "."
    REQUIRES espressif__esp-dl storage preprocessing esp_timer fatfs sdmmc
)
