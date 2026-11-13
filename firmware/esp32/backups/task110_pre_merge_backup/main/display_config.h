#ifndef DISPLAY_CONFIG_H
#define DISPLAY_CONFIG_H

#include "driver/gpio.h"
#include "esp_lcd_types.h"

#ifdef __cplusplus
extern "C" {
#endif

/*
 * ==============================================================================
 * 1. HARDWARE SPI BUS PIN CONFIGURATION (Shared SPI: SPI2_HOST / FSPI)
 * ==============================================================================
 */
#define LCD_HOST               SPI2_HOST

#define PIN_NUM_LCD_SCK        GPIO_NUM_21  /* Shared SPI Clock (Display + Touch) */
#define PIN_NUM_LCD_MOSI       GPIO_NUM_1   /* Shared SPI MOSI  (Display + Touch DIN) */
#define PIN_NUM_LCD_MISO       GPIO_NUM_14  /* Shared SPI MISO  (Display + Touch DO) */

/*
 * ==============================================================================
 * 2. ST7789 TFT DISPLAY CONTROL PINS
 * ==============================================================================
 */
#define PIN_NUM_LCD_CS         GPIO_NUM_42  /* TFT Dedicated Chip Select (Active LOW) */
#define PIN_NUM_LCD_DC         GPIO_NUM_2   /* TFT Data / Command Select */
#define PIN_NUM_LCD_RST        GPIO_NUM_41  /* TFT Hardware Reset (Active LOW) */
#define PIN_NUM_LCD_BCKL       GPIO_NUM_47  /* TFT Backlight Control Pin */

#define LCD_BCKL_ON_LEVEL      1            /* 1 = Active HIGH, 0 = Active LOW */
#define LCD_BCKL_ENABLE_CTRL   1            /* 1 = Driven by GPIO, 0 = Disabled/Safely High-Z */

/*
 * ==============================================================================
 * 3. HR2046 / XPT2046 TOUCH CONTROLLER PINS
 * ==============================================================================
 */
#define PIN_NUM_TOUCH_CS       GPIO_NUM_48  /* Touch Dedicated Chip Select (Active LOW) */
#define PIN_NUM_TOUCH_IRQ      GPIO_NUM_3   /* Touch Pen Interrupt (Active LOW, pull-up) */

/*
 * ==============================================================================
 * 4. DISPLAY RESOLUTION & TIMING PARAMETERS
 * ==============================================================================
 */
#define LCD_PIXEL_CLOCK_HZ     (20 * 1000 * 1000) /* 20 MHz ST7789 SPI clock (PSRAM backbuffer batches DMA) */
#define TOUCH_SPI_CLOCK_HZ     (2 * 1000 * 1000)  /* 2 MHz clock for HR2046 touch */

#define LCD_H_RES              320          /* Landscape horizontal width */
#define LCD_V_RES              240          /* Landscape vertical height */

#define LCD_CMD_BITS           8
#define LCD_PARAM_BITS         8

/*
 * Color Definitions (RGB565 big-endian format)
 */
#define COLOR_BLACK            0x0000
#define COLOR_NAVY             0x000F
#define COLOR_DARKGREEN        0x03E0
#define COLOR_DARKCYAN         0x03EF
#define COLOR_MAROON           0x7800
#define COLOR_PURPLE           0x780F
#define COLOR_OLIVE            0x7BE0
#define COLOR_LIGHTGREY        0xC618
#define COLOR_DARKGREY         0x7BEF
#define COLOR_BLUE             0x001F
#define COLOR_GREEN            0x07E0
#define COLOR_CYAN             0x07FF
#define COLOR_RED              0xF800
#define COLOR_MAGENTA          0xF81F
#define COLOR_YELLOW           0xFFE0
#define COLOR_WHITE            0xFFFF
#define COLOR_ORANGE           0xFD20
#define COLOR_GREENYELLOW      0xAFE5

/* UI Theme Colors (Figma PlantCare AI Design System - RGB565) */
#define COLOR_FIGMA_FOREST     0x11E6  /* #153E32 Status bar, dark stat card */
#define COLOR_FIGMA_GREEN      0x23A9  /* #23744C Primary CTA, progress fill */
#define COLOR_FIGMA_MINT       0xE77B  /* #E1EEDF Secondary CTA, nav buttons, track */
#define COLOR_FIGMA_CANVAS     0xF7BD  /* #F6F6EE Main screen background */
#define COLOR_FIGMA_WHITE      0xFFFF  /* #FFFFFF List row cards, keys, input */
#define COLOR_FIGMA_INK        0x19A5  /* #19372C Primary headings & body text */
#define COLOR_FIGMA_MUTED      0x532B  /* #52665A Subtitles & captions */
#define COLOR_FIGMA_LINE       0xDEFA  /* #D8DED3 Key borders & dividers */
#define COLOR_FIGMA_RED        0xA166  /* #A52C30 Danger / error text */
#define COLOR_FIGMA_ROSE       0xFF3C  /* #F9E6E2 Error alert background */
#define COLOR_FIGMA_AMBER      0x7A81  /* #78500B Warning text */
#define COLOR_FIGMA_SAND       0xFF79  /* #F9EDCF Warning alert background */
#define COLOR_FIGMA_DISABLED   0xE73B  /* #E4E6DF Disabled surface */
#define COLOR_FIGMA_PRESSED    0x1AC7  /* #1A593A Pressed primary feedback */

/* Compatibility Aliases mapped to Figma Tokens */
#define COLOR_MD_BG            COLOR_FIGMA_CANVAS
#define COLOR_MD_SURFACE       COLOR_FIGMA_WHITE
#define COLOR_MD_SURFACE_ALT   COLOR_FIGMA_MINT
#define COLOR_MD_OUTLINE       COLOR_FIGMA_LINE
#define COLOR_MD_OUTLINE_SOFT  COLOR_FIGMA_LINE
#define COLOR_MD_PRIMARY       COLOR_FIGMA_GREEN
#define COLOR_MD_PRIMARY_DARK  COLOR_FIGMA_FOREST
#define COLOR_MD_PRIMARY_CONT  COLOR_FIGMA_MINT
#define COLOR_MD_PRIMARY_TINT  COLOR_FIGMA_MINT
#define COLOR_MD_TEXT_MAIN     COLOR_FIGMA_INK
#define COLOR_MD_TEXT_SUB      COLOR_FIGMA_MUTED
#define COLOR_MD_GREEN         COLOR_FIGMA_GREEN
#define COLOR_MD_GREEN_CONT    COLOR_FIGMA_MINT
#define COLOR_MD_ORANGE        COLOR_FIGMA_AMBER
#define COLOR_MD_ORANGE_CONT   COLOR_FIGMA_SAND
#define COLOR_MD_RED           COLOR_FIGMA_RED
#define COLOR_MD_PRIMARY_LIGHT COLOR_FIGMA_MINT
#define COLOR_MD_GREEN_LIGHT   COLOR_FIGMA_MINT
#define COLOR_MD_ORANGE_LIGHT  COLOR_FIGMA_SAND
#define COLOR_MD_RED_LIGHT     COLOR_FIGMA_ROSE
#define COLOR_MD_RED_CONT      COLOR_FIGMA_ROSE

/* Legacy Aliases (Preserved for compatibility) */
#define COLOR_BG_DARK          0x10A2
#define COLOR_PANEL_BG         0x2124
#define COLOR_HEADER_BG        0x0186
#define COLOR_ACCENT_GREEN     0x05E0
#define COLOR_ACCENT_RED       0xD082
#define COLOR_ACCENT_AMBER     0xFDA0
#define COLOR_BORDER_GRAY      0x5AEB

#ifdef __cplusplus
}
#endif

#endif // DISPLAY_CONFIG_H
