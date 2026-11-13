#ifndef UI_RENDER_H
#define UI_RENDER_H

#include "app_state.h"
#include "esp_err.h"

#ifdef __cplusplus
extern "C" {
#endif

/**
 * @brief Initialize UI rendering engine (embedded fonts & buffers)
 *
 * @return esp_err_t ESP_OK on success
 */
esp_err_t ui_render_init(void);

/**
 * @brief Draw basic ASCII string using embedded font
 *
 * @param x Starting X pixel
 * @param y Starting Y pixel
 * @param str Null-terminated string
 * @param fg Foreground RGB565 color
 * @param bg Background RGB565 color
 * @param scale Font scale multiplier (1 = 8x8, 2 = 16x16)
 * @return esp_err_t ESP_OK on success
 */
esp_err_t ui_draw_string(int x, int y, const char *str, uint16_t fg, uint16_t bg, int scale);

/**
 * @brief Draw an interactive button with border and centered text
 */
void ui_draw_button(int x0, int y0, int x1, int y1, const char *label,
                    uint16_t bg_color, uint16_t fg_color, uint16_t border_color);

/**
 * @brief Downscale 224x224 RGB888 buffer to 112x112 RGB565 display thumbnail
 *
 * @param src_rgb224 Pointer to 224x224 RGB888 image in PSRAM
 * @param dst_rgb565_112 Pointer to preallocated 112x112 uint16_t buffer (25,088 bytes)
 */
void ui_generate_thumbnail(const uint8_t *src_rgb224, uint16_t *dst_rgb565_112);

/*
 * Screen Rendering Functions (Screens 1 through 9)
 */
void ui_render_screen_boot_selftest(const boot_selftest_t *diag);
void ui_render_screen_home(void);
void ui_render_screen_capturing(void);
void ui_render_screen_processing(const char *stage_name, int progress_pct);
void ui_render_screen_result_disease(const prediction_data_t *pred);
void ui_render_screen_result_healthy(const prediction_data_t *pred);
void ui_render_screen_no_leaf(const rejection_data_t *rej);
void ui_render_screen_retry_image(const rejection_data_t *rej);
void ui_render_screen_error(const error_data_t *err);

#ifdef __cplusplus
}
#endif

#endif // UI_RENDER_H
