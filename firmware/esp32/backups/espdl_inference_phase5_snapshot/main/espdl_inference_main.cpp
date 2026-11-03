#include "dl_model_base.hpp"
#include "driver/sdmmc_host.h"
#include "esp_heap_caps.h"
#include "esp_log.h"
#include "esp_rom_sys.h"
#include "esp_timer.h"
#include "esp_vfs_fat.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "sdmmc_cmd.h"

#include <cstdio>
#include <cstring>
#include <map>
#include <string>
#include <sys/stat.h>
#include <vector>

static const char *TAG = "espdl_inference";

static constexpr const char *kMountPoint = "/sdcard";
static constexpr const char *kModelPath =
    "/sdcard/plant_ai/model/cotton_disease_espdl_w8a8_optimized.espdl";

static constexpr int kBenchmarkWarmup = 3;
static constexpr int kBenchmarkIterations = 20;

// Keyestudio MB0184 onboard microSD slot (1-bit SDMMC)
static constexpr gpio_num_t kSdClk = GPIO_NUM_39;
static constexpr gpio_num_t kSdCmd = GPIO_NUM_38;
static constexpr gpio_num_t kSdD0 = GPIO_NUM_40;

static void log_memory(const char *stage)
{
    ESP_LOGI(TAG, "%s: free internal=%u B, free PSRAM=%u B",
             stage,
             (unsigned)heap_caps_get_free_size(MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT),
             (unsigned)heap_caps_get_free_size(MALLOC_CAP_SPIRAM));
}

static esp_err_t mount_sd(sdmmc_card_t **out_card)
{
    sdmmc_host_t host = SDMMC_HOST_DEFAULT();
    host.max_freq_khz = SDMMC_FREQ_DEFAULT;

    sdmmc_slot_config_t slot = SDMMC_SLOT_CONFIG_DEFAULT();
    slot.clk = kSdClk;
    slot.cmd = kSdCmd;
    slot.d0 = kSdD0;
    slot.width = 1;
    slot.flags = 0;

    esp_vfs_fat_mount_config_t mount_config = {};
    mount_config.format_if_mount_failed = false;
    mount_config.max_files = 5;
    mount_config.allocation_unit_size = 0;
    mount_config.disk_status_check_enable = false;
    mount_config.use_one_fat = false;

    esp_err_t err = esp_vfs_fat_sdmmc_mount(kMountPoint, &host, &slot, &mount_config, out_card);
    if (err != ESP_OK) {
        ESP_LOGE(TAG, "SD mount at %s failed: %s (no card inserted or not FAT32)", kMountPoint, esp_err_to_name(err));
        return err;
    }

    ESP_LOGI(TAG, "SD card mounted at %s", kMountPoint);
    sdmmc_card_print_info(stdout, *out_card);
    return ESP_OK;
}

static void log_tensors(const char *role, const std::map<std::string, dl::TensorBase *> &tensors)
{
    for (const auto &entry : tensors) {
        dl::TensorBase *tensor = entry.second;
        if (!tensor) {
            continue;
        }
        ESP_LOGI(TAG, "%s '%s': shape=%s dtype=%s exponent=%d bytes=%d",
                 role,
                 entry.first.c_str(),
                 dl::vector_to_string(tensor->get_shape()).c_str(),
                 tensor->get_dtype_string(),
                 tensor->get_exponent(),
                 tensor->get_bytes());
    }
}

static bool check_model_header()
{
    FILE *f = fopen(kModelPath, "rb");
    if (!f) {
        ESP_LOGE(TAG, "Cannot open %s", kModelPath);
        return false;
    }

    char magic[5] = {};
    size_t read = fread(magic, 1, 4, f);
    fclose(f);

    if (read != 4) {
        ESP_LOGE(TAG, "Model file shorter than 4 bytes");
        return false;
    }

    ESP_LOGI(TAG, "Model magic: '%s'", magic);
    if (strcmp(magic, "EDL2") != 0) {
        ESP_LOGW(TAG, "Expected EDL2 magic, got '%s'", magic);
    }
    return true;
}

static void idle_forever()
{
    while (true) {
        vTaskDelay(pdMS_TO_TICKS(1000));
    }
}

static void fill_deterministic_input(dl::TensorBase *input)
{
    auto *data = static_cast<int8_t *>(input->get_element_ptr());
    const int bytes = input->get_bytes();
    for (int i = 0; i < bytes; ++i) {
        data[i] = static_cast<int8_t>((i * 37 + 11) & 0xFF);
    }
}

static std::vector<int8_t> snapshot_output(dl::TensorBase *output)
{
    const auto *values = static_cast<const int8_t *>(output->get_element_ptr());
    return std::vector<int8_t>(values, values + output->get_bytes());
}

static void log_output_values(const char *stage, dl::TensorBase *output)
{
    if (!output || output->get_dtype() != dl::DATA_TYPE_INT8) {
        ESP_LOGW(TAG, "%s: output is missing or not int8; skipping value log", stage);
        return;
    }

    std::string text;
    const auto *values = static_cast<const int8_t *>(output->get_element_ptr());
    for (int i = 0; i < output->get_bytes(); ++i) {
        char item[8];
        snprintf(item, sizeof(item), "%s%d", i ? "," : "", (int)values[i]);
        text += item;
    }
    ESP_LOGI(TAG, "%s: output=[%s] exponent=%d", stage, text.c_str(), output->get_exponent());
}

