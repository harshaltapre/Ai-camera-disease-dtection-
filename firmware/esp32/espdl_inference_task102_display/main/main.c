#include <stdio.h>
#include <string.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "esp_log.h"
#include "esp_system.h"
#include "esp_heap_caps.h"

#include "display_config.h"
#include "display_driver.h"
#include "touch_driver.h"
#include "display_test.h"

static const char *TAG = "main";

static void log_memory(const char *phase)
{
    size_t internal_free = heap_caps_get_free_size(MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
    size_t psram_free = heap_caps_get_free_size(MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
    ESP_LOGI(TAG, "[MEM] %s: free internal=%u B, free PSRAM=%u B",
             phase, (unsigned)internal_free, (unsigned)psram_free);
}

void app_main(void)
{
    printf("\n");
    ESP_LOGI(TAG, "==================================================");
    ESP_LOGI(TAG, "ESP32-S3 ST7789 + HR2046 TFT TOUCH BRING-UP FIRMWARE");
    ESP_LOGI(TAG, "Task 102 Hardware Diagnostic Build");
    ESP_LOGI(TAG, "==================================================");

    log_memory("Boot");

    // 1. Initialize Shared SPI Bus
    ESP_LOGI(TAG, "[DISPLAY] Starting TFT initialization");
    esp_err_t ret = display_spi_bus_init();
    if (ret != ESP_OK) {
        ESP_LOGE(TAG, "[DISPLAY] SPI bus initialization FAILED: %s", esp_err_to_name(ret));
        return;
    }
    ESP_LOGI(TAG, "[DISPLAY] SPI bus initialized");

    // 2. Initialize Backlight Control
    ret = display_backlight_init(true);
    if (ret != ESP_OK) {
        ESP_LOGW(TAG, "[DISPLAY] Backlight initialization returned: %s", esp_err_to_name(ret));
    } else {
        ESP_LOGI(TAG, "[DISPLAY] Backlight control initialized");
    }

    // 3. Initialize ST7789 Panel
    ret = display_panel_init();
    if (ret != ESP_OK) {
        ESP_LOGE(TAG, "[DISPLAY] ST7789 panel initialization FAILED: %s", esp_err_to_name(ret));
        return;
    }
    ESP_LOGI(TAG, "[DISPLAY] ST7789 panel initialized");

    // 4. Initialize HR2046 Touch Controller
    ESP_LOGI(TAG, "[TOUCH] HR2046 initialization started");
    ret = touch_driver_init();
    if (ret != ESP_OK) {
        ESP_LOGW(TAG, "[TOUCH] HR2046 touch controller initialization returned: %s", esp_err_to_name(ret));
    } else {
        ESP_LOGI(TAG, "[TOUCH] Touch controller initialized");
    }

    log_memory("Post-Init");

    // 5. Run Color-Bar and UI Diagnostic Test
    ESP_LOGI(TAG, "[DISPLAY] Color-bar test started");
    ret = display_run_color_bar_test();
    if (ret != ESP_OK) {
        ESP_LOGE(TAG, "[DISPLAY] Color-bar test FAILED: %s", esp_err_to_name(ret));
    } else {
        ESP_LOGI(TAG, "[DISPLAY] Color-bar test completed successfully");
    }

    // 6. Run 3x3 Touch Grid Physical Verification Screen
    ESP_LOGI(TAG, "[3x3 GRID] Launching 3x3 touch grid physical verification routine...");
    ret = display_run_3x3_grid_verification();
    if (ret != ESP_OK) {
        ESP_LOGE(TAG, "[3x3 GRID] Grid verification error: %s", esp_err_to_name(ret));
    } else {
        ESP_LOGI(TAG, "[3x3 GRID] Grid verification completed successfully");
    }

    ESP_LOGI(TAG, "[SYSTEM] DISPLAY & TOUCH READY");
    ESP_LOGI(TAG, "Entering continuous touch monitoring loop...");

    // 7. Interactive Touch Diagnostic Loop with Continuous IRQ Heartbeat
    touch_point_t tp;
    int touch_counter = 0;
    bool was_pressed = false;
    uint32_t loop_ticks = 0;

    while (1) {
        int irq_level = gpio_get_level(PIN_NUM_TOUCH_IRQ);

        /* Heartbeat every 50 iterations (~1 second at 20ms delay) */
        if ((loop_ticks % 50) == 0) {
            ESP_LOGI(TAG, "[TOUCH HEARTBEAT] GPIO3 (T_IRQ) level = %d (%s)",
                     irq_level, irq_level ? "IDLE / HIGH (Pen Up)" : "ACTIVE / LOW (Pen Down)");
        }
        loop_ticks++;

        if (irq_level == 0) { /* Active LOW pen-down */
            ret = touch_read_point(&tp);
            if (ret == ESP_OK && tp.is_pressed) {
                if (!was_pressed) {
                    touch_counter++;
                    ESP_LOGI(TAG, "[TOUCH #%d] PEN DOWN -> Screen: (%3d, %3d) | Raw ADC: (X=%4d, Y=%4d)",
                             touch_counter, tp.x, tp.y, tp.raw_x, tp.raw_y);

                    /* Update touch coordinates on screen */
                    char buf[48];
                    snprintf(buf, sizeof(buf), "Touch #%d: (%d, %d)", touch_counter, tp.x, tp.y);
                    display_fill_rect(20, 224, LCD_H_RES - 20, 238, 0x0825);
                    display_draw_string(20, 224, buf, COLOR_YELLOW, 0x0825, 1);

                    /* Draw touch crosshair */
                    display_draw_touch_marker(tp.x, tp.y, COLOR_RED);
                    was_pressed = true;
                }
            } else {
                /* Log if IRQ fired LOW but ADC read failed */
                if (!was_pressed) {
                    ESP_LOGW(TAG, "[TOUCH] IRQ is LOW but touch_read_point returned %s (raw_x=%u, raw_y=%u)",
                             esp_err_to_name(ret), tp.raw_x, tp.raw_y);
                }
            }
        } else {
            if (was_pressed) {
                ESP_LOGI(TAG, "[TOUCH] PEN UP");
                was_pressed = false;
            }
        }

        vTaskDelay(pdMS_TO_TICKS(20)); /* 50 Hz poll rate */
    }
}
