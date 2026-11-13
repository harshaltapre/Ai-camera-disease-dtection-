#include "ui_render.h"
#include "display_driver.h"
#include <stdio.h>
#include <string.h>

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

esp_err_t ui_render_init(void)
{
    return ESP_OK;
}

static void draw_char(int x, int y, char c, uint16_t fg, uint16_t bg, int scale)
{
    if (c < 32 || c > 127) c = ' ';
    const uint8_t *bitmap = font8x8_basic[c - 32];

    for (int row = 0; row < 8; row++) {
        uint8_t b = bitmap[row];
        for (int col = 0; col < 8; col++) {
            bool pixel_on = (b & (0x80 >> col)) != 0;
            uint16_t color = pixel_on ? fg : bg;

            if (color != COLOR_BLACK || bg != COLOR_BLACK) {
                if (scale == 1) {
                    display_fill_rect(x + col, y + row, x + col, y + row, color);
                } else {
                    display_fill_rect(x + col * scale, y + row * scale,
                                      x + (col + 1) * scale - 1, y + (row + 1) * scale - 1, color);
                }
            }
        }
    }
}

esp_err_t ui_draw_string(int x, int y, const char *str, uint16_t fg, uint16_t bg, int scale)
{
    if (!str) return ESP_ERR_INVALID_ARG;
    int cur_x = x;
    int char_w = 8 * scale;

    while (*str) {
        if (cur_x + char_w > LCD_H_RES) break;
        draw_char(cur_x, y, *str, fg, bg, scale);
        cur_x += char_w;
        str++;
    }
    return ESP_OK;
}

void ui_draw_button(int x0, int y0, int x1, int y1, const char *label,
                    uint16_t bg_color, uint16_t fg_color, uint16_t border_color)
{
    /* Background */
    display_fill_rect(x0, y0, x1, y1, bg_color);

    /* Border (2 pixels) */
    display_fill_rect(x0, y0, x1, y0 + 1, border_color);
    display_fill_rect(x0, y1 - 1, x1, y1, border_color);
    display_fill_rect(x0, y0, x0 + 1, y1, border_color);
    display_fill_rect(x1 - 1, y0, x1, y1, border_color);

    /* Centered label */
    int len = strlen(label);
    int text_w = len * 16; /* scale 2 font */
    int text_x = x0 + ((x1 - x0 + 1) - text_w) / 2;
    int text_y = y0 + ((y1 - y0 + 1) - 16) / 2;
    if (text_x < x0 + 4) {
        /* Fall back to scale 1 if label is long */
        text_w = len * 8;
        text_x = x0 + ((x1 - x0 + 1) - text_w) / 2;
        text_y = y0 + ((y1 - y0 + 1) - 8) / 2;
        ui_draw_string(text_x, text_y, label, fg_color, bg_color, 1);
    } else {
        ui_draw_string(text_x, text_y, label, fg_color, bg_color, 2);
    }
}

void ui_generate_thumbnail(const uint8_t *src_rgb224, uint16_t *dst_rgb565_112)
{
    if (!src_rgb224 || !dst_rgb565_112) return;

    /* Downscale 224x224 RGB888 by 2x to 112x112 RGB565 */
    for (int y = 0; y < THUMBNAIL_HEIGHT; y++) {
        const uint8_t *src_row = src_rgb224 + (y * 2) * (224 * 3);
        uint16_t *dst_row = dst_rgb565_112 + y * THUMBNAIL_WIDTH;

        for (int x = 0; x < THUMBNAIL_WIDTH; x++) {
            const uint8_t *px = src_row + (x * 2) * 3;
            uint16_t r = px[0] >> 3; /* 5 bits */
            uint16_t g = px[1] >> 2; /* 6 bits */
            uint16_t b = px[2] >> 3; /* 5 bits */

            uint16_t rgb565 = (r << 11) | (g << 5) | b;
            /* Byte swap for ST7789 SPI big-endian stream */
            dst_row[x] = (uint16_t)((rgb565 >> 8) | (rgb565 << 8));
        }
    }
}

