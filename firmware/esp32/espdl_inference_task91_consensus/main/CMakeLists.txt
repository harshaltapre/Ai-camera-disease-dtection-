idf_component_register(
    SRCS "espdl_inference_main.cpp"
         "image_quality_validator.cpp"
         "consensus_engine.cpp"
    INCLUDE_DIRS "."
    REQUIRES espressif__esp-dl camera storage preprocessing wifi_manager gemini_client config_console mbedtls
)

idf_build_get_property(_experimental_build_components BUILD_COMPONENTS)
if("espressif__esp-dl" IN_LIST _experimental_build_components)
    idf_component_get_property(_experimental_espdl_dir espressif__esp-dl COMPONENT_DIR)
    include(${_experimental_espdl_dir}/cmake/compile_register.cmake)
    esp_dl_compile_add_yml(${CMAKE_SOURCE_DIR}/model.compile_req.experimental.yml)
endif()
