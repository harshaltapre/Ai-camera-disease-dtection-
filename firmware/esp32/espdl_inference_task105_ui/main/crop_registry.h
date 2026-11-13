#pragma once

#include <stdbool.h>
#include <stdint.h>
#include "esp_err.h"

#ifdef __cplusplus
extern "C" {
#endif

typedef enum {
    CROP_COTTON = 0,
    CROP_TOMATO = 1,
    CROP_CHILLI = 2,
    CROP_SOYBEAN = 3,
    CROP_COUNT = 4
} crop_id_t;

typedef enum {
    MODEL_SRC_EMBEDDED_RODATA = 0,
    MODEL_SRC_SDCARD = 1,
    MODEL_SRC_NONE = 2
} crop_model_source_t;

typedef struct {
    crop_id_t id;
    const char *name;
    const char *model_id;
    const char *model_version;
    const char *sd_dir;
    const char *sd_model_path;
    const char *expected_sha256;
    crop_model_source_t source;
    uint8_t num_classes;
    const char *class_names[5];
    bool available;
    bool sha_verified;
    bool metadata_verified;
    bool loaded_in_psram;
    char status_text[48];
} crop_model_entry_t;

void crop_registry_init(void);
const crop_model_entry_t *crop_registry_get(crop_id_t crop);
crop_id_t crop_registry_get_active(void);
bool crop_registry_is_available(crop_id_t crop);
bool crop_registry_can_run_inference(crop_id_t crop);

/* 8-step crop model selection & validation state */
esp_err_t crop_registry_select(crop_id_t crop,
                               bool embedded_sha_ok,
                               bool embedded_loaded_ok);

void crop_registry_mark_active_loaded(bool sha_ok, bool meta_ok, bool loaded_ok);

#ifdef __cplusplus
}
#endif
