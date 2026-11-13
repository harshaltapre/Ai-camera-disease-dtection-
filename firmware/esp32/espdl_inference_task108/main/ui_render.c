#include "ui_render.h"
#include "display_driver.h"
#include "display_config.h"
#include <stdio.h>
#include <string.h>

#ifndef DISPLAY_WIDTH
#define DISPLAY_WIDTH LCD_H_RES
#endif
#ifndef DISPLAY_HEIGHT
#define DISPLAY_HEIGHT LCD_V_RES
#endif

/* Minimalist 8x8 font (standard ASCII 32 to 127) */
static const uint8_t font8x8_basic[96][8] = {
    {0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00}, // 32 ' '
    {0x18,0x3C,0x3C,0x18,0x18,0x00,0x18,0x00}, // 33 '!'
    {0x66,0x66,0x24,0x00,0x00,0x00,0x00,0x00}, // 34 '"'
    {0x6C,0x6C,0xFE,0x6C,0xFE,0x6C,0x6C,0x00}, // 35 '#'
    {0x18,0x3E,0x60,0x3C,0x06,0x7C,0x18,0x00}, // 36 '$'
    {0x00,0x63,0x66,0x0C,0x18,0x33,0x63,0x00}, // 37 '%'
    {0x38,0x6C,0x38,0x76,0xDC,0xCC,0x76,0x00}, // 38 '&'
    {0x60,0x60,0x20,0x00,0x00,0x00,0x00,0x00}, // 39 '''
    {0x0C,0x18,0x30,0x30,0x30,0x18,0x0C,0x00}, // 40 '('
    {0x30,0x18,0x0C,0x0C,0x0C,0x18,0x30,0x00}, // 41 ')'
    {0x00,0x66,0x3C,0xFF,0x3C,0x66,0x00,0x00}, // 42 '*'
    {0x00,0x18,0x18,0x7E,0x18,0x18,0x00,0x00}, // 43 '+'
    {0x00,0x00,0x00,0x00,0x00,0x18,0x18,0x30}, // 44 ','
    {0x00,0x00,0x00,0x7E,0x00,0x00,0x00,0x00}, // 45 '-'
    {0x00,0x00,0x00,0x00,0x00,0x18,0x18,0x00}, // 46 '.'
    {0x00,0x03,0x06,0x0C,0x18,0x30,0x60,0x00}, // 47 '/'
    {0x3C,0x66,0x6E,0x76,0x66,0x66,0x3C,0x00}, // 48 '0'
    {0x18,0x18,0x38,0x18,0x18,0x18,0x7E,0x00}, // 49 '1'
    {0x3C,0x66,0x06,0x0C,0x18,0x30,0x7E,0x00}, // 50 '2'
    {0x3C,0x66,0x06,0x1C,0x06,0x66,0x3C,0x00}, // 51 '3'
    {0x06,0x0E,0x1E,0x36,0x66,0x7F,0x06,0x00}, // 52 '4'
    {0x7E,0x60,0x7C,0x06,0x06,0x66,0x3C,0x00}, // 53 '5'
    {0x3C,0x66,0x60,0x7C,0x66,0x66,0x3C,0x00}, // 54 '6'
    {0x7E,0x66,0x06,0x0C,0x18,0x18,0x18,0x00}, // 55 '7'
    {0x3C,0x66,0x66,0x3C,0x66,0x66,0x3C,0x00}, // 56 '8'
    {0x3C,0x66,0x66,0x3E,0x06,0x66,0x3C,0x00}, // 57 '9'
    {0x00,0x18,0x18,0x00,0x00,0x18,0x18,0x00}, // 58 ':'
    {0x00,0x18,0x18,0x00,0x00,0x18,0x18,0x30}, // 59 ';'
    {0x06,0x0C,0x18,0x30,0x18,0x0C,0x06,0x00}, // 60 '<'
    {0x00,0x00,0x7E,0x00,0x7E,0x00,0x00,0x00}, // 61 '='
    {0x30,0x18,0x0C,0x06,0x0C,0x18,0x30,0x00}, // 62 '>'
    {0x3C,0x66,0x06,0x0C,0x18,0x00,0x18,0x00}, // 63 '?'
    {0x3C,0x66,0x6E,0x6E,0x60,0x62,0x3C,0x00}, // 64 '@'
    {0x18,0x3C,0x66,0x66,0x7E,0x66,0x66,0x00}, // 65 'A'
    {0x7C,0x66,0x66,0x7C,0x66,0x66,0x7C,0x00}, // 66 'B'
    {0x3C,0x66,0x60,0x60,0x60,0x66,0x3C,0x00}, // 67 'C'
    {0x78,0x6C,0x66,0x66,0x66,0x6C,0x78,0x00}, // 68 'D'
    {0x7E,0x60,0x60,0x78,0x60,0x60,0x7E,0x00}, // 69 'E'
    {0x7E,0x60,0x60,0x78,0x60,0x60,0x60,0x00}, // 70 'F'
    {0x3C,0x66,0x60,0x6E,0x66,0x66,0x3C,0x00}, // 71 'G'
    {0x66,0x66,0x66,0x7E,0x66,0x66,0x66,0x00}, // 72 'H'
    {0x3C,0x18,0x18,0x18,0x18,0x18,0x3C,0x00}, // 73 'I'
    {0x0E,0x06,0x06,0x06,0x06,0x66,0x3C,0x00}, // 74 'J'
    {0x66,0x6C,0x78,0x70,0x78,0x6C,0x66,0x00}, // 75 'K'
    {0x60,0x60,0x60,0x60,0x60,0x60,0x7E,0x00}, // 76 'L'
    {0x63,0x77,0x7F,0x6B,0x63,0x63,0x63,0x00}, // 77 'M'
    {0x66,0x76,0x7E,0x7E,0x6E,0x66,0x66,0x00}, // 78 'N'
    {0x3C,0x66,0x66,0x66,0x66,0x66,0x3C,0x00}, // 79 'O'
    {0x7C,0x66,0x66,0x7C,0x60,0x60,0x60,0x00}, // 80 'P'
    {0x3C,0x66,0x66,0x66,0x6E,0x3C,0x0E,0x00}, // 81 'Q'
    {0x7C,0x66,0x66,0x7C,0x6C,0x66,0x66,0x00}, // 82 'R'
    {0x3C,0x66,0x60,0x3C,0x06,0x66,0x3C,0x00}, // 83 'S'
    {0x7E,0x5A,0x18,0x18,0x18,0x18,0x18,0x00}, // 84 'T'
    {0x66,0x66,0x66,0x66,0x66,0x66,0x3C,0x00}, // 85 'U'
    {0x66,0x66,0x66,0x66,0x66,0x3C,0x18,0x00}, // 86 'V'
    {0x63,0x63,0x63,0x6B,0x7F,0x77,0x63,0x00}, // 87 'W'
    {0x66,0x66,0x3C,0x18,0x3C,0x66,0x66,0x00}, // 88 'X'
    {0x66,0x66,0x66,0x3C,0x18,0x18,0x18,0x00}, // 89 'Y'
    {0x7E,0x06,0x0C,0x18,0x30,0x60,0x7E,0x00}, // 90 'Z'
    {0x3C,0x30,0x30,0x30,0x30,0x30,0x3C,0x00}, // 91 '['
    {0x00,0x60,0x30,0x18,0x0C,0x06,0x03,0x00}, // 92 '\'
    {0x3C,0x0C,0x0C,0x0C,0x0C,0x0C,0x3C,0x00}, // 93 ']'
    {0x18,0x3C,0x66,0x00,0x00,0x00,0x00,0x00}, // 94 '^'
    {0x00,0x00,0x00,0x00,0x00,0x00,0x00,0xFF}, // 95 '_'
    {0x30,0x18,0x0C,0x00,0x00,0x00,0x00,0x00}, // 96 '`'
    {0x00,0x00,0x3C,0x06,0x3E,0x66,0x3E,0x00}, // 97 'a'
    {0x60,0x60,0x7C,0x66,0x66,0x66,0x7C,0x00}, // 98 'b'
    {0x00,0x00,0x3C,0x66,0x60,0x66,0x3C,0x00}, // 99 'c'
    {0x06,0x06,0x3E,0x66,0x66,0x66,0x3E,0x00}, // 100 'd'
    {0x00,0x00,0x3C,0x66,0x7E,0x60,0x3C,0x00}, // 101 'e'
    {0x0E,0x18,0x7E,0x18,0x18,0x18,0x18,0x00}, // 102 'f'
    {0x00,0x00,0x3E,0x66,0x66,0x3E,0x06,0x3C}, // 103 'g'
    {0x60,0x60,0x7C,0x66,0x66,0x66,0x66,0x00}, // 104 'h'
    {0x18,0x00,0x38,0x18,0x18,0x18,0x3C,0x00}, // 105 'i'
    {0x06,0x00,0x0E,0x06,0x06,0x66,0x3C,0x00}, // 106 'j'
    {0x60,0x60,0x66,0x6C,0x78,0x6C,0x66,0x00}, // 107 'k'
    {0x38,0x18,0x18,0x18,0x18,0x18,0x3C,0x00}, // 108 'l'
    {0x00,0x00,0x66,0x7F,0x7F,0x6B,0x63,0x00}, // 109 'm'
    {0x00,0x00,0x7C,0x66,0x66,0x66,0x66,0x00}, // 110 'n'
    {0x00,0x00,0x3C,0x66,0x66,0x66,0x3C,0x00}, // 111 'o'
    {0x00,0x00,0x7C,0x66,0x66,0x7C,0x60,0x60}, // 112 'p'
    {0x00,0x00,0x3E,0x66,0x66,0x3E,0x06,0x06}, // 113 'q'
    {0x00,0x00,0x7C,0x66,0x60,0x60,0x60,0x00}, // 114 'r'
    {0x00,0x00,0x3E,0x60,0x3C,0x06,0x7C,0x00}, // 115 's'
    {0x18,0x18,0x7E,0x18,0x18,0x18,0x0E,0x00}, // 116 't'
    {0x00,0x00,0x66,0x66,0x66,0x66,0x3E,0x00}, // 117 'u'
    {0x00,0x00,0x66,0x66,0x66,0x3C,0x18,0x00}, // 118 'v'
    {0x00,0x00,0x63,0x6B,0x7F,0x3E,0x36,0x00}, // 119 'w'
    {0x00,0x00,0x66,0x3C,0x18,0x3C,0x66,0x00}, // 120 'x'
    {0x00,0x00,0x66,0x66,0x66,0x3E,0x06,0x3C}, // 121 'y'
    {0x00,0x00,0x7E,0x0C,0x18,0x30,0x7E,0x00}, // 122 'z'
    {0x0E,0x18,0x18,0x70,0x18,0x18,0x0E,0x00}, // 123 '{'
    {0x18,0x18,0x18,0x00,0x18,0x18,0x18,0x00}, // 124 '|'
    {0x70,0x18,0x18,0x0E,0x18,0x18,0x70,0x00}, // 125 '}'
    {0x76,0xDC,0x00,0x00,0x00,0x00,0x00,0x00}, // 126 '~'
    {0x7E,0x7E,0x7E,0x7E,0x7E,0x7E,0x7E,0x00}, // 127
};

static inline uint16_t swap16(uint16_t c)
{
    return (uint16_t)((c >> 8) | (c << 8));
}

void ui_clear_screen(uint16_t color)
{
    display_clear(color);
}

void ui_draw_rect(int x0, int y0, int x1, int y1, uint16_t color)
{
    if (x0 < 0) x0 = 0;
    if (y0 < 0) y0 = 0;
    if (x1 >= DISPLAY_WIDTH) x1 = DISPLAY_WIDTH - 1;
    if (y1 >= DISPLAY_HEIGHT) y1 = DISPLAY_HEIGHT - 1;
    if (x0 > x1 || y0 > y1) return;
    display_fill_rect(x0, y0, x1, y1, color);
}

