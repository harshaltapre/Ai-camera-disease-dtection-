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

/* 16x16 Status Icons (MSB first, 2 bytes/row) */
static const uint16_t kIconWifiOn16[16] = {
    0x0000,0x0000,0x07E0,0x1FF8,0x381C,0x63C6,0x0FF0,0x1C38,
    0x03C0,0x0660,0x0180,0x0180,0x0000,0x0000,0x0000,0x0000
};
static const uint16_t kIconWifiOff16[16] = {
    0x4000,0x2000,0x17E0,0x1FF8,0x3C1C,0x67C6,0x0FF0,0x1C78,
    0x03E0,0x0670,0x0198,0x018C,0x0006,0x0000,0x0000,0x0000
};
static const uint16_t kIconSdWarn16[16] = {
    0x0180,0x0180,0x03C0,0x0660,0x0660,0x0DB0,0x0DB0,0x1998,
    0x1998,0x318C,0x318C,0x6006,0x6186,0x7FFE,0x0000,0x0000
};

/* 16x16 Settings Row Icons (rendered centered in 20x20 slot) */
static const uint16_t kIconDisplay16[16] = {
    0x0000,0x7FFE,0x4002,0x4002,0x4002,0x4002,0x4002,0x4002,
    0x4002,0x4002,0x7FFE,0x0180,0x0180,0x0FF0,0x0000,0x0000
};
static const uint16_t kIconLang16[16] = {
    0x0400,0x0400,0x7FFE,0x0820,0x0820,0x0440,0x0280,0x0100,
    0x0280,0x0C60,0x3018,0x0000,0x0000,0x0000,0x0000,0x0000
};
static const uint16_t kIconCam16[16] = {
    0x0000,0x03C0,0x0FF0,0x7FFE,0x4002,0x43C2,0x4662,0x4662,
    0x4662,0x43C2,0x4002,0x7FFE,0x0000,0x0000,0x0000,0x0000
};
static const uint16_t kIconModel16[16] = {
    0x03C0,0x0FF0,0x1C38,0x300C,0x23C4,0x27E4,0x27E4,0x23C4,
    0x300C,0x1C38,0x0FF0,0x03C0,0x0000,0x0000,0x0000,0x0000
};
static const uint16_t kIconStorage16[16] = {
    0x0FF8,0x1FFC,0x1554,0x1554,0x1004,0x1004,0x1004,0x1004,
    0x1004,0x1004,0x1004,0x1FFC,0x0000,0x0000,0x0000,0x0000
};
static const uint16_t kIconDiag16[16] = {
    0x0000,0x0000,0x0180,0x0180,0x03C0,0x7E7E,0x0000,0x0000,
    0x0C30,0x1818,0x0000,0x0000,0x0000,0x0000,0x0000,0x0000
};
static const uint16_t kIconTouch16[16] = {
    0x0180,0x0240,0x0240,0x0240,0x0270,0x024C,0x024A,0x0E4A,
    0x124A,0x1002,0x0802,0x0404,0x03FC,0x0000,0x0000,0x0000
};
static const uint16_t kIconAbout16[16] = {
    0x03C0,0x0FF0,0x1C38,0x318C,0x2184,0x2004,0x2184,0x2184,
    0x2184,0x318C,0x1C38,0x0FF0,0x03C0,0x0000,0x0000,0x0000
};

static wifi_manager_status_t s_status_wifi = {0};
static bool s_status_wifi_valid = false;
static bool s_status_sd_ok = false;

static inline uint16_t swap16(uint16_t c)
{
    return (uint16_t)((c >> 8) | (c << 8));
}

void ui_render_set_status_context(const wifi_manager_status_t *wifi, bool sd_ok)
{
    if (wifi) {
        s_status_wifi = *wifi;
        s_status_wifi_valid = true;
    }
    s_status_sd_ok = sd_ok;
}

static void draw_icon16(int x, int y, const uint16_t *rows, uint16_t fg, uint16_t bg)
{
    if (!rows || x < 0 || y < 0 || x + 16 > DISPLAY_WIDTH || y + 16 > DISPLAY_HEIGHT) return;
    static uint16_t buf[256];
    uint16_t fg_be = swap16(fg);
    uint16_t bg_be = swap16(bg);
    for (int r = 0; r < 16; r++) {
        uint16_t bits = rows[r];
        for (int c = 0; c < 16; c++) {
            buf[r * 16 + c] = (bits & (0x8000U >> c)) ? fg_be : bg_be;
        }
    }
    display_draw_bitmap(x, y, x + 16, y + 16, buf);
}

void ui_render_status_bar(const char *left_label)
{
    display_begin_frame();
    ui_draw_rect(0, 0, 319, 23, COLOR_FIGMA_FOREST);
    ui_draw_string(10, 8, left_label ? left_label : "PlantCare AI",
                   COLOR_FIGMA_WHITE, COLOR_FIGMA_FOREST, 1);

    const uint16_t *glyph = kIconWifiOff16;
    char status_txt[20] = "Wi-Fi off";
    if (s_status_wifi_valid && s_status_wifi.enabled) {
        if (s_status_wifi.state == WIFI_STATE_CONNECTED) {
            glyph = kIconWifiOn16;
            snprintf(status_txt, sizeof(status_txt), "%.13s",
                     s_status_wifi.connected_ssid[0] ? s_status_wifi.connected_ssid : "Connected");
        } else if (s_status_wifi.state == WIFI_STATE_CONNECTING) {
            glyph = kIconWifiOn16;
            snprintf(status_txt, sizeof(status_txt), "Connecting");
        } else if (s_status_wifi.scan_state == WIFI_SCAN_RUNNING ||
                   s_status_wifi.state == WIFI_STATE_SCANNING) {
            glyph = kIconWifiOn16;
            snprintf(status_txt, sizeof(status_txt), "Scanning");
        } else if (s_status_wifi.state == WIFI_STATE_FAILED) {
            glyph = kIconWifiOff16;
            snprintf(status_txt, sizeof(status_txt), "Wi-Fi err");
        } else {
            glyph = kIconWifiOff16;
            snprintf(status_txt, sizeof(status_txt), "Disconnected");
        }
    }
    draw_icon16(164, 4, glyph, COLOR_FIGMA_WHITE, COLOR_FIGMA_FOREST);
    ui_draw_string(186, 8, status_txt, COLOR_FIGMA_WHITE, COLOR_FIGMA_FOREST, 1);

    if (!s_status_sd_ok) {
        draw_icon16(300, 4, kIconSdWarn16, COLOR_FIGMA_SAND, COLOR_FIGMA_FOREST);
    }
    display_end_frame();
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
    for (int dy = 0; dy < r; dy++) {
        int dx = r;
        while (dx > 0 && (dx * dx + dy * dy) > (r * r)) {
            dx--;
        }
        int inset = r - dx;
        if (inset < 0) inset = 0;
        if (inset < r) {
            ui_draw_rect(x0 + inset, y0 + r - 1 - dy, x0 + r - 1, y0 + r - 1 - dy, color);
            ui_draw_rect(x1 - r + 1, y0 + r - 1 - dy, x1 - inset, y0 + r - 1 - dy, color);
            ui_draw_rect(x0 + inset, y1 - r + 1 + dy, x0 + r - 1, y1 - r + 1 + dy, color);
            ui_draw_rect(x1 - r + 1, y1 - r + 1 + dy, x1 - inset, y1 - r + 1 + dy, color);
        }
    }
}

