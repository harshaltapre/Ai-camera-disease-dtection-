#include "display_driver.h"
#include <string.h>
#include <stdlib.h>
#include "esp_log.h"
#include "esp_heap_caps.h"
#include "driver/spi_master.h"
#include "driver/ledc.h"
#include "esp_lcd_panel_io.h"
#include "esp_lcd_panel_vendor.h"
#include "esp_lcd_panel_ops.h"
#include "esp_lcd_panel_st7789.h"
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"

static const char *TAG = "display_driver";

static bool s_spi_initialized = false;
static esp_lcd_panel_io_handle_t s_io_handle = NULL;
static esp_lcd_panel_handle_t s_panel_handle = NULL;
static bool s_backlight_enabled = false;
static uint8_t s_backlight_brightness = 100;
static SemaphoreHandle_t s_dma_done_sem = NULL;

/* Line buffer for fast filling operations (allocated in DMA-capable memory) */
#define FILL_BUFFER_LINES 16
static uint16_t *s_line_buffer = NULL;
static size_t s_line_buffer_size = 0;

/* Offscreen 320x240 RGB565 backbuffer in PSRAM for tear-free dirty-rect flush */
static uint16_t *s_fb = NULL;
static int s_fb_depth = 0;
static int s_dirty_x0 = LCD_H_RES;
static int s_dirty_y0 = LCD_V_RES;
static int s_dirty_x1 = -1;
static int s_dirty_y1 = -1;

static inline void mark_dirty_rect(int x0, int y0, int x1, int y1)
{
    if (x0 < s_dirty_x0) s_dirty_x0 = x0;
    if (y0 < s_dirty_y0) s_dirty_y0 = y0;
    if (x1 > s_dirty_x1) s_dirty_x1 = x1;
    if (y1 > s_dirty_y1) s_dirty_y1 = y1;
}

static bool IRAM_ATTR on_color_trans_done(esp_lcd_panel_io_handle_t panel_io,
                                          esp_lcd_panel_io_event_data_t *edata,
                                          void *user_ctx)
{
    BaseType_t high_task_wakeup = pdFALSE;
    if (s_dma_done_sem) {
        xSemaphoreGiveFromISR(s_dma_done_sem, &high_task_wakeup);
    }
    return (high_task_wakeup == pdTRUE);
}

esp_err_t display_spi_bus_init(void)
{
    if (s_spi_initialized) {
        ESP_LOGW(TAG, "SPI bus already initialized");
        return ESP_OK;
    }

    ESP_LOGI(TAG, "Initializing shared SPI bus (%d): SCK=GPIO%d, MOSI=GPIO%d, MISO=GPIO%d",
             LCD_HOST, PIN_NUM_LCD_SCK, PIN_NUM_LCD_MOSI, PIN_NUM_LCD_MISO);

    spi_bus_config_t buscfg = {
        .sclk_io_num = PIN_NUM_LCD_SCK,
        .mosi_io_num = PIN_NUM_LCD_MOSI,
        .miso_io_num = PIN_NUM_LCD_MISO,
        .quadwp_io_num = -1,
        .quadhd_io_num = -1,
        .max_transfer_sz = LCD_H_RES * FILL_BUFFER_LINES * sizeof(uint16_t),
        .flags = SPICOMMON_BUSFLAG_MASTER,
    };

    esp_err_t ret = spi_bus_initialize(LCD_HOST, &buscfg, SPI_DMA_CH_AUTO);
    if (ret != ESP_OK) {
        ESP_LOGE(TAG, "Failed to initialize SPI bus: %s", esp_err_to_name(ret));
        return ret;
    }

    s_spi_initialized = true;
    ESP_LOGI(TAG, "Shared SPI bus initialized successfully");
    return ESP_OK;
}

