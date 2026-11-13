# PlantCare AI — Figma Design Tokens (Phase 3)

Extracted from Figma file `Ibmcypwyw4y13o9XPPDp5E` (`01 · Brand identity & design tokens`, `08 · Components & interaction states`, `10 · Developer handoff`).

---

## 1. Color Palette (Exact HEX & RGB565)

| Token Name | HEX | RGB (8-bit) | RGB565 (Big-Endian) | Semantic Role |
|---|---|---|---|---|
| `forest` | `#153E32` | `(21, 62, 50)` | `0x11E6` | Status bar background, dark stat card (`Total`), camera label backing |
| `green` | `#23744C` | `(35, 116, 76)` | `0x23A9` | Primary CTA buttons, progress fill, active accents, chevron `›` |
| `mint` | `#E1EEDF` | `(225, 238, 223)` | `0xE77B` | Secondary buttons, Back/Home nav buttons, progress track, Secondary stat cards |
| `canvas` | `#F6F6EE` | `(246, 246, 238)` | `0xF7BD` | Main screen background |
| `white` | `#FFFFFF` | `(255, 255, 255)` | `0xFFFF` | List row cards, keyboard keys, input fields, primary button text |
| `ink` | `#19372C` | `(25, 55, 44)` | `0x19A5` | Primary headings, body text, secondary button text, keyboard glyphs |
| `muted` | `#52665A` | `(82, 102, 90)` | `0x532B` | Subtitles, secondary captions, metadata labels |
| `line` | `#D8DED3` | `(216, 222, 211)` | `0xDEFA` | Keyboard key borders, subtle dividers |
| `red` | `#A52C30` | `(165, 44, 48)` | `0xA166` | Danger actions, error text, rejection highlights |
| `rose` | `#F9E6E2` | `(249, 230, 226)` | `0xFF3C` | Error/alert container background |
| `amber` | `#78500B` | `(120, 80, 11)` | `0x7A81` | Warning text, caution labels |
| `sand` | `#F9EDCF` | `(249, 237, 207)` | `0xFF79` | Warning container background |
| `disabled` | `#E4E6DF` | `(228, 230, 223)` | `0xE73B` | Disabled button/control surface |

---

## 2. Typography

- **Primary Font Family:** `Inter` (firmware uses crisp pre-rendered ASCII bitmap glyphs scaled to match hierarchy; no web fonts).
- **Indic Font Family:** `IBM Plex Sans Devanagari` for Hindi (`hi`) and Marathi (`mr`), pre-rasterized in `i18n_data.c`.

| Role | Figma Size / Line Height | Weight | Firmware Mapping |
|---|---|---|---|
| Screen Title | `18 px / 23 px` | SemiBold (600) | Scale 2 (`16 px` height) at `(12, 33)` |
| Body & Actions | `14 px / 18 px` | Regular (400) / SemiBold (600) | Scale 1–2 (`8–16 px` height) |
| Status & Captions | `12 px / 15 px` | Medium (500) / SemiBold (600) | Scale 1 (`8 px` height) |
| Large Stat Number | `28 px / 35 px` | SemiBold (600) | Scale 3 (`24 px` height) |
| Keyboard Key Glyph | `15 px / 19 px` | Medium (500) | Scale 2 (`16 px` height) centered in `28×34` key |

---

## 3. Layout Grid & Geometry

- **Screen Size:** `320 × 240 px` Landscape.
- **Base Grid:** `4 px`.
- **Content Inset:** `12 px` left/right (`x = 12`, `width = 296`).
- **Status Bar:** `x = 0, y = 0, w = 320, h = 24` (`#153E32`).
  - Left title (`PlantCare AI` or `‹ Cancel`): `x = 10, y = 4`.
  - Status glyph (`16 × 16`): `x = 164, y = 4`.
  - Status label (`Wi-Fi off` / `Connected` / `Scanning` / `Connecting` / `Warning`): `x = 186, y = 4`.
- **Screen Title:** `x = 12, y = 33, w = 296, h = 23`.
- **Content Area:** `y = 62..192` (`x = 12, w = 296`).
- **Bottom Navigation / Action Bar (`y = 200..240`):**
  - `‹ Back`: `[8, 200, 76, 40]` (`#E1EEDF`, `#19372C`).
  - Primary Center CTA: `[88, 200, 140, 40]` (`#23744C`, `#FFFFFF`).
  - `Home`: `[236, 200, 76, 40]` (`#E1EEDF`, `#19372C`).
  - Home Screen 3-tab bottom bar (`y = 192`): `Guide [8, 192, 96, 40]`, `Apps [112, 192, 96, 40]`, `Settings [216, 192, 96, 40]`.
- **Corner Radius:** `8 px` for buttons, cards, list rows, and keyboard keys; `3 px` for progress bars and camera badge backings; `6 px` for keyboard input field.
- **List Row:** `296 × 44 px`, `#FFFFFF` fill, `8 px` radius, title at `(10, 4)`, subtitle at `(10, 24)`, optional `20×20` icon at `(10, 12)` (shifting text to `x = 38`), `›` chevron at `(276, 10)` in `#23744C`.

---

## 4. Keyboard Geometry (`2:1865`)

- **Input Field:** `[6, 30, 228, 46]`, `#FFFFFF`, radius `6 px`.
- **Cancel Button:** `[240, 30, 74, 40]`, `#E1EEDF`, radius `8 px`.
- **Key Dimensions:** `28 × 34 px`, `3 px` horizontal/vertical gutters, `#FFFFFF` fill, `1 px` `#D8DED3` border, `8 px` radius.
- **Row 1 (`y = 86`):** 10 keys starting `x = 7`, step `31 px` (`7, 38, 69, 100, 131, 162, 193, 224, 255, 286`).
- **Row 2 (`y = 123`):** 9 keys starting `x = 22`, step `31 px` (`22, 53, 84, 115, 146, 177, 208, 239, 270`).
- **Row 3 (`y = 160`):** Shift (`w=36` at `x=7`), 7 letters (`x=46..232`, step `31 px`), Backspace (`w=44` at `x=269`).
- **Row 4 (`y = 197`):** `123` (`[7,197,44,34]`), `#+=` (`[54,197,42,34]`), `Space` (`[99,197,102,34]`), `Clear` (`[204,197,50,34]`), `Done` (`[257,197,56,34]`).

