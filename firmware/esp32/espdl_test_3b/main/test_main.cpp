/**
 * Phase 7B Task 3E: E01_shift_fixed Isolated Hardware Inference Test
 * =================================================================
 *
 * Isolated test build for validating the device-compatible per-tensor int8
 * candidate (E01_shift_fixed) on ESP32-S3 hardware. Does NOT modify or replace
 * the production firmware, production model, camera, SD-card implementation,
 * or the ESP-DL kernel patch.
 *
 * Test sequence:
 *   1. Mount SD card (storage component, same as production)
 *   2. Verify /sdcard/plant_ai/model/E01_shift_fixed.espdl exists
 *   3. Load model, log tensors, memory info, exponents (-6 input, -5 output)
 *   4. model->test() on the embedded reference input
 *   5. Parity test: load exact PC-exported INT8 tensor from
 *      /sdcard/plant_ai/test/parity_input.bin (150528 bytes), run inference,
 *      run twice to check repeated-inference stability, save raw INT8 and
 *      dequantized outputs plus predicted class
 *   6. Benchmark: 3 warmup + 20 timed runs on the parity input
 *   7. Record internal RAM / PSRAM before and after model load
 *   8. Write /sdcard/plant_ai/test/task3c_results.json and raw output bin
 *
 * No camera use. No Wi-Fi. No production model touched.
 */

#include "dl_model_base.hpp"
#include "storage_manager.h"
#include "esp_heap_caps.h"
#include "esp_log.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "mbedtls/sha256.h"

#include <cmath>
#include <cstdio>
#include <cstring>
#include <inttypes.h>
#include <map>
#include <string>
#include <sys/stat.h>
#include <vector>

static const char *TAG = "task3c_test";

static constexpr const char *kModelPath =
    "/sdcard/plant_ai/model/E01_shift_fixed.espdl";
static constexpr const char *kParityInputPath =
    "/sdcard/plant_ai/test/parity_input.bin";
static constexpr const char *kResultsPath =
    "/sdcard/plant_ai/test/task3c_results.json";
static constexpr const char *kRawOutputPath =
    "/sdcard/plant_ai/test/task3c_raw_output.bin";
static constexpr const char *kParityRawOutputPath =
    "/sdcard/plant_ai/test/parity_raw_output.bin";
static constexpr const char *kParityInputPattern =
    "/sdcard/plant_ai/test/parity_input_%02d.bin";
static constexpr const char *kParityRawOutputPattern =
    "/sdcard/plant_ai/test/parity_raw_output_%02d.bin";

// Expectations for the artifact this build is meant to validate.
static constexpr int kExpectedInputExponent = -6;
static constexpr int kExpectedOutputExponent = -5;
static constexpr const char *kModelSha256Expected =
    "45cff79b75040ce0291f110c14dcbd1ad82501b1096fbe675c0501c65c71fe21";

static constexpr int kInputElements = 224 * 224 * 3; // 150528 INT8 bytes
static constexpr int kParitySampleCount = 5;
static constexpr int kWarmupRuns = 3;
static constexpr int kBenchmarkRuns = 20;

static const char *kClassNames[5] = {
    "Alternaria_Leaf",
    "Bacterial_Blight",
    "Fusarium_Wilt",
    "Healthy_Leaf",
    "Verticillium_Wilt"};

struct ParitySample {
    int index = -1;
    bool found = false;
    bool repeated_identical = false;
    uint32_t fnv1a = 0;
    std::vector<int8_t> raw;
    std::vector<float> dequant;
    int predicted_class = -1;
};

