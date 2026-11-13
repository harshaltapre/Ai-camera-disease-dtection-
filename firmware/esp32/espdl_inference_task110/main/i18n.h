#pragma once

#include "i18n_data.h"
#include <stdbool.h>

#ifdef __cplusplus
extern "C" {
#endif

void i18n_set_lang(i18n_lang_t lang);
i18n_lang_t i18n_get_lang(void);
const char *i18n_get(i18n_str_id_t id);
const char *i18n_get_lang_code(i18n_lang_t lang);

/* Returns true if a pre-shaped Devanagari 1-bit strip is available */
bool i18n_get_strip(i18n_lang_t lang,
                    i18n_str_id_t id,
                    const uint8_t **bits_out,
                    uint16_t *width_out,
                    uint8_t *height_out);

#ifdef __cplusplus
}
#endif