/* Screen 1: Startup Hardware Self-Test */
void ui_render_screen_boot_selftest(const boot_selftest_t *diag)
{
    display_clear(COLOR_NAVY);

    /* Header */
    display_fill_rect(0, 0, 319, 22, COLOR_HEADER_BG);
    ui_draw_string(6, 6, "COTTON LEAF DETECTOR v1.0", COLOR_WHITE, COLOR_HEADER_BG, 1);
    ui_draw_string(240, 6, "[BOOT]", COLOR_YELLOW, COLOR_HEADER_BG, 1);

    /* Diagnostics Body */
    char buf[64];
    ui_draw_string(10, 32, "SYSTEM HARDWARE SELF-TEST:", COLOR_WHITE, COLOR_NAVY, 1);

    snprintf(buf, sizeof(buf), "[%s] Internal SRAM : %u B free", diag->internal_ram_ok ? "OK" : "FAIL", (unsigned)diag->internal_free);
    ui_draw_string(10, 48, buf, diag->internal_ram_ok ? COLOR_GREEN : COLOR_RED, COLOR_NAVY, 1);

    snprintf(buf, sizeof(buf), "[%s] Octal PSRAM   : %u B free", diag->psram_ok ? "OK" : "FAIL", (unsigned)diag->psram_free);
    ui_draw_string(10, 62, buf, diag->psram_ok ? COLOR_GREEN : COLOR_RED, COLOR_NAVY, 1);

    snprintf(buf, sizeof(buf), "[%s] MicroSD Card  : %s", diag->sdcard_ok ? "OK" : "FAIL", diag->sdcard_ok ? "FAT32 1-bit SDMMC" : "NOT MOUNTED");
    ui_draw_string(10, 76, buf, diag->sdcard_ok ? COLOR_GREEN : COLOR_RED, COLOR_NAVY, 1);

    snprintf(buf, sizeof(buf), "[%s] Model File    : %s", diag->model_ok ? "OK" : "FAIL", diag->model_ok ? "SHA256 VERIFIED" : "VERIFY FAILED");
    ui_draw_string(10, 90, buf, diag->model_ok ? COLOR_GREEN : COLOR_RED, COLOR_NAVY, 1);

    snprintf(buf, sizeof(buf), "[%s] OV3660 Camera : %s", diag->camera_ok ? "OK" : "FAIL", diag->camera_ok ? "READY (SVGA Q10)" : "INIT FAILED");
    ui_draw_string(10, 104, buf, diag->camera_ok ? COLOR_GREEN : COLOR_RED, COLOR_NAVY, 1);

    snprintf(buf, sizeof(buf), "[%s] ST7789 TFT    : %s", diag->display_ok ? "OK" : "FAIL", diag->display_ok ? "320x240 SPI" : "FAIL");
    ui_draw_string(10, 118, buf, diag->display_ok ? COLOR_GREEN : COLOR_RED, COLOR_NAVY, 1);

    snprintf(buf, sizeof(buf), "[%s] HR2046 Touch  : %s", diag->touch_ok ? "OK" : "WARN", diag->touch_ok ? "CALIBRATED (PENDING 3x3)" : "UNAVAILABLE");
    ui_draw_string(10, 132, buf, diag->touch_ok ? COLOR_GREENYELLOW : COLOR_YELLOW, COLOR_NAVY, 1);

    /* Footer message */
    display_fill_rect(0, 214, 319, 239, COLOR_HEADER_BG);
    ui_draw_string(10, 222, diag->status_msg ? diag->status_msg : "Starting system...", COLOR_WHITE, COLOR_HEADER_BG, 1);
}

/* Screen 2: Home Screen Standby */
void ui_render_screen_home(void)
{
    display_clear(COLOR_BG_DARK);

    /* Header */
    display_fill_rect(0, 0, 319, 22, COLOR_HEADER_BG);
    ui_draw_string(6, 6, "COTTON AI DIAGNOSTICS", COLOR_WHITE, COLOR_HEADER_BG, 1);
    ui_draw_string(210, 6, "[SD:OK] [CAM:OK]", COLOR_GREENYELLOW, COLOR_HEADER_BG, 1);

    /* Instructions */
    ui_draw_string(20, 38, "COTTON LEAF DISEASE DETECTOR", COLOR_ACCENT_AMBER, COLOR_BG_DARK, 2);
    ui_draw_string(20, 62, "Position leaf 10-15 cm from camera lens.", COLOR_LIGHTGREY, COLOR_BG_DARK, 1);
    ui_draw_string(20, 76, "Ensure bright diffuse lighting, no shadows.", COLOR_LIGHTGREY, COLOR_BG_DARK, 1);

    /* SCAN Button */
    ui_draw_button(40, 105, 280, 175, "SCAN LEAF", COLOR_ACCENT_GREEN, COLOR_WHITE, COLOR_WHITE);

    /* Controls & Hotkey Prompt Footer */
    display_fill_rect(0, 214, 319, 239, COLOR_PANEL_BG);
    ui_draw_string(8, 222, "Touch SCAN or press 'S' on Serial Console", COLOR_WHITE, COLOR_PANEL_BG, 1);
}

