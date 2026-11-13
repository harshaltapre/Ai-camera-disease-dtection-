idf_component_register(
    SRCS "camera_driver.c"
    INCLUDE_DIRS "."
    REQUIRES esp32-camera driver esp_timer
)
