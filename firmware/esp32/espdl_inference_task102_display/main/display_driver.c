#include "display_driver.h"
#include <string.h>
#include "esp_log.h"
#include "esp_heap_caps.h"
#include "driver/spi_master.h"
#include "esp_lcd_panel_io.h"
#include "esp_lcd_panel_vendor.h"
#include "esp_lcd_panel_ops.h"
#include "esp_lcd_panel_st7789.h"

static const char *TAG = "display_driver";

static bool s_spi_initialized = false;
static esp_lcd_panel_io_handle_t s_io_handle = NULL;
static esp_lcd_panel_handle_t s_panel_handle = NULL;
static bool s_backlight_enabled = false;

/* Line buffer for fast filling operations (allocated in DMA-capable memory) */
#define FILL_BUFFER_LINES 16
static uint16_t *s_line_buffer = NULL;
static size_t s_line_buffer_size = 0;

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

    esp_lcd_panel_io_spi_config_t io_config = {
        .dc_gpio_num = PIN_NUM_LCD_DC,
        .cs_gpio_num = PIN_NUM_LCD_CS,
        .pclk_hz = LCD_PIXEL_CLOCK_HZ,
        .lcd_cmd_bits = LCD_CMD_BITS,
        .lcd_param_bits = LCD_PARAM_BITS,
        .spi_mode = 0,
        .trans_queue_depth = 10,
        .on_color_trans_done = NULL,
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

    /*
     * Configure Landscape Orientation (320 x 240):
     * Native ST7789 panel is 240 (W) x 320 (H).
     * To achieve 320 (W) x 240 (H) landscape:
     * swap_xy = true, mirror_x = false, mirror_y = true (or variant depending on connector orientation).
     */
    ESP_LOGI(TAG, "Configuring Landscape Orientation (320x240): swap_xy=true, mirror_x=false, mirror_y=true");
    esp_lcd_panel_swap_xy(s_panel_handle, true);
    esp_lcd_panel_mirror(s_panel_handle, false, true);

    /* Invert colors if necessary (ST7789 IPS typically requires inversion ON) */
    esp_lcd_panel_invert_color(s_panel_handle, true);

    /* Turn display on */
    ret = esp_lcd_panel_disp_on_off(s_panel_handle, true);
    if (ret != ESP_OK) {
        ESP_LOGE(TAG, "Failed to turn on display: %s", esp_err_to_name(ret));
        return ret;
    }

    /* Allocate line buffer in DMA-capable internal RAM */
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

    ESP_LOGI(TAG, "ST7789 panel initialized successfully (320x240 RGB565)");
    return ESP_OK;
}

esp_err_t display_backlight_init(bool enable)
{
#if LCD_BCKL_ENABLE_CTRL
    ESP_LOGI(TAG, "Initializing backlight on GPIO%d (active %s)...",
             PIN_NUM_LCD_BCKL, LCD_BCKL_ON_LEVEL ? "HIGH" : "LOW");

    gpio_config_t bk_gpio_config = {
        .mode = GPIO_MODE_OUTPUT,
        .pin_bit_mask = 1ULL << PIN_NUM_LCD_BCKL,
        .pull_down_en = GPIO_PULLDOWN_DISABLE,
        .pull_up_en = GPIO_PULLUP_DISABLE,
        .intr_type = GPIO_INTR_DISABLE,
    };
    esp_err_t ret = gpio_config(&bk_gpio_config);
    if (ret != ESP_OK) {
        ESP_LOGE(TAG, "Failed to configure backlight GPIO: %s", esp_err_to_name(ret));
        return ret;
    }

    display_backlight_set(enable);
    ESP_LOGI(TAG, "Backlight initialized: %s", enable ? "ON" : "OFF");
    return ESP_OK;
#else
    ESP_LOGI(TAG, "Backlight GPIO control disabled (hardwired or external driver)");
    return ESP_OK;
#endif
}

void display_backlight_set(bool enable)
{
#if LCD_BCKL_ENABLE_CTRL
    uint32_t level = enable ? LCD_BCKL_ON_LEVEL : !LCD_BCKL_ON_LEVEL;
    gpio_set_level(PIN_NUM_LCD_BCKL, level);
    s_backlight_enabled = enable;
#endif
}

esp_err_t display_draw_bitmap(int x_start, int y_start, int x_end, int y_end, const void *color_data)
{
    if (!s_panel_handle) {
        return ESP_ERR_INVALID_STATE;
    }
    return esp_lcd_panel_draw_bitmap(s_panel_handle, x_start, y_start, x_end, y_end, color_data);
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
    int height = y_end - y_start + 1;

    /* Fill line buffer with color (byte swapped for ST7789 big-endian SPI stream) */
    uint16_t swapped_color = (uint16_t)((color >> 8) | (color << 8));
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
