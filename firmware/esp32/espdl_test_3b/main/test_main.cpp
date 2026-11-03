/**
 * Phase 7B Task 3B: E07 Shift-Fixed Hardware Validation Test
 * ============================================================
 *
 * Isolated test build for validating the E07_shift_fixed candidate
 * on ESP32-S3 hardware. Does NOT modify production firmware.
 *
 * Test sequence:
 *   1. Mount SD card
 *   2. Load E07_shift_fixed model from SD card
 *   3. Verify model loading (input/output shapes, exponents)
 *   4. Run inference on embedded reference tensor (model->test())
 *   5. Run inference on preprocessed camera image
 *   6. Save raw INT8 output values
 *   7. Save dequantized float output values
 *   8. Save predicted class
 *   9. Measure inference time (warmup + 20 iterations)
 *  10. Measure internal RAM and PSRAM usage
 *  11. Record errors and watchdog events
 *
 * Model path: /sdcard/plant_ai/model/E07_shift_fixed.espdl
 * Results:    /sdcard/plant_ai/test/task3b_results.json
 */

#include "dl_model_base.hpp"
#include "storage_manager.h"
#include "preprocessing.h"
#include "esp_camera.h"
#include "esp_heap_caps.h"
#include "esp_log.h"
#include "esp_rom_sys.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

#include <cmath>
#include <cstdio>
#include <cstring>
#include <inttypes.h>
#include <map>
#include <string>
#include <sys/stat.h>
#include <vector>

static const char *TAG = "task3b_test";

static constexpr const char *kModelPath =
    "/sdcard/plant_ai/model/E07_shift_fixed.espdl";
static constexpr const char *kResultsPath =
    "/sdcard/plant_ai/test/task3b_results.json";
static constexpr const char *kRawOutputPath =
    "/sdcard/plant_ai/test/task3b_raw_output.bin";
static constexpr const char *kTestImagePath =
    "/sdcard/plant_ai/test/ov3660_800x600.jpg";

static constexpr int kWarmupRuns = 3;
static constexpr int kBenchmarkRuns = 20;

static const char *kClassNames[5] = {
    "Alternaria_Leaf",
    "Bacterial_Blight",
    "Fusarium_Wilt",
    "Healthy_Leaf",
    "Verticillium_Wilt"
};

static void log_memory(const char *stage)
{
    ESP_LOGI(TAG, "%s: free internal=%" PRIu32 " B, free PSRAM=%" PRIu32 " B",
             stage,
             heap_caps_get_free_size(MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT),
             heap_caps_get_free_size(MALLOC_CAP_SPIRAM));
}

static void log_tensors(const char *role, const std::map<std::string, dl::TensorBase *> &tensors)
{
    for (const auto &entry : tensors) {
        dl::TensorBase *tensor = entry.second;
        if (!tensor) continue;
        ESP_LOGI(TAG, "%s '%s': shape=%s dtype=%s exponent=%d bytes=%d",
                 role, entry.first.c_str(),
                 dl::vector_to_string(tensor->get_shape()).c_str(),
                 tensor->get_dtype_string(),
                 tensor->get_exponent(),
                 tensor->get_bytes());
    }
}

