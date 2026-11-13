#include "display_test.h"
#include "display_driver.h"
#include "touch_driver.h"
#include "driver/gpio.h"
#include <stdlib.h>
#include <stdio.h>
#include <math.h>
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

static const char *TAG = "display_test";

/* Embedded 8x8 minimalist ASCII font (standard 5x7 matrix padded to 8x8) */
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
    {0x7E,0x7E,0x7E,0x7E,0x7E,0x7E,0x7E,0x00}, // 127 delta
};

static void draw_char(int x, int y, char c, uint16_t fg, uint16_t bg, int scale)
{
    if (c < 32 || c > 127) c = ' ';
    const uint8_t *bitmap = font8x8_basic[c - 32];

    for (int row = 0; row < 8; row++) {
        uint8_t b = bitmap[row];
        for (int col = 0; col < 8; col++) {
            uint16_t color = (b & (1 << (7 - col))) ? fg : bg;
            if (scale == 1) {
                display_fill_rect(x + col, y + row, x + col, y + row, color);
            } else {
                display_fill_rect(x + col * scale, y + row * scale,
                                  x + (col + 1) * scale - 1, y + (row + 1) * scale - 1, color);
            }
        }
    }
}

esp_err_t display_draw_string(int x, int y, const char *str, uint16_t fg_color, uint16_t bg_color, int scale)
{
    if (!str) return ESP_ERR_INVALID_ARG;
    int cur_x = x;
    while (*str) {
        if (*str == '\n') {
            cur_x = x;
            y += (8 * scale) + 2;
        } else {
            draw_char(cur_x, y, *str, fg_color, bg_color, scale);
            cur_x += (8 * scale);
        }
        str++;
    }
    return ESP_OK;
}

void display_draw_touch_marker(int x, int y, uint16_t color)
{
    /* 9x9 crosshair */
    display_fill_rect(x - 4, y, x + 4, y, color);
    display_fill_rect(x, y - 4, x, y + 4, color);
}

esp_err_t display_draw_diagnostic_screen(void)
{
    ESP_LOGI(TAG, "Rendering diagnostic screen (320x240)...");

    /* 1. Clear background to dark navy */
    display_clear(0x0825);

    /* 2. Top Banner Header (Green Bar) */
    display_fill_rect(0, 0, LCD_H_RES - 1, 32, 0x03E0); /* Dark Green */
    display_draw_string(16, 8, "COTTON DISEASE IDENTIFIER", COLOR_WHITE, 0x03E0, 2);

    /* 3. Subtitle / Test Status */
    display_draw_string(12, 40, "ESP32-S3 DISPLAY TEST", COLOR_YELLOW, 0x0825, 2);

    /* 4. Specifications card */
    display_fill_rect(10, 64, LCD_H_RES - 11, 140, 0x18C3); /* Dark Slate Grey Box */
    display_draw_string(20, 72, "Resolution : 320 x 240 (Landscape)", COLOR_WHITE, 0x18C3, 1);
    display_draw_string(20, 86, "Controller : ST7789 SPI (DMA 20MHz)", COLOR_WHITE, 0x18C3, 1);
    display_draw_string(20, 100, "Touch IC   : HR2046 / XPT2046", COLOR_WHITE, 0x18C3, 1);
    display_draw_string(20, 114, "Status     : DISPLAY INITIALIZED", COLOR_GREENYELLOW, 0x18C3, 1);
    display_draw_string(20, 128, "Framework  : ESP-IDF v5.5.6 Native", COLOR_CYAN, 0x18C3, 1);

    /* 5. 8-Segment RGB Color Bars at Bottom */
    const uint16_t test_colors[8] = {
        COLOR_WHITE,
        COLOR_YELLOW,
        COLOR_CYAN,
        COLOR_GREEN,
        COLOR_MAGENTA,
        COLOR_RED,
        COLOR_BLUE,
        COLOR_BLACK
    };

    int bar_width = LCD_H_RES / 8; /* 40 pixels each */
    int bar_y_start = 150;
    int bar_y_end = 215;

    for (int i = 0; i < 8; i++) {
        int x1 = i * bar_width;
        int x2 = (i == 7) ? (LCD_H_RES - 1) : (x1 + bar_width - 1);
        display_fill_rect(x1, bar_y_start, x2, bar_y_end, test_colors[i]);
    }

    /* 6. Footer prompt */
    display_draw_string(20, 224, "Touch screen to test HR2046 coordinates...", COLOR_LIGHTGREY, 0x0825, 1);

    return ESP_OK;
}

esp_err_t display_run_color_bar_test(void)
{
    ESP_LOGI(TAG, "Starting full-screen color test sequence...");

    /* Step 1: Red */
    ESP_LOGI(TAG, "Display Test: Full RED");
    display_clear(COLOR_RED);
    vTaskDelay(pdMS_TO_TICKS(500));

    /* Step 2: Green */
    ESP_LOGI(TAG, "Display Test: Full GREEN");
    display_clear(COLOR_GREEN);
    vTaskDelay(pdMS_TO_TICKS(500));

    /* Step 3: Blue */
    ESP_LOGI(TAG, "Display Test: Full BLUE");
    display_clear(COLOR_BLUE);
    vTaskDelay(pdMS_TO_TICKS(500));

    /* Step 4: White */
    ESP_LOGI(TAG, "Display Test: Full WHITE");
    display_clear(COLOR_WHITE);
    vTaskDelay(pdMS_TO_TICKS(500));

    /* Step 5: Black */
    ESP_LOGI(TAG, "Display Test: Full BLACK");
    display_clear(COLOR_BLACK);
    vTaskDelay(pdMS_TO_TICKS(500));

    /* Step 6: Render Static Diagnostic Screen */
    ESP_LOGI(TAG, "Display Test: Rendering Final Diagnostic Screen");
    return display_draw_diagnostic_screen();
}

