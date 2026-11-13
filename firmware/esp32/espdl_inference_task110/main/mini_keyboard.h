#pragma once

#include <stdint.h>
#include <stdbool.h>

#ifdef __cplusplus
extern "C" {
#endif

#define KEYBOARD_MAX_STR_LEN 64

typedef enum {
    KB_MODE_LOWER = 0,
    KB_MODE_UPPER,
    KB_MODE_NUMERIC,
    KB_MODE_SYMBOLS
} keyboard_mode_t;

typedef enum {
    KB_KEY_NONE = 0,
    KB_KEY_CHAR,
    KB_KEY_SHIFT,
    KB_KEY_BACKSPACE,
    KB_KEY_SPACE,
    KB_KEY_CLEAR,
    KB_KEY_MODE_NUM,
    KB_KEY_MODE_SYM,
    KB_KEY_CONFIRM,
    KB_KEY_CANCEL,
    KB_KEY_TOGGLE_MASK
} keyboard_key_type_t;

typedef struct {
    uint16_t x0;
    uint16_t y0;
    uint16_t x1;
    uint16_t y1;
    keyboard_key_type_t type;
    char char_lower;
    char char_upper;
    char char_num;
    char char_sym;
    const char *label_override;
} keyboard_key_def_t;

typedef struct {
    char target_str[KEYBOARD_MAX_STR_LEN + 1];
    int cursor_pos;
    keyboard_mode_t mode;
    bool is_password;
    bool mask_input;
    bool active;
    const char *prompt_title;
    int pressed_key_idx; /* -1 if none, used for visual touch feedback */
    bool touch_was_down; /* Debounce / release tracking */
} keyboard_state_t;

void keyboard_init(keyboard_state_t *kb, const char *prompt, bool is_password);
void keyboard_append_char(keyboard_state_t *kb, char c);
void keyboard_backspace(keyboard_state_t *kb);
void keyboard_clear(keyboard_state_t *kb);
void keyboard_toggle_numeric(keyboard_state_t *kb);
void keyboard_toggle_symbols(keyboard_state_t *kb);
void keyboard_toggle_shift(keyboard_state_t *kb);
void keyboard_toggle_mask(keyboard_state_t *kb);

/* Total key count in the Figma keyboard geometry layout */
#define KEYBOARD_TOTAL_KEYS 35

const keyboard_key_def_t *keyboard_get_key_defs(int *out_count);
int keyboard_hit_test(uint16_t x, uint16_t y);

#ifdef __cplusplus
}
#endif