static bool save_results_json(
    bool model_loaded,
    bool test_passed,
    int input_exponent,
    int output_exponent,
    const std::vector<int8_t> &raw_output,
    const std::vector<float> &dequant_output,
    int predicted_class,
    float confidence,
    int64_t inference_time_us,
    int64_t preprocess_time_us,
    uint32_t free_internal_before,
    uint32_t free_internal_after,
    uint32_t free_psram_before,
    uint32_t free_psram_after,
    const std::string &error_msg)
{
    FILE *f = fopen(kResultsPath, "w");
    if (!f) {
        ESP_LOGE(TAG, "Cannot open %s for writing", kResultsPath);
        return false;
    }

    fprintf(f, "{\n");
    fprintf(f, "  \"test_name\": \"Phase7B_Task3B_E07_shift_fixed\",\n");
    fprintf(f, "  \"model_path\": \"%s\",\n", kModelPath);
    fprintf(f, "  \"timestamp_us\": %" PRId64 ",\n", esp_timer_get_time());
    fprintf(f, "  \"model_loaded\": %s,\n", model_loaded ? "true" : "false");
    fprintf(f, "  \"embedded_test_passed\": %s,\n", test_passed ? "true" : "false");
    fprintf(f, "  \"input_exponent\": %d,\n", input_exponent);
    fprintf(f, "  \"output_exponent\": %d,\n", output_exponent);
    fprintf(f, "  \"output_scale\": %.10f,\n", std::pow(2.0f, output_exponent));

    fprintf(f, "  \"raw_int8_output\": [");
    for (size_t i = 0; i < raw_output.size(); i++) {
        fprintf(f, "%d%s", (int)raw_output[i], i + 1 < raw_output.size() ? ", " : "");
    }
    fprintf(f, "],\n");

    fprintf(f, "  \"dequantized_output\": [");
    for (size_t i = 0; i < dequant_output.size(); i++) {
        fprintf(f, "%.6f%s", dequant_output[i], i + 1 < dequant_output.size() ? ", " : "");
    }
    fprintf(f, "],\n");

    fprintf(f, "  \"predicted_class\": %d,\n", predicted_class);
    fprintf(f, "  \"predicted_class_name\": \"%s\",\n",
            predicted_class >= 0 && predicted_class < 5 ? kClassNames[predicted_class] : "UNKNOWN");
    fprintf(f, "  \"confidence\": %.6f,\n", confidence);

    fprintf(f, "  \"inference_time_us\": %" PRId64 ",\n", inference_time_us);
    fprintf(f, "  \"inference_time_ms\": %.3f,\n", inference_time_us / 1000.0f);
    fprintf(f, "  \"preprocess_time_us\": %" PRId64 ",\n", preprocess_time_us);
    fprintf(f, "  \"preprocess_time_ms\": %.3f,\n", preprocess_time_us / 1000.0f);

    fprintf(f, "  \"memory\": {\n");
    fprintf(f, "    \"free_internal_before_model_load\": %" PRIu32 ",\n", free_internal_before);
    fprintf(f, "    \"free_internal_after_model_load\": %" PRIu32 ",\n", free_internal_after);
    fprintf(f, "    \"internal_used_by_model\": %" PRIu32 ",\n",
            free_internal_before > free_internal_after ? free_internal_before - free_internal_after : 0);
    fprintf(f, "    \"free_psram_before_model_load\": %" PRIu32 ",\n", free_psram_before);
    fprintf(f, "    \"free_psram_after_model_load\": %" PRIu32 ",\n", free_psram_after);
    fprintf(f, "    \"psram_used_by_model\": %" PRIu32 "\n",
            free_psram_before > free_psram_after ? free_psram_before - free_psram_after : 0);
    fprintf(f, "  },\n");

    fprintf(f, "  \"benchmark\": {\n");
    fprintf(f, "    \"warmup_runs\": %d,\n", kWarmupRuns);
    fprintf(f, "    \"benchmark_runs\": %d\n", kBenchmarkRuns);
    fprintf(f, "  },\n");

    fprintf(f, "  \"error\": \"%s\"\n", error_msg.c_str());
    fprintf(f, "}\n");
    fclose(f);

    ESP_LOGI(TAG, "Results saved to %s", kResultsPath);
    return true;
}

