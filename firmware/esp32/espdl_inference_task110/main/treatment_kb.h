#pragma once

#include <stdbool.h>
#include "crop_registry.h"
#include "i18n.h"

#ifdef __cplusplus
extern "C" {
#endif

typedef struct {
    crop_id_t crop;
    char disease_id[32];
    char disease_name[40];
    char description[128];
    char symptoms[128];
    char immediate_steps[128];
    char treatment_options[128];
    char application_guidance[96];
    char safety_precautions[96];
    char prevention[128];
    char source_ref[64];
    char version[16];
    bool verified_available;
    bool loaded_from_sd;
} treatment_entry_t;

void treatment_kb_lookup(crop_id_t crop,
                         const char *disease_name,
                         i18n_lang_t lang,
                         treatment_entry_t *out);

#ifdef __cplusplus
}
#endif
