# PlantCare AI — Figma Design Inventory (Phase 1 & Phase 2 Audit)

**Authoritative Figma Source:** `https://www.figma.com/design/Ibmcypwyw4y13o9XPPDp5E/Untitled?node-id=2-50&m=dev&t=w61H5RyiFXEnyskL-1`  
**File Key:** `Ibmcypwyw4y13o9XPPDp5E`  
**Page:** `0:1` — `PlantCare AI · OS design & prototype`

---

## 1. Page & Section Structure

The Figma document contains **1 page** (`0:1: PlantCare AI · OS design & prototype`) organized into **10 canvas sections**:

| Section ID | Section Name | Contents Summary | Resolution |
|---|---|---|---|
| `2:43` | `01 · Brand identity & design tokens` | Identity board (`2:139`, 1840×920), Leaf mark (`2:3`, 64×64), Sample cotton image (`2:176`, 320×240) | 320×240 (sample) |
| `2:44` | `02 · Main OS screens` | 9 OS screens (Boot, Home, Main navigation, Notifications, offline/error variants) | **320 × 240** |
| `2:45` | `03 · AI scanner & diagnosis` | 23 screens (Scanner, Crop selector, Scan modes, 4 Validation stages, Inference, 6 Reject states, Diagnosis/Disease result, Save states, Treatment/Guide) | **320 × 240** |
| `2:46` | `04 · History & statistics` | 9 screens (History, Record details, Filters, Empty/Loading/Error, Statistics, Distribution, Empty) | **320 × 240** |
| `2:47` | `05 · Settings hub & subpages` | 22 screens (Settings 1/2/3, Display/Timeout/Test/Unavailable, Language EN/HI/MR, Camera settings/Preview/Capture/Res/Quality, AI management/Metadata/Validation/Loading/Validated/Classes, About) | **320 × 240** |
| `2:48` | `06 · Wi-Fi & keyboard` | 29 screens (Wi-Fi disconnected/off/scanning/networks/empty/selection/open/connecting/connected/details/errors, Hidden network/security, Saved networks/profile/full/forget/empty, 10 Keyboard variants) | **320 × 240** |
| `2:49` | `07 · Storage & device diagnostics` | 27 screens (Storage, Images, Image, Records, JSON, Cleanup, Delete confirm/success, Empty/Error/Full; Diagnostics, Memory, Peripherals, System, Running/Success/Failed; Touchscreen, Calibration 1–5, Cal success/failed, Touch test) | **320 × 240** |
| `2:50` | `08 · Components & interaction states` | Component library & state variants (Button, Status bar, Keyboard key, Header, Cards, Alerts, Dialog, Badges, Progress, Toggle states, Selection row states) | Component sheet |
| `2:51` | `09 · Interactive prototype` | 33 `Demo · *` prototype flow frames | **320 × 240** |
| `2:52` | `10 · Developer handoff` | Engineering contract (`3:7058`), Runtime state machines (`3:7077`), Per-screen measurements & navigation manifest (`3:7081`), Agronomy & calibration addendum (`3:7702`) | Documentation |

**Total unique 320 × 240 OS screen frames (Sections 02–07):** **119 frames** (plus 33 prototype frames in Section 09).

---

## 2. Hardware Compatibility Audit (Phase 2)

Target hardware: **ESP32-S3**, **OV3660**, **ST7789 TFT (320 × 240 landscape)**, **HR2046 resistive touchscreen**, **microSD**, **ESP-IDF 5.5.6**, **8 MB PSRAM**.

| Audit Criterion | Figma Specification | Hardware Compatibility | Notes / Adaptation |
|---|---|---|---|
| **Display Resolution** | Every OS screen is natively **320 × 240 px landscape** | **100% Native Match** | No scaling or breakpoint adaptation required. |
| **Color Format** | 12-color semantic palette (`#153E32`, `#23744C`, `#E1EEDF`, `#F6F6EE`, `#FFFFFF`, `#19372C`, `#52665A`, `#D8DED3`, `#A52C30`, `#F9E6E2`, `#78500B`, `#F9EDCF`, `#E4E6DF`) | **RGB565 Compatible** | Direct RGB565 conversion with byte-swap for ST7789 SPI DMA. |
| **Touch Targets** | Standard buttons `40 px` high, list rows `44 px` high; half-open `[x, x+w), [y, y+h)` hitboxes | **Compatible** | Meets resistive touch ergonomics. |
| **Keyboard Keys** | `28 × 34 px` keys with `3 px` gutters | **Stylus-first exception** | Explicitly noted in Figma (`2:173` & `3:7066`). Debounce until release with immediate pressed feedback. |
| **Typography** | `Inter` (18/23 Titles, 14/18 Body & actions, 12/15 Status/captions); `IBM Plex Sans Devanagari` for HI/MR | **Adaptable** | Firmware uses crisp 8×8 / scaled bitmap ASCII glyphs + pre-rasterized Devanagari bitmaps (`i18n_data.c`). No web fonts. |
| **Icons & Leaf Mark** | 20 px outline icons (1.7 px stroke), 16 px status icons, Leaf mark | **Adaptable** | Pre-rasterized/vector-primitive monochrome bitmaps in firmware (no runtime SVG/cloud loading). |
| **Calibration Screen** | Targets at `(0,0)`, `(280,0)`, `(280,200)`, `(0,200)`, center `(140,100)` (`40×40`), Cancel `(88,152,144,40)` | **Compatible** | Supersedes earlier calibration cards per addendum `3:7705`. |
| **Runtime Truthfulness** | Battery & clock omitted until telemetry exists; Cotton-only verified model; unimplemented modes disabled | **Enforced** | Matches actual hardware (no battery ADC/RTC, Cotton INT8 model only, no LED flash on MB0184). |