/* Screen 3: Camera Capture in Progress */
void ui_render_screen_capturing(void)
{
    display_clear(COLOR_BLACK);

    /* Header */
    display_fill_rect(0, 0, 319, 22, COLOR_MAROON);
    ui_draw_string(6, 6, "ACQUIRING IMAGE...", COLOR_WHITE, COLOR_MAROON, 1);
    ui_draw_string(230, 6, "[HOLD STILL]", COLOR_YELLOW, COLOR_MAROON, 1);

    /* Body */
    ui_draw_string(40, 90, "CAPTURING OV3660 FRAME", COLOR_YELLOW, COLOR_BLACK, 2);
    ui_draw_string(50, 125, "Please keep leaf and device steady...", COLOR_WHITE, COLOR_BLACK, 1);
}

/* Screen 4: Preprocessing & Inference Progress */
void ui_render_screen_processing(const char *stage_name, int progress_pct)
{
    display_clear(COLOR_BG_DARK);

    /* Header */
    display_fill_rect(0, 0, 319, 22, COLOR_HEADER_BG);
    ui_draw_string(6, 6, "ANALYZING LEAF TISSUE...", COLOR_WHITE, COLOR_HEADER_BG, 1);
    ui_draw_string(230, 6, "[INFERENCE]", COLOR_CYAN, COLOR_HEADER_BG, 1);

    /* Progress box */
    display_fill_rect(30, 60, 290, 150, COLOR_PANEL_BG);
    display_fill_rect(30, 60, 290, 62, COLOR_BORDER_GRAY);
    display_fill_rect(30, 148, 290, 150, COLOR_BORDER_GRAY);

    ui_draw_string(50, 75, "ESP-DL INT8 CLASSIFIER", COLOR_WHITE, COLOR_PANEL_BG, 1);
    ui_draw_string(50, 95, stage_name ? stage_name : "Evaluating neural network...", COLOR_YELLOW, COLOR_PANEL_BG, 1);

    /* Progress bar */
    display_fill_rect(50, 120, 270, 135, COLOR_BLACK);
    int bar_w = (progress_pct * 218) / 100;
    if (bar_w > 0) {
        display_fill_rect(51, 121, 51 + bar_w, 134, COLOR_CYAN);
    }

    display_fill_rect(0, 214, 319, 239, COLOR_PANEL_BG);
    ui_draw_string(20, 222, "Evaluating across 5 cotton leaf classes...", COLOR_LIGHTGREY, COLOR_PANEL_BG, 1);
}

