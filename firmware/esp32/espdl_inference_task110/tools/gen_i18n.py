import json
import os
import subprocess
from PIL import Image

TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
MAIN_DIR = os.path.join(os.path.dirname(TOOLS_DIR), "main")
TRANS_JSON = os.path.join(TOOLS_DIR, "translations.json")
RASTER_DIR = os.path.join(TOOLS_DIR, "_raster_tmp")
PS1_SCRIPT = os.path.join(TOOLS_DIR, "rasterize_deva.ps1")

def main():
    subprocess.run([
        "powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
        "-File", PS1_SCRIPT, "-InputJson", TRANS_JSON, "-OutDir", RASTER_DIR
    ], check=True)

    with open(TRANS_JSON, "r", encoding="utf-8") as f:
        trans = json.load(f)

    keys = list(trans.keys())
    packed_bytes = bytearray()
    strips = {"hi": {}, "mr": {}}

    for key in keys:
        for lang in ("hi", "mr"):
            png_path = os.path.join(RASTER_DIR, f"{key}_{lang}.png")
            img = Image.open(png_path).convert("L")
            w, h = img.size
            # Trim trailing blank columns while keeping >= 4px
            px = img.load()
            max_x = 0
            for y in range(h):
                for x in range(w):
                    if px[x, y] < 180:
                        if x > max_x:
                            max_x = x
            w_trim = max(4, min(w, max_x + 2))
            row_bytes = (w_trim + 7) // 8
            offset = len(packed_bytes)
            for y in range(h):
                for xb in range(row_bytes):
                    b = 0
                    for bit in range(8):
                        xx = xb * 8 + bit
                        if xx < w_trim and px[xx, y] < 180:
                            b |= (1 << (7 - bit))
                    packed_bytes.append(b)
            strips[lang][key] = (offset, w_trim, h)

    # Write i18n_data.h
    h_lines = [
        "#pragma once",
        "#include <stdint.h>",
        "#include <stddef.h>",
        "",
        "typedef enum {",
        "    LANG_EN = 0,",
        "    LANG_HI = 1,",
        "    LANG_MR = 2,",
        "    LANG_COUNT = 3",
        "} i18n_lang_t;",
        "",
        "typedef enum {",
    ]
    for i, k in enumerate(keys):
        h_lines.append(f"    {k} = {i},")
    h_lines.extend([
        f"    STR_COUNT = {len(keys)}",
        "} i18n_str_id_t;",
        "",
        "typedef struct {",
        "    uint32_t offset;",
        "    uint16_t width;",
        "    uint8_t height;",
        "} i18n_bitmap_strip_t;",
        "",
        "extern const char * const kI18nUtf8[LANG_COUNT][STR_COUNT];",
        "extern const i18n_bitmap_strip_t kI18nDevaStrips[2][STR_COUNT];",
        "extern const uint8_t kI18nDevaBitmapData[];",
        "extern const size_t kI18nDevaBitmapDataSize;",
        ""
    ])
    with open(os.path.join(MAIN_DIR, "i18n_data.h"), "w", encoding="utf-8") as f:
        f.write("\n".join(h_lines))

    # Write i18n_data.c
    c_lines = [
        '#include "i18n_data.h"',
        "",
        "const char * const kI18nUtf8[LANG_COUNT][STR_COUNT] = {"
    ]
    for lang in ("en", "hi", "mr"):
        c_lines.append("    {")
        for k in keys:
            s = trans[k][lang].replace("\\", "\\\\").replace('"', '\\"')
            c_lines.append(f'        "{s}", /* {k} */')
        c_lines.append("    },")
    c_lines.append("};")
    c_lines.append("")
    c_lines.append("const i18n_bitmap_strip_t kI18nDevaStrips[2][STR_COUNT] = {")
    for lang in ("hi", "mr"):
        c_lines.append("    {")
        for k in keys:
            off, w, h = strips[lang][k]
            c_lines.append(f"        {{{off}u, {w}u, {h}u}}, /* {k} */")
        c_lines.append("    },")
    c_lines.append("};")
    c_lines.append("")
    c_lines.append(f"const size_t kI18nDevaBitmapDataSize = {len(packed_bytes)}u;")
    c_lines.append("const uint8_t kI18nDevaBitmapData[] = {")
    for i in range(0, len(packed_bytes), 16):
        chunk = ", ".join(f"0x{b:02X}" for b in packed_bytes[i:i+16])
        c_lines.append(f"    {chunk},")
    c_lines.append("};")
    c_lines.append("")
    with open(os.path.join(MAIN_DIR, "i18n_data.c"), "w", encoding="utf-8") as f:
        f.write("\n".join(c_lines))

    print(f"Generated i18n_data.h/.c: {len(keys)} keys, {len(packed_bytes)} bytes packed Devanagari bitmap data")

if __name__ == "__main__":
    main()
