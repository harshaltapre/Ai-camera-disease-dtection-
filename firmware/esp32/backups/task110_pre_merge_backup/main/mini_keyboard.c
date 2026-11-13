#include "mini_keyboard.h"
#include <string.h>

/*
 * Exact Figma Keyboard Geometry (Node 2:1865 / 2:2015 / 2:2165 / 2:2242):
 * Half-open bounds [x0, x1), [y0, y1) matching [x, y, w, h] -> [x, y, x+w, y+h)
 * Standard letter keys: 28 x 34 px, 3 px gutters.
 */
static const keyboard_key_def_t s_keys[KEYBOARD_TOTAL_KEYS] = {
    /* Row 0: 10 keys (y = 86..120, h = 34, w = 28, step = 31) */
    {   7,  86,  35, 120, KB_KEY_CHAR, 'q', 'Q', '1', '[', NULL },
    {  38,  86,  66, 120, KB_KEY_CHAR, 'w', 'W', '2', ']', NULL },
    {  69,  86,  97, 120, KB_KEY_CHAR, 'e', 'E', '3', '{', NULL },
    { 100,  86, 128, 120, KB_KEY_CHAR, 'r', 'R', '4', '}', NULL },
    { 131,  86, 159, 120, KB_KEY_CHAR, 't', 'T', '5', '#', NULL },
    { 162,  86, 190, 120, KB_KEY_CHAR, 'y', 'Y', '6', '%', NULL },
    { 193,  86, 221, 120, KB_KEY_CHAR, 'u', 'U', '7', '^', NULL },
    { 224,  86, 252, 120, KB_KEY_CHAR, 'i', 'I', '8', '*', NULL },
    { 255,  86, 283, 120, KB_KEY_CHAR, 'o', 'O', '9', '+', NULL },
    { 286,  86, 314, 120, KB_KEY_CHAR, 'p', 'P', '0', '=', NULL },

    /* Row 1: 9 keys (y = 123..157, h = 34, w = 28, step = 31) */
    {  22, 123,  50, 157, KB_KEY_CHAR, 'a', 'A', '-', '_', NULL },
    {  53, 123,  81, 157, KB_KEY_CHAR, 's', 'S', '/', '\\', NULL },
    {  84, 123, 112, 157, KB_KEY_CHAR, 'd', 'D', ':', '|', NULL },
    { 115, 123, 143, 157, KB_KEY_CHAR, 'f', 'F', ';', '~', NULL },
    { 146, 123, 174, 157, KB_KEY_CHAR, 'g', 'G', '(', '<', NULL },
    { 177, 123, 205, 157, KB_KEY_CHAR, 'h', 'H', ')', '>', NULL },
    { 208, 123, 236, 157, KB_KEY_CHAR, 'j', 'J', '$', '$', NULL },
    { 239, 123, 267, 157, KB_KEY_CHAR, 'k', 'K', '&', '&', NULL },
    { 270, 123, 298, 157, KB_KEY_CHAR, 'l', 'L', '@', '@', NULL },

    /* Row 2: Shift (w=36) + 7 chars (w=28) + Backspace (w=44) (y = 160..194) */
    {   7, 160,  43, 194, KB_KEY_SHIFT,     0,   0,   0,   0,  "SHF" },
    {  46, 160,  74, 194, KB_KEY_CHAR, 'z', 'Z', '.', '.', NULL },
    {  77, 160, 105, 194, KB_KEY_CHAR, 'x', 'X', ',', ',', NULL },
    { 108, 160, 136, 194, KB_KEY_CHAR, 'c', 'C', '?', '?', NULL },
    { 139, 160, 167, 194, KB_KEY_CHAR, 'v', 'V', '!', '!', NULL },
    { 170, 160, 198, 194, KB_KEY_CHAR, 'b', 'B', '\'', '\'', NULL },
    { 201, 160, 229, 194, KB_KEY_CHAR, 'n', 'N', '"', '"', NULL },
    { 232, 160, 260, 194, KB_KEY_CHAR, 'm', 'M', '-', '-', NULL },
    { 269, 160, 313, 194, KB_KEY_BACKSPACE, 0,   0,   0,   0,  "DEL" },

    /* Row 3: Bottom control bar (y = 197..231, h = 34) */
    {   7, 197,  51, 231, KB_KEY_MODE_NUM,  0,   0,   0,   0,  "123" },
    {  54, 197,  96, 231, KB_KEY_MODE_SYM,  0,   0,   0,   0,  "#+=" },
    {  99, 197, 201, 231, KB_KEY_SPACE, ' ', ' ', ' ', ' ', "Space" },
    { 204, 197, 254, 231, KB_KEY_CLEAR,     0,   0,   0,   0,  "Clear" },
    { 257, 197, 313, 231, KB_KEY_CONFIRM,   0,   0,   0,   0,  "Done" },

    /* Header actions: Mask/Show toggle inside input field + Cancel button [240,30,74,40] */
    { 194,  33, 232,  73, KB_KEY_TOGGLE_MASK, 0, 0,   0,   0,  "EYE" },
    { 240,  30, 314,  70, KB_KEY_CANCEL,      0, 0,   0,   0,  "Cancel" }
};

const keyboard_key_def_t *keyboard_get_key_defs(int *out_count)
{
    if (out_count) *out_count = KEYBOARD_TOTAL_KEYS;
    return s_keys;
}

int keyboard_hit_test(uint16_t x, uint16_t y)
{
    for (int i = 0; i < KEYBOARD_TOTAL_KEYS; i++) {
        if (x >= s_keys[i].x0 && x < s_keys[i].x1 &&
            y >= s_keys[i].y0 && y < s_keys[i].y1) {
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

void keyboard_toggle_numeric(keyboard_state_t *kb)
{
    if (!kb) return;
    kb->mode = (kb->mode == KB_MODE_NUMERIC) ? KB_MODE_LOWER : KB_MODE_NUMERIC;
}

void keyboard_toggle_symbols(keyboard_state_t *kb)
{
    if (!kb) return;
    kb->mode = (kb->mode == KB_MODE_SYMBOLS) ? KB_MODE_LOWER : KB_MODE_SYMBOLS;
}

void keyboard_toggle_shift(keyboard_state_t *kb)
{
    if (!kb) return;
    if (kb->mode == KB_MODE_LOWER) {
        kb->mode = KB_MODE_UPPER;
    } else if (kb->mode == KB_MODE_UPPER) {
        kb->mode = KB_MODE_LOWER;
    } else {
        kb->mode = KB_MODE_UPPER;
    }
}

void keyboard_toggle_mask(keyboard_state_t *kb)
{
    if (!kb || !kb->is_password) return;
    kb->mask_input = !kb->mask_input;
}