/* Helper to sort uint16_t array for median filtering */
static void sort_samples(uint16_t *arr, int n)
{
    for (int i = 0; i < n - 1; i++) {
        for (int j = i + 1; j < n; j++) {
            if (arr[i] > arr[j]) {
                uint16_t tmp = arr[i];
                arr[i] = arr[j];
                arr[j] = tmp;
            }
        }
    }
}

static void draw_cal_target(int tx, int ty, uint16_t color)
{
    /* 25x25 Target Box Outline */
    display_fill_rect(tx - 12, ty - 12, tx + 12, ty - 11, COLOR_WHITE);
    display_fill_rect(tx - 12, ty + 11, tx + 12, ty + 12, COLOR_WHITE);
    display_fill_rect(tx - 12, ty - 12, tx - 11, ty + 12, COLOR_WHITE);
    display_fill_rect(tx + 11, ty - 12, tx + 12, ty + 12, COLOR_WHITE);

    /* Crosshair */
    display_fill_rect(tx - 10, ty - 1, tx + 10, ty + 1, color);
    display_fill_rect(tx - 1, ty - 10, tx + 1, ty + 10, color);

    /* Center Dot */
    display_fill_rect(tx - 2, ty - 2, tx + 2, ty + 2, COLOR_YELLOW);
}

typedef struct {
    const char *full_name;
    const char *short_name;
    int target_x;
    int target_y;
    uint16_t samples_x[7];
    uint16_t samples_y[7];
    uint16_t median_x;
    uint16_t median_y;
} calibration_point_t;

