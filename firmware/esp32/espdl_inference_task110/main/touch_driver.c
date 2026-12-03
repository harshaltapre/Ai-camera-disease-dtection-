#include "touch_driver.h"
#include <string.h>
#include "driver/gpio.h"
#include "driver/spi_master.h"
#include "esp_log.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

static const char *TAG = "touch_driver";

static spi_device_handle_t s_touch_spi_handle = NULL;
static bool s_touch_initialized = false;

/*
 * Calibrated parameters for 2.4" ST7789 320x240 landscape + HR2046 resistive touch.
 * Derived from Task 102 5-point calibration report:
 * - Horizontal target span: 270 px, raw Y span: 3120 counts -> 11.556 counts/px
 *   Extrapolated X=0: 3858 counts; X=319: 172 counts
 * - Vertical target span: 190 px, raw X span: 2866.5 counts -> 15.087 counts/px
 *   Extrapolated Y=0: 3835 counts; Y=239: 229 counts
 * Since swap_xy is true:
 *   Screen X is mapped from raw Y (min=172, max=3858, inverted)
 *   Screen Y is mapped from raw X (min=229, max=3835, inverted)
 */
static touch_calibration_t s_cal = {
    .x_min = 172,      /* Raw Y min (at Screen X = 319) */
    .x_max = 3858,     /* Raw Y max (at Screen X = 0)   */
    .y_min = 229,      /* Raw X min (at Screen Y = 239) */
    .y_max = 3835,     /* Raw X max (at Screen Y = 0)   */
    .swap_xy = true,   /* Screen X mapped from Raw Y, Screen Y from Raw X */
    .invert_x = true,  /* Raw Y decreases as Screen X increases */
    .invert_y = true,  /* Raw X decreases as Screen Y increases */
};

esp_err_t touch_driver_init(void)
{
    if (s_touch_initialized) {
        ESP_LOGW(TAG, "Touch driver already initialized");
        return ESP_OK;
    }

    ESP_LOGI(TAG, "Initializing HR2046 touch controller: CS=GPIO%d, IRQ=GPIO%d, Clock=%d Hz",
             PIN_NUM_TOUCH_CS, PIN_NUM_TOUCH_IRQ, TOUCH_SPI_CLOCK_HZ);

    /* Configure IRQ pin with internal pull-up */
    gpio_config_t irq_config = {
        .pin_bit_mask = 1ULL << PIN_NUM_TOUCH_IRQ,
        .mode = GPIO_MODE_INPUT,
        .pull_up_en = GPIO_PULLUP_ENABLE,
        .pull_down_en = GPIO_PULLDOWN_DISABLE,
        .intr_type = GPIO_INTR_DISABLE,
    };
    esp_err_t ret = gpio_config(&irq_config);
    if (ret != ESP_OK) {
        ESP_LOGE(TAG, "Failed to configure Touch IRQ pin: %s", esp_err_to_name(ret));
        return ret;
    }

    /* Add HR2046 as a device on the shared SPI bus (LCD_HOST) */
    spi_device_interface_config_t devcfg = {
        .clock_speed_hz = TOUCH_SPI_CLOCK_HZ,
        .mode = 0,                         /* SPI mode 0 */
        .spics_io_num = PIN_NUM_TOUCH_CS,  /* Dedicated Touch CS pin */
        .queue_size = 3,
        .flags = 0,
    };

    ret = spi_bus_add_device(LCD_HOST, &devcfg, &s_touch_spi_handle);
    if (ret != ESP_OK) {
        ESP_LOGE(TAG, "Failed to add touch device to SPI bus: %s", esp_err_to_name(ret));
        return ret;
    }

    s_touch_initialized = true;
    vTaskDelay(pdMS_TO_TICKS(10));
    /* Arm HR2046 PENIRQ (PD1:PD0 = 00) on cold power-on so touch works without manual reset */
    (void)touch_read_raw_channel(CMD_READ_X);
    (void)touch_read_raw_channel(CMD_READ_Y);
    ESP_LOGI(TAG, "HR2046 touch controller initialized successfully (Calibrated: X[%d..%d], Y[%d..%d], IRQ=%d)",
             s_cal.x_min, s_cal.x_max, s_cal.y_min, s_cal.y_max,
             gpio_get_level(PIN_NUM_TOUCH_IRQ));
    return ESP_OK;
}

bool touch_is_pressed(void)
{
    /* T_IRQ is active LOW when pen/touch is detected */
    return (gpio_get_level(PIN_NUM_TOUCH_IRQ) == 0);
}