esp_err_t display_panel_init(void)
{
    if (!s_spi_initialized) {
        esp_err_t ret = display_spi_bus_init();
        if (ret != ESP_OK) {
            return ret;
        }
    }

    ESP_LOGI(TAG, "Attaching ST7789 IO to SPI bus: CS=GPIO%d, DC=GPIO%d, Clock=%d Hz",
             PIN_NUM_LCD_CS, PIN_NUM_LCD_DC, LCD_PIXEL_CLOCK_HZ);

    if (!s_dma_done_sem) {
        s_dma_done_sem = xSemaphoreCreateBinary();
        if (!s_dma_done_sem) {
            return ESP_ERR_NO_MEM;
        }
    }

    esp_lcd_panel_io_spi_config_t io_config = {
        .dc_gpio_num = PIN_NUM_LCD_DC,
        .cs_gpio_num = PIN_NUM_LCD_CS,
        .pclk_hz = LCD_PIXEL_CLOCK_HZ,
        .lcd_cmd_bits = LCD_CMD_BITS,
        .lcd_param_bits = LCD_PARAM_BITS,
        .spi_mode = 0,
        .trans_queue_depth = 10,
        .on_color_trans_done = on_color_trans_done,
        .user_ctx = NULL,
        .flags = {
            .dc_low_on_data = 0,
            .octal_mode = 0,
            .sio_mode = 0,
            .lsb_first = 0,
            .cs_high_active = 0,
        },
    };

    esp_err_t ret = esp_lcd_new_panel_io_spi((esp_lcd_spi_bus_handle_t)LCD_HOST, &io_config, &s_io_handle);
    if (ret != ESP_OK) {
        ESP_LOGE(TAG, "Failed to create panel IO: %s", esp_err_to_name(ret));
        return ret;
    }

    ESP_LOGI(TAG, "Creating ST7789 panel handle: RST=GPIO%d, RGB_ENDIAN=BGR", PIN_NUM_LCD_RST);
    esp_lcd_panel_dev_config_t panel_config = {
        .reset_gpio_num = PIN_NUM_LCD_RST,
        .rgb_endian = LCD_RGB_ENDIAN_BGR,
        .bits_per_pixel = 16,
    };

    ret = esp_lcd_new_panel_st7789(s_io_handle, &panel_config, &s_panel_handle);
    if (ret != ESP_OK) {
        ESP_LOGE(TAG, "Failed to create ST7789 panel: %s", esp_err_to_name(ret));
        return ret;
    }

    ESP_LOGI(TAG, "Resetting ST7789 panel...");
    ret = esp_lcd_panel_reset(s_panel_handle);
    if (ret != ESP_OK) {
        ESP_LOGE(TAG, "Failed to reset panel: %s", esp_err_to_name(ret));
        return ret;
    }

    ESP_LOGI(TAG, "Initializing ST7789 registers...");
    ret = esp_lcd_panel_init(s_panel_handle);
    if (ret != ESP_OK) {
        ESP_LOGE(TAG, "Failed to init panel: %s", esp_err_to_name(ret));
        return ret;
    }
    vTaskDelay(pdMS_TO_TICKS(120));

    /* Configure Landscape Orientation (320 x 240) */
    ESP_LOGI(TAG, "Configuring Landscape Orientation (320x240): swap_xy=true, mirror_x=false, mirror_y=true");
    esp_lcd_panel_swap_xy(s_panel_handle, true);
    esp_lcd_panel_mirror(s_panel_handle, false, true);

    /* Normal (non-inverted) color polarity for SBT240-W01 ST7789 panel */
    esp_lcd_panel_invert_color(s_panel_handle, false);

    /* Allocate line buffer in DMA-capable internal RAM (16 lines = 10,240 bytes) */
    s_line_buffer_size = LCD_H_RES * FILL_BUFFER_LINES * sizeof(uint16_t);
    s_line_buffer = (uint16_t *)heap_caps_malloc(s_line_buffer_size, MALLOC_CAP_DMA | MALLOC_CAP_INTERNAL);
    if (!s_line_buffer) {
        ESP_LOGW(TAG, "DMA buffer allocation failed, falling back to standard heap");
        s_line_buffer = (uint16_t *)malloc(s_line_buffer_size);
    }
    if (!s_line_buffer) {
        ESP_LOGE(TAG, "Failed to allocate line buffer (%u bytes)", s_line_buffer_size);
        return ESP_ERR_NO_MEM;
    }

    if (!s_fb) {
        size_t fb_bytes = (size_t)LCD_H_RES * (size_t)LCD_V_RES * sizeof(uint16_t);
        s_fb = (uint16_t *)heap_caps_malloc(fb_bytes, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
        if (s_fb) {
            memset(s_fb, 0, fb_bytes);
            ESP_LOGI(TAG, "PSRAM backbuffer allocated (%u bytes)", (unsigned)fb_bytes);
        } else {
            ESP_LOGW(TAG, "PSRAM backbuffer allocation failed, using direct SPI");
        }
    }

    /* Pre-clear GRAM before enabling display output to prevent white-screen flash */
    display_clear(COLOR_FIGMA_CANVAS);

    /* Turn display on */
    ret = esp_lcd_panel_disp_on_off(s_panel_handle, true);
    if (ret != ESP_OK) {
        ESP_LOGE(TAG, "Failed to turn on display: %s", esp_err_to_name(ret));
        return ret;
    }

    ESP_LOGI(TAG, "ST7789 panel initialized successfully (320x240 RGB565)");
    return ESP_OK;
}

#define LCD_BCKL_LEDC_TIMER   LEDC_TIMER_1
#define LCD_BCKL_LEDC_MODE    LEDC_LOW_SPEED_MODE
#define LCD_BCKL_LEDC_CHANNEL LEDC_CHANNEL_1

esp_err_t display_backlight_init(bool enable)
{
#if LCD_BCKL_ENABLE_CTRL
    ESP_LOGI(TAG, "Initializing PWM backlight on GPIO%d (active %s)...",
             PIN_NUM_LCD_BCKL, LCD_BCKL_ON_LEVEL ? "HIGH" : "LOW");

    ledc_timer_config_t ledc_timer = {
        .speed_mode       = LCD_BCKL_LEDC_MODE,
        .duty_resolution  = LEDC_TIMER_8_BIT,
        .timer_num        = LCD_BCKL_LEDC_TIMER,
        .freq_hz          = 5000,
        .clk_cfg          = LEDC_AUTO_CLK
    };
    esp_err_t ret = ledc_timer_config(&ledc_timer);
    if (ret != ESP_OK) {
        ESP_LOGE(TAG, "Failed to configure backlight LEDC timer: %s", esp_err_to_name(ret));
        return ret;
    }

    ledc_channel_config_t ledc_channel = {
        .gpio_num       = PIN_NUM_LCD_BCKL,
        .speed_mode     = LCD_BCKL_LEDC_MODE,
        .channel        = LCD_BCKL_LEDC_CHANNEL,
        .intr_type      = LEDC_INTR_DISABLE,
        .timer_sel      = LCD_BCKL_LEDC_TIMER,
        .duty           = 0,
        .hpoint         = 0
    };
    ret = ledc_channel_config(&ledc_channel);
    if (ret != ESP_OK) {
        ESP_LOGE(TAG, "Failed to configure backlight LEDC channel: %s", esp_err_to_name(ret));
        return ret;
    }

    s_backlight_brightness = 100;
    display_backlight_set(enable);
    ESP_LOGI(TAG, "Backlight PWM initialized: %s (%u%%)", enable ? "ON" : "OFF", s_backlight_brightness);
    return ESP_OK;
#else
    ESP_LOGI(TAG, "Backlight GPIO control disabled");
    return ESP_OK;
#endif
}

static void apply_backlight_duty(uint32_t duty)
{
#if LCD_BCKL_ENABLE_CTRL
    uint32_t hw_duty = LCD_BCKL_ON_LEVEL ? duty : (255 - duty);
    ledc_set_duty(LCD_BCKL_LEDC_MODE, LCD_BCKL_LEDC_CHANNEL, hw_duty);
    ledc_update_duty(LCD_BCKL_LEDC_MODE, LCD_BCKL_LEDC_CHANNEL);
#endif
}

void display_backlight_set(bool enable)
{
#if LCD_BCKL_ENABLE_CTRL
    s_backlight_enabled = enable;
    if (!enable) {
        apply_backlight_duty(0);
    } else {
        uint32_t duty = (uint32_t)s_backlight_brightness * 255U / 100U;
        apply_backlight_duty(duty);
    }
#endif
}

void display_backlight_set_brightness(uint8_t percent)
{
    if (percent < 10) percent = 10;
    if (percent > 100) percent = 100;
    s_backlight_brightness = percent;
    if (s_backlight_enabled) {
        uint32_t duty = (uint32_t)s_backlight_brightness * 255U / 100U;
        apply_backlight_duty(duty);
    }
}

uint8_t display_backlight_get_brightness(void)
{
    return s_backlight_brightness;
}

esp_err_t display_draw_bitmap(int x_start, int y_start, int x_end, int y_end, const void *color_data)
{
    if (!s_panel_handle || !s_line_buffer || !color_data) {
        return ESP_ERR_INVALID_STATE;
    }
    if (x_start < 0 || y_start < 0 || x_end > LCD_H_RES || y_end > LCD_V_RES ||
        x_start >= x_end || y_start >= y_end) {
        return ESP_ERR_INVALID_ARG;
    }

    int width = x_end - x_start;
    int height = y_end - y_start;
    const uint16_t *src = (const uint16_t *)color_data;

    if (s_fb && s_fb_depth > 0) {
        for (int r = 0; r < height; r++) {
            memcpy(&s_fb[(y_start + r) * LCD_H_RES + x_start],
                   src + (size_t)r * (size_t)width,
                   (size_t)width * sizeof(uint16_t));
        }
        mark_dirty_rect(x_start, y_start, x_end - 1, y_end - 1);
        return ESP_OK;
    }

    size_t max_pixels = s_line_buffer_size / sizeof(uint16_t);
    int max_lines = (int)(max_pixels / (size_t)width);
    if (max_lines < 1) {
        return ESP_ERR_INVALID_SIZE;
    }

    int cur_y = y_start;
    int rows_done = 0;

    while (rows_done < height) {
        int chunk_lines = height - rows_done;
        if (chunk_lines > max_lines) {
            chunk_lines = max_lines;
        }
        size_t chunk_pixels = (size_t)width * (size_t)chunk_lines;
        memcpy(s_line_buffer, src + (size_t)rows_done * (size_t)width, chunk_pixels * sizeof(uint16_t));

        if (s_dma_done_sem) {
            xSemaphoreTake(s_dma_done_sem, 0);
        }
        esp_err_t ret = esp_lcd_panel_draw_bitmap(
            s_panel_handle,
            x_start,
            cur_y,
            x_end,
            cur_y + chunk_lines,
            s_line_buffer);
        if (ret != ESP_OK) {
            return ret;
        }
        if (s_dma_done_sem) {
            xSemaphoreTake(s_dma_done_sem, pdMS_TO_TICKS(500));
        }

        cur_y += chunk_lines;
        rows_done += chunk_lines;
    }

    return ESP_OK;
}

esp_err_t display_fill_rect(int x_start, int y_start, int x_end, int y_end, uint16_t color)
{
    if (!s_panel_handle || !s_line_buffer) {
        return ESP_ERR_INVALID_STATE;
    }

    /* Boundary clamping */
    if (x_start < 0) x_start = 0;
    if (y_start < 0) y_start = 0;
    if (x_end >= LCD_H_RES) x_end = LCD_H_RES - 1;
    if (y_end >= LCD_V_RES) y_end = LCD_V_RES - 1;
    if (x_start > x_end || y_start > y_end) {
        return ESP_ERR_INVALID_ARG;
    }

    int width = x_end - x_start + 1;

    /* Fill line buffer with color (byte swapped for ST7789 big-endian SPI stream) */
    uint16_t swapped_color = (uint16_t)((color >> 8) | (color << 8));

    if (s_fb && s_fb_depth > 0) {
        for (int y = y_start; y <= y_end; y++) {
            uint16_t *row = &s_fb[y * LCD_H_RES + x_start];
            for (int i = 0; i < width; i++) {
                row[i] = swapped_color;
            }
        }
        mark_dirty_rect(x_start, y_start, x_end, y_end);
        return ESP_OK;
    }

    size_t pixels_in_buffer = width * FILL_BUFFER_LINES;
    for (size_t i = 0; i < pixels_in_buffer; i++) {
        s_line_buffer[i] = swapped_color;
    }

    int cur_y = y_start;
    while (cur_y <= y_end) {
        int lines = (y_end - cur_y + 1);
        if (lines > FILL_BUFFER_LINES) {
            lines = FILL_BUFFER_LINES;
        }

        if (s_dma_done_sem) {
            xSemaphoreTake(s_dma_done_sem, 0);
        }
        esp_err_t ret = esp_lcd_panel_draw_bitmap(
            s_panel_handle,
            x_start,
            cur_y,
            x_end + 1,
            cur_y + lines,
            s_line_buffer);

        if (ret != ESP_OK) {
            return ret;
        }
        if (s_dma_done_sem) {
            xSemaphoreTake(s_dma_done_sem, pdMS_TO_TICKS(500));
        }
        cur_y += lines;
    }

    return ESP_OK;
}

esp_err_t display_clear(uint16_t color)
{
    return display_fill_rect(0, 0, LCD_H_RES - 1, LCD_V_RES - 1, color);
}

esp_lcd_panel_handle_t display_get_panel_handle(void)
{
    return s_panel_handle;
}

void display_begin_frame(void)
{
    if (!s_fb) return;
    if (s_fb_depth == 0) {
        s_dirty_x0 = LCD_H_RES;
        s_dirty_y0 = LCD_V_RES;
        s_dirty_x1 = -1;
        s_dirty_y1 = -1;
    }
    s_fb_depth++;
}

esp_err_t display_end_frame(void)
{
    if (!s_fb || s_fb_depth <= 0) return ESP_OK;
    s_fb_depth--;
    if (s_fb_depth > 0) return ESP_OK;

    if (s_dirty_x1 < s_dirty_x0 || s_dirty_y1 < s_dirty_y0) {
        return ESP_OK;
    }

    int x0 = (s_dirty_x0 < 0) ? 0 : s_dirty_x0;
    int y0 = (s_dirty_y0 < 0) ? 0 : s_dirty_y0;
    int x1 = (s_dirty_x1 >= LCD_H_RES) ? (LCD_H_RES - 1) : s_dirty_x1;
    int y1 = (s_dirty_y1 >= LCD_V_RES) ? (LCD_V_RES - 1) : s_dirty_y1;

    int width = x1 - x0 + 1;
    int height = y1 - y0 + 1;
    size_t max_pixels = s_line_buffer_size / sizeof(uint16_t);
    int max_lines = (int)(max_pixels / (size_t)width);
    if (max_lines < 1) max_lines = 1;

    int cur_y = y0;
    int rows_done = 0;
    while (rows_done < height) {
        int chunk_lines = height - rows_done;
        if (chunk_lines > max_lines) chunk_lines = max_lines;

        for (int r = 0; r < chunk_lines; r++) {
            memcpy(s_line_buffer + (size_t)r * (size_t)width,
                   &s_fb[(cur_y + r) * LCD_H_RES + x0],
                   (size_t)width * sizeof(uint16_t));
        }

        if (s_dma_done_sem) {
            xSemaphoreTake(s_dma_done_sem, 0);
        }
        esp_err_t ret = esp_lcd_panel_draw_bitmap(
            s_panel_handle,
            x0,
            cur_y,
            x1 + 1,
            cur_y + chunk_lines,
            s_line_buffer);
        if (ret != ESP_OK) return ret;
        if (s_dma_done_sem) {
            xSemaphoreTake(s_dma_done_sem, pdMS_TO_TICKS(500));
        }

        cur_y += chunk_lines;
        rows_done += chunk_lines;
    }

    return ESP_OK;
}
