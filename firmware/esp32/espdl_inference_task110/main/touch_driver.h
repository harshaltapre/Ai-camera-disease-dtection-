#ifndef TOUCH_DRIVER_H
#define TOUCH_DRIVER_H

#include <stdbool.h>
#include <stdint.h>
#include "esp_err.h"
#include "display_config.h"

#ifdef __cplusplus
extern "C" {
#endif

/* HR2046 / XPT2046 Command Bytes (12-bit differential mode) */
#define CMD_READ_X             0xD0  /* Read X position */
#define CMD_READ_Y             0x90  /* Read Y position */
#define CMD_READ_Z1            0xB0  /* Read Pressure Z1 */
#define CMD_READ_Z2            0xC0  /* Read Pressure Z2 */

/**
 * @brief Calibration structure for mapping raw ADC touch readings to display pixels
 */
typedef struct {
    uint16_t x_min;
    uint16_t x_max;
    uint16_t y_min;
    uint16_t y_max;
    bool swap_xy;
    bool invert_x;
    bool invert_y;
} touch_calibration_t;

/**
 * @brief Processed touch point
 */
typedef struct {
    uint16_t x;         /* Screen X coordinate (0 .. LCD_H_RES - 1) */
    uint16_t y;         /* Screen Y coordinate (0 .. LCD_V_RES - 1) */
    uint16_t raw_x;     /* Raw 12-bit ADC X value */
    uint16_t raw_y;     /* Raw 12-bit ADC Y value */
    bool is_pressed;    /* True if pen down */
} touch_point_t;

/**
 * @brief Initialize HR2046 / XPT2046 touch controller on the shared SPI bus
 *
 * Configures CS (GPIO 48) and IRQ (GPIO 3), adds device to SPI bus.
 *
 * @return esp_err_t ESP_OK on success
 */
esp_err_t touch_driver_init(void);

/**
 * @brief Check if touchscreen is currently being pressed (via IRQ pin level)
 *
 * @return true Pen down
 * @return false Pen up
 */
bool touch_is_pressed(void);

/**
 * @brief Read touch coordinates with median filtering and calibration mapping
 *
 * Reads 12-bit ADC values for X and Y, filters noise, checks range,
 * and applies calibration to return landscape display coordinates.
 *
 * @param[out] point Pointer to touch_point_t to populate
 * @return esp_err_t ESP_OK if valid touch read, ESP_ERR_NOT_FOUND if not pressed
 */
esp_err_t touch_read_point(touch_point_t *point);

/**
 * @brief Read a single raw ADC channel (12-bit) without calibration or filtering
 *
 * @param cmd CMD_READ_X, CMD_READ_Y, CMD_READ_Z1, CMD_READ_Z2
 * @return uint16_t Raw 12-bit ADC value (0 .. 4095)
 */
uint16_t touch_read_raw_channel(uint8_t cmd);

/**
 * @brief Set custom calibration parameters
 *
 * @param cal Pointer to calibration structure
 */
void touch_set_calibration(const touch_calibration_t *cal);

/**
 * @brief Get current calibration parameters
 *
 * @param[out] cal Pointer to calibration structure to populate
 */
void touch_get_calibration(touch_calibration_t *cal);

#ifdef __cplusplus
}
#endif

#endif // TOUCH_DRIVER_H
