# PlantCare AI — Figma to Firmware Screen Mapping (Phase 4)

Audit of existing Task108 firmware (`firmware/esp32/espdl_inference_task108/`) mapped against the authoritative Figma design (`Ibmcypwyw4y13o9XPPDp5E`).

| Figma Frame(s) | Existing Task108 State / Screen | Mapping & Required Changes |
|---|---|---|
| `Boot`, `Boot ready`, `Boot hardware error` | `STATE_BOOT` (`ui_render_screen_boot`, `ui_render_boot_anim_step`) | Restyle to Figma `#F6F6EE` canvas, `#153E32` status bar, `PlantCare AI` title, `Initializing hardware` white row card, `#E1EEDF`/`#23744C` 6 px progress bar, and real module status. |
| `Home`, `Home offline` | `STATE_HOME` (`ui_render_screen_home`) | Replace MD3 2×2 crop grid with Figma `Ready for the field` / `Local AI · No internet required`, full-width `New scan` (`#23744C`), 2-col `History` + `Statistics` (`#E1EEDF`), 3-col bottom `Guide` / `Apps` / `Settings` (`#E1EEDF`). |
| `Main navigation` | *(New in Task109)* | Add `STATE_MAIN_NAV` ("Your applications") with `Treatment guide` and `File manager` rows + `Notifications` center button. |
| `Notifications`, `Notifications SD error`, `Notifications model warning` | *(New in Task109)* | Add `STATE_NOTIFICATIONS` reflecting live Wi-Fi, SD card, RTC/clock ("No clock available"), and model verification state. |
| `Scanner`, `Crop selector`, `Scan modes`, `Scan modes details` | `STATE_CROP_LOAD`, `STATE_MODE_SELECT`, `STATE_CAMERA_LIGHTING` | Implement Figma `Scanner` (`AI scanner` with live camera preview `[12,64,184,124]`, `Crop` `[204,64,104,40]`, `Standard` `[204,112,104,40]`, `Capture` `[88,200,140,40]`) plus `Crop selector` (Cotton active; Tomato/Chilli/Soybean clearly marked unsupported) and `Scan modes` (`Standard` active; Precision/Low-Light/Batch wired to real firmware support or marked unavailable). |
| `Validation quality/leaf/crop/accepted`, `Inference` | `STATE_CAPTURING`, `STATE_PROCESSING` | Align progress bar & stage labels (`Checking image quality` → `Detecting a leaf` → `Checking crop` → `Running local AI`) with real pipeline gates. |
| `Reject no leaf / non cotton / uncertain / dark / blurry / capture` | `STATE_REJECT` (`ui_render_screen_reject`) | Restyle rejection card with `#F9E6E2` / `#A52C30` alert styling and `Retry` (`[88,200,140,40]`) + `‹ Back` / `Home`. |
| `Diagnosis`, `Disease result`, `Result saved`, `Result save failed` | `STATE_RESULT` (`ui_render_screen_result`) | Match Figma `Diagnosis` layout: thumbnail `[12,64,92,108]`, crop badge, disease/healthy title, confidence %, `Guide` / `Save` / `New scan` action row `[12/116/216, 152]`, plus real SD save status feedback. |
| `Treatment`, `Treatment library`, `Treatment disease`, `Treatment management` | `STATE_TREATMENT_GUIDE` (`ui_render_screen_treatment_guide`) | Restyle to Figma `#F6F6EE` list/detail layout with `treatment_kb.c` real agronomy data. |
| `History`, `Record details`, `History filters`, `History empty/loading/error` | `STATE_HISTORY`, `STATE_HISTORY_DETAIL` | Match Figma `Inspection history` 2-row paginated list (`[12,66,296,44]`, `[12,114,296,44]`), `Filter / sort` center CTA, empty/error states, and `Record details` view. |
| `Statistics`, `Statistics distribution`, `Statistics empty` | `STATE_STATS` (`ui_render_screen_stats`) | Match Figma 3-card summary (`Total` `#153E32`, `Healthy` `#E1EEDF`, `Diseased` `#E1EEDF`), real counts from `history_stats.c`, and `Distribution` view. |
| `Settings 1`, `Settings 2`, `Settings 3` | `STATE_SETTINGS_HUB` (`ui_render_screen_settings_hub`) | Replace 3×3 MD3 grid with Figma's 3-page paginated Settings list (3 rows per page, `44 px` rows with `20 px` icons and `›` chevron, `Next`/`Prev` center button). |
| `Display`, `Display timeout`, `Display test`, `Display unavailable` | `STATE_SETTINGS_DISPLAY` | Match Figma Display settings layout, real LEDC backlight brightness controls. |
| `Language`, `Language Hindi`, `Language Marathi` | `STATE_SETTINGS_LANG` | Match Figma Language row/card selection wired to `i18n_set_language()`. |
| `Camera settings`, `Camera preview/capture/res/quality` | `STATE_SETTINGS_CAMERA`, `STATE_CAMERA_LIGHTING` | Match Figma Camera settings and truthful OV3660 status. |
| `AI management`, `AI metadata/validation/loading/validated/classes` | `STATE_SETTINGS_MODEL` | Match Figma AI management screens with real model SHA-256, size, and 5 Cotton classes. |
| `About` | `STATE_ABOUT` | Match Figma About screen with real firmware/hardware/PSRAM info. |
| `Wi-Fi disconnected/off/scanning/networks/no networks/selection/open/connecting/connected/details/failed`, `Hidden network`, `Saved networks/profile/forget` | `STATE_SETTINGS_WIFI` | Match Figma Wi-Fi list rows, truthful `wifi_manager.c` states, scan results, and saved profiles (max 4). |
| `Keyboard text/uppercase/password/revealed/numeric/symbols` | `STATE_SETTINGS_WIFI_KEYBOARD` (`mini_keyboard.c`) | Update `mini_keyboard.c` and renderer to exact Figma `28×34 px` keys, `3 px` gutters, `#FFFFFF` keys with `#D8DED3` border, `#E1EEDF` Cancel `[240,30,74,40]`, and input field `[6,30,228,46]`. |
| `Storage`, `Storage images/records/cleanup/delete confirm/empty/error/full` | `STATE_SETTINGS_STORAGE`, `STATE_SETTINGS_STORAGE_CONFIRM` | Match Figma Storage screens wired to `storage_manager.c` SD telemetry and safe cleanup confirmation. |
| `Diagnostics`, `Diagnostics memory/peripherals/system/running/success/failed` | `STATE_SETTINGS_DIAG`, `STATE_TEXT_DIAG` | Match Figma Diagnostics screens wired to real heap/PSRAM/peripheral checks. |
| `Touchscreen`, `Calibration 1–5`, `Calibration success/failed`, `Touch test` | `STATE_SETTINGS_TOUCH_TEST` | Match Figma Touch test + 5-point Calibration targets (`40×40` at `(0,0),(280,0),(280,200),(0,200),(140,100)`). |