---

## 3. Complete Screen Inventory by Section

### Section `02 · Main OS screens` (`2:44`) — 9 frames
- `2:177` `Boot`
- `2:194` `Boot ready`
- `2:210` `Boot hardware error`
- `2:226` `Home`
- `2:248` `Main navigation`
- `2:267` `Notifications`
- `2:284` `Notifications SD error`
- `2:298` `Notifications model warning`
- `2:312` `Home offline`

### Section `03 · AI scanner & diagnosis` (`2:45`) — 23 frames
- `2:325` `Scanner`, `2:343` `Crop selector`, `2:358` `Scan modes`, `2:375` `Scan modes details`
- `2:386` `Validation quality`, `2:401` `Validation leaf`, `2:416` `Validation crop`, `2:431` `Validation accepted`, `2:446` `Inference`
- `2:461` `Reject no leaf`, `2:477` `Reject non cotton`, `2:493` `Reject uncertain`, `2:509` `Reject dark`, `2:525` `Reject blurry`, `2:541` `Reject capture`
- `2:557` `Diagnosis`, `2:577` `Disease result`, `2:593` `Result saved`, `2:609` `Result save failed`
- `2:625` `Treatment`, `2:637` `Treatment library`, `2:654` `Treatment disease`, `2:669` `Treatment management`

### Section `04 · History & statistics` (`2:46`) — 9 frames
- `2:680` `History`, `2:699` `Record details`, `2:713` `History filters`, `2:732` `History empty`, `2:744` `History loading`, `2:756` `History error`
- `2:769` `Statistics`, `2:790` `Statistics distribution`, `2:804` `Statistics empty`

### Section `05 · Settings hub & subpages` (`2:47`) — 22 frames
- `2:816` `Settings 1`, `2:845` `Settings 2`, `2:874` `Settings 3`
- `2:903` `Display`, `2:922` `Display unavailable`, `2:936` `Display timeout`, `2:950` `Display test`
- `2:965` `Language`, `2:986` `Language Hindi`, `2:997` `Language Marathi`
- `2:1008` `Camera settings`, `2:1029` `Camera preview`, `2:1040` `Camera capture`, `2:1057` `Camera resolution`, `2:1068` `Camera quality`
- `2:1082` `AI management`, `2:1103` `AI metadata`, `2:1114` `AI validation`, `2:1130` `AI loading`, `2:1142` `AI validated`, `2:1156` `AI classes`
- `2:1167` `About`

### Section `06 · Wi-Fi & keyboard` (`2:48`) — 29 frames
- `2:1570` `Wi-Fi disconnected`, `2:1589` `Wi-Fi off`, `2:1603` `Wi-Fi scanning`, `2:1617` `Wi-Fi networks`, `2:1638` `Wi-Fi no networks`
- `2:1652` `Network selection`, `2:1668` `Open network`, `2:1683` `Wi-Fi connecting`, `2:1697` `Wi-Fi connected`, `2:1715` `Wi-Fi details`
- `2:1725` `Wi-Fi incorrect password`, `2:1740` `Wi-Fi failed`, `2:1755` `Hidden network`, `2:1774` `Hidden security`
- `2:1791` `Saved networks`, `2:1810` `Saved profile`, `2:1827` `Profiles full`, `2:1839` `Forget confirmation`, `2:1853` `Saved empty`
- `2:1865` `Keyboard text`, `2:1940` `Keyboard uppercase`, `2:2015` `Keyboard password`, `2:2090` `Keyboard revealed`, `2:2165` `Keyboard numeric`, `2:2242` `Keyboard symbols`, `2:2317` `Keyboard password filled`, `3:6236` `Keyboard password uppercase`, `3:6275` `Keyboard password numeric`, `3:6315` `Keyboard password symbols`

### Section `07 · Storage & device diagnostics` (`2:49`) — 27 frames
- `2:1177` `Storage`, `2:1196` `Storage images`, `2:1213` `Storage image`, `2:1225` `Storage records`, `2:1242` `Record JSON`
- `2:1252` `Storage cleanup`, `2:1266` `Delete confirmation`, `2:1280` `Delete success`, `2:1293` `Storage empty`, `2:1305` `Storage error`, `2:1321` `Storage full`
- `2:1336` `Diagnostics`, `2:1357` `Diagnostics memory`, `2:1369` `Diagnostics peripherals`, `2:1381` `Diagnostics system`, `2:1393` `Diagnostics running`, `2:1404` `Diagnostics success`, `2:1418` `Diagnostics failed`
- `2:1433` `Touchscreen`, `2:1450`–`2:1498` `Calibration 1–5`, `2:1510` `Calibration success`, `2:1525` `Calibration failed`, `2:1540` `Touch test`