void ui_draw_rounded_rect(int x0, int y0, int x1, int y1, int r, uint16_t color)
{
    if (x1 - x0 < 2 * r) r = (x1 - x0) / 2;
    if (y1 - y0 < 2 * r) r = (y1 - y0) / 2;
    if (r <= 1) {
        ui_draw_rect(x0, y0, x1, y1, color);
        return;
    }
    ui_draw_rect(x0 + r, y0, x1 - r, y1, color);
    ui_draw_rect(x0, y0 + r, x0 + r - 1, y1 - r, color);
    ui_draw_rect(x1 - r + 1, y0 + r, x1, y1 - r, color);
    for (int dy = 1; dy < r; dy++) {
        int dx = (r * dy) / (r + 1);
        int inset = r - 1 - dx;
        if (inset < 0) inset = 0;
        ui_draw_rect(x0 + inset, y0 + r - 1 - dy, x0 + r - 1, y0 + r - 1 - dy, color);
        ui_draw_rect(x1 - r + 1, y0 + r - 1 - dy, x1 - inset, y0 + r - 1 - dy, color);
        ui_draw_rect(x0 + inset, y1 - r + 1 + dy, x0 + r - 1, y1 - r + 1 + dy, color);
        ui_draw_rect(x1 - r + 1, y1 - r + 1 + dy, x1 - inset, y1 - r + 1 + dy, color);
    }
}

void ui_draw_card(int x0, int y0, int x1, int y1, int r, uint16_t bg_color, uint16_t border_color)
{
    ui_draw_rounded_rect(x0, y0, x1, y1, r, border_color);
    ui_draw_rounded_rect(x0 + 1, y0 + 1, x1 - 1, y1 - 1, r > 1 ? r - 1 : 0, bg_color);
}

static void draw_char_fast(int x, int y, char c, uint16_t fg, uint16_t bg, int scale)
{
    if (x < 0 || y < 0) return;
    if (c < 32 || c > 127) c = ' ';
    const uint8_t *bitmap = font8x8_basic[(int)c - 32];
    uint16_t fg_be = swap16(fg);
    uint16_t bg_be = swap16(bg);

    if (scale == 1) {
        if (x + 8 > DISPLAY_WIDTH || y + 8 > DISPLAY_HEIGHT) return;
        static uint16_t buf1[64];
        for (int row = 0; row < 8; row++) {
            uint8_t b = bitmap[row];
            for (int col = 0; col < 8; col++) {
                buf1[row * 8 + col] = (b & (0x80 >> col)) ? fg_be : bg_be;
            }
        }
        display_draw_bitmap(x, y, x + 8, y + 8, buf1);
    } else {
        static uint16_t buf2[256]; /* scale=2 => 16x16 */
        int s = 2;
        int dim = 16;
        if (x + dim > DISPLAY_WIDTH || y + dim > DISPLAY_HEIGHT) return;
        for (int row = 0; row < 8; row++) {
            uint8_t b = bitmap[row];
            for (int col = 0; col < 8; col++) {
                uint16_t col_val = (b & (0x80 >> col)) ? fg_be : bg_be;
                for (int sy = 0; sy < s; sy++) {
                    for (int sx = 0; sx < s; sx++) {
                        buf2[(row * s + sy) * dim + (col * s + sx)] = col_val;
                    }
                }
            }
        }
        display_draw_bitmap(x, y, x + dim, y + dim, buf2);
    }
}

void ui_draw_string(int x, int y, const char *str, uint16_t fg_color, uint16_t bg_color, int scale)
{
    if (!str) return;
    int s = (scale >= 2) ? 2 : 1;
    int step = 8 * s;
    int cx = x;
    while (*str && cx + step <= DISPLAY_WIDTH) {
        draw_char_fast(cx, y, *str++, fg_color, bg_color, s);
        cx += step;
    }
}

void ui_draw_string_wrapped(int x, int y, int max_w, int max_lines, const char *str,
                            uint16_t fg_color, uint16_t bg_color)
{
    if (!str || max_w < 8 || max_lines < 1) return;
    int cols = max_w / 8;
    if (cols < 1) cols = 1;
    int line = 0;
    const char *p = str;
    while (*p && line < max_lines) {
        int len = (int)strlen(p);
        int take = (len <= cols) ? len : cols;
        if (len > cols) {
            int sp = take;
            while (sp > 0 && p[sp] != ' ') sp--;
            if (sp > 0) take = sp;
        }
        char tmp[48];
        int copy_n = (take < (int)sizeof(tmp) - 1) ? take : (int)sizeof(tmp) - 1;
        memcpy(tmp, p, (size_t)copy_n);
        tmp[copy_n] = '\0';
        ui_draw_string(x, y + line * 11, tmp, fg_color, bg_color, 1);
        p += take;
        while (*p == ' ') p++;
        line++;
    }
}

static void draw_deva_strip(int x, int y, int max_w, const uint8_t *bits,
                            uint16_t w, uint8_t h, uint16_t fg, uint16_t bg)
{
    if (!bits || w == 0 || h == 0 || x < 0 || y < 0) return;
    int draw_w = w;
    if (max_w > 0 && draw_w > max_w) draw_w = max_w;
    if (x + draw_w > DISPLAY_WIDTH) draw_w = DISPLAY_WIDTH - x;
    if (draw_w <= 0 || y + h > DISPLAY_HEIGHT) return;

    uint16_t fg_be = swap16(fg);
    uint16_t bg_be = swap16(bg);
    static uint16_t s_row_buf[320];
    int row_bytes = (w + 7) / 8;

    for (int r = 0; r < h; r++) {
        const uint8_t *rptr = bits + r * row_bytes;
        for (int c = 0; c < draw_w; c++) {
            bool on = (rptr[c >> 3] & (0x80 >> (c & 7))) != 0;
            s_row_buf[c] = on ? fg_be : bg_be;
        }
        display_draw_bitmap(x, y + r, x + draw_w, y + r + 1, s_row_buf);
    }
}

void ui_draw_i18n_lang(int x, int y, int max_w, i18n_lang_t lang, i18n_str_id_t id,
                       uint16_t fg, uint16_t bg, int en_scale)
{
    if (lang == LANG_HI || lang == LANG_MR) {
        const uint8_t *bits = NULL;
        uint16_t w = 0;
        uint8_t h = 0;
        if (i18n_get_strip(lang, id, &bits, &w, &h)) {
            draw_deva_strip(x, y, max_w, bits, w, h, fg, bg);
            return;
        }
    }
    const char *s = (id >= 0 && id < STR_COUNT) ? kI18nUtf8[LANG_EN][id] : "";
    if (max_w > 0) {
        int s_px = (int)strlen(s) * 8 * ((en_scale >= 2) ? 2 : 1);
        if (s_px > max_w && en_scale >= 2) en_scale = 1;
    }
    ui_draw_string(x, y, s, fg, bg, en_scale);
}

void ui_draw_i18n(int x, int y, int max_w, i18n_str_id_t id, uint16_t fg, uint16_t bg, int en_scale)
{
    ui_draw_i18n_lang(x, y, max_w, i18n_get_lang(), id, fg, bg, en_scale);
}

void ui_draw_button(int x0, int y0, int x1, int y1, const char *label,
                    uint16_t bg_color, uint16_t text_color, uint16_t border_color)
{
    ui_draw_card(x0, y0, x1, y1, 8, bg_color, border_color);
    if (!label) return;
    int len = (int)strlen(label);
    int tw = len * 8;
    int tx = x0 + ((x1 - x0 + 1) - tw) / 2;
    int ty = y0 + ((y1 - y0 + 1) - 8) / 2;
    if (tx < x0 + 4) tx = x0 + 4;
    ui_draw_string(tx, ty, label, text_color, bg_color, 1);
}

void ui_draw_button_i18n(int x0, int y0, int x1, int y1, i18n_str_id_t str_id,
                         uint16_t bg_color, uint16_t text_color, uint16_t border_color)
{
    ui_draw_card(x0, y0, x1, y1, 8, bg_color, border_color);
    i18n_lang_t lang = i18n_get_lang();
    if (lang == LANG_EN) {
        const char *s = kI18nUtf8[LANG_EN][str_id];
        int tw = (int)strlen(s) * 8;
        int tx = x0 + ((x1 - x0 + 1) - tw) / 2;
        int ty = y0 + ((y1 - y0 + 1) - 8) / 2;
        if (tx < x0 + 4) tx = x0 + 4;
        ui_draw_string(tx, ty, s, text_color, bg_color, 1);
    } else {
        const uint8_t *bits = NULL;
        uint16_t w = 0;
        uint8_t h = 0;
        if (i18n_get_strip(lang, str_id, &bits, &w, &h)) {
            int max_w = (x1 - x0) - 8;
            int draw_w = (w > max_w) ? max_w : w;
            int tx = x0 + ((x1 - x0 + 1) - draw_w) / 2;
            int ty = y0 + ((y1 - y0 + 1) - h) / 2;
            draw_deva_strip(tx, ty, max_w, bits, w, h, text_color, bg_color);
        }
    }
}

void ui_draw_status_chip(int x0, int y0, int x1, int y1, const char *text,
                         uint16_t bg_color, uint16_t text_color)
{
    ui_draw_rounded_rect(x0, y0, x1, y1, (y1 - y0) / 2, bg_color);
    if (!text) return;
    int tw = (int)strlen(text) * 8;
    int tx = x0 + ((x1 - x0 + 1) - tw) / 2;
    int ty = y0 + ((y1 - y0 + 1) - 8) / 2;
    if (tx < x0 + 3) tx = x0 + 3;
    ui_draw_string(tx, ty, text, text_color, bg_color, 1);
}