esp_err_t display_run_5point_calibration(void)
{
    ESP_LOGI(TAG, "==================================================");
    ESP_LOGI(TAG, "STARTING HR2046 5-POINT TOUCHSCREEN CALIBRATION");
    ESP_LOGI(TAG, "Screen resolution: 320 x 240 (Landscape)");
    ESP_LOGI(TAG, "==================================================");

    calibration_point_t targets[5] = {
        {"1. TOP-LEFT",     "Top-Left",     25,  25, {0}, {0}, 0, 0},
        {"2. TOP-RIGHT",    "Top-Right",   295,  25, {0}, {0}, 0, 0},
        {"3. BOTTOM-LEFT",  "Bottom-Left",  25, 215, {0}, {0}, 0, 0},
        {"4. BOTTOM-RIGHT", "Bottom-Right",295, 215, {0}, {0}, 0, 0},
        {"5. CENTER",       "Center",      160, 120, {0}, {0}, 0, 0},
    };

    for (int i = 0; i < 5; i++) {
        int tx = targets[i].target_x;
        int ty = targets[i].target_y;

        /* 1. Clear Screen for Target */
        display_clear(0x0000); /* Black */

        /* Header */
        display_fill_rect(0, 0, LCD_H_RES - 1, 28, 0x001F); /* Blue */
        char title_buf[48];
        snprintf(title_buf, sizeof(title_buf), "CALIBRATION [%d/5]: %s", i + 1, targets[i].short_name);
        display_draw_string(10, 8, title_buf, COLOR_WHITE, 0x001F, 1);

        /* Instructions */
        char prompt_buf[64];
        snprintf(prompt_buf, sizeof(prompt_buf), "Target (%d, %d)", tx, ty);
        display_draw_string(20, 36, prompt_buf, COLOR_YELLOW, 0x0000, 1);
        display_draw_string(20, 52, "Press & HOLD stylus on target...", COLOR_WHITE, 0x0000, 1);

        /* Draw Target Crosshair */
        draw_cal_target(tx, ty, COLOR_RED);

        ESP_LOGI(TAG, "--------------------------------------------------");
        ESP_LOGI(TAG, "[CALIBRATION] Step %d/5: %s -> Target Screen pos: (%3d, %3d)",
                 i + 1, targets[i].full_name, tx, ty);
        ESP_LOGI(TAG, "[CALIBRATION] Waiting for stylus touch on target...");

        /* 2. Wait for Touch Press (Active LOW on GPIO3) */
        uint32_t wait_ticks = 0;
        while (gpio_get_level(PIN_NUM_TOUCH_IRQ) != 0) {
            if ((wait_ticks % 50) == 0) {
                ESP_LOGI(TAG, "[CALIBRATION] ...waiting at (%3d, %3d) | GPIO3 T_IRQ = %d",
                         tx, ty, gpio_get_level(PIN_NUM_TOUCH_IRQ));
            }
            wait_ticks++;
            vTaskDelay(pdMS_TO_TICKS(20));
        }

        /* 3. Debounce */
        vTaskDelay(pdMS_TO_TICKS(50));

        /* 4. Capture 7 Raw Samples while held */
        ESP_LOGI(TAG, "[CALIBRATION] Pen down detected! Capturing 7 raw ADC samples...");
        uint16_t sx[7];
        uint16_t sy[7];
        for (int s = 0; s < 7; s++) {
            sx[s] = touch_read_raw_channel(CMD_READ_X);
            sy[s] = touch_read_raw_channel(CMD_READ_Y);
            targets[i].samples_x[s] = sx[s];
            targets[i].samples_y[s] = sy[s];
            vTaskDelay(pdMS_TO_TICKS(15));
        }

        /* Compute Median */
        sort_samples(sx, 7);
        sort_samples(sy, 7);
        targets[i].median_x = sx[3];
        targets[i].median_y = sy[3];

        /* Print All Samples and Median */
        for (int s = 0; s < 7; s++) {
            ESP_LOGI(TAG, "[CALIBRATION]   Sample %d: Raw X = %4u, Raw Y = %4u",
                     s + 1, targets[i].samples_x[s], targets[i].samples_y[s]);
        }
        ESP_LOGI(TAG, "[CALIBRATION]   >>> MEDIAN: Raw X = %4u, Raw Y = %4u <<<",
                 targets[i].median_x, targets[i].median_y);

        /* 5. Update Screen with Capture Confirmation (Green) */
        draw_cal_target(tx, ty, COLOR_GREEN);
        char conf_buf[64];
        snprintf(conf_buf, sizeof(conf_buf), "Captured! Raw:(%u, %u)", targets[i].median_x, targets[i].median_y);
        display_draw_string(20, 72, conf_buf, COLOR_GREEN, 0x0000, 1);
        display_draw_string(20, 88, "RELEASE STYLUS NOW...", COLOR_CYAN, 0x0000, 1);

        /* 6. Wait for Pen Release (T_IRQ goes HIGH) */
        while (gpio_get_level(PIN_NUM_TOUCH_IRQ) == 0) {
            vTaskDelay(pdMS_TO_TICKS(20));
        }
        ESP_LOGI(TAG, "[CALIBRATION] Pen released. Step %d complete.", i + 1);

        /* Inter-target settle pause */
        vTaskDelay(pdMS_TO_TICKS(500));
    }

    /* 7. Comprehensive Calibration Log & Analysis */
    ESP_LOGI(TAG, "================================================================================");
    ESP_LOGI(TAG, "                 HR2046 5-POINT TOUCHSCREEN CALIBRATION AUDIT                   ");
    ESP_LOGI(TAG, "================================================================================");
    ESP_LOGI(TAG, "Target Point           Screen (X, Y)    Median Raw X    Median Raw Y");
    ESP_LOGI(TAG, "--------------------------------------------------------------------------------");
    for (int i = 0; i < 5; i++) {
        ESP_LOGI(TAG, "%-22s  (%3d, %3d)         %4u            %4u",
                 targets[i].full_name, targets[i].target_x, targets[i].target_y,
                 targets[i].median_x, targets[i].median_y);
    }
    ESP_LOGI(TAG, "--------------------------------------------------------------------------------");

    /* Raw Delays & Axis Mapping Analysis */
    int d_raw_x_horiz = (int)targets[1].median_x - (int)targets[0].median_x; // TR.x - TL.x
    int d_raw_y_horiz = (int)targets[1].median_y - (int)targets[0].median_y; // TR.y - TL.y
    int d_raw_x_vert  = (int)targets[2].median_x - (int)targets[0].median_x; // BL.x - TL.x
    int d_raw_y_vert  = (int)targets[2].median_y - (int)targets[0].median_y; // BL.y - TL.y

    ESP_LOGI(TAG, "AXIS & ORIENTATION ANALYSIS:");
    ESP_LOGI(TAG, "  Horizontal vector (TL -> TR | Screen dX=+270, dY=0):");
    ESP_LOGI(TAG, "    Raw Delta X = %+d", d_raw_x_horiz);
    ESP_LOGI(TAG, "    Raw Delta Y = %+d", d_raw_y_horiz);
    ESP_LOGI(TAG, "  Vertical vector   (TL -> BL | Screen dX=0, dY=+190):");
    ESP_LOGI(TAG, "    Raw Delta X = %+d", d_raw_x_vert);
    ESP_LOGI(TAG, "    Raw Delta Y = %+d", d_raw_y_vert);

    bool swap_xy = (abs(d_raw_y_horiz) > abs(d_raw_x_horiz));
    bool invert_x = false;
    bool invert_y = false;

    if (swap_xy) {
        invert_x = (d_raw_y_horiz < 0);
        invert_y = (d_raw_x_vert < 0);
    } else {
        invert_x = (d_raw_x_horiz < 0);
        invert_y = (d_raw_y_vert < 0);
    }

    ESP_LOGI(TAG, "  DETERMINED PARAMETERS:");
    ESP_LOGI(TAG, "    swap_xy  : %s", swap_xy ? "TRUE (Screen X mapped to Raw Y)" : "FALSE");
    ESP_LOGI(TAG, "    invert_x : %s", invert_x ? "TRUE" : "FALSE");
    ESP_LOGI(TAG, "    invert_y : %s", invert_y ? "TRUE" : "FALSE");

    /* Extrapolate to edge 0..319 and 0..239 */
    float raw_x_span_horiz = abs(d_raw_y_horiz);
    float raw_y_span_vert  = abs(d_raw_x_vert);
    if (!swap_xy) {
        raw_x_span_horiz = abs(d_raw_x_horiz);
        raw_y_span_vert  = abs(d_raw_y_vert);
    }

    float full_x_raw_span = (raw_x_span_horiz > 0) ? (raw_x_span_horiz * 319.0f / 270.0f) : 0;
    float full_y_raw_span = (raw_y_span_vert > 0) ? (raw_y_span_vert * 239.0f / 190.0f) : 0;

    ESP_LOGI(TAG, "  EXTRAPOLATED SPANS (Screen 0..319 x 0..239):");
    ESP_LOGI(TAG, "    Target X span (270px) = %.0f raw counts -> Full 320px span = %.0f raw counts",
             raw_x_span_horiz, full_x_raw_span);
    ESP_LOGI(TAG, "    Target Y span (190px) = %.0f raw counts -> Full 240px span = %.0f raw counts",
             raw_y_span_vert, full_y_raw_span);

    ESP_LOGI(TAG, "  CENTER VALIDATION (Target 5):");
    ESP_LOGI(TAG, "    Nominal Screen Center = (160, 120)");
    ESP_LOGI(TAG, "    Measured Center Raw   = (%4u, %4u)", targets[4].median_x, targets[4].median_y);
    ESP_LOGI(TAG, "================================================================================");

    /* 8. Render Calibration Summary Table on Display */
    display_clear(0x0825); /* Dark Navy */
    display_fill_rect(0, 0, LCD_H_RES - 1, 26, 0x03E0); /* Dark Green */
    display_draw_string(10, 8, "TOUCH CALIBRATION COMPLETE", COLOR_WHITE, 0x03E0, 1);

    display_draw_string(10, 32, "Target        Screen    Raw X  Raw Y", COLOR_YELLOW, 0x0825, 1);
    display_fill_rect(10, 44, LCD_H_RES - 10, 45, COLOR_WHITE);

    char row_buf[64];
    for (int i = 0; i < 5; i++) {
        snprintf(row_buf, sizeof(row_buf), "%-12s (%3d,%3d)   %4u   %4u",
                 targets[i].short_name, targets[i].target_x, targets[i].target_y,
                 targets[i].median_x, targets[i].median_y);
        display_draw_string(10, 50 + i * 16, row_buf, COLOR_WHITE, 0x0825, 1);
    }

    display_fill_rect(10, 134, LCD_H_RES - 10, 135, COLOR_DARKGREY);
    char param_buf[64];
    snprintf(param_buf, sizeof(param_buf), "swap_xy:%s inv_x:%s inv_y:%s",
             swap_xy ? "YES" : "NO", invert_x ? "YES" : "NO", invert_y ? "YES" : "NO");
    display_draw_string(10, 142, param_buf, COLOR_GREENYELLOW, 0x0825, 1);

    display_draw_string(10, 162, "Raw data captured and printed to log.", COLOR_CYAN, 0x0825, 1);
    display_draw_string(10, 178, "Touch screen anywhere to test live...", COLOR_YELLOW, 0x0825, 1);

    return ESP_OK;
}

