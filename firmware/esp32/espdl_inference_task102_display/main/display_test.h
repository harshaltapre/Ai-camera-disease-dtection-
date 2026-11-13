#ifndef DISPLAY_TEST_H
#define DISPLAY_TEST_H

#include "esp_err.h"

#ifdef __cplusplus
extern "C" {
#endif

/**
 * @brief Run full display diagnostic test sequence
 *
 * Steps:
 * 1. Full-screen Red
 * 2. Full-screen Green
 * 3. Full-screen Blue
 * 4. Full-screen White
 * 5. Full-screen Black
 * 6. 8-bar RGB color bar screen
 * 7. System Diagnostics & Cotton Disease Identification UI mockup
 *
 * @return esp_err_t ESP_OK on success
 */
esp_err_t display_run_color_bar_test(void);

/**
 * @brief Render the static diagnostic screen with header text and color bars
 *
 * Displays:
 * - "COTTON DISEASE IDENTIFICATION"
 * - "ESP32-S3 DISPLAY TEST"
 * - "Resolution: 320 x 240"
 * - "Controller: ST7789"
 * - "Status: DISPLAY INITIALIZED"
 *
 * @return esp_err_t ESP_OK on success
 */
esp_err_t display_draw_diagnostic_screen(void);

/**
 * @brief Draw a basic ASCII character string at (x, y) using an 8x12 embedded font
 *
 * @param x Starting X pixel
 * @param y Starting Y pixel
 * @param str Null-terminated string
 * @param fg_color Foreground RGB565 color
 * @param bg_color Background RGB565 color
 * @param scale Font scale multiplier (1 = 8x12, 2 = 16x24)
 * @return esp_err_t ESP_OK on success
 */
esp_err_t display_draw_string(int x, int y, const char *str, uint16_t fg_color, uint16_t bg_color, int scale);

/**
 * @brief Draw a small crosshair / marker at touch coordinate
 *
 * @param x Center X
 * @param y Center Y
 * @param color RGB565 color
 */
void display_draw_touch_marker(int x, int y, uint16_t color);

/**
 * @brief Run interactive 5-point touch calibration diagnostic routine
 *
 * Displays targets at:
 * 1. Top-Left     (25, 25)
 * 2. Top-Right    (295, 25)
 * 3. Bottom-Left  (25, 215)
 * 4. Bottom-Right (295, 215)
 * 5. Center       (160, 120)
 *
 * Captures 7 raw ADC samples per point, computes medians, and outputs complete calibration report.
 *
 * @return esp_err_t ESP_OK on success
 */
esp_err_t display_run_5point_calibration(void);

/**
 * @brief Run targeted repeat diagnostic measurement routine for Target 3 only (Bottom-Left: 25, 215)
 *
 * Procedure:
 * 1. Wait for stylus contact on Target 3.
 * 2. Wait 150 ms debounce.
 * 3. Discard first 3 ADC readings.
 * 4. Collect 15 consecutive Raw X/Y samples.
 * 5. Compute median, min, max, spread.
 * 6. Repeat 3 times (45 total samples per channel).
 * 7. Report stability comparison across runs.
 *
 * @return esp_err_t ESP_OK on success
 */
esp_err_t display_run_target3_repeat_diagnostic(void);

/**
 * @brief Run 3x3 touch grid physical verification screen
 *
 * Displays a 3x3 grid of target points across the 320x240 display:
 * Rows: Y = 35, 120, 205
 * Cols: X = 35, 160, 285
 *
 * Measures coordinates using the updated touch calibration, computes error in pixels:
 * - Expected screen coordinates
 * - Measured screen coordinates
 * - X error, Y error, total euclidean error
 *
 * @return esp_err_t ESP_OK on success
 */
esp_err_t display_run_3x3_grid_verification(void);

#ifdef __cplusplus
}
#endif

#endif // DISPLAY_TEST_H
