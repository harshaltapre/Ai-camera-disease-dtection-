#pragma once

#include <stdint.h>
#include <stdbool.h>
#include <stddef.h>

#ifdef __cplusplus
extern "C" {
#endif

#define KEYBOARD_MAX_STR_LEN 48

typedef enum {
    KB_MODE_LOWER = 0,
    KB_MODE_UPPER,
    KB_MODE_SYMBOLS
} keyboard_mode_t;

typedef struct {
    char target_str[KEYBOARD_MAX_STR_LEN + 1];
    int cursor_pos;
    bool mask_input;
    bool is_password;
    keyboard_mode_t mode;
    const char *prompt_title;
    bool active;
    bool confirmed;
    bool cancelled;
} keyboard_state_t;

void keyboard_init(keyboard_state_t *kb, const char *prompt, bool is_password);
void keyboard_append_char(keyboard_state_t *kb, char c);
void keyboard_backspace(keyboard_state_t *kb);
void keyboard_toggle_mode(keyboard_state_t *kb);
void keyboard_toggle_mask(keyboard_state_t *kb);

#ifdef __cplusplus
}
#endif