esp_err_t display_run_target3_repeat_diagnostic(void)
{
    const int tx = 25;
    const int ty = 215;

    ESP_LOGI(TAG, "================================================================================");
    ESP_LOGI(TAG, "      HR2046 TARGET 3 (BOTTOM-LEFT: 25, 215) REPEAT MEASUREMENT AUDIT           ");
    ESP_LOGI(TAG, "Protocol: Wait 150ms debounce -> Discard first 3 -> 15 samples x 3 runs (45 total)");
    ESP_LOGI(TAG, "================================================================================");

    uint16_t all_x[3][15];
    uint16_t all_y[3][15];
    uint16_t med_x[3], med_y[3];
    uint16_t min_x[3], min_y[3];
    uint16_t max_x[3], max_y[3];
    uint16_t spread_x[3], spread_y[3];

    for (int run = 0; run < 3; run++) {
        /* Clear Screen */
        display_clear(0x0000); /* Black */

        /* Header */
        display_fill_rect(0, 0, LCD_H_RES - 1, 28, 0x001F); /* Blue */
        char title_buf[64];
        snprintf(title_buf, sizeof(title_buf), "TARGET 3 AUDIT - RUN [%d/3]", run + 1);
        display_draw_string(10, 8, title_buf, COLOR_WHITE, 0x001F, 1);

        /* Instructions */
        display_draw_string(20, 36, "Target: Bottom-Left (25, 215)", COLOR_YELLOW, 0x0000, 1);
        display_draw_string(20, 52, "Press stylus & KEEP STATIONARY...", COLOR_WHITE, 0x0000, 1);

        /* Draw Target Crosshair */
        draw_cal_target(tx, ty, COLOR_RED);

        ESP_LOGI(TAG, "--------------------------------------------------------------------------------");
        ESP_LOGI(TAG, "[TARGET 3 AUDIT] RUN %d/3: Waiting for stylus touch at (25, 215)...", run + 1);

        /* 1. Wait for Pen Down (GPIO3 == 0) */
        uint32_t wait_ticks = 0;
        while (gpio_get_level(PIN_NUM_TOUCH_IRQ) != 0) {
            if ((wait_ticks % 50) == 0) {
                ESP_LOGI(TAG, "[TARGET 3 AUDIT] RUN %d: Waiting for stylus contact...", run + 1);
            }
            wait_ticks++;
            vTaskDelay(pdMS_TO_TICKS(20));
        }

        /* 2. Debounce: Wait 150 ms, verifying IRQ remains asserted */
        ESP_LOGI(TAG, "[TARGET 3 AUDIT] Contact detected! Waiting 150ms debounce...");
        bool contact_lost = false;
        for (int d = 0; d < 15; d++) {
            vTaskDelay(pdMS_TO_TICKS(10));
            if (gpio_get_level(PIN_NUM_TOUCH_IRQ) != 0) {
                contact_lost = true;
                break;
            }
        }
        if (contact_lost) {
            ESP_LOGW(TAG, "[TARGET 3 AUDIT] Contact lost during 150ms debounce! Invalidation: retrying run %d...", run + 1);
            display_fill_rect(20, 72, LCD_H_RES - 20, 100, 0x0000);
            display_draw_string(20, 72, "CONTACT LOST! RETRYING RUN...", COLOR_RED, 0x0000, 1);
            vTaskDelay(pdMS_TO_TICKS(800));
            run--;
            continue;
        }

        /* 3. Discard first 3 ADC readings to bypass settling */
        ESP_LOGI(TAG, "[TARGET 3 AUDIT] Discarding first 3 ADC conversion readings...");
        for (int d = 0; d < 3; d++) {
            if (gpio_get_level(PIN_NUM_TOUCH_IRQ) != 0) {
                contact_lost = true;
                break;
            }
            touch_read_raw_channel(CMD_READ_X);
            touch_read_raw_channel(CMD_READ_Y);
            vTaskDelay(pdMS_TO_TICKS(5));
        }
        if (contact_lost) {
            ESP_LOGW(TAG, "[TARGET 3 AUDIT] Contact lost during discard phase! Invalidation: retrying run %d...", run + 1);
            display_fill_rect(20, 72, LCD_H_RES - 20, 100, 0x0000);
            display_draw_string(20, 72, "CONTACT LOST! RETRYING RUN...", COLOR_RED, 0x0000, 1);
            vTaskDelay(pdMS_TO_TICKS(800));
            run--;
            continue;
        }

        /* 4. Collect 15 consecutive Raw X/Y samples with IRQ stability verification */
        ESP_LOGI(TAG, "[TARGET 3 AUDIT] Collecting 15 consecutive samples (10ms interval)...");
        for (int s = 0; s < 15; s++) {
            if (gpio_get_level(PIN_NUM_TOUCH_IRQ) != 0) {
                contact_lost = true;
                ESP_LOGW(TAG, "[TARGET 3 AUDIT] Contact lost at sample %d/15! Invalidation: retrying run %d...", s + 1, run + 1);
                break;
            }
            all_x[run][s] = touch_read_raw_channel(CMD_READ_X);
            all_y[run][s] = touch_read_raw_channel(CMD_READ_Y);
            vTaskDelay(pdMS_TO_TICKS(10));
        }
        if (contact_lost) {
            display_fill_rect(20, 72, LCD_H_RES - 20, 100, 0x0000);
            display_draw_string(20, 72, "CONTACT LOST! RETRYING RUN...", COLOR_RED, 0x0000, 1);
            while (gpio_get_level(PIN_NUM_TOUCH_IRQ) == 0) {
                vTaskDelay(pdMS_TO_TICKS(20));
            }
            vTaskDelay(pdMS_TO_TICKS(800));
            run--;
            continue;
        }

        /* 5. Calculate Statistics for this run */
        uint16_t sorted_x[15];
        uint16_t sorted_y[15];
        memcpy(sorted_x, all_x[run], sizeof(sorted_x));
        memcpy(sorted_y, all_y[run], sizeof(sorted_y));
        sort_samples(sorted_x, 15);
        sort_samples(sorted_y, 15);

        med_x[run] = sorted_x[7]; /* Median of 15 elements (index 7) */
        med_y[run] = sorted_y[7];
        min_x[run] = sorted_x[0];
        min_y[run] = sorted_y[0];
        max_x[run] = sorted_x[14];
        max_y[run] = sorted_y[14];
        spread_x[run] = max_x[run] - min_x[run];
        spread_y[run] = max_y[run] - min_y[run];

        /* Print All 15 Samples for this Run */
        ESP_LOGI(TAG, "[TARGET 3 AUDIT] RUN %d/3 - 15 Acquired Samples:", run + 1);
        for (int s = 0; s < 15; s++) {
            ESP_LOGI(TAG, "  Run %d Sample %2d: Raw X = %4u, Raw Y = %4u",
                     run + 1, s + 1, all_x[run][s], all_y[run][s]);
        }
        ESP_LOGI(TAG, "[TARGET 3 AUDIT] RUN %d STATS:", run + 1);
        ESP_LOGI(TAG, "  Raw X -> Median=%4u, Min=%4u, Max=%4u, Spread=%3u counts",
                 med_x[run], min_x[run], max_x[run], spread_x[run]);
        ESP_LOGI(TAG, "  Raw Y -> Median=%4u, Min=%4u, Max=%4u, Spread=%3u counts",
                 med_y[run], min_y[run], max_y[run], spread_y[run]);

        /* Visual Feedback */
        draw_cal_target(tx, ty, COLOR_GREEN);
        char conf_buf[64];
        snprintf(conf_buf, sizeof(conf_buf), "RUN %d CAPTURED! Med:(%u, %u)", run + 1, med_x[run], med_y[run]);
        display_draw_string(20, 72, conf_buf, COLOR_GREEN, 0x0000, 1);
        display_draw_string(20, 88, "PLEASE RELEASE STYLUS NOW...", COLOR_CYAN, 0x0000, 1);

        /* Wait for Pen Release */
        while (gpio_get_level(PIN_NUM_TOUCH_IRQ) == 0) {
            vTaskDelay(pdMS_TO_TICKS(20));
        }
        ESP_LOGI(TAG, "[TARGET 3 AUDIT] Pen released. Run %d complete.", run + 1);

        /* Inter-run pause */
        vTaskDelay(pdMS_TO_TICKS(600));
    }

    /* 6. Comprehensive 45-Sample Audit Summary */
    ESP_LOGI(TAG, "================================================================================");
    ESP_LOGI(TAG, "               TARGET 3 REPEAT MEASUREMENT COMPLETE AUDIT REPORT                ");
    ESP_LOGI(TAG, "================================================================================");
    ESP_LOGI(TAG, "Run  | Raw X Median | Raw X Min-Max (Spread) | Raw Y Median | Raw Y Min-Max (Spread)");
    ESP_LOGI(TAG, "--------------------------------------------------------------------------------");
    for (int r = 0; r < 3; r++) {
        ESP_LOGI(TAG, " %d   |     %4u     |  %4u - %4u (%3u)     |     %4u     |  %4u - %4u (%3u)",
                 r + 1, med_x[r], min_x[r], max_x[r], spread_x[r],
                 med_y[r], min_y[r], max_y[r], spread_y[r]);
    }
    ESP_LOGI(TAG, "--------------------------------------------------------------------------------");

    /* Stability Comparison Across Runs */
    uint16_t min_med_x = med_x[0], max_med_x = med_x[0];
    uint16_t min_med_y = med_y[0], max_med_y = med_y[0];
    for (int r = 1; r < 3; r++) {
        if (med_x[r] < min_med_x) min_med_x = med_x[r];
        if (med_x[r] > max_med_x) max_med_x = med_x[r];
        if (med_y[r] < min_med_y) min_med_y = med_y[r];
        if (med_y[r] > max_med_y) max_med_y = med_y[r];
    }
    uint16_t drift_x = max_med_x - min_med_x;
    uint16_t drift_y = max_med_y - min_med_y;

    ESP_LOGI(TAG, "STABILITY COMPARISON ACROSS 3 RUNS:");
    ESP_LOGI(TAG, "  Raw X Median Drift: %u counts (%.2f pixels)", drift_x, (float)drift_x / 15.0868f);
    ESP_LOGI(TAG, "  Raw Y Median Drift: %u counts (%.2f pixels)", drift_y, (float)drift_y / 11.5167f);
    ESP_LOGI(TAG, "  Mean of 3 Medians : Raw X = %.1f, Raw Y = %.1f",
             (med_x[0] + med_x[1] + med_x[2]) / 3.0f,
             (med_y[0] + med_y[1] + med_y[2]) / 3.0f);
    ESP_LOGI(TAG, "================================================================================");

    /* Render Final Result on Display */
    display_clear(0x0825); /* Navy */
    display_fill_rect(0, 0, LCD_H_RES - 1, 26, 0x03E0);
    display_draw_string(10, 8, "TARGET 3 REPEAT AUDIT COMPLETE", COLOR_WHITE, 0x03E0, 1);

    char line_buf[64];
    display_draw_string(10, 36, "Run  X_Med  X_Sprd  Y_Med  Y_Sprd", COLOR_YELLOW, 0x0825, 1);
    display_fill_rect(10, 48, LCD_H_RES - 10, 49, COLOR_WHITE);
    for (int r = 0; r < 3; r++) {
        snprintf(line_buf, sizeof(line_buf), " %d    %4u    %3u    %4u    %3u",
                 r + 1, med_x[r], spread_x[r], med_y[r], spread_y[r]);
        display_draw_string(10, 54 + r * 16, line_buf, COLOR_WHITE, 0x0825, 1);
    }
    snprintf(line_buf, sizeof(line_buf), "X Drift: %u cts  |  Y Drift: %u cts", drift_x, drift_y);
    display_draw_string(10, 110, line_buf, COLOR_GREENYELLOW, 0x0825, 1);
    display_draw_string(10, 130, "All 45 samples printed to serial.", COLOR_CYAN, 0x0825, 1);

    return ESP_OK;
}

