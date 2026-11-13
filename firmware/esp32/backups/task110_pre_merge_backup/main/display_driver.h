#ifndef DISPLAY_DRIVER_H
#define DISPLAY_DRIVER_H

#include <stdbool.h>
#include <stdint.h>
#include "esp_err.h"
#include "esp_lcd_panel_io.h"
#include "esp_lcd_panel_ops.h"
#include "display_config.h"

#ifdef __cplusplus
extern "C" {
#endif

/**
 * @brief Initialize the shared SPI bus (SPI2_HOST)
 *
 * Configures SCK (GPIO 21), MOSI (GPIO 1), and MISO (GPIO 14) with DMA enabled.
 *
 * @return esp_err_t ESP_OK on success
 */
esp_err_t display_spi_bus_init(void);

/**
 * @brief Initialize the ST7789 TFT display panel
 *
 * Creates panel IO device on SPI bus, resets panel, initializes registers,
 * and sets 320x240 landscape orientation.
 *
 * @return esp_err_t ESP_OK on success
 */
esp_err_t display_panel_init(void);

/**
 * @brief Initialize and set the display backlight
 *
 * @param enable True to illuminate backlight, false to turn off
 * @return esp_err_t ESP_OK on success
 */
esp_err_t display_backlight_init(bool enable);

/**
 * @brief Set backlight state
 *
 * @param enable True to illuminate, false to extinguish
 */
void display_backlight_set(bool enable);

/**
 * @brief Set backlight brightness level (via LEDC PWM on GPIO47)
 *
 * @param percent Brightness percentage (10 .. 100)
 */
void display_backlight_set_brightness(uint8_t percent);

/**
 * @brief Get current backlight brightness percentage
 *
 * @return uint8_t Current brightness (10 .. 100)
 */
uint8_t display_backlight_get_brightness(void);

/**
 * @brief Fill a rectangular area on the display with a single RGB565 color
 *
 * @param x_start Top-left X coordinate (0 .. LCD_H_RES - 1)
 * @param y_start Top-left Y coordinate (0 .. LCD_V_RES - 1)
 * @param x_end Bottom-right X coordinate (inclusive)
 * @param y_end Bottom-right Y coordinate (inclusive)
 * @param color RGB565 color value
 * @return esp_err_t ESP_OK on success
 */
esp_err_t display_fill_rect(int x_start, int y_start, int x_end, int y_end, uint16_t color);

/**
 * @brief Fill the entire screen with a single RGB565 color
 *
 * @param color RGB565 color value
 * @return esp_err_t ESP_OK on success
 */
esp_err_t display_clear(uint16_t color);

/**
 * @brief Draw a bitmap buffer to the specified region (EXCLUSIVE x_end, y_end)
 *
 * Automatically chunks transfers larger than the DMA line buffer and waits
 * for SPI DMA completion so caller buffers are never corrupted or contended.
 *
 * @param x_start Top-left X (inclusive)
 * @param y_start Top-left Y (inclusive)
 * @param x_end Bottom-right X (exclusive, i.e., x_start + width)
 * @param y_end Bottom-right Y (exclusive, i.e., y_start + height)
 * @param color_data Pointer to RGB565 buffer (byte-swapped for ST7789)
 * @return esp_err_t ESP_OK on success
 */
esp_err_t display_draw_bitmap(int x_start, int y_start, int x_end, int y_end, const void *color_data);

/**
 * @brief Begin batched offscreen frame composition in PSRAM backbuffer.
 * Supports nesting; only the outermost display_end_frame() flushes to SPI.
 */
void display_begin_frame(void);

/**
 * @brief Flush dirty bounding box from PSRAM backbuffer to ST7789 via DMA.
 */
esp_err_t display_end_frame(void);

/**
 * @brief Get the initialized panel handle
 *
 * @return esp_lcd_panel_handle_t
 */
esp_lcd_panel_handle_t display_get_panel_handle(void);

#ifdef __cplusplus
}
#endif

#endif // DISPLAY_DRIVER_H