/* Screen 5: Disease Prediction Result */
void ui_render_screen_result_disease(const prediction_data_t *pred)
{
    display_clear(COLOR_BG_DARK);

    /* Header */
    display_fill_rect(0, 0, 319, 22, COLOR_MAROON);
    ui_draw_string(6, 6, "DIAGNOSIS: DISEASE DETECTED", COLOR_WHITE, COLOR_MAROON, 1);

    char timing_buf[32];
    snprintf(timing_buf, sizeof(timing_buf), "[%u ms]", (unsigned)pred->inference_time_ms);
    ui_draw_string(240, 6, timing_buf, COLOR_YELLOW, COLOR_MAROON, 1);

    /* 112x112 Thumbnail on left pane */
    if (pred->thumbnail_valid) {
        display_draw_bitmap(12, 32, 12 + THUMBNAIL_WIDTH, 32 + THUMBNAIL_HEIGHT, pred->thumbnail);
    } else {
        display_fill_rect(12, 32, 12 + THUMBNAIL_WIDTH - 1, 32 + THUMBNAIL_HEIGHT - 1, COLOR_BLACK);
        ui_draw_string(30, 80, "[NO IMAGE]", COLOR_DARKGREY, COLOR_BLACK, 1);
    }

    /* Thumbnail border */
    display_fill_rect(10, 30, 12 + THUMBNAIL_WIDTH + 1, 31, COLOR_BORDER_GRAY);
    display_fill_rect(10, 32 + THUMBNAIL_HEIGHT, 12 + THUMBNAIL_WIDTH + 1, 33 + THUMBNAIL_HEIGHT, COLOR_BORDER_GRAY);
    display_fill_rect(10, 30, 11, 33 + THUMBNAIL_HEIGHT, COLOR_BORDER_GRAY);
    display_fill_rect(12 + THUMBNAIL_WIDTH, 30, 13 + THUMBNAIL_WIDTH, 33 + THUMBNAIL_HEIGHT, COLOR_BORDER_GRAY);

    /* Right pane: Diagnosis details */
    int rx = 135;
    ui_draw_string(rx, 32, "PATHOGEN IDENTIFIED:", COLOR_ACCENT_AMBER, COLOR_BG_DARK, 1);
    ui_draw_string(rx, 46, pred->predicted_class_name, COLOR_WHITE, COLOR_BG_DARK, 2);

    char buf[64];
    snprintf(buf, sizeof(buf), "Model Score : %.2f (Raw)", pred->top1_score);
    ui_draw_string(rx, 68, buf, COLOR_LIGHTGREY, COLOR_BG_DARK, 1);

    snprintf(buf, sizeof(buf), "Margin      : +%.2f (Top2)", pred->logit_margin);
    ui_draw_string(rx, 82, buf, COLOR_LIGHTGREY, COLOR_BG_DARK, 1);

    snprintf(buf, sizeof(buf), "Total Latency: %u ms", (unsigned)pred->total_time_ms);
    ui_draw_string(rx, 96, buf, COLOR_LIGHTGREY, COLOR_BG_DARK, 1);

    if (pred->log_saved) {
        ui_draw_string(rx, 112, "Logged to MicroSD", COLOR_GREENYELLOW, COLOR_BG_DARK, 1);
    } else {
        ui_draw_string(rx, 112, "SD Log Skipped", COLOR_YELLOW, COLOR_BG_DARK, 1);
    }

    /* Bottom Interactive Buttons */
    ui_draw_button(12, 185, 150, 230, "SCAN AGAIN", COLOR_ACCENT_GREEN, COLOR_WHITE, COLOR_WHITE);
    ui_draw_button(170, 185, 308, 230, "HOME", COLOR_PANEL_BG, COLOR_WHITE, COLOR_BORDER_GRAY);
}