typedef struct {
    const char *name;
    int exp_x;
    int exp_y;
    int meas_x;
    int meas_y;
    uint16_t raw_x;
    uint16_t raw_y;
    int err_x;
    int err_y;
    float dist_err;
} grid_point_t;

static void draw_grid_target(int gx, int gy, uint16_t box_color, uint16_t cross_color)
{
    /* 17x17 Bounding Box Outline */
    display_fill_rect(gx - 8, gy - 8, gx + 8, gy - 7, box_color);
    display_fill_rect(gx - 8, gy + 7, gx + 8, gy + 8, box_color);
    display_fill_rect(gx - 8, gy - 8, gx - 7, gy + 8, box_color);
    display_fill_rect(gx + 7, gy - 8, gx + 8, gy + 8, box_color);

    /* Crosshair */
    display_fill_rect(gx - 6, gy, gx + 6, gy, cross_color);
    display_fill_rect(gx, gy - 6, gx, gy + 6, cross_color);
}

esp_err_t display_run_3x3_grid_verification(void)
{
    ESP_LOGI(TAG, "================================================================================");
    ESP_LOGI(TAG, "                 STARTING 3x3 TOUCH GRID VERIFICATION SCREEN                    ");
    ESP_LOGI(TAG, "Resolution: 320x240 | Non-Overlapping Layout | Testing 9 Inset Grid Targets      ");
    ESP_LOGI(TAG, "Coordinates: X in {40, 160, 280}, Y in {50, 120, 190}                           ");
    ESP_LOGI(TAG, "================================================================================");

    grid_point_t grid[9] = {
        {"1. Top-Left",       40,  50, 0, 0, 0, 0, 0, 0, 0.0f},
        {"2. Top-Center",    160,  50, 0, 0, 0, 0, 0, 0, 0.0f},
        {"3. Top-Right",     280,  50, 0, 0, 0, 0, 0, 0, 0.0f},
        {"4. Mid-Left",       40, 120, 0, 0, 0, 0, 0, 0, 0.0f},
        {"5. Center",        160, 120, 0, 0, 0, 0, 0, 0, 0.0f},
        {"6. Mid-Right",     280, 120, 0, 0, 0, 0, 0, 0, 0.0f},
        {"7. Bottom-Left",    40, 190, 0, 0, 0, 0, 0, 0, 0.0f},
        {"8. Bottom-Center", 160, 190, 0, 0, 0, 0, 0, 0, 0.0f},
        {"9. Bottom-Right",  280, 190, 0, 0, 0, 0, 0, 0, 0.0f},
    };

    /* 1. Clear Screen & Draw Dedicated Outer Layout */
    display_clear(0x0825); /* Dark Navy */

    /* Dedicated Header Region (Y: 0..22) - outside target area */
    display_fill_rect(0, 0, LCD_H_RES - 1, 22, 0x03E0); /* Green Header */
    display_draw_string(8, 7, "3x3 TOUCH GRID VERIFICATION", COLOR_WHITE, 0x03E0, 1);

    /* Dedicated Footer Region (Y: 214..239) - outside target area */
    display_fill_rect(0, 214, LCD_H_RES - 1, 239, 0x001F); /* Blue Footer */
    display_draw_string(8, 218, "Initializing 9-point grid...", COLOR_WHITE, 0x001F, 1);

    /* Draw all 9 initial targets simultaneously (White box, Red crosshair) */
    for (int i = 0; i < 9; i++) {
        draw_grid_target(grid[i].exp_x, grid[i].exp_y, COLOR_WHITE, COLOR_RED);
    }

    char hdr_buf[64];
    char result_buf[64];

    /* 2. Sequentially Verify Each of the 9 Targets */
    for (int t = 0; t < 9; t++) {
        int gx = grid[t].exp_x;
        int gy = grid[t].exp_y;

        /* Highlight Current Target in Yellow */
        draw_grid_target(gx, gy, COLOR_YELLOW, COLOR_YELLOW);

        /* Update Header Banner (Y: 0..22) */
        display_fill_rect(0, 0, LCD_H_RES - 1, 22, 0x03E0);
        snprintf(hdr_buf, sizeof(hdr_buf), "3x3 TEST [%d/9]: %s", t + 1, grid[t].name);
        display_draw_string(8, 7, hdr_buf, COLOR_WHITE, 0x03E0, 1);

        /* Update Footer Region (Y: 214..239) */
        display_fill_rect(0, 214, LCD_H_RES - 1, 239, 0x001F);
        snprintf(result_buf, sizeof(result_buf), "Exp:(%3d,%3d) | Touch highlighted target", gx, gy);
        display_draw_string(8, 218, result_buf, COLOR_YELLOW, 0x001F, 1);
        display_draw_string(8, 229, "Keep stylus stationary on target...", COLOR_LIGHTGREY, 0x001F, 1);

        ESP_LOGI(TAG, "--------------------------------------------------------------------------------");
        ESP_LOGI(TAG, "[3x3 GRID] Target %d/9 [%s]: Waiting for touch at Expected=(%3d, %3d)...",
                 t + 1, grid[t].name, gx, gy);

        /* Wait for touch contact */
        while (gpio_get_level(PIN_NUM_TOUCH_IRQ) != 0) {
            vTaskDelay(pdMS_TO_TICKS(20));
        }

        /* 100ms debounce */
        vTaskDelay(pdMS_TO_TICKS(100));

        /* Read transformed screen point using calibrated driver */
        touch_point_t tp;
        esp_err_t ret = touch_read_point(&tp);
        if (ret != ESP_OK || !tp.is_pressed) {
            vTaskDelay(pdMS_TO_TICKS(50));
            touch_read_point(&tp);
        }

        grid[t].meas_x = tp.x;
        grid[t].meas_y = tp.y;
        grid[t].raw_x = tp.raw_x;
        grid[t].raw_y = tp.raw_y;
        grid[t].err_x = (int)tp.x - gx;
        grid[t].err_y = (int)tp.y - gy;
        grid[t].dist_err = sqrtf((float)(grid[t].err_x * grid[t].err_x + grid[t].err_y * grid[t].err_y));

        /* Mark Target as Completed in Green */
        draw_grid_target(gx, gy, COLOR_DARKGREEN, COLOR_GREEN);

        /* Draw Cyan Marker at Measured Coordinate */
        display_draw_touch_marker(tp.x, tp.y, COLOR_CYAN);

        /* Update Footer Region with Measurement and Error */
        display_fill_rect(0, 214, LCD_H_RES - 1, 239, 0x001F);
        snprintf(result_buf, sizeof(result_buf), "Exp:(%d,%d) Meas:(%d,%d) Err:dX=%+d dY=%+d",
                 gx, gy, tp.x, tp.y, grid[t].err_x, grid[t].err_y);
        display_draw_string(8, 218, result_buf, COLOR_GREENYELLOW, 0x001F, 1);
        display_draw_string(8, 229, "RELEASE STYLUS TO ADVANCE...", COLOR_WHITE, 0x001F, 1);

        ESP_LOGI(TAG, "[3x3 GRID] Target %d/9 [%s]: Expected=(%3d, %3d) | Measured=(%3d, %3d) | Raw=(%4u, %4u) | Error: dX=%+d px, dY=%+d px (Distance: %.2f px)",
                 t + 1, grid[t].name, gx, gy, tp.x, tp.y, tp.raw_x, tp.raw_y,
                 grid[t].err_x, grid[t].err_y, grid[t].dist_err);

        /* Wait for Pen Release before accepting next touch */
        while (gpio_get_level(PIN_NUM_TOUCH_IRQ) == 0) {
            vTaskDelay(pdMS_TO_TICKS(20));
        }
        vTaskDelay(pdMS_TO_TICKS(300));
    }

    /* 3. Comprehensive 9-Point Verification Summary */
    float sum_err_x = 0.0f, sum_err_y = 0.0f, sum_dist = 0.0f;
    float max_dist = 0.0f;
    int max_err_x = 0, max_err_y = 0;

    for (int i = 0; i < 9; i++) {
        float abs_x = fabsf((float)grid[i].err_x);
        float abs_y = fabsf((float)grid[i].err_y);
        sum_err_x += abs_x;
        sum_err_y += abs_y;
        sum_dist += grid[i].dist_err;
        if (abs_x > max_err_x) max_err_x = (int)abs_x;
        if (abs_y > max_err_y) max_err_y = (int)abs_y;
        if (grid[i].dist_err > max_dist) max_dist = grid[i].dist_err;
    }

    float mae_x = sum_err_x / 9.0f;
    float mae_y = sum_err_y / 9.0f;
    float mean_dist = sum_dist / 9.0f;

    ESP_LOGI(TAG, "================================================================================");
    ESP_LOGI(TAG, "                 3x3 TOUCH GRID VERIFICATION AUDIT REPORT                       ");
    ESP_LOGI(TAG, "================================================================================");
    ESP_LOGI(TAG, "Target Point        Expected    Measured     Raw (X, Y)     Error (dX, dY)   Dist Error");
    ESP_LOGI(TAG, "--------------------------------------------------------------------------------");
    for (int i = 0; i < 9; i++) {
        ESP_LOGI(TAG, "%-18s (%3d, %3d)   (%3d, %3d)   (%4u, %4u)     (%+3d, %+3d) px    %5.2f px",
                 grid[i].name, grid[i].exp_x, grid[i].exp_y,
                 grid[i].meas_x, grid[i].meas_y, grid[i].raw_x, grid[i].raw_y,
                 grid[i].err_x, grid[i].err_y, grid[i].dist_err);
    }
    ESP_LOGI(TAG, "--------------------------------------------------------------------------------");
    ESP_LOGI(TAG, "ACCURACY METRICS OVER 9 TARGETS:");
    ESP_LOGI(TAG, "  Mean Absolute Error (MAE) X : %.2f pixels (Max X Error: %d px)", mae_x, max_err_x);
    ESP_LOGI(TAG, "  Mean Absolute Error (MAE) Y : %.2f pixels (Max Y Error: %d px)", mae_y, max_err_y);
    ESP_LOGI(TAG, "  Mean Euclidean Distance Err : %.2f pixels (Max Dist Err: %.2f px)", mean_dist, max_dist);
    ESP_LOGI(TAG, "================================================================================");

    /* Render Final Verification Summary in Header & Footer */
    display_fill_rect(0, 0, LCD_H_RES - 1, 22, 0x03E0);
    display_draw_string(8, 7, "3x3 GRID TEST COMPLETE", COLOR_WHITE, 0x03E0, 1);

    display_fill_rect(0, 214, LCD_H_RES - 1, 239, 0x001F);
    char summary_buf[64];
    snprintf(summary_buf, sizeof(summary_buf), "MAE: X=%.1fpx, Y=%.1fpx | Max=%.1fpx",
             mae_x, mae_y, max_dist);
    display_draw_string(8, 218, summary_buf, COLOR_GREENYELLOW, 0x001F, 1);
    display_draw_string(8, 229, "Test complete! Touch anywhere to draw...", COLOR_WHITE, 0x001F, 1);

    return ESP_OK;
}
