# Button GPIO Selection

## Status: PENDING USER CONFIRMATION

The button GPIO must be confirmed from available GPIOs on the Keyestudio MB0184 board.

## Already Used GPIOs

**Camera (OV3660):** 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 15, 16, 17, 18
**SD Card:** 38, 39, 40

## Available GPIO Candidates

Based on ESP32-S3-WROOM-1 pinout and avoiding conflicts:

- GPIO 14
- GPIO 19
- GPIO 20
- GPIO 21
- GPIO 35, 36, 37 (not 38, 39, 40 - used by SD)
- GPIO 41, 42

## Action Required

Please check:
1. Keyestudio MB0184 documentation for exposed pins
2. Physical pin header on your board
3. Confirm which GPIO is available

Once confirmed, update `config.h`:
```cpp
#define BUTTON_GPIO_NUM    XX  // Replace XX with confirmed GPIO
```

## Current Placeholder

I've set `BUTTON_GPIO_NUM = 14` as a placeholder in `config.h`. This is an example - please confirm if GPIO 14 is available on your board before using it.

## Button Wiring

Once GPIO is confirmed:
- Connect one side of button to selected GPIO
- Connect other side to GND
- Use internal pull-up resistor (already configured in code)
- Active-low logic (button press = LOW)