void ui_draw_card(int x0, int y0, int x1, int y1, int r, uint16_t bg_color, uint16_t border_color)
{
    if (bg_color == border_color) {
        ui_draw_rounded_rect(x0, y0, x1, y1, r, bg_color);
        return;
    }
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
    } else if (scale == 2) {
        static uint16_t buf2[256];
        if (x + 16 > DISPLAY_WIDTH || y + 16 > DISPLAY_HEIGHT) return;
        for (int row = 0; row < 8; row++) {
            uint8_t b = bitmap[row];
            for (int col = 0; col < 8; col++) {
                uint16_t col_val = (b & (0x80 >> col)) ? fg_be : bg_be;
                for (int sy = 0; sy < 2; sy++) {
                    for (int sx = 0; sx < 2; sx++) {
                        buf2[(row * 2 + sy) * 16 + (col * 2 + sx)] = col_val;
                    }
                }
            }
        }
        display_draw_bitmap(x, y, x + 16, y + 16, buf2);
    } else {
        static uint16_t buf3[576]; /* scale=3 => 24x24 */
        if (x + 24 > DISPLAY_WIDTH || y + 24 > DISPLAY_HEIGHT) return;
        for (int row = 0; row < 8; row++) {
            uint8_t b = bitmap[row];
            for (int col = 0; col < 8; col++) {
                uint16_t col_val = (b & (0x80 >> col)) ? fg_be : bg_be;
                for (int sy = 0; sy < 3; sy++) {
                    for (int sx = 0; sx < 3; sx++) {
                        buf3[(row * 3 + sy) * 24 + (col * 3 + sx)] = col_val;
                    }
                }
            }
        }
        display_draw_bitmap(x, y, x + 24, y + 24, buf3);
    }
}

