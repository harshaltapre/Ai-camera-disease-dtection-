#pragma once

#include <stdint.h>
#include <stdbool.h>
#include "app_state.h"
#include "wifi_manager.h"
#include "mini_keyboard.h"

#ifdef __cplusplus
extern "C" {
#endif

/* Global Status Bar Context (Truthful Wi-Fi & SD state for Figma 24px top bar) */
void ui_render_set_status_context(const wifi_manager_status_t *wifi, bool sd_ok);
void ui_render_status_bar(const char *left_label);

/* Basic Figma Drawing Primitives */
void ui_clear_screen(uint16_t color);
void ui_draw_rect(int x0, int y0, int x1, int y1, uint16_t color);
void ui_draw_rounded_rect(int x0, int y0, int x1, int y1, int r, uint16_t color);
void ui_draw_card(int x0, int y0, int x1, int y1, int r, uint16_t bg_color, uint16_t border_color);
void ui_draw_button(int x0, int y0, int x1, int y1, const char *label,
                    uint16_t bg_color, uint16_t text_color, uint16_t border_color);
void ui_draw_button_i18n(int x0, int y0, int x1, int y1, i18n_str_id_t str_id,
                         uint16_t bg_color, uint16_t text_color, uint16_t border_color);
void ui_draw_status_chip(int x0, int y0, int x1, int y1, const char *text,
                         uint16_t bg_color, uint16_t text_color);

/* Text & Multilingual Rendering */
void ui_draw_string(int x, int y, const char *str, uint16_t fg_color, uint16_t bg_color, int scale);
void ui_draw_string_wrapped(int x, int y, int max_w, int max_lines, const char *str,
                            uint16_t fg_color, uint16_t bg_color);
void ui_draw_i18n(int x, int y, int max_w, i18n_str_id_t id, uint16_t fg, uint16_t bg, int en_scale);
void ui_draw_i18n_lang(int x, int y, int max_w, i18n_lang_t lang, i18n_str_id_t id,
                       uint16_t fg, uint16_t bg, int en_scale);

/* Thumbnail Generation & Drawing */
void ui_generate_thumbnail(const uint8_t *rgb888_224x224, uint16_t *rgb565_112x112);
void ui_draw_thumbnail(int x0, int y0, const uint16_t *rgb565_112x112);

/* Core App Screens */
void ui_render_screen_boot(const boot_diagnostics_t *diag);
void ui_render_boot_anim_step(int progress_pct, const char *stage_label);
void ui_render_screen_home(const boot_diagnostics_t *diag, const stats_summary_t *stats);
void ui_render_screen_crop_load(const crop_model_entry_t *entry);
void ui_render_screen_mode_select(const crop_model_entry_t *entry);
void ui_render_screen_camera_lighting(const lighting_state_t *light,
                                      const uint16_t *preview_thumb, bool preview_valid);
void ui_render_screen_processing(const char *step_text, int progress_pct,
                                 const char *mode_badge,
                                 const uint16_t *thumb_112, bool thumb_valid,
                                 const char *gate_note);
void ui_render_screen_result(const prediction_data_t *pred,
                             const treatment_entry_t *treat,
                             result_tab_t active_tab,
                             bool is_batch_mode);
void ui_render_screen_batch_summary(const batch_session_t *batch);
void ui_render_screen_reject(const rejection_data_t *rej);
void ui_render_screen_history(const history_view_t *hist);
void ui_render_screen_history_detail(const history_entry_t *entry,
                                     const uint16_t *thumb_112, bool thumb_valid);
void ui_render_screen_stats(const stats_summary_t *stats);
void ui_render_screen_treatment_guide(crop_id_t crop, int disease_idx, const treatment_entry_t *treat);

/* Categorized Settings Architecture (Task 107) */
void ui_render_screen_settings_hub(const settings_info_t *info);
void ui_render_screen_settings_wifi(const wifi_manager_status_t *wifi);
void ui_render_screen_settings_wifi_keyboard(const keyboard_state_t *kb);
void ui_render_screen_settings_display(const settings_info_t *info);
void ui_render_screen_settings_lang(const settings_info_t *info);
void ui_render_screen_settings_camera(const settings_info_t *info, const lighting_state_t *light);
void ui_render_screen_settings_storage(const settings_info_t *info);
void ui_render_screen_settings_storage_confirm(const settings_info_t *info);
void ui_render_screen_settings_model(const settings_info_t *info);
void ui_render_screen_settings_diag(const settings_info_t *info);
void ui_render_screen_settings_touch_test(int touch_x, int touch_y, bool is_pressed);
void ui_render_screen_touch_cal(uint8_t step, bool failed);
void ui_render_screen_main_nav(void);
void ui_render_screen_notifications(const boot_diagnostics_t *diag, const wifi_manager_status_t *wifi);
void ui_render_screen_stats_dist(const stats_summary_t *stats);
void ui_render_keyboard_key_feedback(const keyboard_state_t *kb, int key_idx, bool pressed);
void ui_render_keyboard_input_only(const keyboard_state_t *kb);
void ui_render_screen_about(const settings_info_t *info);
void ui_render_screen_text_diag(void);
void ui_render_screen_error(const error_data_t *err);

#ifdef __cplusplus
}
#endif
