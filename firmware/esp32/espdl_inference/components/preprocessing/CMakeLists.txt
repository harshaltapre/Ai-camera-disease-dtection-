idf_component_register(
    SRCS "preprocessing.cpp"
    INCLUDE_DIRS "."
    REQUIRES espressif__esp-dl
    PRIV_REQUIRES esp_timer esp_hw_support
)
