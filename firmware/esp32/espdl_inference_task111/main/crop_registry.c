#include "crop_registry.h"
#include "esp_log.h"
#include <stdio.h>
#include <string.h>
#include <sys/stat.h>

static const char *TAG = "crop_registry";

static crop_model_entry_t s_registry[CROP_COUNT];
static crop_id_t s_active_crop = CROP_COTTON;

void crop_registry_init(void)
{
    memset(s_registry, 0, sizeof(s_registry));

    /* 1. Cotton — Operational Candidate Task99 INT8 model (backward-compatible SD path) */
    s_registry[CROP_COTTON] = (crop_model_entry_t){
        .id = CROP_COTTON,
        .name = "Cotton",
        .model_id = "Candidate Task99 INT8",
        .model_version = "task99-w8a8-v1",
        .sd_dir = "/sdcard/plant_ai/model",
        .sd_model_path = "/sdcard/plant_ai/model/candidate_task99.espdl",
        .expected_sha256 = "9e1e1ac6199d9d5a30a4ae0a3b9bce88707f8b9ecfc99a21ad2f3366c9e0b2ff",
        .source = MODEL_SRC_SDCARD,
        .num_classes = 5,
        .class_names = {
            "Alternaria Leaf",
            "Bacterial Blight",
            "Fusarium Wilt",
            "Healthy Leaf",
            "Verticillium Wilt"
        },
        .available = true,
        .sha_verified = false,
        .metadata_verified = false,
        .loaded_in_psram = false,
        .status_text = "Registered (SD Card)"
    };

    /* 2. Tomato — Coming Soon */
    s_registry[CROP_TOMATO] = (crop_model_entry_t){
        .id = CROP_TOMATO,
        .name = "Tomato",
        .model_id = "Not Available",
        .model_version = "none",
        .sd_dir = "/sdcard/plant_ai/models/tomato",
        .sd_model_path = "/sdcard/plant_ai/models/tomato/model.espdl",
        .expected_sha256 = "",
        .source = MODEL_SRC_NONE,
        .num_classes = 0,
        .class_names = {NULL, NULL, NULL, NULL, NULL},
        .available = false,
        .sha_verified = false,
        .metadata_verified = false,
        .loaded_in_psram = false,
        .status_text = "Coming Soon (No Model)"
    };

    /* 3. Chilli — Coming Soon */
    s_registry[CROP_CHILLI] = (crop_model_entry_t){
        .id = CROP_CHILLI,
        .name = "Chilli",
        .model_id = "Not Available",
        .model_version = "none",
        .sd_dir = "/sdcard/plant_ai/models/chilli",
        .sd_model_path = "/sdcard/plant_ai/models/chilli/model.espdl",
        .expected_sha256 = "",
        .source = MODEL_SRC_NONE,
        .num_classes = 0,
        .class_names = {NULL, NULL, NULL, NULL, NULL},
        .available = false,
        .sha_verified = false,
        .metadata_verified = false,
        .loaded_in_psram = false,
        .status_text = "Coming Soon (No Model)"
    };

    /* 4. Soybean — Coming Soon */
    s_registry[CROP_SOYBEAN] = (crop_model_entry_t){
        .id = CROP_SOYBEAN,
        .name = "Soybean",
        .model_id = "Not Available",
        .model_version = "none",
        .sd_dir = "/sdcard/plant_ai/models/soybean",
        .sd_model_path = "/sdcard/plant_ai/models/soybean/model.espdl",
        .expected_sha256 = "",
        .source = MODEL_SRC_NONE,
        .num_classes = 0,
        .class_names = {NULL, NULL, NULL, NULL, NULL},
        .available = false,
        .sha_verified = false,
        .metadata_verified = false,
        .loaded_in_psram = false,
        .status_text = "Coming Soon (No Model)"
    };

    s_active_crop = CROP_COTTON;
    ESP_LOGI(TAG, "Crop registry initialized (4 crops; 1 operational: Cotton)");
}

const crop_model_entry_t *crop_registry_get(crop_id_t crop)
{
    if (crop < 0 || crop >= CROP_COUNT) return NULL;
    return &s_registry[crop];
}

crop_id_t crop_registry_get_active(void)
{
    return s_active_crop;
}

bool crop_registry_is_available(crop_id_t crop)
{
    if (crop < 0 || crop >= CROP_COUNT) return false;
    return s_registry[crop].available;
}

bool crop_registry_can_run_inference(crop_id_t crop)
{
    if (crop < 0 || crop >= CROP_COUNT) return false;
    const crop_model_entry_t *e = &s_registry[crop];
    return e->available && e->sha_verified && e->metadata_verified && e->loaded_in_psram;
}

esp_err_t crop_registry_select(crop_id_t crop,
                               bool embedded_sha_ok,
                               bool embedded_loaded_ok)
{
    if (crop < 0 || crop >= CROP_COUNT) return ESP_ERR_INVALID_ARG;

    crop_model_entry_t *e = &s_registry[crop];

    /* Step 1: Check registered availability */
    if (!e->available || e->source == MODEL_SRC_NONE) {
        snprintf(e->status_text, sizeof(e->status_text), "Model not yet available");
        ESP_LOGW(TAG, "Rejected crop %s: model not available", e->name);
        return ESP_ERR_NOT_SUPPORTED;
    }

    /* Step 2-6: Validate integrity, metadata, and PSRAM load (single active model) */
    if (e->source == MODEL_SRC_EMBEDDED_RODATA || (e->source == MODEL_SRC_SDCARD && crop == CROP_COTTON)) {
        e->sha_verified = embedded_sha_ok;
        e->metadata_verified = embedded_loaded_ok;
        e->loaded_in_psram = embedded_loaded_ok;
        if (!e->sha_verified) {
            snprintf(e->status_text, sizeof(e->status_text), "SHA-256 Verify Failed");
            return ESP_ERR_INVALID_CRC;
        }
        if (!e->loaded_in_psram) {
            snprintf(e->status_text, sizeof(e->status_text), "PSRAM Load Failed");
            return ESP_ERR_NO_MEM;
        }
        snprintf(e->status_text, sizeof(e->status_text), "Active & Verified");
        s_active_crop = crop;
        return ESP_OK;
    }

    /* Future SD-card model path check (never runs Cotton model for other crops) */
    struct stat st;
    if (stat(e->sd_model_path, &st) != 0) {
        snprintf(e->status_text, sizeof(e->status_text), "Model file missing on SD");
        return ESP_ERR_NOT_FOUND;
    }

    snprintf(e->status_text, sizeof(e->status_text), "SD loader pending");
    return ESP_ERR_NOT_SUPPORTED;
}

void crop_registry_mark_active_loaded(bool sha_ok, bool meta_ok, bool loaded_ok)
{
    crop_model_entry_t *e = &s_registry[s_active_crop];
    e->sha_verified = sha_ok;
    e->metadata_verified = meta_ok;
    e->loaded_in_psram = loaded_ok;
    if (sha_ok && meta_ok && loaded_ok) {
        snprintf(e->status_text, sizeof(e->status_text), "Active & Verified");
    } else if (!sha_ok) {
        snprintf(e->status_text, sizeof(e->status_text), "SHA-256 Failed");
    } else {
        snprintf(e->status_text, sizeof(e->status_text), "PSRAM Load Failed");
    }
}
