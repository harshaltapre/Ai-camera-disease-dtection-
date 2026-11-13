#include "mini_keyboard.h"
#include <string.h>

void keyboard_init(keyboard_state_t *kb, const char *prompt, bool is_password)
{
    if (!kb) return;
    memset(kb, 0, sizeof(keyboard_state_t));
    kb->prompt_title = prompt ? prompt : "Enter Text";
    kb->is_password = is_password;
    kb->mask_input = is_password;
    kb->mode = KB_MODE_LOWER;
    kb->active = true;
}

void keyboard_append_char(keyboard_state_t *kb, char c)
{
    if (!kb || !kb->active) return;
    if (kb->cursor_pos < KEYBOARD_MAX_STR_LEN) {
        kb->target_str[kb->cursor_pos++] = c;
        kb->target_str[kb->cursor_pos] = '\0';
    }
}

void keyboard_backspace(keyboard_state_t *kb)
{
    if (!kb || !kb->active) return;
    if (kb->cursor_pos > 0) {
        kb->cursor_pos--;
        kb->target_str[kb->cursor_pos] = '\0';
    }
}

void keyboard_toggle_mode(keyboard_state_t *kb)
{
    if (!kb) return;
    if (kb->mode == KB_MODE_LOWER) kb->mode = KB_MODE_UPPER;
    else if (kb->mode == KB_MODE_UPPER) kb->mode = KB_MODE_SYMBOLS;
    else kb->mode = KB_MODE_LOWER;
}

void keyboard_toggle_mask(keyboard_state_t *kb)
{
    if (!kb || !kb->is_password) return;
    kb->mask_input = !kb->mask_input;
}