uint16_t touch_read_raw_channel(uint8_t cmd)
{
    if (!s_touch_spi_handle) {
        return 0;
    }

    uint8_t tx_data[3] = {cmd, 0x00, 0x00};
    uint8_t rx_data[3] = {0x00, 0x00, 0x00};

    spi_transaction_t t = {
        .length = 24,       /* 3 bytes * 8 bits */
        .tx_buffer = tx_data,
        .rx_buffer = rx_data,
    };

    esp_err_t ret = spi_device_polling_transmit(s_touch_spi_handle, &t);
    if (ret != ESP_OK) {
        return 0;
    }

    /*
     * 12-bit result is contained in bit 14 down to bit 3 of the 24-bit response:
     * rx_data[1] carries upper 7 bits, rx_data[2] carries lower 5 bits.
     */
    uint16_t val = ((rx_data[1] << 8) | rx_data[2]) >> 3;
    return (val & 0x0FFF);
}

/* Median-filter 7 consecutive readings to eliminate mechanical switch bounce and noise */
#define TOUCH_FILTER_SAMPLES 7
static uint16_t touch_read_filtered(uint8_t cmd)
{
    uint16_t samples[TOUCH_FILTER_SAMPLES];
    for (int i = 0; i < TOUCH_FILTER_SAMPLES; i++) {
        samples[i] = touch_read_raw_channel(cmd);
    }

    /* Simple insertion/bubble sort */
    for (int i = 0; i < TOUCH_FILTER_SAMPLES - 1; i++) {
        for (int j = i + 1; j < TOUCH_FILTER_SAMPLES; j++) {
            if (samples[i] > samples[j]) {
                uint16_t tmp = samples[i];
                samples[i] = samples[j];
                samples[j] = tmp;
            }
        }
    }

    return samples[TOUCH_FILTER_SAMPLES / 2]; /* Return median */
}

esp_err_t touch_read_point(touch_point_t *point)
{
    if (!s_touch_initialized || !point) {
        return ESP_ERR_INVALID_STATE;
    }

    if (!touch_is_pressed()) {
        point->is_pressed = false;
        return ESP_ERR_NOT_FOUND;
    }

    uint16_t raw_x = 0;
    uint16_t raw_y = 0;
    if (spi_device_acquire_bus(s_touch_spi_handle, portMAX_DELAY) == ESP_OK) {
        raw_x = touch_read_filtered(CMD_READ_X);
        raw_y = touch_read_filtered(CMD_READ_Y);
        spi_device_release_bus(s_touch_spi_handle);
    } else {
        raw_x = touch_read_filtered(CMD_READ_X);
        raw_y = touch_read_filtered(CMD_READ_Y);
    }

    /* Verify if reading is in plausible ADC range */
    if (raw_x < 20 || raw_x > 4075 || raw_y < 20 || raw_y > 4075) {
        ESP_LOGW(TAG, "Touch out of range: raw=(%u, %u)", (unsigned)raw_x, (unsigned)raw_y);
        point->is_pressed = false;
        return ESP_ERR_INVALID_RESPONSE;
    }

    point->raw_x = raw_x;
    point->raw_y = raw_y;
    point->is_pressed = true;

    /* Apply calibration & coordinate transformation */
    uint16_t tx = raw_x;
    uint16_t ty = raw_y;

    if (s_cal.swap_xy) {
        uint16_t tmp = tx;
        tx = ty;
        ty = tmp;
    }

    /* Clamp to calibration limits */
    if (tx < s_cal.x_min) tx = s_cal.x_min;
    if (tx > s_cal.x_max) tx = s_cal.x_max;
    if (ty < s_cal.y_min) ty = s_cal.y_min;
    if (ty > s_cal.y_max) ty = s_cal.y_max;

    /* Map to display width (LCD_H_RES) */
    uint32_t screen_x = (uint32_t)(tx - s_cal.x_min) * (LCD_H_RES - 1) / (s_cal.x_max - s_cal.x_min);
    uint32_t screen_y = (uint32_t)(ty - s_cal.y_min) * (LCD_V_RES - 1) / (s_cal.y_max - s_cal.y_min);

    if (s_cal.invert_x) {
        screen_x = (LCD_H_RES - 1) - screen_x;
    }
    if (s_cal.invert_y) {
        screen_y = (LCD_V_RES - 1) - screen_y;
    }

    point->x = (uint16_t)screen_x;
    point->y = (uint16_t)screen_y;

    return ESP_OK;
}

void touch_set_calibration(const touch_calibration_t *cal)
{
    if (cal) {
        memcpy(&s_cal, cal, sizeof(touch_calibration_t));
    }
}

void touch_get_calibration(touch_calibration_t *cal)
{
    if (cal) {
        memcpy(cal, &s_cal, sizeof(touch_calibration_t));
    }
}