void ui_draw_string(int x, int y, const char *str, uint16_t fg_color, uint16_t bg_color, int scale)
{
    if (!str) return;
    int s = (scale >= 3) ? 3 : ((scale == 2) ? 2 : 1);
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
        ui_draw_string(x, y + line * 12, tmp, fg_color, bg_color, 1);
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

/* Figma Reusable Components */
static void draw_screen_header(const char *title)
{
    ui_draw_string(12, 33, title ? title : "", COLOR_FIGMA_INK, COLOR_FIGMA_CANVAS, 2);
}

static void draw_nav_footer(const char *center_label, bool center_primary)
{
    ui_draw_button(8, 200, 83, 239, "< Back", COLOR_FIGMA_MINT, COLOR_FIGMA_INK, COLOR_FIGMA_MINT);
    if (center_label && center_label[0]) {
        uint16_t bg = center_primary ? COLOR_FIGMA_GREEN : COLOR_FIGMA_MINT;
        uint16_t fg = center_primary ? COLOR_FIGMA_WHITE : COLOR_FIGMA_INK;
        ui_draw_button(88, 200, 227, 239, center_label, bg, fg, bg);
    }
    ui_draw_button(236, 200, 311, 239, "Home", COLOR_FIGMA_MINT, COLOR_FIGMA_INK, COLOR_FIGMA_MINT);
}

static void draw_list_row(int y, const char *title, const char *subtitle,
                          const uint16_t *icon16, bool selected, bool disabled)
{
    uint16_t bg = disabled ? COLOR_FIGMA_DISABLED : (selected ? COLOR_FIGMA_MINT : COLOR_FIGMA_WHITE);
    ui_draw_rounded_rect(12, y, 307, y + 43, 8, bg);
    int tx = 22;
    if (icon16) {
        draw_icon16(22, y + 14, icon16,
                   disabled ? COLOR_FIGMA_MUTED : COLOR_FIGMA_GREEN, bg);
        tx = 50;
    }
    if (title) {
        ui_draw_string(tx, y + 8, title,
                       disabled ? COLOR_FIGMA_MUTED : COLOR_FIGMA_INK, bg, 1);
    }
    if (subtitle) {
        ui_draw_string(tx, y + 26, subtitle, COLOR_FIGMA_MUTED, bg, 1);
    }
    if (!disabled) {
        ui_draw_string(288, y + 18, ">", COLOR_FIGMA_GREEN, bg, 1);
    }
}

static void draw_progress_bar(int y, int pct)
{
    if (pct < 0) pct = 0;
    if (pct > 100) pct = 100;
    ui_draw_rounded_rect(12, y, 307, y + 5, 3, COLOR_FIGMA_MINT);
    int fw = (296 * pct) / 100;
    if (fw > 4) {
        ui_draw_rounded_rect(12, y, 12 + fw - 1, y + 5, 3, COLOR_FIGMA_GREEN);
    }
}

/* =========================================================================
 * SCREEN IMPLEMENTATIONS (FIGMA PLANTCARE AI OS)
 * ========================================================================= */

void ui_render_screen_boot(const boot_diagnostics_t *diag)
{
    display_begin_frame();
    s_status_sd_ok = diag ? diag->sd_ok : false;
    ui_clear_screen(COLOR_FIGMA_CANVAS);
    ui_render_status_bar("PlantCare AI");

    if (diag && diag->system_ready) {
        draw_screen_header("Ready for the field");
        draw_list_row(72, "All checks complete", "Camera - SD - AI - display - touch ready", NULL, false, false);
        ui_draw_string_wrapped(12, 128, 296, 2,
                               "Startup checks passed. Entering field dashboard.",
                               COLOR_FIGMA_MUTED, COLOR_FIGMA_CANVAS);
    } else if (diag && (!diag->camera_ok || !diag->model_ok || !diag->sd_ok)) {
        draw_screen_header("Startup attention");
        const char *err_title = !diag->camera_ok ? "Camera not detected" :
                               (!diag->sd_ok ? "SD card unavailable" : "Model check failed");
        const char *err_sub   = !diag->camera_ok ? "Check OV3660 connection." :
                               (!diag->sd_ok ? "Insert FAT32 microSD." : "Verify candidate_task99.espdl");
        draw_list_row(72, err_title, err_sub, NULL, false, false);
        char mem[44];
        snprintf(mem, sizeof(mem), "PSRAM: %u KB | SRAM: %u KB",
                 (unsigned)diag->free_psram_kb, (unsigned)diag->free_internal_kb);
        ui_draw_string(12, 130, mem, COLOR_FIGMA_MUTED, COLOR_FIGMA_CANVAS, 1);
    } else {
        draw_screen_header("PlantCare AI");
        ui_draw_string(12, 68, "Intelligent plant care. Offline.", COLOR_FIGMA_MUTED, COLOR_FIGMA_CANVAS, 1);
        draw_list_row(98, "Initializing hardware", "Camera - SD - model - display - touch", NULL, false, false);
        draw_progress_bar(159, 10);
        ui_draw_string(12, 173, "Starting...", COLOR_FIGMA_MUTED, COLOR_FIGMA_CANVAS, 1);
    }
    display_end_frame();
}

void ui_render_boot_anim_step(int progress_pct, const char *stage_label)
{
    display_begin_frame();
    draw_progress_bar(159, progress_pct);
    if (stage_label) {
        ui_draw_rect(12, 173, 307, 186, COLOR_FIGMA_CANVAS);
        ui_draw_string(12, 173, stage_label, COLOR_FIGMA_MUTED, COLOR_FIGMA_CANVAS, 1);
    }
    display_end_frame();
}

void ui_render_screen_home(const boot_diagnostics_t *diag, const stats_summary_t *stats)
{
    display_begin_frame();
    s_status_sd_ok = diag ? diag->sd_ok : false;
    ui_clear_screen(COLOR_FIGMA_CANVAS);
    ui_render_status_bar("PlantCare AI");

    /* Figma Home (2:226) */
    if (i18n_get_lang() == LANG_EN) {
        draw_screen_header("Ready for the field");
    } else {
        ui_draw_i18n(12, 33, 296, STR_READY, COLOR_FIGMA_INK, COLOR_FIGMA_CANVAS, 2);
    }

    char sub[44];
    int total = stats ? stats->total_inspections : 0;
    snprintf(sub, sizeof(sub), "Local AI - %d saved scans", total);
    ui_draw_string(12, 61, sub, COLOR_FIGMA_MUTED, COLOR_FIGMA_CANVAS, 1);

    /* Primary Full-Width CTA [12, 86, 296, 40] */
    bool scan_ready = (!diag) || (diag->camera_ok && diag->model_ok);
    ui_draw_button(12, 86, 307, 125, scan_ready ? "New scan" : "Scanner unavailable",
                   scan_ready ? COLOR_FIGMA_GREEN : COLOR_FIGMA_DISABLED,
                   scan_ready ? COLOR_FIGMA_WHITE : COLOR_FIGMA_MUTED,
                   scan_ready ? COLOR_FIGMA_GREEN : COLOR_FIGMA_DISABLED);

    /* 2-Column Secondary Row [12, 134, 144, 40] & [164, 134, 144, 40] */
    ui_draw_button_i18n(12, 134, 155, 173, STR_NAV_HISTORY, COLOR_FIGMA_MINT, COLOR_FIGMA_INK, COLOR_FIGMA_MINT);
    ui_draw_button_i18n(164, 134, 307, 173, STR_NAV_STATS, COLOR_FIGMA_MINT, COLOR_FIGMA_INK, COLOR_FIGMA_MINT);

    /* 3-Column Bottom Nav [8/112/216, 192, 96, 40] */
    ui_draw_button(8,   192, 103, 231, "Guide",    COLOR_FIGMA_MINT, COLOR_FIGMA_INK, COLOR_FIGMA_MINT);
    ui_draw_button(112, 192, 207, 231, "Apps",     COLOR_FIGMA_MINT, COLOR_FIGMA_INK, COLOR_FIGMA_MINT);
    ui_draw_button_i18n(216, 192, 311, 231, STR_NAV_SETTINGS, COLOR_FIGMA_MINT, COLOR_FIGMA_INK, COLOR_FIGMA_MINT);
    display_end_frame();
}

void ui_render_screen_main_nav(void)
{
    display_begin_frame();
    ui_clear_screen(COLOR_FIGMA_CANVAS);
    ui_render_status_bar("PlantCare AI");
    draw_screen_header("Your applications");

    draw_list_row(66,  "Treatment guide", "Offline symptoms & management", NULL, false, false);
    draw_list_row(112, "File manager",    "Images - JSON records - SD card", NULL, false, false);

    draw_nav_footer("Notifications", false);
    display_end_frame();
}

void ui_render_screen_notifications(const boot_diagnostics_t *diag, const wifi_manager_status_t *wifi)
{
    display_begin_frame();
    ui_clear_screen(COLOR_FIGMA_CANVAS);
    ui_render_status_bar("PlantCare AI");

    bool sd_err  = diag && !diag->sd_ok;
    bool mod_err = diag && !diag->model_ok;
    if (sd_err) {
        draw_screen_header("Storage warning");
        draw_list_row(72, "SD card unavailable", "Results cannot be saved.", NULL, false, false);
        ui_draw_string_wrapped(12, 130, 296, 2,
                               "Live diagnosis still works. Check the card before saving.",
                               COLOR_FIGMA_MUTED, COLOR_FIGMA_CANVAS);
    } else if (mod_err) {
        draw_screen_header("Model warning");
        draw_list_row(72, "Model validation unknown", "Scanning is blocked until verified.", NULL, false, false);
        ui_draw_string(12, 132, "Do not infer from an unverified model.",
                       COLOR_FIGMA_RED, COLOR_FIGMA_CANVAS, 1);
    } else {
        draw_screen_header("Notifications");
        const char *wifi_sub = (wifi && wifi->state == WIFI_STATE_CONNECTED) ?
                               "Connected for optional sync." : "Offline diagnosis remains available.";
        const char *wifi_tit = (wifi && wifi->state == WIFI_STATE_CONNECTED) ?
                               "Wi-Fi connected" : "Wi-Fi disconnected";
        draw_list_row(68,  wifi_tit, wifi_sub, NULL, false, false);
        draw_list_row(116, "No clock available", "Records use a session sequence.", NULL, false, false);
    }
    draw_nav_footer(NULL, false);
    display_end_frame();
}

void ui_render_screen_crop_load(const crop_model_entry_t *entry)
{
    display_begin_frame();
    ui_clear_screen(COLOR_FIGMA_CANVAS);
    ui_render_status_bar("PlantCare AI");
    draw_screen_header("Crop support");

    draw_list_row(66, "Cotton", "Supported only with verified model", NULL, true, false);
    ui_draw_string(12, 124, "Tomato - Chilli - Soybean", COLOR_FIGMA_INK, COLOR_FIGMA_CANVAS, 1);
    ui_draw_string_wrapped(12, 144, 296, 2,
                           "Not supported yet. Separate trained and validated models are required.",
                           COLOR_FIGMA_MUTED, COLOR_FIGMA_CANVAS);
    draw_nav_footer(NULL, false);
    display_end_frame();
}

void ui_render_screen_mode_select(const crop_model_entry_t *entry)
{
    display_begin_frame();
    ui_clear_screen(COLOR_FIGMA_CANVAS);
    ui_render_status_bar("PlantCare AI");
    draw_screen_header("Scan modes");

    draw_list_row(66,  "Standard", "Default capture -> validate -> diagnose", NULL, true, false);
    draw_list_row(114, "Precision / Low-Light / Batch", "Select mode or check support", NULL, false, false);

    ui_draw_button(12,  164, 104, 194, "Precision", COLOR_FIGMA_MINT, COLOR_FIGMA_INK, COLOR_FIGMA_MINT);
    ui_draw_button(112, 164, 204, 194, "Low-Light", COLOR_FIGMA_MINT, COLOR_FIGMA_INK, COLOR_FIGMA_MINT);
    ui_draw_button(212, 164, 307, 194, "Batch",     COLOR_FIGMA_MINT, COLOR_FIGMA_INK, COLOR_FIGMA_MINT);

    draw_nav_footer("Scanner", true);
    display_end_frame();
}

void ui_render_screen_camera_lighting(const lighting_state_t *light,
                                      const uint16_t *preview_thumb, bool preview_valid)
{
    display_begin_frame();
    ui_clear_screen(COLOR_FIGMA_CANVAS);
    ui_render_status_bar("PlantCare AI");
    draw_screen_header("AI scanner");

    /* Preview frame [12, 64, 184, 124] -> x=12..195, y=64..187 */
    ui_draw_rounded_rect(12, 64, 195, 187, 8, COLOR_FIGMA_FOREST);
    if (preview_valid && preview_thumb) {
        ui_draw_thumbnail(48, 70, preview_thumb);
    } else {
        ui_draw_string(48, 118, "Tap Preview", COLOR_FIGMA_WHITE, COLOR_FIGMA_FOREST, 1);
    }
    /* Top-left badge [16, 68, 45, 19] */
    ui_draw_rounded_rect(16, 68, 60, 86, 3, COLOR_FIGMA_FOREST);
    ui_draw_string(20, 73, (light && light->camera_ok) ? "LIVE" : "NO CAM",
                   COLOR_FIGMA_WHITE, COLOR_FIGMA_FOREST, 1);
    /* Bottom guidance badge [18, 167, 168, 22] */
    ui_draw_rounded_rect(18, 167, 185, 188, 3, COLOR_FIGMA_FOREST);
    ui_draw_string(24, 174, "Center a leaf", COLOR_FIGMA_WHITE, COLOR_FIGMA_FOREST, 1);

    /* Right-side controls matching Figma Scanner [204,64,104,40] & [204,112,104,40] */
    ui_draw_button(204, 64,  307, 103, "Crop",     COLOR_FIGMA_MINT, COLOR_FIGMA_INK, COLOR_FIGMA_MINT);
    ui_draw_button(204, 112, 307, 151, "Standard", COLOR_FIGMA_MINT, COLOR_FIGMA_INK, COLOR_FIGMA_MINT);
    ui_draw_button(204, 158, 307, 187, "Preview",  COLOR_FIGMA_WHITE, COLOR_FIGMA_INK, COLOR_FIGMA_LINE);

    draw_nav_footer("Capture", true);
    display_end_frame();
}

void ui_render_screen_processing(const char *step_text, int progress_pct,
                                 const char *mode_badge,
                                 const uint16_t *thumb_112, bool thumb_valid,
                                 const char *gate_note)
{
    display_begin_frame();
    ui_clear_screen(COLOR_FIGMA_CANVAS);
    ui_render_status_bar("PlantCare AI");
    draw_screen_header(step_text ? step_text : "Checking image");

    if (thumb_valid && thumb_112) {
        ui_draw_thumbnail(196, 64, thumb_112);
    }
    ui_draw_string(12, 76, mode_badge ? mode_badge : "Standard", COLOR_FIGMA_INK, COLOR_FIGMA_CANVAS, 1);
    draw_progress_bar(118, progress_pct);
    ui_draw_string_wrapped(12, 142, 176, 3,
                           gate_note ? gate_note : "No disease result is shown yet.",
                           COLOR_FIGMA_MUTED, COLOR_FIGMA_CANVAS);

    draw_nav_footer("Cancel", false);
    display_end_frame();
}

void ui_render_screen_result(const prediction_data_t *pred,
                             const treatment_entry_t *treat,
                             result_tab_t active_tab,
                             bool is_batch_mode)
{
    display_begin_frame();
    ui_clear_screen(COLOR_FIGMA_CANVAS);
    ui_render_status_bar("PlantCare AI");
    draw_screen_header("Diagnosis");

    if (active_tab == RESULT_TAB_TREATMENT && treat) {
        ui_draw_string(12, 62, treat->disease_name, COLOR_FIGMA_INK, COLOR_FIGMA_CANVAS, 1);
        ui_draw_string_wrapped(12, 78, 296, 3, treat->symptoms, COLOR_FIGMA_MUTED, COLOR_FIGMA_CANVAS);
        ui_draw_string_wrapped(12, 118, 296, 3, treat->immediate_steps, COLOR_FIGMA_INK, COLOR_FIGMA_CANVAS);
    } else if (active_tab == RESULT_TAB_DETAILS && pred) {
        char buf[48];
        snprintf(buf, sizeof(buf), "Capture: %lu ms | Prep: %lu ms",
                 (unsigned long)pred->capture_time_ms, (unsigned long)pred->prep_time_ms);
        ui_draw_string(12, 66, buf, COLOR_FIGMA_INK, COLOR_FIGMA_CANVAS, 1);
        snprintf(buf, sizeof(buf), "Infer: %lu ms | Total: %lu ms",
                 (unsigned long)pred->inference_time_ms, (unsigned long)pred->total_time_ms);
        ui_draw_string(12, 84, buf, COLOR_FIGMA_INK, COLOR_FIGMA_CANVAS, 1);
        snprintf(buf, sizeof(buf), "Luma: %.1f | Grad: %.1f", pred->mean_luma, pred->spatial_gradient);
        ui_draw_string(12, 102, buf, COLOR_FIGMA_MUTED, COLOR_FIGMA_CANVAS, 1);
        ui_draw_string(12, 124, pred->sd_saved ? "Saved to SD card" : "Not saved to SD",
                       pred->sd_saved ? COLOR_FIGMA_GREEN : COLOR_FIGMA_AMBER, COLOR_FIGMA_CANVAS, 1);
    } else if (pred) {
        /* Primary Figma Diagnosis screen (2:557) */
        if (pred->thumbnail_valid) {
            ui_draw_thumbnail(12, 64, pred->thumbnail);
        } else {
            ui_draw_rounded_rect(12, 64, 103, 148, 8, COLOR_FIGMA_MINT);
        }
        ui_draw_string(116, 64, "Cotton - accepted", COLOR_FIGMA_GREEN, COLOR_FIGMA_CANVAS, 1);
        ui_draw_string(116, 84, pred->class_name,
                       pred->is_healthy ? COLOR_FIGMA_INK : COLOR_FIGMA_RED,
                       COLOR_FIGMA_CANVAS, 1);
        char conf[32];
        snprintf(conf, sizeof(conf), "%.0f%% confidence", pred->confidence_pct);
        ui_draw_string(116, 108, conf, COLOR_FIGMA_GREEN, COLOR_FIGMA_CANVAS, 1);

        char save_lbl[40];
        uint16_t status_color = COLOR_FIGMA_MUTED;
        if (pred->is_saving) {
            snprintf(save_lbl, sizeof(save_lbl), "Saving to SD...");
            status_color = COLOR_FIGMA_MUTED;
        } else if (pred->sd_saved) {
            if (pred->saved_id_str[0]) {
                snprintf(save_lbl, sizeof(save_lbl), "Saved: %s", pred->saved_id_str);
            } else {
                snprintf(save_lbl, sizeof(save_lbl), "Saved #%lu", (unsigned long)pred->inspection_id);
            }
            status_color = COLOR_FIGMA_GREEN;
        } else if (pred->save_feedback[0]) {
            snprintf(save_lbl, sizeof(save_lbl), "%s", pred->save_feedback);
            status_color = COLOR_FIGMA_RED;
        } else {
            snprintf(save_lbl, sizeof(save_lbl), "Not saved");
            status_color = COLOR_FIGMA_MUTED;
        }
        ui_draw_string(116, 130, save_lbl, status_color, COLOR_FIGMA_CANVAS, 1);
    }

    /* Action Row [12/116/216, 152, 92/88/92, 40] */
    ui_draw_button(12,  152, 103, 191, "Guide", COLOR_FIGMA_MINT, COLOR_FIGMA_INK, COLOR_FIGMA_MINT);

    const char *save_btn_text = (pred && pred->is_saving) ? "Saving..." :
                                (pred && pred->sd_saved)  ? "Saved" :
                                (pred && pred->save_feedback[0]) ? "Retry" : "Save";
    uint16_t save_btn_bg = (pred && pred->sd_saved)   ? COLOR_FIGMA_FOREST :
                           (pred && pred->is_saving)  ? COLOR_FIGMA_MUTED :
                           (pred && pred->save_feedback[0]) ? COLOR_FIGMA_AMBER : COLOR_FIGMA_GREEN;
    ui_draw_button(116, 152, 203, 191, save_btn_text, save_btn_bg, COLOR_FIGMA_WHITE, save_btn_bg);

    ui_draw_button(216, 152, 307, 191, is_batch_mode ? "Next" : "New scan",
                   COLOR_FIGMA_MINT, COLOR_FIGMA_INK, COLOR_FIGMA_MINT);

    draw_nav_footer(NULL, false);
    display_end_frame();
}

void ui_render_screen_batch_summary(const batch_session_t *batch)
{
    display_begin_frame();
    ui_clear_screen(COLOR_FIGMA_CANVAS);
    ui_render_status_bar("PlantCare AI");
    draw_screen_header("Batch summary");

    if (batch) {
        char buf[48];
        snprintf(buf, sizeof(buf), "Scanned: %d | Valid: %d | Rejected: %d",
                 batch->total_scanned, batch->valid_count, batch->rejected_count);
        ui_draw_string(12, 72, buf, COLOR_FIGMA_INK, COLOR_FIGMA_CANVAS, 1);
    }
    draw_nav_footer("New scan", true);
    display_end_frame();
}

void ui_render_screen_reject(const rejection_data_t *rej)
{
    display_begin_frame();
    ui_clear_screen(COLOR_FIGMA_CANVAS);
    ui_render_status_bar("PlantCare AI");
    draw_screen_header(rej && rej->reject_title ? rej->reject_title : "Scan rejected");

    ui_draw_rounded_rect(12, 64, 307, 120, 8, COLOR_FIGMA_ROSE);
    if (rej) {
        ui_draw_string_wrapped(22, 74, 276, 3,
                               rej->reject_reason ? rej->reject_reason : "Invalid leaf image.",
                               COLOR_FIGMA_RED, COLOR_FIGMA_ROSE);
        ui_draw_string_wrapped(12, 134, 296, 3,
                               rej->guidance_message ? rej->guidance_message : "Center a cotton leaf and retry.",
                               COLOR_FIGMA_INK, COLOR_FIGMA_CANVAS);
    }
    draw_nav_footer("Retry", true);
    display_end_frame();
}

void ui_render_screen_history(const history_view_t *hist)
{
    display_begin_frame();
    ui_clear_screen(COLOR_FIGMA_CANVAS);
    ui_render_status_bar("PlantCare AI");
    draw_screen_header("Inspection history");

    if (!hist || hist->filtered_count == 0) {
        ui_draw_rounded_rect(12, 66, 307, 150, 8, COLOR_FIGMA_WHITE);
        ui_draw_string(24, 90, "No saved inspections yet", COLOR_FIGMA_INK, COLOR_FIGMA_WHITE, 1);
        ui_draw_string(24, 110, "Completed scans appear here.", COLOR_FIGMA_MUTED, COLOR_FIGMA_WHITE, 1);
        draw_nav_footer("New scan", true);
        display_end_frame();
        return;
    }

    int start = hist->current_page * 2;
    for (int i = 0; i < 2; i++) {
        int idx = start + i;
        if (idx >= hist->filtered_count) break;
        const history_entry_t *e = &hist->entries[hist->filtered_indices[idx]];
        char title[40], sub[44];
        snprintf(title, sizeof(title), "#%03lu - %.22s", (unsigned long)e->slot_id, e->class_name);
        snprintf(sub, sizeof(sub), "Cotton - %.0f%% - %s", e->confidence_pct, e->timestamp_str);
        draw_list_row(66 + i * 48, title, sub, NULL, false, false);
    }

    char pg[64];
    int total_pages = (hist->filtered_count + 1) / 2;
    snprintf(pg, sizeof(pg), "Page %d / %d (%d records)",
             hist->current_page + 1, total_pages > 0 ? total_pages : 1, hist->filtered_count);
    ui_draw_string(12, 168, pg, COLOR_FIGMA_MUTED, COLOR_FIGMA_CANVAS, 1);

    draw_nav_footer("Filter / sort", true);
    display_end_frame();
}

void ui_render_screen_history_detail(const history_entry_t *entry,
                                     const uint16_t *thumb_112, bool thumb_valid)
{
    display_begin_frame();
    ui_clear_screen(COLOR_FIGMA_CANVAS);
    ui_render_status_bar("PlantCare AI");
    draw_screen_header("Record details");

    if (thumb_valid && thumb_112) {
        ui_draw_thumbnail(12, 64, thumb_112);
    }
    if (entry) {
        char buf[40];
        if (entry->scan_id_str[0]) {
            snprintf(buf, sizeof(buf), "%s", entry->scan_id_str);
        } else {
            snprintf(buf, sizeof(buf), "#%03lu", (unsigned long)entry->slot_id);
        }
        ui_draw_string(134, 68, buf, COLOR_FIGMA_GREEN, COLOR_FIGMA_CANVAS, 1);
        ui_draw_string(134, 88, entry->class_name, COLOR_FIGMA_INK, COLOR_FIGMA_CANVAS, 1);
        snprintf(buf, sizeof(buf), "%.1f%% confidence", entry->confidence_pct);
        ui_draw_string(134, 108, buf, COLOR_FIGMA_INK, COLOR_FIGMA_CANVAS, 1);
        snprintf(buf, sizeof(buf), "%lu ms | %s", (unsigned long)entry->total_ms, entry->timestamp_str);
        ui_draw_string(134, 128, buf, COLOR_FIGMA_MUTED, COLOR_FIGMA_CANVAS, 1);
    }
    draw_nav_footer(NULL, false);
    display_end_frame();
}

void ui_render_screen_stats(const stats_summary_t *stats)
{
    display_begin_frame();
    ui_clear_screen(COLOR_FIGMA_CANVAS);
    ui_render_status_bar("PlantCare AI");
    draw_screen_header("Inspection summary");

    int total   = stats ? stats->total_inspections : 0;
    int healthy = stats ? stats->healthy_count : 0;
    int diseased = total - healthy - (stats ? stats->uncertain_count : 0);
    if (diseased < 0) diseased = 0;

    char s_tot[12], s_hlth[12], s_dis[12];
    snprintf(s_tot,  sizeof(s_tot),  "%d", total);
    snprintf(s_hlth, sizeof(s_hlth), "%d", healthy);
    snprintf(s_dis,  sizeof(s_dis),  "%d", diseased);

    /* 3 Stat Cards [12/112/212, 66, 96, 72] */
    ui_draw_rounded_rect(12,  66, 107, 137, 8, COLOR_FIGMA_FOREST);
    ui_draw_string(22, 74, s_tot, COLOR_FIGMA_WHITE, COLOR_FIGMA_FOREST, 3);
    ui_draw_string(22, 114, "Total", COLOR_FIGMA_WHITE, COLOR_FIGMA_FOREST, 1);

    ui_draw_rounded_rect(112, 66, 207, 137, 8, COLOR_FIGMA_MINT);
    ui_draw_string(122, 74, s_hlth, COLOR_FIGMA_INK, COLOR_FIGMA_MINT, 3);
    ui_draw_string(122, 114, "Healthy", COLOR_FIGMA_MUTED, COLOR_FIGMA_MINT, 1);

    ui_draw_rounded_rect(212, 66, 307, 137, 8, COLOR_FIGMA_MINT);
    ui_draw_string(222, 74, s_dis, COLOR_FIGMA_INK, COLOR_FIGMA_MINT, 3);
    ui_draw_string(222, 114, "Diseased", COLOR_FIGMA_MUTED, COLOR_FIGMA_MINT, 1);

    char line1[48], line2[48];
    snprintf(line1, sizeof(line1), "SD logs: %d saved inspections", total);
    ui_draw_string(12, 146, line1, COLOR_FIGMA_MUTED, COLOR_FIGMA_CANVAS, 1);
    if (stats && stats->last_class_name[0]) {
        snprintf(line2, sizeof(line2), "Recent: %s (%.0f%%)",
                 stats->last_class_name, stats->last_confidence_pct);
    } else {
        snprintf(line2, sizeof(line2), "Recent: None yet");
    }
    ui_draw_string(12, 169, line2, COLOR_FIGMA_MUTED, COLOR_FIGMA_CANVAS, 1);

    draw_nav_footer("Distribution", true);
    display_end_frame();
}

void ui_render_screen_stats_dist(const stats_summary_t *stats)
{
    display_begin_frame();
    ui_clear_screen(COLOR_FIGMA_CANVAS);
    ui_render_status_bar("PlantCare AI");
    draw_screen_header("Disease distribution");

    static const char *kNames[5] = {
        "Alternaria Leaf", "Bacterial Blight", "Fusarium Wilt", "Healthy Leaf", "Verticillium Wilt"
    };
    int total = (stats && stats->total_inspections > 0) ? stats->total_inspections : 1;
    for (int i = 0; i < 5; i++) {
        int y = 66 + i * 24;
        int cnt = stats ? stats->cotton_disease_counts[i] : 0;
        char row[40];
        snprintf(row, sizeof(row), "%-18s %3d", kNames[i], cnt);
        ui_draw_string(12, y, row, COLOR_FIGMA_INK, COLOR_FIGMA_CANVAS, 1);
        int bar_w = (cnt * 100) / total;
        ui_draw_rounded_rect(200, y + 1, 307, y + 8, 3, COLOR_FIGMA_MINT);
        if (bar_w > 2) {
            ui_draw_rounded_rect(200, y + 1, 200 + bar_w, y + 8, 3,
                                 (i == 3) ? COLOR_FIGMA_GREEN : COLOR_FIGMA_AMBER);
        }
    }
    draw_nav_footer(NULL, false);
    display_end_frame();
}

void ui_render_screen_treatment_guide(crop_id_t crop, int disease_idx, const treatment_entry_t *treat)
{
    display_begin_frame();
    ui_clear_screen(COLOR_FIGMA_CANVAS);
    ui_render_status_bar("PlantCare AI");
    draw_screen_header("Treatment library");

    if (treat) {
        draw_list_row(66, treat->disease_name, "Cotton agronomy reference", NULL, false, false);
        ui_draw_string_wrapped(12, 118, 296, 3, treat->symptoms, COLOR_FIGMA_INK, COLOR_FIGMA_CANVAS);
        ui_draw_string_wrapped(12, 156, 296, 3, treat->immediate_steps, COLOR_FIGMA_MUTED, COLOR_FIGMA_CANVAS);
    }
    draw_nav_footer("Next disease", true);
    display_end_frame();
}

void ui_render_screen_settings_hub(const settings_info_t *info)
{
    display_begin_frame();
    ui_clear_screen(COLOR_FIGMA_CANVAS);
    ui_render_status_bar("PlantCare AI");

    uint8_t page = info ? (info->settings_page % 3) : 0;
    char hdr[24];
    snprintf(hdr, sizeof(hdr), "Settings %d / 3", page + 1);
    draw_screen_header(hdr);

    if (page == 0) {
        draw_list_row(62,  "Wi-Fi & Connectivity", "Networks - four saved profiles", kIconWifiOn16,  false, false);
        draw_list_row(106, "Display & Brightness", "Visibility - backlight - test",  kIconDisplay16, false, false);
        draw_list_row(150, "Language",             "English - Hindi - Marathi",      kIconLang16,    false, false);
        draw_nav_footer("Next", true);
    } else if (page == 1) {
        draw_list_row(62,  "Camera & Capture",     "OV3660 sensor & preview",        kIconCam16,     false, false);
        draw_list_row(106, "AI Model & Classes",   "Cotton INT8 - SHA-256 check",    kIconModel16,   false, false);
        draw_list_row(150, "Storage & Records",    "microSD capacity & cleanup",     kIconStorage16, false, false);
        draw_nav_footer("Next", true);
    } else {
        draw_list_row(62,  "Device Diagnostics",   "Memory, PSRAM & peripherals",    kIconDiag16,    false, false);
        draw_list_row(106, "Touchscreen & Cal",    "5-point calibration & test",     kIconTouch16,   false, false);
        draw_list_row(150, "About Device",         "Firmware, build & hardware",     kIconAbout16,   false, false);
        draw_nav_footer("Page 1", false);
    }
    display_end_frame();
}

void ui_render_screen_settings_wifi(const wifi_manager_status_t *wifi)
{
    display_begin_frame();
    ui_clear_screen(COLOR_FIGMA_CANVAS);
    ui_render_status_bar("PlantCare AI");

    bool en = wifi && wifi->enabled;
    draw_screen_header(en ? "Wi-Fi & networks" : "Wi-Fi off");

    ui_draw_button(12,  64, 155, 96, en ? "Turn Off" : "Turn On",
                   en ? COLOR_FIGMA_ROSE : COLOR_FIGMA_GREEN,
                   en ? COLOR_FIGMA_RED  : COLOR_FIGMA_WHITE,
                   en ? COLOR_FIGMA_ROSE : COLOR_FIGMA_GREEN);
    ui_draw_button(164, 64, 307, 96, "Hidden SSID",
                   en ? COLOR_FIGMA_MINT : COLOR_FIGMA_DISABLED,
                   en ? COLOR_FIGMA_INK  : COLOR_FIGMA_MUTED,
                   en ? COLOR_FIGMA_MINT : COLOR_FIGMA_DISABLED);

    if (!en) {
        ui_draw_string(12, 114, "Wi-Fi is disabled. Offline AI stays active.",
                       COLOR_FIGMA_MUTED, COLOR_FIGMA_CANVAS, 1);
        draw_nav_footer(NULL, false);
        display_end_frame();
        return;
    }

    if (wifi->state == WIFI_STATE_CONNECTED) {
        char sub[40];
        snprintf(sub, sizeof(sub), "IP: %s | %d dBm", wifi->ip_addr_str, wifi->connected_rssi);
        draw_list_row(104, wifi->connected_ssid, sub, kIconWifiOn16, true, false);
    } else if (wifi->scan_state == WIFI_SCAN_RUNNING) {
        ui_draw_string(12, 114, "Scanning nearby 2.4 GHz networks...",
                       COLOR_FIGMA_INK, COLOR_FIGMA_CANVAS, 1);
    } else if (wifi->scan_count > 0) {
        int show = wifi->scan_count > 2 ? 2 : wifi->scan_count;
        for (int i = 0; i < show; i++) {
            char sub[40];
            snprintf(sub, sizeof(sub), "%d dBm - %s",
                     wifi->scan_results[i].rssi,
                     wifi_manager_get_auth_str(wifi->scan_results[i].authmode));
            draw_list_row(104 + i * 46, wifi->scan_results[i].ssid, sub, NULL, false, false);
        }
    } else {
        ui_draw_string(12, 114, "No networks found. Tap Scan.",
                       COLOR_FIGMA_MUTED, COLOR_FIGMA_CANVAS, 1);
    }

    draw_nav_footer("Scan", true);
    display_end_frame();
}

void ui_render_keyboard_key_feedback(const keyboard_state_t *kb, int key_idx, bool pressed)
{
    display_begin_frame();
    int count = 0;
    const keyboard_key_def_t *keys = keyboard_get_key_defs(&count);
    if (key_idx < 0 || key_idx >= count) { display_end_frame(); return; }
    const keyboard_key_def_t *k = &keys[key_idx];
    if (k->type == KB_KEY_TOGGLE_MASK) { display_end_frame(); return; }

    uint16_t bg = pressed ? COLOR_FIGMA_GREEN : COLOR_FIGMA_WHITE;
    uint16_t fg = pressed ? COLOR_FIGMA_WHITE : COLOR_FIGMA_INK;
    uint16_t bd = pressed ? COLOR_FIGMA_GREEN : COLOR_FIGMA_LINE;

    if (k->type == KB_KEY_CANCEL) {
        bg = pressed ? COLOR_FIGMA_GREEN : COLOR_FIGMA_MINT;
        bd = bg;
    } else if (k->type == KB_KEY_CONFIRM) {
        bg = pressed ? COLOR_FIGMA_PRESSED : COLOR_FIGMA_GREEN;
        fg = COLOR_FIGMA_WHITE;
        bd = bg;
    }

    char lbl[12] = {0};
    if (k->type == KB_KEY_CHAR) {
        char c = k->char_lower;
        if (kb && kb->mode == KB_MODE_UPPER) c = k->char_upper;
        else if (kb && kb->mode == KB_MODE_NUMERIC) c = k->char_num;
        else if (kb && kb->mode == KB_MODE_SYMBOLS) c = k->char_sym;
        lbl[0] = c;
    } else if (k->label_override) {
        snprintf(lbl, sizeof(lbl), "%s", k->label_override);
    }
    ui_draw_button(k->x0, k->y0, k->x1 - 1, k->y1 - 1, lbl, bg, fg, bd);
    display_end_frame();
}

static void draw_keyboard_input_box(const keyboard_state_t *kb)
{
    /* Input Field [6, 30, 228, 46] -> [6, 30, 233, 75] */
    ui_draw_card(6, 30, 233, 75, 6, COLOR_FIGMA_WHITE, COLOR_FIGMA_LINE);
    if (kb) {
        char disp[24];
        int len = kb->cursor_pos;
        int start = (len > 21) ? (len - 21) : 0;
        int out_i = 0;
        for (int i = start; i < len && out_i < 22; i++) {
            disp[out_i++] = (kb->is_password && kb->mask_input) ? '*' : kb->target_str[i];
        }
        disp[out_i] = '\0';
        ui_draw_string(14, 36, disp[0] ? disp : "_", COLOR_FIGMA_INK, COLOR_FIGMA_WHITE, 1);
        ui_draw_string(14, 56, kb->prompt_title ? kb->prompt_title : "Input",
                       COLOR_FIGMA_MUTED, COLOR_FIGMA_WHITE, 1);
        if (kb->is_password) {
            ui_draw_button(194, 33, 231, 72, kb->mask_input ? "Show" : "Hide",
                           COLOR_FIGMA_MINT, COLOR_FIGMA_INK, COLOR_FIGMA_MINT);
        }
    }
}

void ui_render_keyboard_input_only(const keyboard_state_t *kb)
{
    display_begin_frame();
    draw_keyboard_input_box(kb);
    display_end_frame();
}

void ui_render_screen_settings_wifi_keyboard(const keyboard_state_t *kb)
{
    display_begin_frame();
    ui_clear_screen(COLOR_FIGMA_CANVAS);
    ui_render_status_bar("< Cancel");
    draw_keyboard_input_box(kb);

    int count = 0;
    const keyboard_key_def_t *keys = keyboard_get_key_defs(&count);
    for (int i = 0; i < count; i++) {
        if (keys[i].type == KB_KEY_TOGGLE_MASK) continue;
        bool pressed = (kb && kb->pressed_key_idx == i);
        ui_render_keyboard_key_feedback(kb, i, pressed);
    }
    display_end_frame();
}

void ui_render_screen_settings_display(const settings_info_t *info)
{
    display_begin_frame();
    ui_clear_screen(COLOR_FIGMA_CANVAS);
    ui_render_status_bar("PlantCare AI");
    draw_screen_header("Display & brightness");

    uint8_t pct = info ? info->backlight_pct : 100;
    char cur[32];
    snprintf(cur, sizeof(cur), "Backlight level: %u%%", (unsigned)pct);
    ui_draw_string(12, 62, cur, COLOR_FIGMA_MUTED, COLOR_FIGMA_CANVAS, 1);

    ui_draw_button(12,  84,  81,  123, "25%",  pct == 25  ? COLOR_FIGMA_GREEN : COLOR_FIGMA_MINT, pct == 25  ? COLOR_FIGMA_WHITE : COLOR_FIGMA_INK, COLOR_FIGMA_MINT);
    ui_draw_button(87,  84,  156, 123, "50%",  pct == 50  ? COLOR_FIGMA_GREEN : COLOR_FIGMA_MINT, pct == 50  ? COLOR_FIGMA_WHITE : COLOR_FIGMA_INK, COLOR_FIGMA_MINT);
    ui_draw_button(162, 84,  231, 123, "75%",  pct == 75  ? COLOR_FIGMA_GREEN : COLOR_FIGMA_MINT, pct == 75  ? COLOR_FIGMA_WHITE : COLOR_FIGMA_INK, COLOR_FIGMA_MINT);
    ui_draw_button(237, 84,  307, 123, "100%", pct == 100 ? COLOR_FIGMA_GREEN : COLOR_FIGMA_MINT, pct == 100 ? COLOR_FIGMA_WHITE : COLOR_FIGMA_INK, COLOR_FIGMA_MINT);

    ui_draw_string(12, 142, "ST7789 320x240 landscape RGB565", COLOR_FIGMA_MUTED, COLOR_FIGMA_CANVAS, 1);
    draw_nav_footer(NULL, false);
    display_end_frame();
}

void ui_render_screen_settings_lang(const settings_info_t *info)
{
    display_begin_frame();
    ui_clear_screen(COLOR_FIGMA_CANVAS);
    ui_render_status_bar("PlantCare AI");
    draw_screen_header("Language");

    i18n_lang_t cur = info ? info->language : LANG_EN;
    draw_list_row(62,  "English", "Primary UI language",   NULL, cur == LANG_EN, false);
    draw_list_row(106, "Hindi",   "Devanagari pre-raster", NULL, cur == LANG_HI, false);
    draw_list_row(150, "Marathi", "Devanagari pre-raster", NULL, cur == LANG_MR, false);
    draw_nav_footer(NULL, false);
    display_end_frame();
}

void ui_render_screen_settings_camera(const settings_info_t *info, const lighting_state_t *light)
{
    display_begin_frame();
    ui_clear_screen(COLOR_FIGMA_CANVAS);
    ui_render_status_bar("PlantCare AI");
    draw_screen_header("Camera & capture");

    draw_list_row(66,  "OV3660 Sensor", (light && light->camera_ok) ? "Initialized - SVGA crop" : "Not detected", NULL, false, false);
    draw_list_row(114, "Illumination LED", "Not fitted on MB0184", NULL, false, true);
    draw_nav_footer("Scanner", true);
    display_end_frame();
}

void ui_render_screen_settings_storage(const settings_info_t *info)
{
    display_begin_frame();
    ui_clear_screen(COLOR_FIGMA_CANVAS);
    ui_render_status_bar("PlantCare AI");
    draw_screen_header("Storage & records");

    if (info && info->sd_mounted) {
        char cap[44], cnt[44];
        snprintf(cap, sizeof(cap), "Free: %lu MB / %lu MB",
                 (unsigned long)info->sd_free_mb, (unsigned long)info->sd_total_mb);
        snprintf(cnt, sizeof(cnt), "Logs: %d | Images: %d", info->total_logs, info->total_images);
        draw_list_row(66,  "microSD Mounted", cap, kIconStorage16, false, false);
        draw_list_row(114, "Inspection Records", cnt, NULL, false, false);
        ui_draw_button(12, 162, 307, 194, "Clear All Records",
                       COLOR_FIGMA_ROSE, COLOR_FIGMA_RED, COLOR_FIGMA_ROSE);
    } else {
        draw_list_row(66, "SD Card Missing", "Insert FAT32 microSD card", kIconStorage16, false, false);
    }
    draw_nav_footer(NULL, false);
    display_end_frame();
}

void ui_render_screen_settings_storage_confirm(const settings_info_t *info)
{
    display_begin_frame();
    ui_clear_screen(COLOR_FIGMA_CANVAS);
    ui_render_status_bar("PlantCare AI");
    draw_screen_header("Delete confirmation");

    ui_draw_rounded_rect(12, 66, 307, 134, 8, COLOR_FIGMA_ROSE);
    ui_draw_string_wrapped(22, 78, 276, 3,
                           "Delete all saved inspection logs and captured leaf images?",
                           COLOR_FIGMA_RED, COLOR_FIGMA_ROSE);
    ui_draw_button(12,  150, 154, 190, "Cancel", COLOR_FIGMA_MINT, COLOR_FIGMA_INK, COLOR_FIGMA_MINT);
    ui_draw_button(166, 150, 307, 190, "Delete", COLOR_FIGMA_RED,  COLOR_FIGMA_WHITE, COLOR_FIGMA_RED);
    draw_nav_footer(NULL, false);
    display_end_frame();
}

void ui_render_screen_settings_model(const settings_info_t *info)
{
    display_begin_frame();
    ui_clear_screen(COLOR_FIGMA_CANVAS);
    ui_render_status_bar("PlantCare AI");
    draw_screen_header("AI management");

    draw_list_row(66, "candidate_task99.espdl",
                  (info && info->model_ok) ? "Cotton INT8 - SHA-256 verified" : "Verification failed",
                  kIconModel16, false, false);
    ui_draw_string(12, 120, "Classes (5):", COLOR_FIGMA_INK, COLOR_FIGMA_CANVAS, 1);
    ui_draw_string_wrapped(12, 136, 296, 3,
                           "Alternaria, Bacterial Blight, Fusarium, Healthy, Verticillium",
                           COLOR_FIGMA_MUTED, COLOR_FIGMA_CANVAS);
    draw_nav_footer(NULL, false);
    display_end_frame();
}

void ui_render_screen_settings_diag(const settings_info_t *info)
{
    display_begin_frame();
    ui_clear_screen(COLOR_FIGMA_CANVAS);
    ui_render_status_bar("PlantCare AI");
    draw_screen_header("Device diagnostics");

    if (info) {
        char buf[48];
        snprintf(buf, sizeof(buf), "SRAM: %u KB (min %u KB)",
                 (unsigned)(info->int_free / 1024), (unsigned)(info->int_min / 1024));
        draw_list_row(62, "Internal Heap", buf, kIconDiag16, false, false);
        snprintf(buf, sizeof(buf), "PSRAM: %u KB (min %u KB)",
                 (unsigned)(info->ps_free / 1024), (unsigned)(info->ps_min / 1024));
        draw_list_row(108, "8 MB Octal PSRAM", buf, NULL, false, false);
        snprintf(buf, sizeof(buf), "Uptime: %lu s | Reset: %d",
                 (unsigned long)info->uptime_sec, info->reset_reason);
        ui_draw_string(12, 162, buf, COLOR_FIGMA_MUTED, COLOR_FIGMA_CANVAS, 1);
    }
    draw_nav_footer(NULL, false);
    display_end_frame();
}

void ui_render_screen_settings_touch_test(int touch_x, int touch_y, bool is_pressed)
{
    display_begin_frame();
    ui_clear_screen(COLOR_FIGMA_CANVAS);
    ui_render_status_bar("PlantCare AI");
    draw_screen_header("Touchscreen");

    ui_draw_rounded_rect(12, 64, 307, 174, 8, COLOR_FIGMA_WHITE);
    if (is_pressed && touch_x >= 12 && touch_x <= 307 && touch_y >= 64 && touch_y <= 174) {
        ui_draw_rounded_rect(touch_x - 4, touch_y - 4, touch_x + 4, touch_y + 4, 4, COLOR_FIGMA_GREEN);
    }
    char coord[36];
    snprintf(coord, sizeof(coord), "X=%d Y=%d (%s)", touch_x, touch_y, is_pressed ? "DOWN" : "UP");
    ui_draw_string(20, 74, coord, COLOR_FIGMA_INK, COLOR_FIGMA_WHITE, 1);

    draw_nav_footer("Calibrate", true);
    display_end_frame();
}

void ui_render_screen_touch_cal(uint8_t step, bool failed)
{
    display_begin_frame();
    ui_clear_screen(COLOR_FIGMA_CANVAS);
    /* Calibration replaces status & nav chrome per Figma Addendum (3:7705) */
    static const int kTargets[5][2] = {
        {0, 0}, {280, 0}, {280, 200}, {0, 200}, {140, 100}
    };
    if (step < 5) {
        int tx = kTargets[step][0];
        int ty = kTargets[step][1];
        ui_draw_rounded_rect(tx, ty, tx + 39, ty + 39, 8, COLOR_FIGMA_GREEN);
        ui_draw_rect(tx + 18, ty + 10, tx + 21, ty + 29, COLOR_FIGMA_WHITE);
        ui_draw_rect(tx + 10, ty + 18, tx + 29, ty + 21, COLOR_FIGMA_WHITE);

        char msg[36];
        snprintf(msg, sizeof(msg), "Tap target %d / 5", step + 1);
        ui_draw_string(96, 68, msg, COLOR_FIGMA_INK, COLOR_FIGMA_CANVAS, 1);
        if (failed) {
            ui_draw_string(84, 84, "Out of tolerance, retry", COLOR_FIGMA_RED, COLOR_FIGMA_CANVAS, 1);
        }
        ui_draw_button(88, 152, 231, 191, "Cancel", COLOR_FIGMA_MINT, COLOR_FIGMA_INK, COLOR_FIGMA_MINT);
    }
    display_end_frame();
}

void ui_render_screen_about(const settings_info_t *info)
{
    display_begin_frame();
    ui_clear_screen(COLOR_FIGMA_CANVAS);
    ui_render_status_bar("PlantCare AI");
    draw_screen_header("About device");

    draw_list_row(66,  "PlantCare AI OS", info && info->firmware_version ? info->firmware_version : "Task109", kIconAbout16, false, false);
    draw_list_row(114, "Hardware Target", "ESP32-S3 / OV3660 / ST7789", NULL, false, false);
    ui_draw_string(12, 168, "ESP-IDF 5.5.6 | 8 MB PSRAM", COLOR_FIGMA_MUTED, COLOR_FIGMA_CANVAS, 1);
    draw_nav_footer(NULL, false);
    display_end_frame();
}

void ui_render_screen_text_diag(void)
{
    display_begin_frame();
    ui_clear_screen(COLOR_FIGMA_CANVAS);
    ui_render_status_bar("PlantCare AI");
    draw_screen_header("Display & text test");

    ui_draw_rounded_rect(12, 64, 104, 100, 8, COLOR_FIGMA_FOREST);
    ui_draw_rounded_rect(112, 64, 204, 100, 8, COLOR_FIGMA_GREEN);
    ui_draw_rounded_rect(212, 64, 307, 100, 8, COLOR_FIGMA_MINT);
    ui_draw_string(12, 114, "ASCII 8x8 & 16x16 OK", COLOR_FIGMA_INK, COLOR_FIGMA_CANVAS, 1);
    ui_draw_string(12, 134, "320x240 RGB565 ST7789", COLOR_FIGMA_MUTED, COLOR_FIGMA_CANVAS, 1);
    draw_nav_footer(NULL, false);
    display_end_frame();
}

void ui_render_screen_error(const error_data_t *err)
{
    display_begin_frame();
    ui_clear_screen(COLOR_FIGMA_CANVAS);
    ui_render_status_bar("PlantCare AI");
    draw_screen_header(err && err->error_title ? err->error_title : "System error");

    ui_draw_rounded_rect(12, 66, 307, 136, 8, COLOR_FIGMA_ROSE);
    if (err && err->error_detail) {
        ui_draw_string_wrapped(22, 80, 276, 4, err->error_detail, COLOR_FIGMA_RED, COLOR_FIGMA_ROSE);
    }
    draw_nav_footer("Restart", true);
    display_end_frame();
}
