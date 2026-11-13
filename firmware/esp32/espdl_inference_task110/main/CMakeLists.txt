idf_component_register(
    SRCS
        "main.cpp"
        "display_driver.c"
        "touch_driver.c"
        "ui_events.c"
        "ui_render.c"
        "crop_registry.c"
        "treatment_kb.c"
        "i18n_data.c"
        "i18n.c"
        "precision_scan.c"
        "history_stats.c"
        "wifi_manager.c"
        "mini_keyboard.c"
    INCLUDE_DIRS
        "."
    REQUIRES
        espressif__esp-dl
        camera
        storage
        preprocessing
        esp_lcd
        esp_driver_spi
        esp_driver_gpio
        esp_timer
        driver
        log
        mbedtls
        nvs_flash
        esp_wifi
        esp_netif
        esp_event
)

idf_build_get_property(_experimental_build_components BUILD_COMPONENTS)
if("espressif__esp-dl" IN_LIST _experimental_build_components)
    idf_component_get_property(_experimental_espdl_dir espressif__esp-dl COMPONENT_DIR)
    include(${_experimental_espdl_dir}/cmake/compile_register.cmake)
    esp_dl_compile_add_yml(${CMAKE_SOURCE_DIR}/model.compile_req.experimental.yml)
endif()