static void benchmark_model(dl::Model *model)
{
    dl::TensorBase *input = model->get_input();
    dl::TensorBase *output = model->get_output();
    if (!input || !output) {
        ESP_LOGE(TAG, "Phase 5 benchmark skipped: model input/output tensor missing");
        return;
    }

    fill_deterministic_input(input);
    ESP_LOGI(TAG, "Phase 5: benchmark (%d warm-up + %d measured, single core)",
             kBenchmarkWarmup, kBenchmarkIterations);
    ESP_LOGI(TAG, "CPU frequency: %u MHz", (unsigned)esp_rom_get_cpu_ticks_per_us());

    for (int i = 0; i < kBenchmarkWarmup; ++i) {
        fill_deterministic_input(input);
        model->run(dl::RUNTIME_MODE_SINGLE_CORE);
        vTaskDelay(1);
    }

    const std::vector<int8_t> reference_output = snapshot_output(output);
    log_output_values("warm-up output", output);
    log_memory("before benchmark");

    int64_t min_us = -1;
    int64_t max_us = 0;
    int64_t total_us = 0;
    int output_variations = 0;

    for (int i = 0; i < kBenchmarkIterations; ++i) {
        // The memory planner reuses the graph input buffer as scratch once the
        // first layer has consumed it, so the input must be restored per run.
        fill_deterministic_input(input);

        int64_t start_us = esp_timer_get_time();
        model->run(dl::RUNTIME_MODE_SINGLE_CORE);
        int64_t elapsed_us = esp_timer_get_time() - start_us;

        if (min_us < 0 || elapsed_us < min_us) {
            min_us = elapsed_us;
        }
        if (elapsed_us > max_us) {
            max_us = elapsed_us;
        }
        total_us += elapsed_us;

        if (snapshot_output(output) != reference_output) {
            ++output_variations;
        }

        ESP_LOGI(TAG, "iteration %2d/%d: %lld us | free internal=%u B free PSRAM=%u B",
                 i + 1,
                 kBenchmarkIterations,
                 (long long)elapsed_us,
                 (unsigned)heap_caps_get_free_size(MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT),
                 (unsigned)heap_caps_get_free_size(MALLOC_CAP_SPIRAM));
        vTaskDelay(1);
    }

    log_output_values("final output", output);
    log_memory("after benchmark");
    ESP_LOGI(TAG, "Phase 5 summary: min=%.2f ms max=%.2f ms avg=%.2f ms throughput=%.1f FPS output_variations=%d",
             min_us / 1000.0f,
             max_us / 1000.0f,
             (total_us / (float)kBenchmarkIterations) / 1000.0f,
             1000000.0f * kBenchmarkIterations / (float)total_us,
             output_variations);
}

extern "C" void app_main(void)
{
    ESP_LOGI(TAG, "Phase 3: microSD mount and ESP-DL model load check");
    log_memory("boot");

    sdmmc_card_t *card = nullptr;
    if (mount_sd(&card) != ESP_OK) {
        idle_forever();
    }

    struct stat st = {};
    if (stat(kModelPath, &st) != 0) {
        ESP_LOGE(TAG, "Model file not found: %s", kModelPath);
        idle_forever();
    }
    ESP_LOGI(TAG, "Model file: %s (%ld bytes)", kModelPath, (long)st.st_size);

    if (!check_model_header()) {
        idle_forever();
    }

    log_memory("before model load");
    ESP_LOGI(TAG, "Loading model from SD card ...");

    const int64_t load_start_us = esp_timer_get_time();
    dl::Model *model = new dl::Model(kModelPath, fbs::MODEL_LOCATION_IN_SDCARD);
    if (!model || !model->get_input()) {
        ESP_LOGE(TAG, "Model load/build failed");
        idle_forever();
    }
    ESP_LOGI(TAG, "Model load time: %.2f ms", (esp_timer_get_time() - load_start_us) / 1000.0f);

    ESP_LOGI(TAG, "Model loaded: %u input(s), %u output(s)",
             (unsigned)model->get_inputs().size(),
             (unsigned)model->get_outputs().size());
    log_tensors("input", model->get_inputs());
    log_tensors("output", model->get_outputs());

    for (const auto &entry : model->get_memory_info()) {
        ESP_LOGI(TAG, "memory %-14s internal=%u B psram=%u B flash=%u B",
                 entry.first.c_str(),
                 (unsigned)entry.second.internal,
                 (unsigned)entry.second.psram,
                 (unsigned)entry.second.flash);
    }

    log_memory("after model load");

    ESP_LOGI(TAG, "Running model->test() on the embedded reference input ...");
    esp_err_t test_result = model->test();
    ESP_LOGI(TAG, "Model test result: %s", esp_err_to_name(test_result));
    if (test_result == ESP_OK) {
        ESP_LOGI(TAG, "Phase 4 model execution test PASSED");
    } else {
        ESP_LOGE(TAG, "Phase 4 model execution test FAILED");
    }

    benchmark_model(model);

    idle_forever();
}