/* Screen 6: Healthy Leaf Result */
void ui_render_screen_result_healthy(const prediction_data_t *pred)
{
    display_clear(COLOR_BG_DARK);

    /* Header */
    display_fill_rect(0, 0, 319, 22, COLOR_DARKGREEN);
    ui_draw_string(6, 6, "DIAGNOSIS: HEALTHY FOLIAGE", COLOR_WHITE, COLOR_DARKGREEN, 1);

    char timing_buf[32];
    snprintf(timing_buf, sizeof(timing_buf), "[%u ms]", (unsigned)pred->inference_time_ms);
    ui_draw_string(240, 6, timing_buf, COLOR_WHITE, COLOR_DARKGREEN, 1);

    /* 112x112 Thumbnail on left pane */
    if (pred->thumbnail_valid) {
        display_draw_bitmap(12, 32, 12 + THUMBNAIL_WIDTH, 32 + THUMBNAIL_HEIGHT, pred->thumbnail);
    } else {
        display_fill_rect(12, 32, 12 + THUMBNAIL_WIDTH - 1, 32 + THUMBNAIL_HEIGHT - 1, COLOR_BLACK);
        ui_draw_string(30, 80, "[NO IMAGE]", COLOR_DARKGREY, COLOR_BLACK, 1);
    }

    /* Thumbnail border */
    display_fill_rect(10, 30, 12 + THUMBNAIL_WIDTH + 1, 31, COLOR_BORDER_GRAY);
    display_fill_rect(10, 32 + THUMBNAIL_HEIGHT, 12 + THUMBNAIL_WIDTH + 1, 33 + THUMBNAIL_HEIGHT, COLOR_BORDER_GRAY);
    display_fill_rect(10, 30, 11, 33 + THUMBNAIL_HEIGHT, COLOR_BORDER_GRAY);
    display_fill_rect(12 + THUMBNAIL_WIDTH, 30, 13 + THUMBNAIL_WIDTH, 33 + THUMBNAIL_HEIGHT, COLOR_BORDER_GRAY);

    /* Right pane: Diagnosis details */
    int rx = 135;
    ui_draw_string(rx, 32, "ASSESSMENT:", COLOR_GREENYELLOW, COLOR_BG_DARK, 1);
    ui_draw_string(rx, 46, "HEALTHY LEAF", COLOR_WHITE, COLOR_BG_DARK, 2);

    char buf[64];
    snprintf(buf, sizeof(buf), "Model Score : %.2f (Raw)", pred->top1_score);
    ui_draw_string(rx, 68, buf, COLOR_LIGHTGREY, COLOR_BG_DARK, 1);

    ui_draw_string(rx, 82, "No pathogens detected.", COLOR_GREENYELLOW, COLOR_BG_DARK, 1);

    snprintf(buf, sizeof(buf), "Total Latency: %u ms", (unsigned)pred->total_time_ms);
    ui_draw_string(rx, 96, buf, COLOR_LIGHTGREY, COLOR_BG_DARK, 1);

    if (pred->log_saved) {
        ui_draw_string(rx, 112, "Logged to MicroSD", COLOR_GREENYELLOW, COLOR_BG_DARK, 1);
    }

    /* Bottom Interactive Buttons */
    ui_draw_button(12, 185, 150, 230, "SCAN AGAIN", COLOR_ACCENT_GREEN, COLOR_WHITE, COLOR_WHITE);
    ui_draw_button(170, 185, 308, 230, "HOME", COLOR_PANEL_BG, COLOR_WHITE, COLOR_BORDER_GRAY);
}

/* Screen 7: No Leaf Detected */
void ui_render_screen_no_leaf(const rejection_data_t *rej)
{
    display_clear(COLOR_BG_DARK);

    /* Header */
    display_fill_rect(0, 0, 319, 22, COLOR_OLIVE);
    ui_draw_string(6, 6, "ATTENTION: NO LEAF DETECTED", COLOR_WHITE, COLOR_OLIVE, 1);
    ui_draw_string(215, 6, "[GATE REJECT]", COLOR_YELLOW, COLOR_OLIVE, 1);

    /* Message box */
    ui_draw_string(20, 35, "NO PLANT TISSUE FOUND IN FRAME", COLOR_ACCENT_AMBER, COLOR_BG_DARK, 2);

    char buf[64];
    snprintf(buf, sizeof(buf), "Reason: %s", rej->reject_reason ? rej->reject_reason : "LOW_FOLIAGE_COVERAGE");
    ui_draw_string(20, 60, buf, COLOR_WHITE, COLOR_BG_DARK, 1);

    snprintf(buf, sizeof(buf), "Foliage Area: %.1f%% | Chlorophyll: %.1f%%",
             rej->foliage_ratio * 100.0f, rej->chlorophyll_ratio * 100.0f);
    ui_draw_string(20, 75, buf, COLOR_LIGHTGREY, COLOR_BG_DARK, 1);

    ui_draw_string(20, 100, "Positioning Instructions:", COLOR_YELLOW, COLOR_BG_DARK, 1);
    ui_draw_string(20, 115, "1. Hold cotton leaf directly in front of lens.", COLOR_LIGHTGREY, COLOR_BG_DARK, 1);
    ui_draw_string(20, 130, "2. Fill at least 50% of the camera frame.", COLOR_LIGHTGREY, COLOR_BG_DARK, 1);
    ui_draw_string(20, 145, "3. Avoid background hands or foreign objects.", COLOR_LIGHTGREY, COLOR_BG_DARK, 1);

    /* Bottom Buttons */
    ui_draw_button(12, 185, 150, 230, "RETRY", COLOR_ACCENT_AMBER, COLOR_BLACK, COLOR_WHITE);
    ui_draw_button(170, 185, 308, 230, "HOME", COLOR_PANEL_BG, COLOR_WHITE, COLOR_BORDER_GRAY);
}