struct TestResults {
    std::string error_msg;
    bool model_loaded = false;
    bool embedded_test_passed = false;
    bool parity_input_found = false;
    bool parity_outputs_identical = false;
    bool model_sha256_computed = false;
    bool model_sha256_matches = false;
    std::string model_sha256_device;
    int input_exponent = 0;
    int output_exponent = 0;
    std::vector<int8_t> raw_output;
    std::vector<float> dequant_output;
    int predicted_class = -1;
    float confidence = 0.0f;
    int64_t inference_time_us = 0;
    int64_t inference_min_us = 0;
    int64_t inference_max_us = 0;
    uint32_t free_internal_before = 0;
    uint32_t free_internal_after = 0;
    uint32_t free_psram_before = 0;
    uint32_t free_psram_after = 0;
    uint32_t model_internal_bytes = 0;
    uint32_t model_psram_bytes = 0;
    std::vector<ParitySample> samples;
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

static bool load_file_bytes(const char *path, std::vector<uint8_t> &out)
{
    FILE *f = fopen(path, "rb");
    if (!f) return false;
    fseek(f, 0, SEEK_END);
    long size = ftell(f);
    fseek(f, 0, SEEK_SET);
    if (size <= 0) {
        fclose(f);
        return false;
    }
    out.resize((size_t)size);
    size_t read = fread(out.data(), 1, out.size(), f);
    fclose(f);
    return read == out.size();
}

static uint32_t fnv1a_hash(const uint8_t *data, size_t len)
{
    uint32_t hash = 2166136261u; // FNV-1a
    for (size_t i = 0; i < len; i++) {
        hash ^= data[i];
        hash *= 16777619u;
    }
    return hash;
}

static bool sha256_file(const char *path, std::string &hex_out)
{
    FILE *f = fopen(path, "rb");
    if (!f) return false;

    mbedtls_sha256_context ctx;
    mbedtls_sha256_init(&ctx);
    if (mbedtls_sha256_starts(&ctx, 0) != 0) {
        mbedtls_sha256_free(&ctx);
        fclose(f);
        return false;
    }

    uint8_t buf[4096];
    size_t n;
    while ((n = fread(buf, 1, sizeof(buf), f)) > 0) {
        if (mbedtls_sha256_update(&ctx, buf, n) != 0) {
            mbedtls_sha256_free(&ctx);
            fclose(f);
            return false;
        }
    }
    fclose(f);

    uint8_t digest[32];
    int rc = mbedtls_sha256_finish(&ctx, digest);
    mbedtls_sha256_free(&ctx);
    if (rc != 0) return false;

    static const char *kHex = "0123456789abcdef";
    hex_out.clear();
    hex_out.reserve(64);
    for (uint8_t byte : digest) {
        hex_out.push_back(kHex[byte >> 4]);
        hex_out.push_back(kHex[byte & 0x0f]);
    }
    return true;
}

static void run_tests(TestResults &r)
{
    r.free_internal_before = heap_caps_get_free_size(MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
    r.free_psram_before = heap_caps_get_free_size(MALLOC_CAP_SPIRAM);
    r.free_internal_after = r.free_internal_before;
    r.free_psram_after = r.free_psram_before;
    log_memory("before_init");

    // Step 1: mount SD card
    ESP_LOGI(TAG, "[1] Mounting SD card...");
    esp_err_t sd_ret = storage_manager_init();
    if (sd_ret != ESP_OK) {
        r.error_msg = std::string("SD card mount failed: ") + esp_err_to_name(sd_ret);
        ESP_LOGE(TAG, "%s", r.error_msg.c_str());
        return;
    }
    ESP_LOGI(TAG, "  SD card mounted, free space %" PRIu64 " bytes",
             storage_manager_get_free_space());

    // Step 2: verify model file
    ESP_LOGI(TAG, "[2] Checking model file...");
    struct stat st;
    if (stat(kModelPath, &st) != 0) {
        r.error_msg = std::string("Model file not found: ") + kModelPath;
        ESP_LOGE(TAG, "%s", r.error_msg.c_str());
        return;
    }
    ESP_LOGI(TAG, "  Model file: %s (%" PRId64 " bytes)", kModelPath, (int64_t)st.st_size);

    // Step 2b: hash the model actually on the card, so a wrong-or-stale artifact
    // cannot be mistaken for the candidate under test.
    if (sha256_file(kModelPath, r.model_sha256_device)) {
        r.model_sha256_computed = true;
        r.model_sha256_matches = (r.model_sha256_device == kModelSha256Expected);
        ESP_LOGI(TAG, "  Model SHA-256: %s", r.model_sha256_device.c_str());
        ESP_LOGI(TAG, "  Expected     : %s -> %s",
                 kModelSha256Expected, r.model_sha256_matches ? "MATCH" : "MISMATCH");
        if (!r.model_sha256_matches) {
            r.error_msg = "Model SHA-256 mismatch: staged file is not the expected E01_shift_fixed artifact";
            ESP_LOGE(TAG, "%s", r.error_msg.c_str());
            return;
        }
    } else {
        ESP_LOGW(TAG, "  Could not hash %s (continuing, but integrity unverified)", kModelPath);
    }

    // Step 3: load model
    ESP_LOGI(TAG, "[3] Loading model...");
    dl::Model *model = new dl::Model(kModelPath, fbs::MODEL_LOCATION_IN_SDCARD);
    if (!model || !model->get_input()) {
        r.error_msg = "Model loading failed";
        ESP_LOGE(TAG, "%s", r.error_msg.c_str());
        if (model) delete model;
        return;
    }
    r.model_loaded = true;
    r.free_internal_after = heap_caps_get_free_size(MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
    r.free_psram_after = heap_caps_get_free_size(MALLOC_CAP_SPIRAM);
    r.model_internal_bytes = r.free_internal_before > r.free_internal_after
                                 ? r.free_internal_before - r.free_internal_after : 0;
    r.model_psram_bytes = r.free_psram_before > r.free_psram_after
                              ? r.free_psram_before - r.free_psram_after : 0;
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
    r.input_exponent = input->get_exponent();
    r.output_exponent = output->get_exponent();
    ESP_LOGI(TAG, "  Input exponent: %d (expected %d)", r.input_exponent, kExpectedInputExponent);
    ESP_LOGI(TAG, "  Output exponent: %d (expected %d)", r.output_exponent,
             kExpectedOutputExponent);
    if (r.input_exponent != kExpectedInputExponent)
        ESP_LOGW(TAG, "  Unexpected input exponent %d", r.input_exponent);
    if (r.output_exponent != kExpectedOutputExponent)
        ESP_LOGW(TAG, "  Unexpected output exponent %d", r.output_exponent);
    if (input->get_bytes() != kInputElements) {
        r.error_msg = "Input tensor byte size mismatch";
        ESP_LOGE(TAG, "%s: %d != %d", r.error_msg.c_str(), input->get_bytes(), kInputElements);
        delete model;
        return;
    }

    // Step 4: embedded reference test
    ESP_LOGI(TAG, "[4] Running model->test() on embedded reference input...");
    esp_err_t test_result = model->test();
    r.embedded_test_passed = (test_result == ESP_OK);
    ESP_LOGI(TAG, "  Embedded test: %s", r.embedded_test_passed ? "PASSED" : "FAILED");

    // Step 5: parity sweep over the five PC-exported tensors (one per class)
    ESP_LOGI(TAG, "[5] Running parity sweep over %d input tensors...", kParitySampleCount);
    const float parity_scale = std::pow(2.0f, r.output_exponent);
    int parity_found_count = 0;
    for (int idx = 0; idx < kParitySampleCount; idx++) {
        char in_path[96];
        char out_path[96];
        snprintf(in_path, sizeof(in_path), kParityInputPattern, idx);
        snprintf(out_path, sizeof(out_path), kParityRawOutputPattern, idx);

        ParitySample s;
        s.index = idx;
        std::vector<uint8_t> parity_input;
        if (!load_file_bytes(in_path, parity_input) ||
            parity_input.size() != (size_t)kInputElements) {
            ESP_LOGW(TAG, "  [%d] %s: missing or wrong size, skipped", idx, in_path);
            r.samples.push_back(s);
            continue;
        }
        s.found = true;
        parity_found_count++;
        s.fnv1a = fnv1a_hash(parity_input.data(), parity_input.size());
        ESP_LOGI(TAG, "  [%d] %u bytes, FNV-1a=0x%08" PRIx32, idx,
                 (unsigned)parity_input.size(), s.fnv1a);
        memcpy(input->get_element_ptr(), parity_input.data(), parity_input.size());

        // Run twice to verify repeated-inference stability on this exact input
        model->run(dl::RUNTIME_MODE_SINGLE_CORE);
        const int8_t *first_run = static_cast<const int8_t *>(output->get_element_ptr());
        std::vector<int8_t> first_output(first_run, first_run + output->get_size());
        model->run(dl::RUNTIME_MODE_SINGLE_CORE);
        const int8_t *second_run = static_cast<const int8_t *>(output->get_element_ptr());
        s.repeated_identical =
            std::memcmp(first_output.data(), second_run, first_output.size()) == 0;
        s.raw.assign(second_run, second_run + output->get_size());
        s.dequant.resize(s.raw.size());
        int pred = 0;
        float best = -INFINITY;
        for (size_t i = 0; i < s.raw.size(); i++) {
            s.dequant[i] = (float)s.raw[i] * parity_scale;
            if (s.dequant[i] > best) {
                best = s.dequant[i];
                pred = (int)i;
            }
        }
        s.predicted_class = pred;
        if (s.raw.size() >= 5) {
            ESP_LOGI(TAG, "  [%d] raw=[%d,%d,%d,%d,%d] class=%d repeat=%s", idx,
                     (int)s.raw[0], (int)s.raw[1], (int)s.raw[2], (int)s.raw[3], (int)s.raw[4],
                     pred, s.repeated_identical ? "IDENTICAL" : "DIVERGENT");
        }

        FILE *pf = fopen(out_path, "wb");
        if (pf) {
            fwrite(s.raw.data(), sizeof(int8_t), s.raw.size(), pf);
            fclose(pf);
        } else {
            ESP_LOGW(TAG, "  [%d] Could not write %s", idx, out_path);
        }

        if (idx == 0) {
            // keep the single-sample artifacts the existing PC comparison tool reads
            r.parity_input_found = true;
            r.parity_outputs_identical = s.repeated_identical;
            FILE *legacy = fopen(kParityRawOutputPath, "wb");
            if (legacy) {
                fwrite(s.raw.data(), sizeof(int8_t), s.raw.size(), legacy);
                fclose(legacy);
            }
        }
        r.samples.push_back(s);
    }
    if (parity_found_count == 0) {
        ESP_LOGW(TAG, "  No parity tensor found: benchmark runs on the embedded reference input");
    } else {
        // Pin the benchmark input to sample 0 so latency is measured on a known tensor
        char first_path[96];
        snprintf(first_path, sizeof(first_path), kParityInputPattern, 0);
        std::vector<uint8_t> reload;
        if (load_file_bytes(first_path, reload) && reload.size() == (size_t)kInputElements) {
            memcpy(input->get_element_ptr(), reload.data(), reload.size());
        }
    }

    // Step 6: benchmark (on parity input if loaded, else embedded reference)
    ESP_LOGI(TAG, "[6] Running inference benchmark...");
    for (int i = 0; i < kWarmupRuns; i++) {
        model->run(dl::RUNTIME_MODE_SINGLE_CORE);
    }
    int64_t total_time = 0;
    r.inference_min_us = INT64_MAX;
    r.inference_max_us = 0;
    for (int i = 0; i < kBenchmarkRuns; i++) {
        int64_t start = esp_timer_get_time();
        model->run(dl::RUNTIME_MODE_SINGLE_CORE);
        int64_t elapsed = esp_timer_get_time() - start;
        total_time += elapsed;
        if (elapsed < r.inference_min_us) r.inference_min_us = elapsed;
        if (elapsed > r.inference_max_us) r.inference_max_us = elapsed;
    }
    r.inference_time_us = total_time / kBenchmarkRuns;
    ESP_LOGI(TAG, "  Inference: avg=%" PRId64 " us, min=%" PRId64 " us, max=%" PRId64 " us",
             r.inference_time_us, r.inference_min_us, r.inference_max_us);

    // Step 7: read final output values
    ESP_LOGI(TAG, "[7] Reading output values...");
    const int8_t *out_data = static_cast<const int8_t *>(output->get_element_ptr());
    int out_size = output->get_size();
    float out_scale = std::pow(2.0f, r.output_exponent);
    r.raw_output.assign(out_data, out_data + out_size);
    r.dequant_output.resize(out_size);
    for (int i = 0; i < out_size; i++) {
        r.dequant_output[i] = (float)r.raw_output[i] * out_scale;
    }
    r.predicted_class = 0;
    float max_val = r.dequant_output[0];
    for (int i = 1; i < out_size; i++) {
        if (r.dequant_output[i] > max_val) {
            max_val = r.dequant_output[i];
            r.predicted_class = i;
        }
    }
    float sum_exp = 0.0f;
    for (int i = 0; i < out_size; i++) {
        sum_exp += std::exp(r.dequant_output[i] - max_val);
    }
    r.confidence = 1.0f / sum_exp;

    ESP_LOGI(TAG, "  Raw INT8: [%d, %d, %d, %d, %d]",
             (int)r.raw_output[0], (int)r.raw_output[1], (int)r.raw_output[2],
             (int)r.raw_output[3], (int)r.raw_output[4]);
    ESP_LOGI(TAG, "  Dequantized: [%.4f, %.4f, %.4f, %.4f, %.4f]",
             r.dequant_output[0], r.dequant_output[1], r.dequant_output[2],
             r.dequant_output[3], r.dequant_output[4]);
    ESP_LOGI(TAG, "  Predicted: class %d (%s), confidence=%.4f",
             r.predicted_class, kClassNames[r.predicted_class], r.confidence);

    FILE *rf = fopen(kRawOutputPath, "wb");
    if (rf) {
        fwrite(r.raw_output.data(), sizeof(int8_t), r.raw_output.size(), rf);
        fclose(rf);
        ESP_LOGI(TAG, "  Raw output saved to %s", kRawOutputPath);
    }

    log_memory("after_inference");
    delete model;
}

static void save_results_json(const TestResults &r)
{
    FILE *f = fopen(kResultsPath, "w");
    if (!f) {
        ESP_LOGE(TAG, "Cannot open %s for writing (is SD mounted?)", kResultsPath);
        return;
    }
    fprintf(f, "{\n");
    fprintf(f, "  \"test_name\": \"Phase7B_Task3E_E01_shift_fixed_hardware\",\n");
    fprintf(f, "  \"model_path\": \"%s\",\n", kModelPath);
    fprintf(f, "  \"model_sha256_expected\": \"%s\",\n", kModelSha256Expected);
    fprintf(f, "  \"model_sha256_device\": \"%s\",\n", r.model_sha256_device.c_str());
    fprintf(f, "  \"model_sha256_computed\": %s,\n", r.model_sha256_computed ? "true" : "false");
    fprintf(f, "  \"model_sha256_matches\": %s,\n", r.model_sha256_matches ? "true" : "false");
    fprintf(f, "  \"timestamp_us\": %" PRId64 ",\n", esp_timer_get_time());
    fprintf(f, "  \"model_loaded\": %s,\n", r.model_loaded ? "true" : "false");
    fprintf(f, "  \"embedded_test_passed\": %s,\n", r.embedded_test_passed ? "true" : "false");
    fprintf(f, "  \"parity_input_found\": %s,\n", r.parity_input_found ? "true" : "false");
    fprintf(f, "  \"parity_repeated_inference_identical\": %s,\n",
            r.parity_outputs_identical ? "true" : "false");
    fprintf(f, "  \"input_exponent\": %d,\n", r.input_exponent);
    fprintf(f, "  \"output_exponent\": %d,\n", r.output_exponent);
    fprintf(f, "  \"output_scale\": %.10f,\n", std::pow(2.0f, r.output_exponent));
    fprintf(f, "  \"raw_int8_output\": [");
    for (size_t i = 0; i < r.raw_output.size(); i++) {
        fprintf(f, "%d%s", (int)r.raw_output[i], i + 1 < r.raw_output.size() ? ", " : "");
    }
    fprintf(f, "],\n");
    fprintf(f, "  \"dequantized_output\": [");
    for (size_t i = 0; i < r.dequant_output.size(); i++) {
        fprintf(f, "%.6f%s", r.dequant_output[i], i + 1 < r.dequant_output.size() ? ", " : "");
    }
    fprintf(f, "],\n");
    fprintf(f, "  \"predicted_class\": %d,\n", r.predicted_class);
    fprintf(f, "  \"predicted_class_name\": \"%s\",\n",
            r.predicted_class >= 0 && r.predicted_class < 5 ? kClassNames[r.predicted_class] : "UNKNOWN");
    fprintf(f, "  \"confidence\": %.6f,\n", r.confidence);
    fprintf(f, "  \"inference_time_us\": %" PRId64 ",\n", r.inference_time_us);
    fprintf(f, "  \"inference_time_ms\": %.3f,\n", r.inference_time_us / 1000.0);
    fprintf(f, "  \"inference_min_us\": %" PRId64 ",\n", r.inference_min_us);
    fprintf(f, "  \"inference_max_us\": %" PRId64 ",\n", r.inference_max_us);
    fprintf(f, "  \"benchmark\": { \"warmup_runs\": %d, \"benchmark_runs\": %d },\n",
            kWarmupRuns, kBenchmarkRuns);
    fprintf(f, "  \"memory\": {\n");
    fprintf(f, "    \"free_internal_before_model_load\": %" PRIu32 ",\n", r.free_internal_before);
    fprintf(f, "    \"free_internal_after_model_load\": %" PRIu32 ",\n", r.free_internal_after);
    fprintf(f, "    \"internal_used_by_model\": %" PRIu32 ",\n", r.model_internal_bytes);
    fprintf(f, "    \"free_psram_before_model_load\": %" PRIu32 ",\n", r.free_psram_before);
    fprintf(f, "    \"free_psram_after_model_load\": %" PRIu32 ",\n", r.free_psram_after);
    fprintf(f, "    \"psram_used_by_model\": %" PRIu32 "\n", r.model_psram_bytes);
    fprintf(f, "  },\n");
    fprintf(f, "  \"parity_samples\": [\n");
    for (size_t si = 0; si < r.samples.size(); si++) {
        const ParitySample &s = r.samples[si];
        fprintf(f, "    { \"index\": %d, \"found\": %s, \"input_fnv1a\": \"0x%08x\", "
                   "\"repeated_inference_identical\": %s, \"predicted_class\": %d, "
                   "\"raw_int8_output\": [",
                s.index, s.found ? "true" : "false", (unsigned)s.fnv1a,
                s.repeated_identical ? "true" : "false", s.predicted_class);
        for (size_t i = 0; i < s.raw.size(); i++) {
            fprintf(f, "%d%s", (int)s.raw[i], i + 1 < s.raw.size() ? ", " : "");
        }
        fprintf(f, "], \"dequantized_output\": [");
        for (size_t i = 0; i < s.dequant.size(); i++) {
            fprintf(f, "%.6f%s", s.dequant[i], i + 1 < s.dequant.size() ? ", " : "");
        }
        fprintf(f, "] }%s\n", si + 1 < r.samples.size() ? "," : "");
    }
    fprintf(f, "  ],\n");
    fprintf(f, "  \"error\": \"%s\"\n", r.error_msg.c_str());
    fprintf(f, "}\n");
    fclose(f);
    ESP_LOGI(TAG, "Results saved to %s", kResultsPath);
}

extern "C" void app_main(void)
{
    ESP_LOGI(TAG, "========================================");
    ESP_LOGI(TAG, "Phase 7B Task 3E: E01_shift_fixed Test");
    ESP_LOGI(TAG, "========================================");

    TestResults results;
    run_tests(results);

    ESP_LOGI(TAG, "[8] Saving results...");
    save_results_json(results);
    log_memory("final");

    ESP_LOGI(TAG, "========================================");
    ESP_LOGI(TAG, "Task 3E Test Complete");
    ESP_LOGI(TAG, "  Model loaded: %s", results.model_loaded ? "YES" : "NO");
    ESP_LOGI(TAG, "  Embedded test: %s", results.embedded_test_passed ? "PASSED" : "FAILED");
    ESP_LOGI(TAG, "  Predicted class: %d (%s)", results.predicted_class,
             results.predicted_class >= 0 && results.predicted_class < 5
                 ? kClassNames[results.predicted_class] : "N/A");
    ESP_LOGI(TAG, "  Inference time: %" PRId64 " us (%.2f ms)",
             results.inference_time_us, results.inference_time_us / 1000.0f);
    if (!results.error_msg.empty()) {
        ESP_LOGE(TAG, "  Error: %s", results.error_msg.c_str());
    }
    ESP_LOGI(TAG, "========================================");

    while (true) {
        vTaskDelay(pdMS_TO_TICKS(1000));
    }
}
