#include "mini_keyboard.h"
#include <string.h>

static const keyboard_key_def_t s_keys[KEYBOARD_TOTAL_KEYS] = {
    /* Row 0: 10 keys (y = 62 .. 100) */
    { 6,   62,  35,  100, KB_KEY_CHAR, 'q', 'Q', '1', NULL },
    { 37,  62,  66,  100, KB_KEY_CHAR, 'w', 'W', '2', NULL },
    { 68,  62,  97,  100, KB_KEY_CHAR, 'e', 'E', '3', NULL },
    { 99,  62,  128, 100, KB_KEY_CHAR, 'r', 'R', '4', NULL },
    { 130, 62,  159, 100, KB_KEY_CHAR, 't', 'T', '5', NULL },
    { 161, 62,  190, 100, KB_KEY_CHAR, 'y', 'Y', '6', NULL },
    { 192, 62,  221, 100, KB_KEY_CHAR, 'u', 'U', '7', NULL },
    { 223, 62,  252, 100, KB_KEY_CHAR, 'i', 'I', '8', NULL },
    { 254, 62,  283, 100, KB_KEY_CHAR, 'o', 'O', '9', NULL },
    { 285, 62,  314, 100, KB_KEY_CHAR, 'p', 'P', '0', NULL },

    /* Row 1: 9 keys (y = 104 .. 142) */
    { 18,  104, 47,  142, KB_KEY_CHAR, 'a', 'A', '@', NULL },
    { 50,  104, 79,  142, KB_KEY_CHAR, 's', 'S', '#', NULL },
    { 82,  104, 111, 142, KB_KEY_CHAR, 'd', 'D', '$', NULL },
    { 114, 104, 143, 142, KB_KEY_CHAR, 'f', 'F', '%', NULL },
    { 146, 104, 175, 142, KB_KEY_CHAR, 'g', 'G', '&', NULL },
    { 178, 104, 207, 142, KB_KEY_CHAR, 'h', 'H', '-', NULL },
    { 210, 104, 239, 142, KB_KEY_CHAR, 'j', 'J', '+', NULL },
    { 242, 104, 271, 142, KB_KEY_CHAR, 'k', 'K', '(', NULL },
    { 274, 104, 303, 142, KB_KEY_CHAR, 'l', 'L', ')', NULL },

    /* Row 2: 9 keys (y = 146 .. 184) */
    { 6,   146, 46,  184, KB_KEY_SHIFT,     0,   0,   0,  "SHF" },
    { 50,  146, 79,  184, KB_KEY_CHAR, 'z', 'Z', '=', NULL },
    { 82,  146, 111, 184, KB_KEY_CHAR, 'x', 'X', '/', NULL },
    { 114, 146, 143, 184, KB_KEY_CHAR, 'c', 'C', '*', NULL },
    { 146, 146, 175, 184, KB_KEY_CHAR, 'v', 'V', '"', NULL },
    { 178, 146, 207, 184, KB_KEY_CHAR, 'b', 'B', '\'', NULL },
    { 210, 146, 239, 184, KB_KEY_CHAR, 'n', 'N', ':', NULL },
    { 242, 146, 271, 184, KB_KEY_CHAR, 'm', 'M', ';', NULL },
    { 275, 146, 314, 184, KB_KEY_BACKSPACE, 0,   0,   0,  "DEL" },

    /* Row 3: 4 keys (y = 188 .. 234) */
    { 6,   188, 62,  234, KB_KEY_MODE,      0,   0,   0,  "?123" },
    { 66,  188, 200, 234, KB_KEY_SPACE, ' ', ' ', ' ',  "SPACE" },
    { 204, 188, 252, 234, KB_KEY_CLEAR,     0,   0,   0,  "CLR" },
    { 256, 188, 314, 234, KB_KEY_CONFIRM,   0,   0,   0,  "DONE" },

    /* Header toggle: Mask/Show button (x = 270 .. 314, y = 28 .. 58) */
    { 270, 28,  314, 58,  KB_KEY_TOGGLE_MASK,0,  0,   0,  "EYE" }
};

const keyboard_key_def_t *keyboard_get_key_defs(int *out_count)
{
    if (out_count) *out_count = KEYBOARD_TOTAL_KEYS;
    return s_keys;
}

int keyboard_hit_test(uint16_t x, uint16_t y)
{
    for (int i = 0; i < KEYBOARD_TOTAL_KEYS; i++) {
        if (x >= s_keys[i].x0 && x <= s_keys[i].x1 &&
            y >= s_keys[i].y0 && y <= s_keys[i].y1) {
            return i;
        }
    }
    return -1;
}

void keyboard_init(keyboard_state_t *kb, const char *prompt, bool is_password)
{
    if (!kb) return;
    memset(kb, 0, sizeof(keyboard_state_t));
    kb->prompt_title = prompt ? prompt : "Enter Text";
    kb->is_password = is_password;
    kb->mask_input = is_password;
    kb->mode = KB_MODE_LOWER;
    kb->active = true;
    kb->pressed_key_idx = -1;
    kb->touch_was_down = false;
}

void keyboard_append_char(keyboard_state_t *kb, char c)
{
    if (!kb || !kb->active || c == 0) return;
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

void keyboard_clear(keyboard_state_t *kb)
{
    if (!kb || !kb->active) return;
    kb->cursor_pos = 0;
    kb->target_str[0] = '\0';
}

void keyboard_toggle_mode(keyboard_state_t *kb)
{
    if (!kb) return;
    if (kb->mode == KB_MODE_SYMBOLS) {
        kb->mode = KB_MODE_LOWER;
    } else {
        kb->mode = KB_MODE_SYMBOLS;
    }
}

void keyboard_toggle_shift(keyboard_state_t *kb)
{
    if (!kb) return;
    if (kb->mode == KB_MODE_LOWER) {
        kb->mode = KB_MODE_UPPER;
    } else if (kb->mode == KB_MODE_UPPER) {
        kb->mode = KB_MODE_LOWER;
    }
}

void keyboard_toggle_mask(keyboard_state_t *kb)
{
    if (!kb || !kb->is_password) return;
    kb->mask_input = !kb->mask_input;
}