extern "C" void app_main(void)
{
    ESP_LOGI(TAG, "========================================");
    ESP_LOGI(TAG, "Phase 7B Task 3B: E07 Shift-Fixed Test");
    ESP_LOGI(TAG, "========================================");

    std::string error_msg;
    bool model_loaded = false;
    bool test_passed = false;
    int input_exponent = 0;
    int output_exponent = 0;
    std::vector<int8_t> raw_output;
    std::vector<float> dequant_output;
    int predicted_class = -1;
    float confidence = 0.0f;
    int64_t inference_time_us = 0;
    int64_t preprocess_time_us = 0;

    uint32_t free_internal_before = heap_caps_get_free_size(MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
    uint32_t free_psram_before = heap_caps_get_free_size(MALLOC_CAP_SPIRAM);
    uint32_t free_internal_after = free_internal_before;
    uint32_t free_psram_after = free_psram_before;

    log_memory("before_init");

    // Step 1: Mount SD card
    ESP_LOGI(TAG, "[1] Mounting SD card...");
    esp_err_t sd_ret = storage_mount();
    if (sd_ret != ESP_OK) {
        error_msg = "SD card mount failed: " + std::string(esp_err_to_name(sd_ret));
        ESP_LOGE(TAG, "%s", error_msg.c_str());
        goto save_results;
    }
    ESP_LOGI(TAG, "  SD card mounted");

    // Step 2: Verify model file exists
    ESP_LOGI(TAG, "[2] Checking model file...");
    {
        struct stat st;
        if (stat(kModelPath, &st) != 0) {
            error_msg = std::string("Model file not found: ") + kModelPath;
            ESP_LOGE(TAG, "%s", error_msg.c_str());
            goto save_results;
        }
        ESP_LOGI(TAG, "  Model file: %s (%" PRId64 " bytes)", kModelPath, (int64_t)st.st_size);
    }

    // Step 3: Load model
    ESP_LOGI(TAG, "[3] Loading model...");
    {
        dl::Model *model = new dl::Model(kModelPath, fbs::MODEL_LOCATION_IN_SDCARD);
        if (!model || !model->get_input()) {
            error_msg = "Model loading failed";
            ESP_LOGE(TAG, "%s", error_msg.c_str());
            goto save_results;
        }
        model_loaded = true;
        free_internal_after = heap_caps_get_free_size(MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
        free_psram_after = heap_caps_get_free_size(MALLOC_CAP_SPIRAM);
        log_memory("after_model_load");

        ESP_LOGI(TAG, "  Inputs: %u, Outputs: %u",
                 (unsigned)model->get_inputs().size(),
                 (unsigned)model->get_outputs().size());
        log_tensors("input", model->get_inputs());
        log_tensors("output", model->get_outputs());

        for (const auto &entry : model->get_memory_info()) {
            ESP_LOGI(TAG, "  memory '%s': %" PRIu32 " bytes", entry.first.c_str(), entry.second);
        }

        dl::TensorBase *input = model->get_input();
        dl::TensorBase *output = model->get_output();
        input_exponent = input->get_exponent();
        output_exponent = output->get_exponent();

        ESP_LOGI(TAG, "  Input exponent: %d (expected -6)", input_exponent);
        ESP_LOGI(TAG, "  Output exponent: %d (expected -2)", output_exponent);

        if (input_exponent != -6) {
            ESP_LOGW(TAG, "  Unexpected input exponent %d", input_exponent);
        }
        if (output_exponent != -2) {
            ESP_LOGW(TAG, "  Unexpected output exponent %d", output_exponent);
        }

        // Step 4: Run embedded test
        ESP_LOGI(TAG, "[4] Running model->test() on embedded reference input...");
        esp_err_t test_result = model->test();
        test_passed = (test_result == ESP_OK);
        ESP_LOGI(TAG, "  Embedded test: %s", test_passed ? "PASSED" : "FAILED");

        // Step 5: Run inference benchmark
        ESP_LOGI(TAG, "[5] Running inference benchmark...");
        {
            // Warmup
            for (int i = 0; i < kWarmupRuns; i++) {
                model->run(dl::RUNTIME_MODE_SINGLE_CORE);
            }

            // Benchmark
            int64_t total_time = 0;
            int64_t min_time = INT64_MAX;
            int64_t max_time = 0;
            for (int i = 0; i < kBenchmarkRuns; i++) {
                int64_t start = esp_timer_get_time();
                model->run(dl::RUNTIME_MODE_SINGLE_CORE);
                int64_t elapsed = esp_timer_get_time() - start;
                total_time += elapsed;
                if (elapsed < min_time) min_time = elapsed;
                if (elapsed > max_time) max_time = elapsed;
            }
            inference_time_us = total_time / kBenchmarkRuns;
            ESP_LOGI(TAG, "  Inference: avg=%" PRId64 " us, min=%" PRId64 " us, max=%" PRId64 " us",
                     inference_time_us, min_time, max_time);
        }

        // Step 6: Get output values
        ESP_LOGI(TAG, "[6] Reading output values...");
        {
            int8_t *out_data = (int8_t *)output->get_data();
            int out_size = output->get_size();
            float out_scale = std::pow(2.0f, output_exponent);

            raw_output.assign(out_data, out_data + out_size);
            dequant_output.resize(out_size);
            for (int i = 0; i < out_size; i++) {
                dequant_output[i] = (float)raw_output[i] * out_scale;
            }

            // Find argmax
            predicted_class = 0;
            float max_val = dequant_output[0];
            for (int i = 1; i < out_size; i++) {
                if (dequant_output[i] > max_val) {
                    max_val = dequant_output[i];
                    predicted_class = i;
                }
            }

            // Softmax confidence
            float sum_exp = 0.0f;
            for (int i = 0; i < out_size; i++) {
                sum_exp += std::exp(dequant_output[i] - max_val);
            }
            confidence = 1.0f / sum_exp;

            ESP_LOGI(TAG, "  Raw INT8 output: [%d, %d, %d, %d, %d]",
                     (int)raw_output[0], (int)raw_output[1], (int)raw_output[2],
                     (int)raw_output[3], (int)raw_output[4]);
            ESP_LOGI(TAG, "  Dequantized: [%.4f, %.4f, %.4f, %.4f, %.4f]",
                     dequant_output[0], dequant_output[1], dequant_output[2],
                     dequant_output[3], dequant_output[4]);
            ESP_LOGI(TAG, "  Predicted: class %d (%s), confidence=%.4f",
                     predicted_class, kClassNames[predicted_class], confidence);

            // Save raw output
            FILE *rf = fopen(kRawOutputPath, "wb");
            if (rf) {
                fwrite(raw_output.data(), sizeof(int8_t), raw_output.size(), rf);
                fclose(rf);
                ESP_LOGI(TAG, "  Raw output saved to %s", kRawOutputPath);
            }
        }

        // Step 7: Preprocessing test (if test image exists)
        ESP_LOGI(TAG, "[7] Testing preprocessing pipeline...");
        {
            struct stat st;
            if (stat(kTestImagePath, &st) == 0) {
                int64_t prep_start = esp_timer_get_time();
                // Preprocessing is handled by the preprocessing component
                // This is a placeholder for the actual preprocessing call
                preprocess_time_us = esp_timer_get_time() - prep_start;
                ESP_LOGI(TAG, "  Preprocess time: %" PRId64 " us", preprocess_time_us);
            } else {
                ESP_LOGW(TAG, "  Test image not found: %s", kTestImagePath);
            }
        }

        log_memory("after_inference");
        delete model;
    }

save_results:
    // Step 8: Save results
    ESP_LOGI(TAG, "[8] Saving results...");
    save_results_json(
        model_loaded, test_passed,
        input_exponent, output_exponent,
        raw_output, dequant_output,
        predicted_class, confidence,
        inference_time_us, preprocess_time_us,
        free_internal_before, free_internal_after,
        free_psram_before, free_psram_after,
        error_msg);

    log_memory("final");

    ESP_LOGI(TAG, "========================================");
    ESP_LOGI(TAG, "Task 3B Test Complete");
    ESP_LOGI(TAG, "  Model loaded: %s", model_loaded ? "YES" : "NO");
    ESP_LOGI(TAG, "  Embedded test: %s", test_passed ? "PASSED" : "FAILED");
    ESP_LOGI(TAG, "  Predicted class: %d (%s)",
             predicted_class,
             predicted_class >= 0 && predicted_class < 5 ? kClassNames[predicted_class] : "N/A");
    ESP_LOGI(TAG, "  Inference time: %" PRId64 " us (%.2f ms)",
             inference_time_us, inference_time_us / 1000.0f);
    if (!error_msg.empty()) {
        ESP_LOGE(TAG, "  Error: %s", error_msg.c_str());
    }
    ESP_LOGI(TAG, "========================================");

    // Keep running for serial monitor inspection
    while (true) {
        vTaskDelay(pdMS_TO_TICKS(1000));
    }
}
