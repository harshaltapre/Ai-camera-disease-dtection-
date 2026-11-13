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
#define LCD_PIXEL_CLOCK_HZ     (20 * 1000 * 1000) /* Conservative 20 MHz SPI clock */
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

/* UI Theme Colors (Material Design 3 Light Palette - RGB565) */
#define COLOR_MD_BG            0xFFDF  /* #F8F9FA Light background */
#define COLOR_MD_SURFACE       0xFFFF  /* #FFFFFF Elevated card surface */
#define COLOR_MD_SURFACE_ALT   0xF79E  /* #F1F3F4 Subtle gray pill/track */
#define COLOR_MD_OUTLINE       0xDEFC  /* #DADCE0 Hairline card border */
#define COLOR_MD_OUTLINE_SOFT  0xEF5D  /* #E8EAED Soft divider/shadow */
#define COLOR_MD_PRIMARY       0x1B9D  /* #1A73E8 Google Blue primary */
#define COLOR_MD_PRIMARY_DARK  0x12B6  /* #1557B0 Pressed primary */
#define COLOR_MD_PRIMARY_CONT  0xD71F  /* #D2E3FC Active nav pill */
#define COLOR_MD_PRIMARY_TINT  0xEF9F  /* #E8F0FE Soft blue tint */
#define COLOR_MD_TEXT_MAIN     0x2104  /* #202124 Deep charcoal text */
#define COLOR_MD_TEXT_SUB      0x5B0D  /* #5F6368 Secondary slate text */
#define COLOR_MD_GREEN         0x1C67  /* #1E8E3E Semantic success */
#define COLOR_MD_GREEN_CONT    0xE7BD  /* #E6F4EA Success container */
#define COLOR_MD_ORANGE        0xE3A0  /* #E37400 Semantic warning */
#define COLOR_MD_ORANGE_CONT   0xFFBC  /* #FEF7E0 Warning container */
#define COLOR_MD_RED           0xD984  /* #D93025 Semantic error */
#define COLOR_MD_PRIMARY_LIGHT COLOR_MD_PRIMARY_TINT
#define COLOR_MD_GREEN_LIGHT   COLOR_MD_GREEN_CONT
#define COLOR_MD_ORANGE_LIGHT  COLOR_MD_ORANGE_CONT
#define COLOR_MD_RED_LIGHT     COLOR_MD_RED_CONT
#define COLOR_MD_RED_CONT      0xFF5C  /* #FCE8E6 Error container */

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
