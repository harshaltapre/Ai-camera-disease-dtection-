idf_component_register(
    SRCS "espdl_inference_main.cpp"
    INCLUDE_DIRS "."
    REQUIRES espressif__esp-dl camera storage preprocessing
)