/* Screen 8: Poor Image Quality / Lighting Retry */
void ui_render_screen_retry_image(const rejection_data_t *rej)
{
    display_clear(COLOR_BG_DARK);

    /* Header */
    display_fill_rect(0, 0, 319, 22, COLOR_MAROON);
    ui_draw_string(6, 6, "IMAGE QUALITY WARNING", COLOR_WHITE, COLOR_MAROON, 1);
    ui_draw_string(215, 6, "[RETRY NEEDED]", COLOR_YELLOW, COLOR_MAROON, 1);

    /* Body */
    ui_draw_string(20, 35, "LIGHTING OR FOCUS ISSUE", COLOR_ACCENT_AMBER, COLOR_BG_DARK, 2);

    char buf[64];
    snprintf(buf, sizeof(buf), "Condition: %s", rej->reject_reason ? rej->reject_reason : "POOR_EXPOSURE");
    ui_draw_string(20, 60, buf, COLOR_WHITE, COLOR_BG_DARK, 1);

    snprintf(buf, sizeof(buf), "Mean Luma: %.1f | Gradient: %.2f", rej->mean_luma, rej->spatial_gradient);
    ui_draw_string(20, 75, buf, COLOR_LIGHTGREY, COLOR_BG_DARK, 1);

    ui_draw_string(20, 100, "Correction Guide:", COLOR_YELLOW, COLOR_BG_DARK, 1);
    ui_draw_string(20, 115, "* Avoid harsh direct sunlight reflections.", COLOR_LIGHTGREY, COLOR_BG_DARK, 1);
    ui_draw_string(20, 130, "* Provide diffuse lighting in dark environments.", COLOR_LIGHTGREY, COLOR_BG_DARK, 1);
    ui_draw_string(20, 145, "* Hold camera steady to avoid motion blur.", COLOR_LIGHTGREY, COLOR_BG_DARK, 1);

    /* Bottom Buttons */
    ui_draw_button(12, 185, 150, 230, "RETRY", COLOR_ACCENT_AMBER, COLOR_BLACK, COLOR_WHITE);
    ui_draw_button(170, 185, 308, 230, "HOME", COLOR_PANEL_BG, COLOR_WHITE, COLOR_BORDER_GRAY);
}

/* Screen 9: Hardware / Model Fatal Error */
void ui_render_screen_error(const error_data_t *err)
{
    display_clear(COLOR_BLACK);

    /* Header */
    display_fill_rect(0, 0, 319, 22, COLOR_RED);
    ui_draw_string(6, 6, "SYSTEM FAULT DETECTED", COLOR_WHITE, COLOR_RED, 1);
    ui_draw_string(210, 6, "[SYSTEM HALT]", COLOR_YELLOW, COLOR_RED, 1);

    /* Body */
    ui_draw_string(20, 40, err->error_title ? err->error_title : "CRITICAL HARDWARE FAULT", COLOR_RED, COLOR_BLACK, 2);

    char buf[64];
    snprintf(buf, sizeof(buf), "Error Code: 0x%04X", (unsigned)err->error_code);
    ui_draw_string(20, 70, buf, COLOR_YELLOW, COLOR_BLACK, 1);

    ui_draw_string(20, 88, err->error_detail ? err->error_detail : "Subsystem failed initialization.", COLOR_WHITE, COLOR_BLACK, 1);

    ui_draw_string(20, 115, "Troubleshooting Steps:", COLOR_LIGHTGREY, COLOR_BLACK, 1);
    ui_draw_string(20, 130, "1. Verify MicroSD card is inserted & FAT32.", COLOR_LIGHTGREY, COLOR_BLACK, 1);
    ui_draw_string(20, 145, "2. Check camera flex cable connection.", COLOR_LIGHTGREY, COLOR_BLACK, 1);
    ui_draw_string(20, 160, "3. Confirm model file in /sdcard/plant_ai/model/", COLOR_LIGHTGREY, COLOR_BLACK, 1);

    /* Restart Button */
    ui_draw_button(60, 185, 260, 230, "RESTART DEVICE", COLOR_MAROON, COLOR_WHITE, COLOR_RED);
}