void ui_generate_thumbnail(const uint8_t *rgb888_224x224, uint16_t *rgb565_112x112)
{
    if (!rgb888_224x224 || !rgb565_112x112) return;
    for (int y = 0; y < 112; y++) {
        int src_y = y * 2;
        for (int x = 0; x < 112; x++) {
            int src_idx = (src_y * 224 + x * 2) * 3;
            uint8_t r = rgb888_224x224[src_idx];
            uint8_t g = rgb888_224x224[src_idx + 1];
            uint8_t b = rgb888_224x224[src_idx + 2];
            uint16_t c = (uint16_t)(((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3));
            rgb565_112x112[y * 112 + x] = swap16(c);
        }
    }
}

void ui_draw_thumbnail(int x0, int y0, const uint16_t *rgb565_112x112)
{
    if (!rgb565_112x112) return;
    display_draw_bitmap(x0, y0, x0 + 112, y0 + 112, rgb565_112x112);
}

static void draw_bottom_nav_bar(int active_tab)
{
    ui_draw_rect(0, 203, 319, 203, COLOR_MD_OUTLINE);
    ui_draw_rect(0, 204, 319, 239, COLOR_MD_SURFACE);

    const i18n_str_id_t labels[4] = {
        STR_NAV_HOME, STR_NAV_HISTORY, STR_NAV_STATS, STR_NAV_SETTINGS
    };
    for (int i = 0; i < 4; i++) {
        int x0 = i * 80;
        int x1 = x0 + 79;
        bool act = (i == active_tab);
        uint16_t pill_bg = act ? COLOR_MD_PRIMARY_LIGHT : COLOR_MD_SURFACE;
        uint16_t fg      = act ? COLOR_MD_PRIMARY_DARK  : COLOR_MD_TEXT_SUB;
        if (act) {
            ui_draw_rounded_rect(x0 + 6, 207, x1 - 6, 235, 8, pill_bg);
        }
        ui_draw_i18n(x0 + 10, 214, 62, labels[i], fg, pill_bg, 1);
    }
}

/* =========================================================================
 * SCREEN IMPLEMENTATIONS
 * ========================================================================= */

void ui_render_screen_boot(const boot_diagnostics_t *diag)
{
    ui_clear_screen(COLOR_MD_BG);
    ui_draw_rect(0, 0, 319, 36, COLOR_MD_PRIMARY);
    ui_draw_i18n(14, 10, 290, STR_APP_TITLE, COLOR_WHITE, COLOR_MD_PRIMARY, 2);

    ui_draw_card(14, 48, 306, 204, 10, COLOR_MD_SURFACE, COLOR_MD_OUTLINE);
    if (diag) {
        ui_draw_string(26, 62,  diag->sd_ok     ? "[OK] SD Card Mounted"        : "[ERR] SD Card Missing",
                       diag->sd_ok ? COLOR_MD_GREEN : COLOR_MD_RED, COLOR_MD_SURFACE, 1);
        ui_draw_string(26, 84,  diag->model_ok  ? "[OK] Cotton INT8 SHA256"     : "[ERR] Model Integrity",
                       diag->model_ok ? COLOR_MD_GREEN : COLOR_MD_RED, COLOR_MD_SURFACE, 1);
        ui_draw_string(26, 106, diag->camera_ok ? "[OK] OV3660 Camera SVGA"     : "[ERR] Camera Init",
                       diag->camera_ok ? COLOR_MD_GREEN : COLOR_MD_RED, COLOR_MD_SURFACE, 1);
        ui_draw_string(26, 128, diag->touch_ok  ? "[OK] HR2046 Touchscreen"     : "[WARN] Touch Inactive",
                       diag->touch_ok ? COLOR_MD_GREEN : COLOR_MD_ORANGE, COLOR_MD_SURFACE, 1);
        char mem[44];
        snprintf(mem, sizeof(mem), "PSRAM Free: %u KB | SRAM: %u KB",
                 (unsigned)diag->free_psram_kb, (unsigned)diag->free_internal_kb);
        ui_draw_string(26, 156, mem, COLOR_MD_TEXT_SUB, COLOR_MD_SURFACE, 1);
    }
    ui_draw_string(26, 182, "4 Crops: Cotton (Ready), 3 Coming Soon", COLOR_MD_TEXT_MAIN, COLOR_MD_SURFACE, 1);
}

void ui_render_boot_anim_step(int progress_pct, const char *stage_label)
{
    int pct = (progress_pct < 0) ? 0 : (progress_pct > 100 ? 100 : progress_pct);
    ui_draw_rect(20, 210, 300, 222, COLOR_MD_BG);
    ui_draw_rounded_rect(20, 212, 300, 222, 5, COLOR_MD_SURFACE_ALT);
    int fill_w = (280 * pct) / 100;
    if (fill_w > 4) {
        ui_draw_rounded_rect(20, 212, 20 + fill_w, 222, 5, COLOR_MD_PRIMARY);
    }
    if (stage_label) {
        ui_draw_rect(20, 225, 300, 236, COLOR_MD_BG);
        ui_draw_string(20, 226, stage_label, COLOR_MD_TEXT_SUB, COLOR_MD_BG, 1);
    }
}

void ui_render_screen_home(const boot_diagnostics_t *diag, const stats_summary_t *stats)
{
    ui_clear_screen(COLOR_MD_BG);

    /* Top App Bar with Real Hardware Status Chips */
    ui_draw_rect(0, 0, 319, 32, COLOR_MD_SURFACE);
    ui_draw_rect(0, 32, 319, 32, COLOR_MD_OUTLINE);
    ui_draw_i18n(10, 8, 128, STR_APP_TITLE, COLOR_MD_PRIMARY_DARK, COLOR_MD_SURFACE, 1);

    bool cam_ok = diag && diag->camera_ok;
    bool mod_ok = diag && diag->model_ok;
    bool sd_ok  = diag && diag->sd_ok;
    bool rdy_ok = diag && diag->system_ready;

    ui_draw_status_chip(144, 6, 183, 25, "CAM", cam_ok ? COLOR_MD_GREEN_LIGHT : COLOR_MD_RED_LIGHT,
                        cam_ok ? COLOR_MD_GREEN : COLOR_MD_RED);
    ui_draw_status_chip(187, 6, 221, 25, "AI",  mod_ok ? COLOR_MD_GREEN_LIGHT : COLOR_MD_RED_LIGHT,
                        mod_ok ? COLOR_MD_GREEN : COLOR_MD_RED);
    ui_draw_status_chip(225, 6, 259, 25, "SD",  sd_ok  ? COLOR_MD_GREEN_LIGHT : COLOR_MD_ORANGE_LIGHT,
                        sd_ok  ? COLOR_MD_GREEN : COLOR_MD_ORANGE);
    ui_draw_status_chip(263, 6, 312, 25, rdy_ok ? "RDY" : "WAIT",
                        rdy_ok ? COLOR_MD_PRIMARY_LIGHT : COLOR_MD_ORANGE_LIGHT,
                        rdy_ok ? COLOR_MD_PRIMARY_DARK : COLOR_MD_ORANGE);

    /* Disease Identification Header + Scan Count */
    ui_draw_i18n(12, 35, 190, STR_SUBTITLE_ID, COLOR_MD_TEXT_SUB, COLOR_MD_BG, 1);
    if (stats) {
        char sc[20];
        snprintf(sc, sizeof(sc), "Scans:%d", stats->total_inspections);
        ui_draw_string(240, 36, sc, COLOR_MD_TEXT_SUB, COLOR_MD_BG, 1);
    }

    /* 2x2 Crop Cards */
    /* 1. Cotton (Operational) */
    ui_draw_card(12, 50, 156, 96, 8, COLOR_MD_SURFACE, COLOR_MD_PRIMARY);
    ui_draw_i18n(20, 56, 88, STR_CROP_COTTON, COLOR_MD_TEXT_MAIN, COLOR_MD_SURFACE, 1);
    ui_draw_status_chip(106, 54, 150, 70, "RDY", COLOR_MD_GREEN_LIGHT, COLOR_MD_GREEN);
    ui_draw_string(20, 78, "Task99 INT8 (5)", COLOR_MD_TEXT_SUB, COLOR_MD_SURFACE, 1);

    /* 2. Tomato (Coming Soon - Disabled) */
    ui_draw_card(164, 50, 308, 96, 8, COLOR_MD_SURFACE_ALT, COLOR_MD_OUTLINE);
    ui_draw_i18n(172, 56, 128, STR_CROP_TOMATO, COLOR_MD_TEXT_SUB, COLOR_MD_SURFACE_ALT, 1);
    ui_draw_i18n(172, 76, 128, STR_COMING_SOON, COLOR_MD_ORANGE, COLOR_MD_SURFACE_ALT, 1);

    /* 3. Chilli (Coming Soon - Disabled) */
    ui_draw_card(12, 102, 156, 148, 8, COLOR_MD_SURFACE_ALT, COLOR_MD_OUTLINE);
    ui_draw_i18n(20, 108, 128, STR_CROP_CHILLI, COLOR_MD_TEXT_SUB, COLOR_MD_SURFACE_ALT, 1);
    ui_draw_i18n(20, 128, 128, STR_COMING_SOON, COLOR_MD_ORANGE, COLOR_MD_SURFACE_ALT, 1);

    /* 4. Soybean (Coming Soon - Disabled) */
    ui_draw_card(164, 102, 308, 148, 8, COLOR_MD_SURFACE_ALT, COLOR_MD_OUTLINE);
    ui_draw_i18n(172, 108, 128, STR_CROP_SOYBEAN, COLOR_MD_TEXT_SUB, COLOR_MD_SURFACE_ALT, 1);
    ui_draw_i18n(172, 128, 128, STR_COMING_SOON, COLOR_MD_ORANGE, COLOR_MD_SURFACE_ALT, 1);

    /* Quick Action Strip */
    ui_draw_button_i18n(12, 154, 156, 196, STR_MENU_TREATMENT, COLOR_MD_SURFACE, COLOR_MD_PRIMARY_DARK, COLOR_MD_OUTLINE);
    ui_draw_button_i18n(164, 154, 308, 196, STR_MENU_LIGHTING, COLOR_MD_SURFACE, COLOR_MD_PRIMARY_DARK, COLOR_MD_OUTLINE);

    draw_bottom_nav_bar(0);
}

void ui_render_screen_crop_load(const crop_model_entry_t *entry)
{
    ui_clear_screen(COLOR_MD_BG);
    ui_draw_rect(0, 0, 319, 32, COLOR_MD_PRIMARY);
    ui_draw_string(12, 10, entry ? entry->name : "Crop Model", COLOR_WHITE, COLOR_MD_PRIMARY, 1);

    ui_draw_card(12, 42, 308, 180, 10, COLOR_MD_SURFACE, COLOR_MD_OUTLINE);
    if (!entry || !entry->available) {
        ui_draw_i18n(24, 60, 270, STR_COMING_SOON, COLOR_MD_ORANGE, COLOR_MD_SURFACE, 2);
        ui_draw_i18n(24, 92, 270, STR_MODEL_NOT_AVAIL, COLOR_MD_TEXT_MAIN, COLOR_MD_SURFACE, 1);
        ui_draw_string(24, 122, "Planned SD Path:", COLOR_MD_TEXT_SUB, COLOR_MD_SURFACE, 1);
        ui_draw_string(24, 138, entry ? entry->sd_dir : "/sdcard/plant_ai/models/", COLOR_MD_TEXT_SUB, COLOR_MD_SURFACE, 1);
    } else {
        ui_draw_i18n(24, 54, 260, STR_LOADING_MODEL, COLOR_MD_PRIMARY_DARK, COLOR_MD_SURFACE, 1);
        ui_draw_string(24, 80, entry->sha_verified ? "[OK] SHA-256 Verified" : "[ERR] SHA-256 Failed",
                       entry->sha_verified ? COLOR_MD_GREEN : COLOR_MD_RED, COLOR_MD_SURFACE, 1);
        ui_draw_string(24, 100, entry->metadata_verified ? "[OK] Metadata Compatible" : "[ERR] Metadata Invalid",
                       entry->metadata_verified ? COLOR_MD_GREEN : COLOR_MD_RED, COLOR_MD_SURFACE, 1);
        ui_draw_string(24, 120, entry->loaded_in_psram ? "[OK] Loaded in PSRAM" : "[ERR] PSRAM Load Failed",
                       entry->loaded_in_psram ? COLOR_MD_GREEN : COLOR_MD_RED, COLOR_MD_SURFACE, 1);
        ui_draw_string(24, 146, entry->status_text, COLOR_MD_TEXT_SUB, COLOR_MD_SURFACE, 1);
    }
    ui_draw_button_i18n(12, 192, 154, 232, STR_BTN_HOME, COLOR_MD_SURFACE, COLOR_MD_TEXT_MAIN, COLOR_MD_OUTLINE);
}

void ui_render_screen_mode_select(const crop_model_entry_t *entry)
{
    ui_clear_screen(COLOR_MD_BG);
    ui_draw_rect(0, 0, 319, 32, COLOR_MD_PRIMARY);
    ui_draw_i18n(10, 8, 220, STR_SELECT_MODE, COLOR_WHITE, COLOR_MD_PRIMARY, 1);
    ui_draw_status_chip(238, 6, 312, 26, entry ? entry->name : "Cotton", COLOR_MD_PRIMARY_LIGHT, COLOR_MD_PRIMARY_DARK);

    ui_draw_card(12, 38, 156, 112, 8, COLOR_MD_SURFACE, COLOR_MD_PRIMARY);
    ui_draw_i18n(20, 48, 128, STR_MODE_STANDARD, COLOR_MD_PRIMARY_DARK, COLOR_MD_SURFACE, 1);
    ui_draw_string(20, 76, "1 Frame + Gate", COLOR_MD_TEXT_SUB, COLOR_MD_SURFACE, 1);
    ui_draw_string(20, 92, "Fast AI Scan", COLOR_MD_TEXT_SUB, COLOR_MD_SURFACE, 1);

    ui_draw_card(164, 38, 308, 112, 8, COLOR_MD_SURFACE, COLOR_MD_OUTLINE);
    ui_draw_i18n(172, 48, 128, STR_MODE_PRECISION, COLOR_MD_PRIMARY_DARK, COLOR_MD_SURFACE, 1);
    ui_draw_string(172, 76, "Up to 5 Frames", COLOR_MD_TEXT_SUB, COLOR_MD_SURFACE, 1);
    ui_draw_string(172, 92, "Logit Consensus", COLOR_MD_TEXT_SUB, COLOR_MD_SURFACE, 1);

    ui_draw_card(12, 120, 156, 190, 8, COLOR_MD_SURFACE, COLOR_MD_OUTLINE);
    ui_draw_i18n(20, 130, 128, STR_MODE_LOWLIGHT, COLOR_MD_ORANGE, COLOR_MD_SURFACE, 1);
    ui_draw_string(20, 154, "Luma Validation", COLOR_MD_TEXT_SUB, COLOR_MD_SURFACE, 1);
    ui_draw_string(20, 170, "Warn & Retry", COLOR_MD_TEXT_SUB, COLOR_MD_SURFACE, 1);

    ui_draw_card(164, 120, 308, 190, 8, COLOR_MD_SURFACE, COLOR_MD_OUTLINE);
    ui_draw_i18n(172, 130, 128, STR_MODE_BATCH, COLOR_MD_GREEN, COLOR_MD_SURFACE, 1);
    ui_draw_string(172, 154, "Multi-Leaf Run", COLOR_MD_TEXT_SUB, COLOR_MD_SURFACE, 1);
    ui_draw_string(172, 170, "Batch Summary", COLOR_MD_TEXT_SUB, COLOR_MD_SURFACE, 1);

    ui_draw_button_i18n(12, 198, 154, 234, STR_BTN_HOME, COLOR_MD_SURFACE, COLOR_MD_TEXT_MAIN, COLOR_MD_OUTLINE);
    ui_draw_button_i18n(166, 198, 308, 234, STR_MENU_LIGHTING, COLOR_MD_SURFACE, COLOR_MD_PRIMARY_DARK, COLOR_MD_OUTLINE);
}

void ui_render_screen_camera_lighting(const lighting_state_t *light,
                                      const uint16_t *preview_thumb, bool preview_valid)
{
    ui_clear_screen(COLOR_MD_BG);
    ui_draw_rect(0, 0, 319, 32, COLOR_MD_SURFACE);
    ui_draw_rect(0, 32, 319, 32, COLOR_MD_OUTLINE);
    ui_draw_i18n(10, 8, 200, STR_MENU_LIGHTING, COLOR_MD_PRIMARY_DARK, COLOR_MD_SURFACE, 1);
    ui_draw_status_chip(216, 6, 310, 26, (light && light->camera_ok) ? "CAM OK" : "CAM ERR",
                        (light && light->camera_ok) ? COLOR_MD_GREEN_LIGHT : COLOR_MD_RED_LIGHT,
                        (light && light->camera_ok) ? COLOR_MD_GREEN : COLOR_MD_RED);

    /* Left: 112x112 Live Preview & Quality */
    ui_draw_card(10, 38, 126, 154, 6, COLOR_MD_SURFACE, COLOR_MD_OUTLINE);
    if (preview_valid && preview_thumb) {
        ui_draw_thumbnail(12, 40, preview_thumb);
    } else {
        ui_draw_string(24, 90, "No Preview", COLOR_MD_TEXT_SUB, COLOR_MD_SURFACE, 1);
    }
    char qbuf[24];
    snprintf(qbuf, sizeof(qbuf), "Luma:%.0f G:%.1f",
             light ? light->preview_luma : 0.0f,
             light ? light->preview_gradient : 0.0f);
    ui_draw_string(10, 162, qbuf, COLOR_MD_TEXT_SUB, COLOR_MD_BG, 1);

    /* Right: Hardware-Honest LED & Lighting Controls */
    ui_draw_card(134, 38, 310, 72, 6, COLOR_MD_ORANGE_LIGHT, COLOR_MD_ORANGE);
    ui_draw_i18n(140, 46, 164, STR_LED_NOT_FITTED, COLOR_MD_ORANGE, COLOR_MD_ORANGE_LIGHT, 1);

    ui_draw_button(136, 78, 218, 106, (light && light->led_on) ? "LED:ON" : "LED:OFF",
                   COLOR_MD_SURFACE_ALT, COLOR_MD_TEXT_SUB, COLOR_MD_OUTLINE);
    ui_draw_button_i18n(224, 78, 304, 106,
                        (light && light->auto_lighting) ? STR_LIGHTING_AUTO : STR_LIGHTING_MANUAL,
                        COLOR_MD_PRIMARY_LIGHT, COLOR_MD_PRIMARY_DARK, COLOR_MD_PRIMARY);

    const uint8_t lvls[4] = {25, 50, 75, 100};
    const char *lbls[4] = {"25", "50", "75", "100"};
    for (int i = 0; i < 4; i++) {
        int x0 = 136 + i * 43;
        bool act = (light && light->manual_brightness_pct == lvls[i]);
        ui_draw_button(x0, 114, x0 + 39, 142, lbls[i],
                       act ? COLOR_MD_PRIMARY : COLOR_MD_SURFACE,
                       act ? COLOR_WHITE : COLOR_MD_TEXT_MAIN, COLOR_MD_OUTLINE);
    }

    ui_draw_button_i18n(136, 150, 304, 186, STR_PREVIEW, COLOR_MD_SURFACE, COLOR_MD_PRIMARY_DARK, COLOR_MD_PRIMARY);

    ui_draw_button_i18n(12, 192, 154, 232, STR_BTN_HOME, COLOR_MD_SURFACE, COLOR_MD_TEXT_MAIN, COLOR_MD_OUTLINE);
    ui_draw_button_i18n(166, 192, 308, 232, STR_BTN_START_SCAN, COLOR_MD_PRIMARY, COLOR_WHITE, COLOR_MD_PRIMARY_DARK);
}

void ui_render_screen_processing(const char *step_text, int progress_pct,
                                 const char *mode_badge,
                                 const uint16_t *thumb_112, bool thumb_valid,
                                 const char *gate_note)
{
    ui_clear_screen(COLOR_MD_BG);
    ui_draw_rect(0, 0, 319, 32, COLOR_MD_PRIMARY);
    ui_draw_i18n(12, 8, 190, STR_SCANNING, COLOR_WHITE, COLOR_MD_PRIMARY, 1);
    if (mode_badge) {
        ui_draw_status_chip(210, 6, 312, 26, mode_badge, COLOR_MD_PRIMARY_LIGHT, COLOR_MD_PRIMARY_DARK);
    }

    ui_draw_card(12, 42, 128, 158, 8, COLOR_MD_SURFACE, COLOR_MD_OUTLINE);
    if (thumb_valid && thumb_112) {
        ui_draw_thumbnail(14, 44, thumb_112);
    } else {
        ui_draw_string(30, 96, "Capturing", COLOR_MD_TEXT_SUB, COLOR_MD_SURFACE, 1);
    }

    ui_draw_card(136, 42, 308, 158, 8, COLOR_MD_SURFACE, COLOR_MD_OUTLINE);
    ui_draw_string(144, 56, step_text ? step_text : "Processing...", COLOR_MD_TEXT_MAIN, COLOR_MD_SURFACE, 1);

    int pct = progress_pct < 0 ? 0 : (progress_pct > 100 ? 100 : progress_pct);
    ui_draw_rounded_rect(144, 82, 298, 98, 6, COLOR_MD_SURFACE_ALT);
    int fill_w = (154 * pct) / 100;
    if (fill_w > 4) {
        ui_draw_rounded_rect(144, 82, 144 + fill_w, 98, 6, COLOR_MD_PRIMARY);
    }
    char pstr[16];
    snprintf(pstr, sizeof(pstr), "%d%%", pct);
    ui_draw_string(208, 108, pstr, COLOR_MD_PRIMARY_DARK, COLOR_MD_SURFACE, 1);

    if (gate_note) {
        ui_draw_string(144, 134, gate_note, COLOR_MD_GREEN, COLOR_MD_SURFACE, 1);
    }

    ui_draw_button_i18n(180, 192, 304, 232, STR_BTN_CANCEL, COLOR_MD_SURFACE, COLOR_MD_RED, COLOR_MD_RED);
}

void ui_render_screen_result(const prediction_data_t *pred,
                             const treatment_entry_t *treat,
                             result_tab_t active_tab,
                             bool is_batch_mode)
{
    if (!pred) return;
    ui_clear_screen(COLOR_MD_BG);

    uint16_t hdr_bg = COLOR_MD_RED;
    if (pred->is_uncertain) {
        hdr_bg = COLOR_MD_ORANGE;
    } else if (pred->is_healthy) {
        hdr_bg = COLOR_MD_GREEN;
    } else if (strcmp(pred->class_name, "Alternaria Leaf") == 0) {
        hdr_bg = COLOR_MD_ORANGE;
    }

    ui_draw_rect(0, 0, 319, 32, hdr_bg);
    char hdr[40];
    snprintf(hdr, sizeof(hdr), "%s (%.1f%%)",
             pred->is_uncertain ? "Uncertain" : pred->class_name,
             pred->confidence_pct);
    ui_draw_string(10, 10, hdr, COLOR_WHITE, hdr_bg, 1);

    /* 3 Tabs: Diagnosis / Treatment / Details */
    const i18n_str_id_t t_ids[3] = {STR_TAB_DIAGNOSIS, STR_TAB_TREATMENT, STR_TAB_DETAILS};
    const int tx0[3] = {8, 110, 212};
    for (int t = 0; t < 3; t++) {
        bool act = ((int)active_tab == t);
        ui_draw_button_i18n(tx0[t], 34, tx0[t] + 100, 62, t_ids[t],
                            act ? COLOR_MD_PRIMARY : COLOR_MD_SURFACE,
                            act ? COLOR_WHITE : COLOR_MD_TEXT_MAIN, COLOR_MD_OUTLINE);
    }

    if (active_tab == RESULT_TAB_DIAGNOSIS) {
        ui_draw_card(10, 68, 126, 184, 8, COLOR_MD_SURFACE, COLOR_MD_OUTLINE);
        if (pred->thumbnail_valid) ui_draw_thumbnail(12, 70, pred->thumbnail);

        ui_draw_card(132, 68, 310, 184, 8, COLOR_MD_SURFACE, COLOR_MD_OUTLINE);
        const crop_model_entry_t *cm = crop_registry_get(pred->crop);
        char l1[36];
        snprintf(l1, sizeof(l1), "Crop: %s", cm ? cm->name : "Cotton");
        ui_draw_string(140, 76, l1, COLOR_MD_TEXT_MAIN, COLOR_MD_SURFACE, 1);

        const char *mstr = (pred->mode == SCAN_MODE_PRECISION) ? "Precision" :
                           (pred->mode == SCAN_MODE_LOW_LIGHT) ? "Low-Light" :
                           (pred->mode == SCAN_MODE_BATCH)     ? "Batch" : "Standard";
        char l2[36];
        snprintf(l2, sizeof(l2), "Mode: %s", mstr);
        ui_draw_string(140, 94, l2, COLOR_MD_TEXT_SUB, COLOR_MD_SURFACE, 1);

        ui_draw_string(140, 112, "Task99 INT8", COLOR_MD_TEXT_SUB, COLOR_MD_SURFACE, 1);

        if (pred->mode == SCAN_MODE_PRECISION) {
            char pinfo[32];
            snprintf(pinfo, sizeof(pinfo), "Agree: %d/%d", pred->precision_agree, pred->precision_accepted);
            ui_draw_string(140, 130, pinfo, pred->is_uncertain ? COLOR_MD_ORANGE : COLOR_MD_GREEN, COLOR_MD_SURFACE, 1);
        } else {
            ui_draw_string(140, 130, pred->is_uncertain ? "Low Confidence!" : "AI Prediction",
                           pred->is_uncertain ? COLOR_MD_ORANGE : COLOR_MD_PRIMARY_DARK, COLOR_MD_SURFACE, 1);
        }

        ui_draw_string(140, 152, pred->sd_saved ? "SD: Saved" : "SD: Not Saved",
                       pred->sd_saved ? COLOR_MD_GREEN : COLOR_MD_ORANGE, COLOR_MD_SURFACE, 1);
        ui_draw_string(140, 168, "Not Lab Diagnosis", COLOR_MD_TEXT_SUB, COLOR_MD_SURFACE, 1);
    } else if (active_tab == RESULT_TAB_TREATMENT) {
        ui_draw_card(10, 68, 310, 184, 8, COLOR_MD_SURFACE, COLOR_MD_OUTLINE);
        if (!treat || !treat->verified_available) {
            ui_draw_i18n(18, 86, 280, STR_TREAT_UNAVAILABLE, COLOR_MD_ORANGE, COLOR_MD_SURFACE, 1);
        } else {
            ui_draw_string(18, 74, "Immediate Action:", COLOR_MD_PRIMARY_DARK, COLOR_MD_SURFACE, 1);
            ui_draw_string_wrapped(18, 86, 284, 2, treat->immediate_steps, COLOR_MD_TEXT_MAIN, COLOR_MD_SURFACE);
            ui_draw_string(18, 112, "Options / Prevention:", COLOR_MD_PRIMARY_DARK, COLOR_MD_SURFACE, 1);
            ui_draw_string_wrapped(18, 124, 284, 2, treat->treatment_options, COLOR_MD_TEXT_SUB, COLOR_MD_SURFACE);
            ui_draw_string_wrapped(18, 150, 284, 2, treat->safety_precautions, COLOR_MD_ORANGE, COLOR_MD_SURFACE);
        }
    } else {
        ui_draw_card(10, 68, 310, 184, 8, COLOR_MD_SURFACE, COLOR_MD_OUTLINE);
        char d1[40], d2[40], d3[40];
        snprintf(d1, sizeof(d1), "ID: insp_%03u | Ver: task99", (unsigned)pred->inspection_id);
        snprintf(d2, sizeof(d2), "Time: %ums (Inf:%ums)", (unsigned)pred->total_time_ms, (unsigned)pred->inference_time_ms);
        snprintf(d3, sizeof(d3), "Luma: %.0f | Grad: %.1f", pred->mean_luma, pred->spatial_gradient);
        ui_draw_string(18, 76, d1, COLOR_MD_TEXT_MAIN, COLOR_MD_SURFACE, 1);
        ui_draw_string(18, 92, d2, COLOR_MD_TEXT_SUB, COLOR_MD_SURFACE, 1);
        ui_draw_string(18, 108, d3, COLOR_MD_TEXT_SUB, COLOR_MD_SURFACE, 1);
        if (treat && treat->symptoms[0]) {
            ui_draw_string_wrapped(18, 128, 284, 3, treat->symptoms, COLOR_MD_TEXT_SUB, COLOR_MD_SURFACE);
        }
    }

    if (is_batch_mode) {
        ui_draw_button_i18n(12, 192, 154, 232, STR_NEXT_LEAF, COLOR_MD_PRIMARY, COLOR_WHITE, COLOR_MD_PRIMARY_DARK);
        ui_draw_button_i18n(166, 192, 308, 232, STR_FINISH_BATCH, COLOR_MD_SURFACE, COLOR_MD_TEXT_MAIN, COLOR_MD_OUTLINE);
    } else {
        ui_draw_button_i18n(12, 192, 154, 232, STR_BTN_SCAN_AGAIN, COLOR_MD_PRIMARY, COLOR_WHITE, COLOR_MD_PRIMARY_DARK);
        ui_draw_button_i18n(166, 192, 308, 232, STR_BTN_HOME, COLOR_MD_SURFACE, COLOR_MD_TEXT_MAIN, COLOR_MD_OUTLINE);
    }
}

void ui_render_screen_batch_summary(const batch_session_t *batch)
{
    ui_clear_screen(COLOR_MD_BG);
    ui_draw_rect(0, 0, 319, 32, COLOR_MD_PRIMARY);
    ui_draw_i18n(12, 8, 290, STR_BATCH_SUMMARY, COLOR_WHITE, COLOR_MD_PRIMARY, 1);

    ui_draw_card(12, 42, 308, 184, 8, COLOR_MD_SURFACE, COLOR_MD_OUTLINE);
    if (batch) {
        const crop_model_entry_t *cm = crop_registry_get(batch->crop);
        char s1[40];
        snprintf(s1, sizeof(s1), "Crop: %s | Total: %d (OK:%d Rej:%d)",
                 cm ? cm->name : "Cotton", batch->total_scanned, batch->valid_count, batch->rejected_count);
        ui_draw_string(20, 52, s1, COLOR_MD_TEXT_MAIN, COLOR_MD_SURFACE, 1);

        for (int c = 0; c < 5 && cm; c++) {
            char row[40];
            snprintf(row, sizeof(row), "%-18s : %d", cm->class_names[c], batch->class_counts[c]);
            ui_draw_string(20, 76 + c * 18, row,
                           (c == 3) ? COLOR_MD_GREEN : COLOR_MD_TEXT_SUB, COLOR_MD_SURFACE, 1);
        }
        ui_draw_i18n(20, 168, 280, STR_AI_DISCLAIMER, COLOR_MD_TEXT_SUB, COLOR_MD_SURFACE, 1);
    }

    ui_draw_button_i18n(12, 192, 154, 232, STR_BTN_SCAN_AGAIN, COLOR_MD_PRIMARY, COLOR_WHITE, COLOR_MD_PRIMARY_DARK);
    ui_draw_button_i18n(166, 192, 308, 232, STR_BTN_HOME, COLOR_MD_SURFACE, COLOR_MD_TEXT_MAIN, COLOR_MD_OUTLINE);
}

void ui_render_screen_reject(const rejection_data_t *rej)
{
    ui_clear_screen(COLOR_MD_BG);
    uint16_t hdr_color = COLOR_MD_RED;
    const char *hdr_title = "FRAME REJECTED";

    if (rej) {
        if (rej->is_low_light) {
            hdr_color = COLOR_MD_ORANGE;
            hdr_title = "POOR IMAGE QUALITY";
        } else if (rej->is_no_leaf) {
            hdr_color = COLOR_MD_RED;
            hdr_title = "NO LEAF DETECTED";
        } else if (rej->is_non_cotton) {
            hdr_color = COLOR_MD_ORANGE;
            hdr_title = "NON-COTTON LEAF";
        } else if (rej->is_uncertain) {
            hdr_color = COLOR_MD_ORANGE;
            hdr_title = "UNCERTAIN SPECIMEN";
        }
    }

    ui_draw_rect(0, 0, 319, 32, hdr_color);
    ui_draw_string(14, 10, hdr_title, COLOR_WHITE, hdr_color, 1);

    ui_draw_card(12, 40, 308, 184, 8, COLOR_MD_SURFACE, COLOR_MD_OUTLINE);
    if (rej) {
        /* Title and reason */
        const char *t = rej->reject_title ? rej->reject_title : "Validation Failed";
        const char *r = rej->reject_reason ? rej->reject_reason : "Image did not meet criteria";
        ui_draw_string(22, 50, t, hdr_color, COLOR_MD_SURFACE, 1);
        ui_draw_string(22, 68, r, COLOR_MD_TEXT_MAIN, COLOR_MD_SURFACE, 1);

        /* Diagnostic details depending on rejection type */
        char d1[56], d2[56], d3[56];
        if (rej->is_no_leaf) {
            snprintf(d1, sizeof(d1), "Foliage Coverage : %.1f%% (min 8.0%%)", rej->foliage_ratio * 100.0f);
            snprintf(d2, sizeof(d2), "Chlorophyll ExG  : %.1f (min 8.0)", rej->chlorophyll_ratio);
            snprintf(d3, sizeof(d3), "Skin/Wood Guard  : %s", (rej->chlorophyll_ratio < 8.0f) ? "Non-vegetation detected" : "Passed");
        } else if (rej->is_non_cotton || rej->is_uncertain) {
            snprintf(d1, sizeof(d1), "Texture Gradient : %.2f (valid 3.5..16.0)", rej->spatial_gradient);
            snprintf(d2, sizeof(d2), "Confidence/Margin: %.1f%% / %.2f", rej->top_confidence * 100.0f, rej->logit_margin);
            snprintf(d3, sizeof(d3), "Shannon Entropy  : %.2f bits (max 1.45)", rej->entropy);
        } else {
            snprintf(d1, sizeof(d1), "Mean Luma        : %.1f (valid 25..242)", rej->mean_luma);
            snprintf(d2, sizeof(d2), "Blur / Gradient  : %.2f (min 3.20)", rej->spatial_gradient);
            snprintf(d3, sizeof(d3), "Lighting State   : %s", rej->is_low_light ? "Under/Over exposed" : "Low contrast");
        }
        ui_draw_string(22, 92, d1, COLOR_MD_TEXT_SUB, COLOR_MD_SURFACE, 1);
        ui_draw_string(22, 110, d2, COLOR_MD_TEXT_SUB, COLOR_MD_SURFACE, 1);
        ui_draw_string(22, 128, d3, COLOR_MD_TEXT_SUB, COLOR_MD_SURFACE, 1);

        /* Guidance prompt */
        const char *g = rej->guidance_message ? rej->guidance_message : "Center cotton leaf under even light and retry.";
        ui_draw_string(22, 154, g, COLOR_MD_PRIMARY_DARK, COLOR_MD_SURFACE, 1);
    }

    ui_draw_button_i18n(12, 192, 154, 232, STR_BTN_RETRY, COLOR_MD_PRIMARY, COLOR_WHITE, COLOR_MD_PRIMARY_DARK);
    ui_draw_button_i18n(166, 192, 308, 232, STR_BTN_HOME, COLOR_MD_SURFACE, COLOR_MD_TEXT_MAIN, COLOR_MD_OUTLINE);
}

void ui_render_screen_history(const history_view_t *hist)
{
    ui_clear_screen(COLOR_MD_BG);
    ui_draw_rect(0, 0, 319, 32, COLOR_MD_SURFACE);
    ui_draw_rect(0, 32, 319, 32, COLOR_MD_OUTLINE);
    ui_draw_i18n(12, 8, 160, STR_NAV_HISTORY, COLOR_MD_PRIMARY_DARK, COLOR_MD_SURFACE, 1);
    ui_draw_button(196, 4, 252, 30, "<", COLOR_MD_SURFACE_ALT, COLOR_MD_TEXT_MAIN, COLOR_MD_OUTLINE);
    ui_draw_button(258, 4, 314, 30, ">", COLOR_MD_SURFACE_ALT, COLOR_MD_TEXT_MAIN, COLOR_MD_OUTLINE);

    /* Crop & Disease Filter Chips */
    const char *fc = "Crop: All";
    if (hist && hist->filter_crop >= 0) {
        const crop_model_entry_t *cm = crop_registry_get((crop_id_t)hist->filter_crop);
        fc = cm ? cm->name : "Cotton";
    }
    const char *fd = "Dis: All";
    if (hist && hist->filter_disease >= 0) {
        const crop_model_entry_t *cm = crop_registry_get(CROP_COTTON);
        if (cm && hist->filter_disease < cm->num_classes) fd = cm->class_names[hist->filter_disease];
    }
    ui_draw_button(12, 34, 154, 58, fc, COLOR_MD_SURFACE, COLOR_MD_PRIMARY_DARK, COLOR_MD_OUTLINE);
    ui_draw_button(166, 34, 308, 58, fd, COLOR_MD_SURFACE, COLOR_MD_PRIMARY_DARK, COLOR_MD_OUTLINE);

    int count = hist ? hist->filtered_count : 0;
    if (count == 0) {
        ui_draw_card(14, 72, 306, 174, 8, COLOR_MD_SURFACE, COLOR_MD_OUTLINE);
        ui_draw_i18n(36, 114, 250, STR_EMPTY_HISTORY, COLOR_MD_TEXT_SUB, COLOR_MD_SURFACE, 1);
    } else {
        int page = hist->current_page;
        int total_pages = (count + 2) / 3;
        int start = page * 3;
        const int y_tops[3] = {62, 104, 146};
        for (int row = 0; row < 3; row++) {
            int fidx = start + row;
            if (fidx >= count) break;
            const history_entry_t *e = &hist->entries[hist->filtered_indices[fidx]];
            int y0 = y_tops[row];
            ui_draw_card(12, y0, 308, y0 + 38, 6, COLOR_MD_SURFACE, COLOR_MD_OUTLINE);
            uint16_t dot = e->is_healthy ? COLOR_MD_GREEN : (e->is_uncertain ? COLOR_MD_ORANGE : COLOR_MD_RED);
            ui_draw_rounded_rect(20, y0 + 13, 30, y0 + 23, 5, dot);
            char l1[40], l2[44];
            snprintf(l1, sizeof(l1), "#%03u %s", (unsigned)e->slot_id, e->class_name);
            snprintf(l2, sizeof(l2), "%.1f%% | %ums | %s", e->confidence_pct, (unsigned)e->total_ms,
                     e->image_exists ? "IMG" : "NO IMG");
            ui_draw_string(38, y0 + 6, l1, COLOR_MD_TEXT_MAIN, COLOR_MD_SURFACE, 1);
            ui_draw_string(38, y0 + 22, l2, COLOR_MD_TEXT_SUB, COLOR_MD_SURFACE, 1);
        }
        char pg[48];
        snprintf(pg, sizeof(pg), "Page %d/%d (%d)", page + 1, total_pages, count);
        ui_draw_string(104, 189, pg, COLOR_MD_TEXT_SUB, COLOR_MD_BG, 1);
    }

    draw_bottom_nav_bar(1);
}

void ui_render_screen_history_detail(const history_entry_t *entry,
                                     const uint16_t *thumb_112, bool thumb_valid)
{
    ui_clear_screen(COLOR_MD_BG);
    ui_draw_rect(0, 0, 319, 32, COLOR_MD_PRIMARY);
    char hdr[32];
    snprintf(hdr, sizeof(hdr), "Record #%03u", entry ? (unsigned)entry->slot_id : 0);
    ui_draw_string(12, 10, hdr, COLOR_WHITE, COLOR_MD_PRIMARY, 1);

    ui_draw_card(10, 42, 126, 158, 8, COLOR_MD_SURFACE, COLOR_MD_OUTLINE);
    if (thumb_valid && thumb_112) {
        ui_draw_thumbnail(12, 44, thumb_112);
    } else {
        ui_draw_string(24, 92, "No JPEG", COLOR_MD_TEXT_SUB, COLOR_MD_SURFACE, 1);
    }

    ui_draw_card(134, 42, 310, 158, 8, COLOR_MD_SURFACE, COLOR_MD_OUTLINE);
    if (entry) {
        char c1[32], c2[32], c3[32];
        snprintf(c1, sizeof(c1), "%s", entry->class_name);
        snprintf(c2, sizeof(c2), "Conf: %.1f%%", entry->confidence_pct);
        snprintf(c3, sizeof(c3), "Time: %ums", (unsigned)entry->total_ms);
        ui_draw_string(142, 54, c1, COLOR_MD_TEXT_MAIN, COLOR_MD_SURFACE, 1);
        ui_draw_string(142, 76, c2, COLOR_MD_PRIMARY_DARK, COLOR_MD_SURFACE, 1);
        ui_draw_string(142, 98, c3, COLOR_MD_TEXT_SUB, COLOR_MD_SURFACE, 1);
        ui_draw_string(142, 120, entry->timestamp_str, COLOR_MD_TEXT_SUB, COLOR_MD_SURFACE, 1);
    }

    ui_draw_button_i18n(12, 192, 154, 232, STR_BTN_BACK, COLOR_MD_SURFACE, COLOR_MD_TEXT_MAIN, COLOR_MD_OUTLINE);
    ui_draw_button_i18n(166, 192, 308, 232, STR_BTN_HOME, COLOR_MD_PRIMARY, COLOR_WHITE, COLOR_MD_PRIMARY_DARK);
}

void ui_render_screen_stats(const stats_summary_t *stats)
{
    ui_clear_screen(COLOR_MD_BG);
    ui_draw_rect(0, 0, 319, 32, COLOR_MD_SURFACE);
    ui_draw_rect(0, 32, 319, 32, COLOR_MD_OUTLINE);
    ui_draw_i18n(10, 8, 290, STR_STATS_TITLE, COLOR_MD_PRIMARY_DARK, COLOR_MD_SURFACE, 1);

    ui_draw_i18n(12, 36, 296, STR_AI_DISCLAIMER, COLOR_MD_ORANGE, COLOR_MD_BG, 1);

    ui_draw_card(12, 54, 308, 196, 8, COLOR_MD_SURFACE, COLOR_MD_OUTLINE);
    if (stats) {
        char s1[44];
        snprintf(s1, sizeof(s1), "Total: %d | Healthy: %d | Uncert: %d",
                 stats->total_inspections, stats->healthy_count, stats->uncertain_count);
        ui_draw_string(20, 64, s1, COLOR_MD_TEXT_MAIN, COLOR_MD_SURFACE, 1);

        const crop_model_entry_t *cm = crop_registry_get(CROP_COTTON);
        for (int c = 0; c < 5 && cm; c++) {
            char row[40];
            snprintf(row, sizeof(row), "%-18s: %d", cm->class_names[c], stats->cotton_disease_counts[c]);
            ui_draw_string(20, 86 + c * 17, row, COLOR_MD_TEXT_SUB, COLOR_MD_SURFACE, 1);
        }
        char cs[44];
        snprintf(cs, sizeof(cs), "Cotton:%d Tom:%d Chi:%d Soy:%d",
                 stats->crop_counts[0], stats->crop_counts[1], stats->crop_counts[2], stats->crop_counts[3]);
        ui_draw_string(20, 174, cs, COLOR_MD_PRIMARY_DARK, COLOR_MD_SURFACE, 1);
    }

    draw_bottom_nav_bar(2);
}

void ui_render_screen_treatment_guide(crop_id_t crop, int disease_idx, const treatment_entry_t *treat)
{
    ui_clear_screen(COLOR_MD_BG);
    ui_draw_rect(0, 0, 319, 32, COLOR_MD_SURFACE);
    ui_draw_rect(0, 32, 319, 32, COLOR_MD_OUTLINE);
    ui_draw_i18n(12, 8, 210, STR_MENU_TREATMENT, COLOR_MD_PRIMARY_DARK, COLOR_MD_SURFACE, 1);
    ui_draw_button(240, 4, 312, 30, "Next >", COLOR_MD_PRIMARY_LIGHT, COLOR_MD_PRIMARY_DARK, COLOR_MD_PRIMARY);

    const char *cnames[4] = {"Cotton", "Tomato", "Chilli", "Soybean"};
    const int cx0[4] = {12, 87, 162, 237};
    for (int i = 0; i < 4; i++) {
        bool act = ((int)crop == i);
        ui_draw_button(cx0[i], 36, cx0[i] + 71, 62, cnames[i],
                       act ? COLOR_MD_PRIMARY : COLOR_MD_SURFACE,
                       act ? COLOR_WHITE : COLOR_MD_TEXT_MAIN, COLOR_MD_OUTLINE);
    }

    ui_draw_card(12, 68, 308, 186, 8, COLOR_MD_SURFACE, COLOR_MD_OUTLINE);
    if (!treat || !treat->verified_available) {
        ui_draw_i18n(20, 88, 276, STR_TREAT_UNAVAILABLE, COLOR_MD_ORANGE, COLOR_MD_SURFACE, 1);
    } else {
        ui_draw_string(20, 74, treat->disease_name, COLOR_MD_PRIMARY_DARK, COLOR_MD_SURFACE, 1);
        ui_draw_string_wrapped(20, 92, 280, 3, treat->immediate_steps, COLOR_MD_TEXT_MAIN, COLOR_MD_SURFACE);
        ui_draw_string_wrapped(20, 132, 280, 3, treat->prevention, COLOR_MD_TEXT_SUB, COLOR_MD_SURFACE);
    }

    ui_draw_button_i18n(166, 192, 308, 232, STR_BTN_HOME, COLOR_MD_PRIMARY, COLOR_WHITE, COLOR_MD_PRIMARY_DARK);
}

void ui_render_screen_settings_hub(const settings_info_t *info)
{
    ui_clear_screen(COLOR_MD_BG);
    ui_draw_rect(0, 0, 319, 32, COLOR_MD_SURFACE);
    ui_draw_rect(0, 32, 319, 32, COLOR_MD_OUTLINE);
    ui_draw_i18n(12, 8, 280, STR_NAV_SETTINGS, COLOR_MD_PRIMARY_DARK, COLOR_MD_SURFACE, 1);

    static const char *titles[9] = {
        "Wi-Fi", "Display", "Language",
        "Camera", "Storage", "AI Model",
        "Diagnostics", "Touch Test", "About"
    };
    static const char *subs[9] = {
        "Networks & NVS", "Brightness", "EN / HI / MR",
        "OV3660 Info", "SD & Cleanup", "Task99 INT8",
        "RAM & Uptime", "Grid & Trace", "System Info"
    };

    int col_w = 98;
    int row_h = 46;
    for (int i = 0; i < 9; i++) {
        int r = i / 3;
        int c = i % 3;
        int x0 = 10 + c * 104;
        int y0 = 40 + r * 54;
        ui_draw_card(x0, y0, x0 + col_w, y0 + row_h, 6, COLOR_MD_SURFACE, COLOR_MD_OUTLINE);
        ui_draw_string(x0 + 6, y0 + 8, titles[i], COLOR_MD_PRIMARY_DARK, COLOR_MD_SURFACE, 1);
        ui_draw_string(x0 + 6, y0 + 26, subs[i], COLOR_MD_TEXT_SUB, COLOR_MD_SURFACE, 1);
    }

    draw_bottom_nav_bar(3);
}

void ui_render_screen_settings_wifi(const wifi_manager_status_t *wifi)
{
    ui_clear_screen(COLOR_MD_BG);
    ui_draw_rect(0, 0, 319, 32, COLOR_MD_PRIMARY);
    ui_draw_string(12, 10, "Wi-Fi & Connectivity", COLOR_WHITE, COLOR_MD_PRIMARY, 1);

    bool en = wifi && wifi->enabled;
    ui_draw_button(230, 4, 310, 28, en ? "ENABLED" : "DISABLED",
                   en ? COLOR_MD_GREEN : COLOR_MD_SURFACE,
                   en ? COLOR_WHITE : COLOR_MD_TEXT_MAIN, COLOR_WHITE);

    ui_draw_button(12, 36, 154, 64, (wifi && wifi->scan_state == WIFI_SCAN_RUNNING) ? "Scanning..." : "Rescan",
                   COLOR_MD_SURFACE_ALT, COLOR_MD_PRIMARY_DARK, COLOR_MD_OUTLINE);
    ui_draw_button(166, 36, 308, 64, "+ Add Network",
                   COLOR_MD_PRIMARY_LIGHT, COLOR_MD_PRIMARY_DARK, COLOR_MD_PRIMARY);

    ui_draw_card(12, 70, 308, 186, 8, COLOR_MD_SURFACE, COLOR_MD_OUTLINE);
    if (!en) {
        ui_draw_string(24, 96, "Wi-Fi is currently disabled.", COLOR_MD_TEXT_SUB, COLOR_MD_SURFACE, 1);
        ui_draw_string(24, 118, "Tap 'DISABLED' to turn on 2.4 GHz station.", COLOR_MD_TEXT_MAIN, COLOR_MD_SURFACE, 1);
        ui_draw_string(24, 142, "Offline plant inference is unaffected.", COLOR_MD_GREEN, COLOR_MD_SURFACE, 1);
    } else if (wifi->scan_state == WIFI_SCAN_RUNNING) {
        ui_draw_string(24, 96, "Searching for 2.4 GHz networks...", COLOR_MD_PRIMARY_DARK, COLOR_MD_SURFACE, 1);
        ui_draw_string(24, 120, "Scanning channels 1 to 13...", COLOR_MD_TEXT_SUB, COLOR_MD_SURFACE, 1);
        ui_draw_string(24, 144, "Please wait a moment...", COLOR_MD_TEXT_SUB, COLOR_MD_SURFACE, 1);
    } else if (wifi->scan_count == 0) {
        ui_draw_string(24, 96, "No 2.4 GHz Wi-Fi networks found.", COLOR_MD_TEXT_MAIN, COLOR_MD_SURFACE, 1);
        ui_draw_string(24, 120, "Tap 'Rescan' to scan again,", COLOR_MD_TEXT_SUB, COLOR_MD_SURFACE, 1);
        ui_draw_string(24, 140, "or '+ Add Network' for hidden SSID.", COLOR_MD_PRIMARY_DARK, COLOR_MD_SURFACE, 1);
    } else {
        /* Render up to 4 discovered network items */
        int show_count = (wifi->scan_count > 4) ? 4 : wifi->scan_count;
        for (int i = 0; i < show_count; i++) {
            const wifi_scan_result_t *res = &wifi->scan_results[i];
            uint16_t y0 = 74 + i * 28;
            uint16_t y1 = y0 + 24;
            bool is_conn = (wifi->state == WIFI_STATE_CONNECTED &&
                            strncmp(res->ssid, wifi->connected_ssid, WIFI_SSID_MAX_LEN) == 0);

            uint16_t bg = is_conn ? COLOR_MD_PRIMARY_LIGHT : COLOR_MD_SURFACE_ALT;
            uint16_t border = is_conn ? COLOR_MD_PRIMARY : COLOR_MD_OUTLINE;
            ui_draw_card(16, y0, 304, y1, 4, bg, border);

            /* Truncate SSID to 14 chars for display */
            char disp_ssid[16];
            strncpy(disp_ssid, res->ssid, 14);
            disp_ssid[14] = '\0';

            char info_str[42];
            const char *auth = wifi_manager_get_auth_str(res->authmode);
            int bars = wifi_manager_get_signal_bars(res->rssi);
            const char *bar_sym = (bars >= 4) ? "||||" : (bars == 3) ? "|||." : (bars == 2) ? "||.." : "|...";

            snprintf(info_str, sizeof(info_str), "%s %-12s %3d%% %-5s %s",
                     is_conn ? "*" : " ", disp_ssid, res->signal_quality, auth, bar_sym);
            ui_draw_string(20, y0 + 7, info_str,
                           is_conn ? COLOR_MD_PRIMARY_DARK : COLOR_MD_TEXT_MAIN, bg, 1);
        }
    }

    ui_draw_button_i18n(12, 192, 154, 232, STR_BTN_BACK, COLOR_MD_SURFACE, COLOR_MD_TEXT_MAIN, COLOR_MD_OUTLINE);
    ui_draw_button_i18n(166, 192, 308, 232, STR_BTN_HOME, COLOR_MD_PRIMARY, COLOR_WHITE, COLOR_MD_PRIMARY_DARK);
}

void ui_render_screen_settings_wifi_keyboard(const keyboard_state_t *kb)
{
    ui_clear_screen(COLOR_MD_BG);

    /* Header Bar: y = 0..26 */
    ui_draw_rect(0, 0, 319, 26, COLOR_MD_PRIMARY);
    ui_draw_string(10, 8, kb && kb->prompt_title ? kb->prompt_title : "Wi-Fi Input", COLOR_WHITE, COLOR_MD_PRIMARY, 1);
    /* Header Cancel Button */
    ui_draw_button(252, 2, 314, 24, "Cancel", COLOR_MD_PRIMARY_DARK, COLOR_WHITE, COLOR_WHITE);

    /* Text Entry Field Card: y = 28..58, x = 6..264 */
    ui_draw_card(6, 28, 264, 58, 4, COLOR_MD_SURFACE, COLOR_MD_PRIMARY);
    if (kb) {
        char disp[KEYBOARD_MAX_STR_LEN + 4];
        if (kb->mask_input) {
            int len = (int)strlen(kb->target_str);
            for (int i = 0; i < len && i < 28; i++) disp[i] = '*';
            disp[len < 28 ? len : 28] = '\0';
        } else {
            strncpy(disp, kb->target_str, 28);
            disp[28] = '\0';
        }
        if (disp[0] == '\0') {
            const char *ph = kb->is_password ? "Enter password..." : "Enter SSID...";
            ui_draw_string(12, 38, ph, COLOR_MD_TEXT_SUB, COLOR_MD_SURFACE, 1);
        } else {
            strcat(disp, "_");
            ui_draw_string(12, 38, disp, COLOR_MD_TEXT_MAIN, COLOR_MD_SURFACE, 1);
        }
    }

    /* Render all 33 keyboard keys from mini_keyboard geometry definitions */
    int total_keys = 0;
    const keyboard_key_def_t *keys = keyboard_get_key_defs(&total_keys);
    keyboard_mode_t mode = kb ? kb->mode : KB_MODE_LOWER;

    for (int i = 0; i < total_keys; i++) {
        const keyboard_key_def_t *k = &keys[i];
        bool is_pressed = (kb && kb->pressed_key_idx == i);

        /* Determine background & text color */
        uint16_t bg_color = COLOR_MD_SURFACE;
        uint16_t txt_color = COLOR_MD_TEXT_MAIN;
        uint16_t border_color = COLOR_MD_OUTLINE;

        if (is_pressed) {
            bg_color = COLOR_MD_PRIMARY_CONT;
            txt_color = COLOR_MD_PRIMARY_DARK;
            border_color = COLOR_MD_PRIMARY;
        } else if (k->type == KB_KEY_CONFIRM) {
            bg_color = COLOR_MD_PRIMARY;
            txt_color = COLOR_WHITE;
            border_color = COLOR_MD_PRIMARY_DARK;
        } else if (k->type == KB_KEY_SHIFT) {
            if (mode == KB_MODE_UPPER) {
                bg_color = COLOR_MD_PRIMARY_LIGHT;
                txt_color = COLOR_MD_PRIMARY_DARK;
                border_color = COLOR_MD_PRIMARY;
            } else {
                bg_color = COLOR_MD_SURFACE_ALT;
                txt_color = COLOR_MD_TEXT_MAIN;
            }
        } else if (k->type == KB_KEY_MODE) {
            if (mode == KB_MODE_SYMBOLS) {
                bg_color = COLOR_MD_PRIMARY_LIGHT;
                txt_color = COLOR_MD_PRIMARY_DARK;
                border_color = COLOR_MD_PRIMARY;
            } else {
                bg_color = COLOR_MD_SURFACE_ALT;
                txt_color = COLOR_MD_TEXT_MAIN;
            }
        } else if (k->type == KB_KEY_BACKSPACE || k->type == KB_KEY_CLEAR) {
            bg_color = COLOR_MD_SURFACE_ALT;
            txt_color = (k->type == KB_KEY_BACKSPACE) ? COLOR_MD_RED : COLOR_MD_TEXT_SUB;
        } else if (k->type == KB_KEY_TOGGLE_MASK) {
            bg_color = COLOR_MD_SURFACE;
            txt_color = COLOR_MD_PRIMARY;
            border_color = COLOR_MD_PRIMARY;
        }

        /* Draw key rectangle/card */
        ui_draw_card(k->x0, k->y0, k->x1, k->y1, 3, bg_color, border_color);

        /* Determine label */
        char lbl[8];
        const char *p_lbl = NULL;
        if (k->type == KB_KEY_TOGGLE_MASK) {
            p_lbl = (kb && kb->mask_input) ? "SHOW" : "HIDE";
        } else if (k->label_override != NULL) {
            p_lbl = k->label_override;
        } else {
            char c = 0;
            if (mode == KB_MODE_UPPER) c = k->char_upper;
            else if (mode == KB_MODE_SYMBOLS) c = k->char_sym;
            else c = k->char_lower;
            lbl[0] = c;
            lbl[1] = '\0';
            p_lbl = lbl;
        }

        /* Center label inside key */
        int llen = (int)strlen(p_lbl);
        int tw = llen * 6;
        int th = 8;
        int kw = k->x1 - k->x0 + 1;
        int kh = k->y1 - k->y0 + 1;
        int tx = k->x0 + (kw - tw) / 2;
        int ty = k->y0 + (kh - th) / 2;
        if (tx < k->x0 + 1) tx = k->x0 + 1;
        if (ty < k->y0 + 1) ty = k->y0 + 1;

        ui_draw_string(tx, ty, p_lbl, txt_color, bg_color, 1);
    }
}

void ui_render_screen_settings_display(const settings_info_t *info)
{
    ui_clear_screen(COLOR_MD_BG);
    ui_draw_rect(0, 0, 319, 32, COLOR_MD_PRIMARY);
    ui_draw_string(12, 10, "Display & Brightness", COLOR_WHITE, COLOR_MD_PRIMARY, 1);

    ui_draw_card(12, 42, 308, 136, 8, COLOR_MD_SURFACE, COLOR_MD_OUTLINE);
    ui_draw_string(20, 52, "Backlight PWM Level:", COLOR_MD_TEXT_MAIN, COLOR_MD_SURFACE, 1);

    const uint8_t lvls[4] = {25, 50, 75, 100};
    const char *lbls[4] = {"25%", "50%", "75%", "100%"};
    const int bx0[4] = {16, 89, 162, 235};
    for (int i = 0; i < 4; i++) {
        bool act = (info && info->backlight_pct == lvls[i]);
        ui_draw_button(bx0[i], 80, bx0[i] + 68, 116, lbls[i],
                       act ? COLOR_MD_PRIMARY : COLOR_MD_SURFACE,
                       act ? COLOR_WHITE : COLOR_MD_TEXT_MAIN, COLOR_MD_OUTLINE);
    }

    ui_draw_card(12, 142, 308, 184, 6, COLOR_MD_SURFACE_ALT, COLOR_MD_OUTLINE);
    ui_draw_string(20, 154, "Theme: Material 3 Light | Orientation: Landscape", COLOR_MD_TEXT_SUB, COLOR_MD_SURFACE_ALT, 1);

    ui_draw_button_i18n(12, 192, 154, 232, STR_BTN_BACK, COLOR_MD_SURFACE, COLOR_MD_TEXT_MAIN, COLOR_MD_OUTLINE);
    ui_draw_button_i18n(166, 192, 308, 232, STR_BTN_HOME, COLOR_MD_PRIMARY, COLOR_WHITE, COLOR_MD_PRIMARY_DARK);
}

void ui_render_screen_settings_lang(const settings_info_t *info)
{
    ui_clear_screen(COLOR_MD_BG);
    ui_draw_rect(0, 0, 319, 32, COLOR_MD_PRIMARY);
    ui_draw_string(12, 10, "Language Settings", COLOR_WHITE, COLOR_MD_PRIMARY, 1);

    ui_draw_card(12, 44, 308, 180, 8, COLOR_MD_SURFACE, COLOR_MD_OUTLINE);
    ui_draw_string(20, 56, "Select Interface Language:", COLOR_MD_TEXT_MAIN, COLOR_MD_SURFACE, 1);

    const i18n_lang_t langs[3] = {LANG_EN, LANG_HI, LANG_MR};
    const i18n_str_id_t lids[3] = {STR_LANG_EN, STR_LANG_HI, STR_LANG_MR};
    const int lx0[3] = {16, 114, 212};
    for (int i = 0; i < 3; i++) {
        bool act = (info && info->language == langs[i]);
        uint16_t bg = act ? COLOR_MD_PRIMARY : COLOR_MD_SURFACE;
        uint16_t fg = act ? COLOR_WHITE : COLOR_MD_TEXT_MAIN;
        ui_draw_card(lx0[i], 80, lx0[i] + 92, 126, 8, bg, COLOR_MD_OUTLINE);
        ui_draw_i18n_lang(lx0[i] + 12, 94, 72, langs[i], lids[i], fg, bg, 1);
    }

    ui_draw_string(20, 144, "Native pre-shaped Devanagari 1-bit strips active.", COLOR_MD_GREEN, COLOR_MD_SURFACE, 1);

    ui_draw_button_i18n(12, 192, 154, 232, STR_BTN_BACK, COLOR_MD_SURFACE, COLOR_MD_TEXT_MAIN, COLOR_MD_OUTLINE);
    ui_draw_button_i18n(166, 192, 308, 232, STR_BTN_HOME, COLOR_MD_PRIMARY, COLOR_WHITE, COLOR_MD_PRIMARY_DARK);
}

void ui_render_screen_settings_camera(const settings_info_t *info, const lighting_state_t *light)
{
    ui_clear_screen(COLOR_MD_BG);
    ui_draw_rect(0, 0, 319, 32, COLOR_MD_PRIMARY);
    ui_draw_string(12, 10, "Camera & Scanning", COLOR_WHITE, COLOR_MD_PRIMARY, 1);

    ui_draw_card(12, 44, 308, 180, 8, COLOR_MD_SURFACE, COLOR_MD_OUTLINE);
    ui_draw_string(20, 56,  "Sensor: OV3660 (PID 0x3660)", COLOR_MD_PRIMARY_DARK, COLOR_MD_SURFACE, 1);
    ui_draw_string(20, 76,  "Capture Format: SVGA (800x600) JPEG", COLOR_MD_TEXT_MAIN, COLOR_MD_SURFACE, 1);
    ui_draw_string(20, 96,  "Inference Crop: 224x224 RGB888", COLOR_MD_TEXT_SUB, COLOR_MD_SURFACE, 1);
    ui_draw_string(20, 116, "Illumination LED: None (MB0184 Hardware)", COLOR_MD_TEXT_SUB, COLOR_MD_SURFACE, 1);
    ui_draw_string(20, 136, "Leaf Quality Gate: Stage D Active", COLOR_MD_GREEN, COLOR_MD_SURFACE, 1);

    ui_draw_button_i18n(12, 192, 154, 232, STR_BTN_BACK, COLOR_MD_SURFACE, COLOR_MD_TEXT_MAIN, COLOR_MD_OUTLINE);
    ui_draw_button_i18n(166, 192, 308, 232, STR_BTN_HOME, COLOR_MD_PRIMARY, COLOR_WHITE, COLOR_MD_PRIMARY_DARK);
}

void ui_render_screen_settings_storage(const settings_info_t *info)
{
    ui_clear_screen(COLOR_MD_BG);
    ui_draw_rect(0, 0, 319, 32, COLOR_MD_PRIMARY);
    ui_draw_string(12, 10, "Storage Management", COLOR_WHITE, COLOR_MD_PRIMARY, 1);

    ui_draw_card(12, 42, 308, 136, 8, COLOR_MD_SURFACE, COLOR_MD_OUTLINE);
    if (info) {
        char s1[48], s2[48];
        snprintf(s1, sizeof(s1), "SD Card: %s (%lu MB free / %lu MB)",
                 info->sd_mounted ? "Mounted" : "Not Mounted",
                 (unsigned long)info->sd_free_mb, (unsigned long)info->sd_total_mb);
        snprintf(s2, sizeof(s2), "Inspection Logs: %d | Images: %d",
                 info->total_logs, info->total_images);
        ui_draw_string(20, 56, s1, COLOR_MD_TEXT_MAIN, COLOR_MD_SURFACE, 1);
        ui_draw_string(20, 78, s2, COLOR_MD_TEXT_SUB, COLOR_MD_SURFACE, 1);
        ui_draw_string(20, 104, "Index cache active: O(1) page loads", COLOR_MD_GREEN, COLOR_MD_SURFACE, 1);
    }

    ui_draw_button(12, 144, 308, 180, "Clear History & Cached Logs", COLOR_MD_SURFACE, COLOR_MD_RED, COLOR_MD_RED);

    ui_draw_button_i18n(12, 192, 154, 232, STR_BTN_BACK, COLOR_MD_SURFACE, COLOR_MD_TEXT_MAIN, COLOR_MD_OUTLINE);
    ui_draw_button_i18n(166, 192, 308, 232, STR_BTN_HOME, COLOR_MD_PRIMARY, COLOR_WHITE, COLOR_MD_PRIMARY_DARK);
}

void ui_render_screen_settings_storage_confirm(const settings_info_t *info)
{
    ui_clear_screen(COLOR_MD_BG);
    ui_draw_rect(0, 0, 319, 32, COLOR_MD_RED);
    ui_draw_string(12, 10, "Confirm Storage Cleanup", COLOR_WHITE, COLOR_MD_RED, 1);

    ui_draw_card(12, 44, 308, 180, 8, COLOR_MD_SURFACE, COLOR_MD_RED);
    ui_draw_string(20, 58, "Are you sure you want to delete all", COLOR_MD_TEXT_MAIN, COLOR_MD_SURFACE, 1);
    ui_draw_string(20, 76, "saved inspection records & images?", COLOR_MD_TEXT_MAIN, COLOR_MD_SURFACE, 1);
    ui_draw_string(20, 104, "Models & system settings will be preserved.", COLOR_MD_TEXT_SUB, COLOR_MD_SURFACE, 1);
    ui_draw_string(20, 126, "This action cannot be undone.", COLOR_MD_RED, COLOR_MD_SURFACE, 1);

    ui_draw_button(12, 192, 154, 232, "Cancel", COLOR_MD_SURFACE, COLOR_MD_TEXT_MAIN, COLOR_MD_OUTLINE);
    ui_draw_button(166, 192, 308, 232, "Confirm Delete", COLOR_MD_RED, COLOR_WHITE, COLOR_MD_RED);
}

void ui_render_screen_settings_model(const settings_info_t *info)
{
    ui_clear_screen(COLOR_MD_BG);
    ui_draw_rect(0, 0, 319, 32, COLOR_MD_PRIMARY);
    ui_draw_string(12, 10, "AI Model Management", COLOR_WHITE, COLOR_MD_PRIMARY, 1);

    ui_draw_card(12, 44, 308, 180, 8, COLOR_MD_SURFACE, COLOR_MD_OUTLINE);
    ui_draw_string(20, 56,  "Active Model: Candidate Task99 INT8", COLOR_MD_PRIMARY_DARK, COLOR_MD_SURFACE, 1);
    ui_draw_string(20, 76,  "Active Crop: Cotton (5 Disease Classes)", COLOR_MD_TEXT_MAIN, COLOR_MD_SURFACE, 1);
    ui_draw_string(20, 96,  "Model File: candidate_task99.espdl", COLOR_MD_TEXT_SUB, COLOR_MD_SURFACE, 1);
    ui_draw_string(20, 116, "Integrity: Verified SHA-256 (359,008 B)", COLOR_MD_GREEN, COLOR_MD_SURFACE, 1);
    ui_draw_string(20, 136, "Planned Models: Tomato, Chilli, Soybean", COLOR_MD_TEXT_SUB, COLOR_MD_SURFACE, 1);

    ui_draw_button_i18n(12, 192, 154, 232, STR_BTN_BACK, COLOR_MD_SURFACE, COLOR_MD_TEXT_MAIN, COLOR_MD_OUTLINE);
    ui_draw_button_i18n(166, 192, 308, 232, STR_BTN_HOME, COLOR_MD_PRIMARY, COLOR_WHITE, COLOR_MD_PRIMARY_DARK);
}

void ui_render_screen_settings_diag(const settings_info_t *info)
{
    ui_clear_screen(COLOR_MD_BG);
    ui_draw_rect(0, 0, 319, 32, COLOR_MD_PRIMARY);
    ui_draw_string(12, 10, "Device Diagnostics", COLOR_WHITE, COLOR_MD_PRIMARY, 1);

    ui_draw_card(12, 40, 308, 184, 8, COLOR_MD_SURFACE, COLOR_MD_OUTLINE);
    if (info) {
        char m1[48], m2[48], m3[48], m4[48];
        snprintf(m1, sizeof(m1), "Internal RAM: %u KB free (min %u KB)",
                 (unsigned)(info->int_free / 1024), (unsigned)(info->int_min / 1024));
        snprintf(m2, sizeof(m2), "Largest Free Block: %u KB",
                 (unsigned)(info->int_largest_blk / 1024));
        snprintf(m3, sizeof(m3), "PSRAM: %u KB free (min %u KB)",
                 (unsigned)(info->ps_free / 1024), (unsigned)(info->ps_min / 1024));
        snprintf(m4, sizeof(m4), "Reset Reason: %d | Uptime: %lu s",
                 info->reset_reason, (unsigned long)info->uptime_sec);
        ui_draw_string(20, 52, m1, COLOR_MD_TEXT_MAIN, COLOR_MD_SURFACE, 1);
        ui_draw_string(20, 72, m2, COLOR_MD_TEXT_SUB, COLOR_MD_SURFACE, 1);
        ui_draw_string(20, 92, m3, COLOR_MD_TEXT_MAIN, COLOR_MD_SURFACE, 1);
        ui_draw_string(20, 112, m4, COLOR_MD_TEXT_SUB, COLOR_MD_SURFACE, 1);
        ui_draw_string(20, 134, "Watchdog: 10s TWDT yielding active", COLOR_MD_GREEN, COLOR_MD_SURFACE, 1);
        ui_draw_string(20, 154, "DMA transfers: Synchronous & safe", COLOR_MD_GREEN, COLOR_MD_SURFACE, 1);
    }

    ui_draw_button_i18n(12, 192, 154, 232, STR_BTN_BACK, COLOR_MD_SURFACE, COLOR_MD_TEXT_MAIN, COLOR_MD_OUTLINE);
    ui_draw_button_i18n(166, 192, 308, 232, STR_BTN_HOME, COLOR_MD_PRIMARY, COLOR_WHITE, COLOR_MD_PRIMARY_DARK);
}

void ui_render_screen_settings_touch_test(int touch_x, int touch_y, bool is_pressed)
{
    static bool s_inited = false;
    if (!s_inited) {
        ui_clear_screen(COLOR_MD_BG);
        ui_draw_rect(0, 0, 319, 32, COLOR_MD_PRIMARY);
        ui_draw_string(12, 10, "Touchscreen Test (Draw & Trace)", COLOR_WHITE, COLOR_MD_PRIMARY, 1);
        ui_draw_button_i18n(12, 196, 154, 234, STR_BTN_BACK, COLOR_MD_SURFACE, COLOR_MD_TEXT_MAIN, COLOR_MD_OUTLINE);
        ui_draw_button(166, 196, 308, 234, "Clear Canvas", COLOR_MD_PRIMARY, COLOR_WHITE, COLOR_MD_PRIMARY_DARK);
        s_inited = true;
    }

    if (is_pressed && touch_y >= 36 && touch_y <= 190 && touch_x >= 6 && touch_x <= 314) {
        /* Draw small point without full screen redraw */
        ui_draw_rect(touch_x - 1, touch_y - 1, touch_x + 1, touch_y + 1, COLOR_MD_PRIMARY);
    }
}

void ui_render_screen_about(const settings_info_t *info)
{
    ui_clear_screen(COLOR_MD_BG);
    ui_draw_rect(0, 0, 319, 32, COLOR_MD_PRIMARY);
    ui_draw_i18n(12, 8, 280, STR_ABOUT_TITLE, COLOR_WHITE, COLOR_MD_PRIMARY, 1);

    ui_draw_card(12, 40, 308, 184, 8, COLOR_MD_SURFACE, COLOR_MD_OUTLINE);
    ui_draw_string(22, 50,  "PlantCare AI (ESP32-S3 Handheld)", COLOR_MD_PRIMARY_DARK, COLOR_MD_SURFACE, 1);
    ui_draw_string(22, 68,  "Firmware: PlantCare-t107-v1", COLOR_MD_TEXT_MAIN, COLOR_MD_SURFACE, 1);
    ui_draw_string(22, 86,  "Model: Candidate Task99 INT8", COLOR_MD_TEXT_SUB, COLOR_MD_SURFACE, 1);
    ui_draw_string(22, 104, "Wi-Fi: Station Mode + NVS Credentials", COLOR_MD_TEXT_SUB, COLOR_MD_SURFACE, 1);
    ui_draw_string(22, 122, "UI: Google Material Design 3 Style", COLOR_MD_TEXT_SUB, COLOR_MD_SURFACE, 1);
    ui_draw_string(22, 140, "Langs: English, Hindi, Marathi", COLOR_MD_TEXT_SUB, COLOR_MD_SURFACE, 1);
    ui_draw_i18n(22, 158, 276, STR_AI_DISCLAIMER, COLOR_MD_ORANGE, COLOR_MD_SURFACE, 1);

    ui_draw_button_i18n(12, 192, 154, 232, STR_BTN_BACK, COLOR_MD_SURFACE, COLOR_MD_TEXT_MAIN, COLOR_MD_OUTLINE);
    ui_draw_button_i18n(166, 192, 308, 232, STR_BTN_HOME, COLOR_MD_PRIMARY, COLOR_WHITE, COLOR_MD_PRIMARY_DARK);
}

void ui_render_screen_text_diag(void)
{
    ui_clear_screen(COLOR_MD_BG);
    ui_draw_rect(0, 0, 319, 32, COLOR_MD_PRIMARY);
    ui_draw_string(12, 10, "Text & Display Diag (320x240)", COLOR_WHITE, COLOR_MD_PRIMARY, 1);

    ui_draw_card(12, 40, 308, 184, 8, COLOR_MD_SURFACE, COLOR_MD_OUTLINE);
    ui_draw_string(20, 48,  "ASCII 1x: PlantCare AI 0123456789 !?", COLOR_MD_TEXT_MAIN, COLOR_MD_SURFACE, 1);
    ui_draw_string(20, 64,  "Scale 2x: OK 98.5%", COLOR_MD_PRIMARY_DARK, COLOR_MD_SURFACE, 2);

    ui_draw_string(20, 90, "HI:", COLOR_MD_TEXT_SUB, COLOR_MD_SURFACE, 1);
    ui_draw_i18n_lang(48, 86, 250, LANG_HI, STR_APP_TITLE, COLOR_MD_TEXT_MAIN, COLOR_MD_SURFACE, 1);

    ui_draw_string(20, 114, "MR:", COLOR_MD_TEXT_SUB, COLOR_MD_SURFACE, 1);
    ui_draw_i18n_lang(48, 110, 250, LANG_MR, STR_APP_TITLE, COLOR_MD_TEXT_MAIN, COLOR_MD_SURFACE, 1);

    /* Color & DMA strip verification swatches */
    ui_draw_string(20, 140, "RGB565:", COLOR_MD_TEXT_SUB, COLOR_MD_SURFACE, 1);
    ui_draw_rounded_rect(84,  136, 128, 154, 4, COLOR_MD_PRIMARY);
    ui_draw_rounded_rect(134, 136, 178, 154, 4, COLOR_MD_GREEN);
    ui_draw_rounded_rect(184, 136, 228, 154, 4, COLOR_MD_ORANGE);
    ui_draw_rounded_rect(234, 136, 278, 154, 4, COLOR_MD_RED);
    ui_draw_string(20, 162, "DMA sync: ON | Exclusive bounds: OK", COLOR_MD_GREEN, COLOR_MD_SURFACE, 1);

    ui_draw_button_i18n(12, 192, 154, 232, STR_BTN_BACK, COLOR_MD_SURFACE, COLOR_MD_TEXT_MAIN, COLOR_MD_OUTLINE);
    ui_draw_button_i18n(166, 192, 308, 232, STR_BTN_HOME, COLOR_MD_PRIMARY, COLOR_WHITE, COLOR_MD_PRIMARY_DARK);
}

void ui_render_screen_error(const error_data_t *err)
{
    ui_clear_screen(COLOR_MD_BG);
    ui_draw_rect(0, 0, 319, 34, COLOR_MD_RED);
    ui_draw_string(12, 10, (err && err->error_title) ? err->error_title : "SYSTEM ERROR", COLOR_WHITE, COLOR_MD_RED, 1);
    ui_draw_card(14, 48, 306, 174, 8, COLOR_MD_SURFACE, COLOR_MD_RED);
    ui_draw_string_wrapped(24, 68, 272, 4, (err && err->error_detail) ? err->error_detail : "Initialization failed.",
                           COLOR_MD_TEXT_MAIN, COLOR_MD_SURFACE);
    ui_draw_button(60, 190, 260, 232, "RESTART DEVICE", COLOR_MD_RED, COLOR_WHITE, COLOR_MD_RED);
}

