#include "i18n.h"
#include <stddef.h>

static i18n_lang_t s_current_lang = LANG_EN;

void i18n_set_lang(i18n_lang_t lang)
{
    if (lang >= 0 && lang < LANG_COUNT) {
        s_current_lang = lang;
    }
}

i18n_lang_t i18n_get_lang(void)
{
    return s_current_lang;
}

const char *i18n_get(i18n_str_id_t id)
{
    if (id < 0 || id >= STR_COUNT) return "";
    return kI18nUtf8[s_current_lang][id];
}

const char *i18n_get_lang_code(i18n_lang_t lang)
{
    switch (lang) {
        case LANG_HI: return "HI";
        case LANG_MR: return "MR";
        default:      return "EN";
    }
}

bool i18n_get_strip(i18n_lang_t lang,
                    i18n_str_id_t id,
                    const uint8_t **bits_out,
                    uint16_t *width_out,
                    uint8_t *height_out)
{
    if (lang != LANG_HI && lang != LANG_MR) return false;
    if (id < 0 || id >= STR_COUNT) return false;

    int lidx = (lang == LANG_HI) ? 0 : 1;
    const i18n_bitmap_strip_t *st = &kI18nDevaStrips[lidx][id];
    if (st->width == 0 || st->height == 0) return false;

    if (bits_out)   *bits_out   = &kI18nDevaBitmapData[st->offset];
    if (width_out)  *width_out  = st->width;
    if (height_out) *height_out = st->height;
    return true;
}
