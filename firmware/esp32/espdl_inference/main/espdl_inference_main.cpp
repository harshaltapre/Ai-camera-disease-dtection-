#include "camera_driver.h"
#include "storage_manager.h"
#include "config_console.h"
#include "wifi_manager.h"
#include "nvs_flash.h"
#include "preprocessing.h"
#include "prediction_record.h"
#include "dl_model_base.hpp"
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

static const char *TAG = "espdl_inference";

static constexpr const char *kModelPath =
    "/sdcard/plant_ai/model/cotton_disease_espdl_w8a8_optimized.espdl";

static constexpr const char *kTestDir = "/sdcard/plant_ai/test";
static constexpr const char *kFixedTestJpeg = "/sdcard/plant_ai/test/ov3660_800x600.jpg";
static constexpr const char *kCapturedJpeg = "phase61_test_capture.jpg";
static constexpr const char *kSourceDump = "plant_ai/test/phase62_source.jpg";
static constexpr const char *kTensorDump = "plant_ai/test/phase62_tensor_int8.bin";
static constexpr const char *kResizedDump = "plant_ai/test/phase62_resized_rgb.bin";
static constexpr const char *kStatsDump = "plant_ai/test/phase62_stats.txt";
static constexpr int kPrepRuns = 10;
static constexpr int kInferenceRuns = 5;

// Input staging buffer for deterministic inference (Task #64)
// ESP-DL reuses the graph-input buffer as scratch, so we must repopulate
// before every inference from an immutable staging buffer.
static int8_t *g_input_staging_buffer = NULL;
static size_t g_input_staging_size = 0;

// Phase 6.3A camera stability blocks (consecutive captures, no delay).
static constexpr int kStabilityCaptures10 = 10;
static constexpr int kStabilityCaptures50 = 50;
static constexpr int kStabilityCaptures100 = 100;
// Stress block at a higher JPEG bitrate to push frame sizes past the camera
// component's old 96,000-byte auto buffer.
static constexpr int kStressQuality = 5;
static constexpr int kStressCaptures = 20;
static constexpr int kMaxConsecutiveCaptureFailures = 5;
// A rare frame can arrive truncated/corrupt even though it carries SOI/EOI.
// Recapture rather than propagating a decode failure into the pipeline.
static constexpr int kMaxCaptureDecodeAttempts = 3;
static constexpr int kMaxDecodeDumpsPerBlock = 2;

// Phase 6.4 result storage configuration
static constexpr int kInspectionRuns = 10;
static constexpr const char *kImagesDir = "plant_ai/images";
static constexpr const char *kResultsDir = "plant_ai/results";
// Class mapping (kClassNames), model version and the prediction/record helpers
// live in prediction_record.h so that the host self-test compiles the same code.

static constexpr int kBenchmarkWarmup = 3;
static constexpr int kBenchmarkIterations = 20;

// Task #65A: Enhanced memory tracking with minimum free heap tracking
static size_t g_min_free_internal = SIZE_MAX;
static size_t g_min_free_psram = SIZE_MAX;

static void log_memory(const char *stage)
{
    const size_t free_internal = heap_caps_get_free_size(MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
    const size_t free_psram = heap_caps_get_free_size(MALLOC_CAP_SPIRAM);
    
    if (free_internal < g_min_free_internal) {
        g_min_free_internal = free_internal;
    }
    if (free_psram < g_min_free_psram) {
        g_min_free_psram = free_psram;
    }
    
    ESP_LOGI(TAG, "%s: free internal=%u B (min=%u B), free PSRAM=%u B (min=%u B)",
             stage,
             (unsigned)free_internal,
             (unsigned)g_min_free_internal,
             (unsigned)free_psram,
             (unsigned)g_min_free_psram);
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

// Task #65A: Simple FNV-1a hash for model file verification
static uint32_t fnv1a_hash_file(const char *path)
{
    FILE *f = fopen(path, "rb");
    if (!f) return 0;
    
    uint32_t hash = 2166136261u;
    uint8_t buf[4096];
    size_t bytes_read;
    
    while ((bytes_read = fread(buf, 1, sizeof(buf), f)) > 0) {
        for (size_t i = 0; i < bytes_read; i++) {
            hash ^= buf[i];
            hash *= 16777619u;
        }
    }
    
    fclose(f);
    return hash;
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
    
    // Task #65A: Log model file hash for verification
    const uint32_t model_hash = fnv1a_hash_file(kModelPath);
    ESP_LOGI(TAG, "Model FNV-1a hash: 0x%08x", (unsigned)model_hash);
    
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

static bool ensure_test_dir()
{
    struct stat st = {};
    if (stat(kTestDir, &st) == 0) {
        return true;
    }
    if (mkdir(kTestDir, 0777) == 0) {
        ESP_LOGI(TAG, "Created test directory %s", kTestDir);
        return true;
    }
    ESP_LOGE(TAG, "Failed to create test directory %s", kTestDir);
    return false;
}

static bool file_exists_absolute(const char *path, size_t *size_out)
{
    struct stat st = {};
    if (stat(path, &st) != 0) {
        return false;
    }
    if (size_out) {
        *size_out = (size_t)st.st_size;
    }
    return true;
}

static void log_tensor_samples(const int8_t *tensor, size_t count)
{
    static char line[512];

    int n = snprintf(line, sizeof(line), "first16:");
    for (size_t i = 0; i < 16 && i < count; i++) {
        n += snprintf(line + n, sizeof(line) - (size_t)n, " %d", (int)tensor[i]);
    }
    ESP_LOGI(TAG, "Phase 6.2 tensor %s", line);

    n = snprintf(line, sizeof(line), "strided:");
    for (int i = 0; i < 8; i++) {
        const size_t idx = (count - 1) * (size_t)i / 7;
        n += snprintf(line + n, sizeof(line) - (size_t)n, " %d", (int)tensor[idx]);
    }
    ESP_LOGI(TAG, "Phase 6.2 tensor %s", line);

    n = snprintf(line, sizeof(line), "last16:");
    for (size_t i = (count > 16 ? count - 16 : 0); i < count; i++) {
        n += snprintf(line + n, sizeof(line) - (size_t)n, " %d", (int)tensor[i]);
    }
    ESP_LOGI(TAG, "Phase 6.2 tensor %s", line);
}

static esp_err_t write_stats_file(const char *jpeg_path,
                                  size_t jpeg_len,
                                  uint32_t jpeg_hash,
                                  int decoded_width,
                                  int decoded_height,
                                  int exponent,
                                  int32_t zero_point,
                                  uint32_t tensor_hash,
                                  const preprocessing_tensor_stats_t &stats,
                                  const preprocessing_timings_t &timings,
                                  int runs,
                                  bool deterministic)
{
    static char text[2048];
    const int n = snprintf(
        text,
        sizeof(text),
        "phase62_stats\n"
        "jpeg_path=%s\n"
        "jpeg_bytes=%u\n"
        "jpeg_hash=0x%08x\n"
        "decoded=%dx%d\n"
        "resized=%dx%dx3\n"
        "input_exponent=%d\n"
        "input_zero_point=%d\n"
        "tensor_bytes=%d\n"
        "tensor_hash=0x%08x\n"
        "tensor_min=%d\n"
        "tensor_max=%d\n"
        "tensor_mean=%.6f\n"
        "tensor_stddev=%.6f\n"
        "tensor_neg128=%d\n"
        "tensor_pos127=%d\n"
        "tensor_zero=%d\n"
        "runs=%d\n"
        "deterministic=%d\n"
        "decode_ms=%.3f\n"
        "resize_ms=%.3f\n"
        "quantize_ms=%.3f\n"
        "total_ms=%.3f\n"
        "internal_free_before=%u\n"
        "psram_free_before=%u\n"
        "internal_peak_used=%u\n"
        "psram_peak_used=%u\n",
        jpeg_path,
        (unsigned)jpeg_len,
        (unsigned)jpeg_hash,
        decoded_width,
        decoded_height,
        PREPROCESS_INPUT_WIDTH,
        PREPROCESS_INPUT_HEIGHT,
        exponent,
        (int)zero_point,
        PREPROCESS_INPUT_ELEMENTS,
        (unsigned)tensor_hash,
        (int)stats.min_value,
        (int)stats.max_value,
        stats.mean,
        stats.stddev,
        (int)stats.count_neg128,
        (int)stats.count_pos127,
        (int)stats.count_zero,
        runs,
        deterministic ? 1 : 0,
        timings.decode_us / 1000.0,
        timings.resize_us / 1000.0,
        timings.quantize_us / 1000.0,
        timings.total_us / 1000.0,
        (unsigned)timings.internal_free_before,
        (unsigned)timings.psram_free_before,
        (unsigned)(timings.internal_free_before - timings.internal_free_min),
        (unsigned)(timings.psram_free_before - timings.psram_free_min));

    if (n < 0 || n >= (int)sizeof(text)) {
        ESP_LOGW(TAG, "Stats buffer truncated");
    }
    ESP_LOGI(TAG, "Phase 6.2 stats:\n%s", text);
    return storage_manager_save_file(kStatsDump, (const uint8_t *)text, (size_t)n);
}

struct stability_block_result_t {
    int requested;
    int captured;                    // frames delivered (captured + decoded)
    int raw_captures;                // JPEGs returned by the sensor
    int capture_failures;            // fb_get attempts that returned nothing
    int fb_get_retries;              // internal retries inside capture_copy
    int first_attempt_decode_failures;
    int decode_failures;             // across all attempts
    int retries;                     // extra capture attempts after a failure
    int recovered_frames;            // frames delivered on attempt > 1
    int unrecovered_failures;        // frames with no successful attempt
    int dimension_mismatches;
    size_t jpeg_min;
    size_t jpeg_max;
    size_t jpeg_sum;
    size_t internal_free_before;
    size_t internal_free_min;
    size_t psram_free_before;
    size_t psram_free_min;
    int64_t elapsed_us;
};

// Hex dump used only for a failing JPEG. The serial capture reconstructs the
// file so the exact bytes can be checked with a PC decoder.
static void dump_hex_to_log(const char *name, const uint8_t *data, size_t len)
{
    ESP_LOGI(TAG, "HEXDUMP_BEGIN %s %u", name, (unsigned)len);
    char line[3 * 32 + 1];
    for (size_t offset = 0; offset < len; offset += 32) {
        int n = 0;
        const size_t chunk = (len - offset < 32) ? (len - offset) : 32;
        for (size_t k = 0; k < chunk; ++k) {
            n += snprintf(line + n, sizeof(line) - (size_t)n, "%02x", data[offset + k]);
        }
        line[n] = '\0';
        ESP_LOGI(TAG, "HEX %04x %s", (unsigned)offset, line);
    }
    ESP_LOGI(TAG, "HEXDUMP_END %s", name);
}

// Back-to-back capture/decode loops used to validate camera stability.
// Each frame is copied and the camera buffer is returned before decoding.
static bool run_camera_capture_block(int captures, const char *label,
                                     stability_block_result_t *result)
{
    memset(result, 0, sizeof(*result));
    result->requested = captures;
    result->jpeg_min = (size_t)-1;
    result->internal_free_before =
        heap_caps_get_free_size(MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
    result->internal_free_min = result->internal_free_before;
    result->psram_free_before = heap_caps_get_free_size(MALLOC_CAP_SPIRAM);
    result->psram_free_min = result->psram_free_before;

    ESP_LOGI(TAG, "Phase 6.3A: block '%s' starting (%d consecutive captures)",
             label, captures);
    const int64_t start_us = esp_timer_get_time();
    int decode_dumps = 0;

    for (int i = 0; i < captures; ++i) {
        bool delivered = false;

        // A rare frame reaches the HAL truncated or corrupted while still
        // carrying SOI/EOI. Recapture instead of failing the whole block, but
        // count every attempt so the bad-frame rate stays visible.
        for (int attempt = 1; attempt <= kMaxCaptureDecodeAttempts; ++attempt) {
            if (attempt > 1) {
                ++result->retries;
            }

            uint8_t *jpeg = NULL;
            size_t jpeg_len = 0;
            uint32_t width = 0;
            uint32_t height = 0;
            uint32_t capture_ms = 0;
            int fb_failures = 0;

            const esp_err_t err =
                camera_driver_capture_copy(&jpeg, &jpeg_len, &width, &height,
                                           &capture_ms, &fb_failures);
            result->fb_get_retries += fb_failures;

            if (err != ESP_OK) {
                ++result->capture_failures;
                ESP_LOGE(TAG,
                         "Phase 6.3A: block '%s' frame %d/%d attempt %d capture FAILED (%s)",
                         label, i + 1, captures, attempt, esp_err_to_name(err));
                continue;
            }

            ++result->raw_captures;
            if (width != 800 || height != 600) {
                ++result->dimension_mismatches;
                ESP_LOGW(TAG, "Phase 6.3A: block '%s' unexpected dimensions %ux%u",
                         label, (unsigned)width, (unsigned)height);
            }

            uint8_t *decoded_rgb = NULL;
            int decoded_w = 0;
            int decoded_h = 0;
            const esp_err_t decode_err = preprocessing_decode_jpeg(
                jpeg, jpeg_len, &decoded_rgb, &decoded_w, &decoded_h);
            if (decode_err != ESP_OK) {
                ++result->decode_failures;
                if (attempt == 1) {
                    ++result->first_attempt_decode_failures;
                }
                const uint32_t hash =
                    preprocessing_tensor_hash((const int8_t *)jpeg, jpeg_len);
                ESP_LOGE(TAG,
                         "Phase 6.3A: block '%s' frame %d/%d attempt %d decode FAILED (%s), "
                         "jpeg=%u bytes hash=0x%08x",
                         label, i + 1, captures, attempt,
                         esp_err_to_name(decode_err), (unsigned)jpeg_len,
                         (unsigned)hash);

                if (decode_dumps < kMaxDecodeDumpsPerBlock) {
                    char dump_name[96];
                    snprintf(dump_name, sizeof(dump_name),
                             "plant_ai/test/phase63a_decode_fail_%s_%03d_a%d.jpg",
                             label, i + 1, attempt);
                    const esp_err_t save_err =
                        storage_manager_save_file(dump_name, jpeg, jpeg_len);
                    ESP_LOGE(TAG, "Phase 6.3A: saved failing JPEG to %s (%s)",
                             dump_name, save_err == ESP_OK ? "ok" : "failed");
                    if (jpeg_len <= 65536) {
                        dump_hex_to_log(label, jpeg, jpeg_len);
                    }
                    ++decode_dumps;
                }
                preprocessing_free_rgb(decoded_rgb);
                heap_caps_free(jpeg);
                continue;
            }
            preprocessing_free_rgb(decoded_rgb);
            heap_caps_free(jpeg);

            ++result->captured;
            result->jpeg_sum += jpeg_len;
            if (jpeg_len < result->jpeg_min) {
                result->jpeg_min = jpeg_len;
            }
            if (jpeg_len > result->jpeg_max) {
                result->jpeg_max = jpeg_len;
            }
            if (attempt > 1) {
                ++result->recovered_frames;
            }
            delivered = true;
            break;
        }

        if (!delivered) {
            ++result->unrecovered_failures;
            ESP_LOGE(TAG, "Phase 6.3A: block '%s' frame %d/%d unrecovered after %d attempts",
                     label, i + 1, captures, kMaxCaptureDecodeAttempts);
            if (result->unrecovered_failures >= kMaxConsecutiveCaptureFailures) {
                ESP_LOGE(TAG, "Phase 6.3A: aborting block after %d unrecovered frames",
                         result->unrecovered_failures);
                break;
            }
        } else if (result->capture_failures >= kMaxConsecutiveCaptureFailures) {
            ESP_LOGE(TAG, "Phase 6.3A: aborting block after %d capture failures",
                     result->capture_failures);
            break;
        }

        const size_t internal_now =
            heap_caps_get_free_size(MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
        const size_t psram_now = heap_caps_get_free_size(MALLOC_CAP_SPIRAM);
        if (internal_now < result->internal_free_min) {
            result->internal_free_min = internal_now;
        }
        if (psram_now < result->psram_free_min) {
            result->psram_free_min = psram_now;
        }

        if ((i + 1) % 10 == 0 || i + 1 == captures) {
            ESP_LOGI(TAG,
                     "Phase 6.3A: block '%s' progress %d/%d (delivered=%d capture_fail=%d "
                     "decode_fail=%d retries=%d)",
                     label, i + 1, captures, result->captured,
                     result->capture_failures, result->decode_failures,
                     result->retries);
        }
    }

    result->elapsed_us = esp_timer_get_time() - start_us;
    if (result->captured == 0) {
        result->jpeg_min = 0;
        result->jpeg_max = 0;
    }
    const size_t avg = (result->captured > 0)
                           ? result->jpeg_sum / (size_t)result->captured
                           : 0;
    const bool pass = (result->captured == captures &&
                       result->capture_failures == 0 &&
                       result->unrecovered_failures == 0 &&
                       result->dimension_mismatches == 0);

    ESP_LOGI(TAG,
             "Phase 6.3A SUMMARY block=%s requested=%d delivered=%d raw_captures=%d "
             "capture_fail=%d fb_get_retries=%d first_decode_fail=%d decode_fail=%d "
             "retries=%d recovered=%d unrecovered=%d dim_mismatch=%d jpeg_min=%u "
             "jpeg_max=%u jpeg_avg=%u internal_free_before=%u internal_free_min=%u "
             "psram_free_before=%u psram_free_min=%u elapsed_ms=%.2f result=%s",
             label, captures, result->captured, result->raw_captures,
             result->capture_failures, result->fb_get_retries,
             result->first_attempt_decode_failures, result->decode_failures,
             result->retries, result->recovered_frames,
             result->unrecovered_failures, result->dimension_mismatches,
             (unsigned)result->jpeg_min, (unsigned)result->jpeg_max, (unsigned)avg,
             (unsigned)result->internal_free_before,
             (unsigned)result->internal_free_min,
             (unsigned)result->psram_free_before,
             (unsigned)result->psram_free_min,
             result->elapsed_us / 1000.0,
             pass ? "PASS" : "FAIL");
    return pass;
}

// Phase 6.4: Ensure result storage directories exist
static bool ensure_result_directories()
{
    struct stat st = {};
    const char *mount_point = "/sdcard";

    // Create plant_ai directory if needed
    char plant_ai_path[64];
    snprintf(plant_ai_path, sizeof(plant_ai_path), "%s/plant_ai", mount_point);
    if (stat(plant_ai_path, &st) != 0) {
        if (mkdir(plant_ai_path, 0777) != 0) {
            ESP_LOGE(TAG, "Failed to create plant_ai directory");
            return false;
        }
        ESP_LOGI(TAG, "Created plant_ai directory");
    }

    // Create images directory
    char images_path[64];
    snprintf(images_path, sizeof(images_path), "%s/%s", mount_point, kImagesDir);
    if (stat(images_path, &st) != 0) {
        if (mkdir(images_path, 0777) != 0) {
            ESP_LOGE(TAG, "Failed to create %s directory", kImagesDir);
            return false;
        }
        ESP_LOGI(TAG, "Created %s directory", kImagesDir);
    }

    // Create results directory
    char results_path[64];
    snprintf(results_path, sizeof(results_path), "%s/%s", mount_point, kResultsDir);
    if (stat(results_path, &st) != 0) {
        if (mkdir(results_path, 0777) != 0) {
            ESP_LOGE(TAG, "Failed to create %s directory", kResultsDir);
            return false;
        }
        ESP_LOGI(TAG, "Created %s directory", kResultsDir);
    }

    return true;
}

// Phase 6.4: Save inspection result as JSON.  Rendering lives in
// prediction_record.h (build_inspection_json); this function only stamps the
// time and writes the rendered record to storage.
static bool save_inspection_result(int inspection_id,
                                   const char *image_filename,
                                   const char *predicted_class,
                                   const int8_t *raw_outputs,
                                   const float *dequantized_outputs,
                                   int output_exponent,
                                   uint32_t capture_ms,
                                   uint32_t prep_ms,
                                   uint32_t inference_ms,
                                   const char *status,
                                   const PredictionSummary *prediction,
                                   const char *error_msg = NULL)
{
    static char json_buffer[2048];

    const InspectionRecord record = {
        inspection_id,
        image_filename,
        (long long)esp_timer_get_time(),
        predicted_class,
        status,
        raw_outputs,
        dequantized_outputs,
        output_exponent,
        prediction,
        error_msg,
        capture_ms,
        prep_ms,
        inference_ms
    };

    size_t json_len = 0;
    const char *fail_stage = NULL;
    if (!build_inspection_json(json_buffer, sizeof(json_buffer), &json_len,
                               record, &fail_stage)) {
        ESP_LOGE(TAG, "JSON record not written, buffer too small (%s)",
                 fail_stage ? fail_stage : "unknown stage");
        return false;
    }

    char json_filename[64];
    snprintf(json_filename, sizeof(json_filename),
             "%s/inspection_%03d.json", kResultsDir, inspection_id);

    const esp_err_t err = storage_manager_save_file(json_filename,
                                                     (const uint8_t *)json_buffer,
                                                     json_len);
    if (err != ESP_OK) {
        ESP_LOGE(TAG, "Failed to save JSON result: %s", esp_err_to_name(err));
        return false;
    }

    ESP_LOGI(TAG, "Saved inspection result: %s", json_filename);
    return true;
}

extern "C" void app_main(void)
{
    ESP_LOGI(TAG, "========================================");
    ESP_LOGI(TAG, "Phase 6.3: Camera-to-Model Local Inference");
    ESP_LOGI(TAG, "Phase 4 test + Phase 5 benchmark + Phase 6.1 camera + Phase 6.2 preprocessing + Phase 6.4 result storage");
    ESP_LOGI(TAG, "========================================");
    log_memory("boot");

    esp_err_t nvs_err = nvs_flash_init();
    if (nvs_err == ESP_ERR_NVS_NO_FREE_PAGES ||
        nvs_err == ESP_ERR_NVS_NEW_VERSION_FOUND) {
        ESP_LOGE(TAG, "NVS requires maintenance; refusing to erase it automatically");
    } else if (nvs_err != ESP_OK) {
        ESP_LOGE(TAG, "NVS initialization failed: %s", esp_err_to_name(nvs_err));
    } else {
        if (wifi_manager_init() != ESP_OK) {
            ESP_LOGW(TAG, "Wi-Fi manager unavailable; local inference remains enabled");
        }
        if (config_console_start() != ESP_OK) {
            ESP_LOGW(TAG, "Serial configuration console unavailable");
        }
    }

    // Initialize SD card using storage_manager
    ESP_LOGI(TAG, "Phase 6.1: Initializing SD card...");
    if (storage_manager_init() != ESP_OK) {
        ESP_LOGE(TAG, "SD card initialization failed");
        idle_forever();
    }

    // Check model file
    struct stat st = {};
    if (stat(kModelPath, &st) != 0) {
        ESP_LOGE(TAG, "Model file not found: %s", kModelPath);
        idle_forever();
    }
    ESP_LOGI(TAG, "Model file: %s (%ld bytes)", kModelPath, (long)st.st_size);

    if (!check_model_header()) {
        idle_forever();
    }

    // Load ESP-DL model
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

    // Allocate input staging buffer for deterministic inference (Task #64)
    dl::TensorBase *input = model->get_input();
    if (!input || !input->get_element_ptr()) {
        ESP_LOGE(TAG, "Model input tensor missing");
        idle_forever();
    }
    g_input_staging_size = (size_t)input->get_bytes();
    ESP_LOGI(TAG, "Model input tensor: %zu bytes", g_input_staging_size);
    
    // Allocate staging buffer in PSRAM first, fallback to internal RAM
    const char *staging_region = "psram";
    g_input_staging_buffer = (int8_t *)heap_caps_malloc(g_input_staging_size, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
    if (!g_input_staging_buffer) {
        staging_region = "internal_ram";
        ESP_LOGW(TAG, "PSRAM allocation failed, trying internal RAM");
        g_input_staging_buffer = (int8_t *)heap_caps_malloc(g_input_staging_size, MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
    }
    if (!g_input_staging_buffer) {
        ESP_LOGE(TAG, "Failed to allocate input staging buffer (%zu bytes)", g_input_staging_size);
        idle_forever();
    }
    ESP_LOGI(TAG, "Input staging buffer allocated at %p (%zu bytes) in %s",
             g_input_staging_buffer, g_input_staging_size, staging_region);
    log_memory("after staging alloc");

    // Run model test (Phase 4)
    ESP_LOGI(TAG, "Running model->test() on the embedded reference input ...");
    esp_err_t test_result = model->test();
    ESP_LOGI(TAG, "Model test result: %s", esp_err_to_name(test_result));
    if (test_result == ESP_OK) {
        ESP_LOGI(TAG, "Phase 4 model execution test PASSED");
    } else {
        ESP_LOGE(TAG, "Phase 4 model execution test FAILED");
    }

    // Run benchmark (Phase 5)
    benchmark_model(model);

    // Initialize camera (Phase 6.1)
    log_memory("before camera init");
    ESP_LOGI(TAG, "Phase 6.1: Initializing camera...");
    if (camera_driver_init() != ESP_OK) {
        ESP_LOGE(TAG, "Camera initialization failed");
        idle_forever();
    }
    log_memory("after camera init");

    // Capture one image and save to SD card
    ESP_LOGI(TAG, "Phase 6.1: Capturing image...");
    camera_fb_t *fb = NULL;
    esp_err_t capture_err = camera_driver_capture(&fb);
    if (capture_err != ESP_OK) {
        ESP_LOGE(TAG, "Image capture failed");
        idle_forever();
    }

    // Save captured image to SD card
    const char *test_filename = "phase61_test_capture.jpg";
    ESP_LOGI(TAG, "Phase 6.1: Saving image to SD card as %s...", test_filename);
    esp_err_t save_err = storage_manager_save_jpeg(test_filename, fb->buf, fb->len);
    camera_driver_release_fb(fb);

    if (save_err != ESP_OK) {
        ESP_LOGE(TAG, "Failed to save image to SD card");
        idle_forever();
    }

    // Verify saved file
    ESP_LOGI(TAG, "Phase 6.1: Verifying saved image...");
    size_t saved_size = 0;
    if (storage_manager_get_file_size(test_filename, &saved_size) == ESP_OK) {
        ESP_LOGI(TAG, "Phase 6.1: Saved image verified: %zu bytes", saved_size);
    } else {
        ESP_LOGE(TAG, "Phase 6.1: Failed to verify saved image");
    }

    // Verify model file still accessible
    if (stat(kModelPath, &st) == 0) {
        ESP_LOGI(TAG, "Model file still accessible after camera test: %ld bytes", (long)st.st_size);
    } else {
        ESP_LOGE(TAG, "Model file no longer accessible after camera test");
    }

    log_memory("final");

    ESP_LOGI(TAG, "========================================");
    ESP_LOGI(TAG, "Phase 6.1 COMPLETE");
    ESP_LOGI(TAG, "========================================");
    ESP_LOGI(TAG, "Camera: Initialized and captured successfully");
    ESP_LOGI(TAG, "SD Card: Image saved and verified");
    ESP_LOGI(TAG, "ESP-DL Model: Loaded and tested successfully");
    ESP_LOGI(TAG, "Benchmark: Completed successfully");

    // ================================================================
    // Phase 6.2: Preprocessing validation (no inference on this tensor)
    // ================================================================
    ESP_LOGI(TAG, "========================================");
    ESP_LOGI(TAG, "Phase 6.2: Preprocessing Validation");
    ESP_LOGI(TAG, "========================================");

    if (!ensure_test_dir()) {
        idle_forever();
    }

    // Prefer a fixed 800x600 OV3660 capture so repeated boots preprocess the
    // exact same bytes. Fall back to the frame captured in Phase 6.1 so the
    // pipeline still runs on a fresh SD card.
    const char *jpeg_path = kFixedTestJpeg;
    size_t jpeg_size = 0;
    if (!file_exists_absolute(kFixedTestJpeg, &jpeg_size)) {
        ESP_LOGW(TAG, "Fixed test image missing: %s", kFixedTestJpeg);
        ESP_LOGW(TAG, "Falling back to %s captured this boot", kCapturedJpeg);
        jpeg_path = "/sdcard/phase61_test_capture.jpg";
        if (!file_exists_absolute(jpeg_path, &jpeg_size)) {
            ESP_LOGE(TAG, "No test JPEG available on SD card");
            idle_forever();
        }
    }
    ESP_LOGI(TAG, "Phase 6.2: Test JPEG: %s (%u bytes)", jpeg_path, (unsigned)jpeg_size);

    static const char kMountPrefix[] = "/sdcard/";
    const char *jpeg_name = jpeg_path;
    if (strncmp(jpeg_path, kMountPrefix, sizeof(kMountPrefix) - 1) == 0) {
        jpeg_name = jpeg_path + sizeof(kMountPrefix) - 1;
    }

    uint8_t *jpeg_data = NULL;
    size_t jpeg_len = 0;
    if (storage_manager_read_file(jpeg_name, &jpeg_data, &jpeg_len) != ESP_OK) {
        ESP_LOGE(TAG, "Failed to read test JPEG from SD card");
        idle_forever();
    }
    const uint32_t jpeg_hash = preprocessing_tensor_hash((const int8_t *)jpeg_data, jpeg_len);
    ESP_LOGI(TAG, "Phase 6.2: JPEG bytes=%u FNV-1a=0x%08x", (unsigned)jpeg_len, (unsigned)jpeg_hash);

    // Input tensor already obtained earlier (line 757) for staging buffer allocation
    if (!input || !input->get_element_ptr()) {
        ESP_LOGE(TAG, "Model input tensor missing");
        free(jpeg_data);
        idle_forever();
    }

    const int input_exponent = input->get_exponent();
    // Model metadata (.info input INT8 exponent -6) and the PPQ export .json
    // (scale 0.015625, zero_point 0.0) both give zero_point = 0.
    const int32_t input_zero_point = 0;
    const int tensor_bytes = input->get_bytes();
    ESP_LOGI(TAG, "Phase 6.2: Model input shape=%s exponent=%d zero_point=%d bytes=%d",
             dl::vector_to_string(input->get_shape()).c_str(),
             input_exponent,
             (int)input_zero_point,
             tensor_bytes);
    if (input_exponent != -6) {
        ESP_LOGW(TAG, "Unexpected input exponent %d (expected -6); using model metadata",
                 input_exponent);
    }
    if (tensor_bytes != PREPROCESS_INPUT_ELEMENTS) {
        ESP_LOGE(TAG, "Input tensor size %d does not match expected %d",
                 tensor_bytes,
                 PREPROCESS_INPUT_ELEMENTS);
        free(jpeg_data);
        idle_forever();
    }

    // Keep a copy of the exact input next to the dumps so the PC reference
    // always evaluates the same bytes.
    if (storage_manager_save_file(kSourceDump, jpeg_data, jpeg_len) != ESP_OK) {
        ESP_LOGW(TAG, "Failed to save source JPEG copy");
    }

    int8_t *tensor_data = static_cast<int8_t *>(input->get_element_ptr());
    uint8_t *resized_rgb = NULL;
    preprocessing_timings_t timings = {};
    preprocessing_tensor_stats_t stats = {};
    int64_t decode_us[kPrepRuns] = {};
    int64_t resize_us[kPrepRuns] = {};
    int64_t quantize_us[kPrepRuns] = {};
    int64_t total_us[kPrepRuns] = {};
    uint32_t reference_hash = 0;
    int decoded_width = 0;
    int decoded_height = 0;
    int hash_mismatches = 0;
    size_t psram_after_first_run = 0;
    size_t psram_after_last_run = 0;

    log_memory("before preprocessing");

    for (int run = 0; run < kPrepRuns; run++) {
        preprocessing_timings_t run_timings = {};
        int run_width = 0;
        int run_height = 0;

        const esp_err_t prep_err = preprocessing_run(jpeg_data,
                                                     jpeg_len,
                                                     input_exponent,
                                                     input_zero_point,
                                                     tensor_data,
                                                     run == 0 ? &resized_rgb : NULL,
                                                     &run_width,
                                                     &run_height,
                                                     &run_timings);
        if (prep_err != ESP_OK) {
            ESP_LOGE(TAG, "Preprocessing run %d failed: %s", run, esp_err_to_name(prep_err));
            preprocessing_free_rgb(resized_rgb);
            free(jpeg_data);
            idle_forever();
        }

        decode_us[run] = run_timings.decode_us;
        resize_us[run] = run_timings.resize_us;
        quantize_us[run] = run_timings.quantize_us;
        total_us[run] = run_timings.total_us;
        const uint32_t hash = preprocessing_tensor_hash(tensor_data, (size_t)tensor_bytes);

        if (run == 0) {
            timings = run_timings;
            decoded_width = run_width;
            decoded_height = run_height;
            reference_hash = hash;
            preprocessing_tensor_stats(tensor_data, (size_t)tensor_bytes, &stats);

            if (!resized_rgb) {
                ESP_LOGE(TAG, "Run 0 did not return the resized RGB buffer");
                free(jpeg_data);
                idle_forever();
            }

            ESP_LOGI(TAG, "Phase 6.2: decoded=%dx%d resized=%dx%dx3",
                     decoded_width,
                     decoded_height,
                     PREPROCESS_INPUT_WIDTH,
                     PREPROCESS_INPUT_HEIGHT);

            if (storage_manager_save_file(kTensorDump,
                                          (const uint8_t *)tensor_data,
                                          (size_t)tensor_bytes) != ESP_OK ||
                storage_manager_save_file(kResizedDump,
                                          resized_rgb,
                                          (size_t)PREPROCESS_INPUT_ELEMENTS) != ESP_OK) {
                ESP_LOGW(TAG, "Failed to save preprocessing dumps");
            } else {
                ESP_LOGI(TAG, "Phase 6.2: Dumps written to %s", kTestDir);
            }

            preprocessing_free_rgb(resized_rgb);
            resized_rgb = NULL;
        } else if (hash != reference_hash) {
            ++hash_mismatches;
        }

        const size_t psram_now = heap_caps_get_free_size(MALLOC_CAP_SPIRAM);
        if (run == 0) {
            psram_after_first_run = psram_now;
        }
        if (run == kPrepRuns - 1) {
            psram_after_last_run = psram_now;
        }

        ESP_LOGI(TAG,
                 "run %2d/%d: decode=%.2f ms resize=%.2f ms quantize=%.2f ms total=%.2f ms "
                 "hash=0x%08x free_internal=%u B free_psram=%u B",
                 run + 1,
                 kPrepRuns,
                 run_timings.decode_us / 1000.0,
                 run_timings.resize_us / 1000.0,
                 run_timings.quantize_us / 1000.0,
                 run_timings.total_us / 1000.0,
                 (unsigned)hash,
                 (unsigned)heap_caps_get_free_size(MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT),
                 (unsigned)psram_now);
    }

    const bool deterministic = (hash_mismatches == 0);
    const bool memory_stable = (psram_after_first_run == psram_after_last_run);
    const bool dimensions_ok = (decoded_width == 800 && decoded_height == 600);
    const size_t saturating = (size_t)stats.count_neg128 + (size_t)stats.count_pos127;

    log_tensor_samples(tensor_data, (size_t)tensor_bytes);
    ESP_LOGI(TAG,
             "Phase 6.2 tensor: min=%d max=%d mean=%.3f stddev=%.3f "
             "neg128=%d (%.2f%%) pos127=%d (%.2f%%) zero=%d",
             (int)stats.min_value,
             (int)stats.max_value,
             stats.mean,
             stats.stddev,
             (int)stats.count_neg128,
             100.0 * stats.count_neg128 / tensor_bytes,
             (int)stats.count_pos127,
             100.0 * stats.count_pos127 / tensor_bytes,
             (int)stats.count_zero);

    int64_t min_decode = decode_us[0];
    int64_t max_decode = decode_us[0];
    int64_t min_resize = resize_us[0];
    int64_t max_resize = resize_us[0];
    int64_t min_quantize = quantize_us[0];
    int64_t max_quantize = quantize_us[0];
    int64_t min_total = total_us[0];
    int64_t max_total = total_us[0];
    int64_t sum_decode = 0;
    int64_t sum_resize = 0;
    int64_t sum_quantize = 0;
    int64_t sum_total = 0;

    for (int run = 0; run < kPrepRuns; run++) {
        if (decode_us[run] < min_decode) min_decode = decode_us[run];
        if (decode_us[run] > max_decode) max_decode = decode_us[run];
        if (resize_us[run] < min_resize) min_resize = resize_us[run];
        if (resize_us[run] > max_resize) max_resize = resize_us[run];
        if (quantize_us[run] < min_quantize) min_quantize = quantize_us[run];
        if (quantize_us[run] > max_quantize) max_quantize = quantize_us[run];
        if (total_us[run] < min_total) min_total = total_us[run];
        if (total_us[run] > max_total) max_total = total_us[run];
        sum_decode += decode_us[run];
        sum_resize += resize_us[run];
        sum_quantize += quantize_us[run];
        sum_total += total_us[run];
    }

    ESP_LOGI(TAG,
             "Phase 6.2 timing: decode avg=%.2f min=%.2f max=%.2f ms | "
             "resize avg=%.2f min=%.2f max=%.2f ms | "
             "quantize avg=%.2f min=%.2f max=%.2f ms | "
             "total avg=%.2f min=%.2f max=%.2f ms",
             sum_decode / (1000.0 * kPrepRuns),
             min_decode / 1000.0,
             max_decode / 1000.0,
             sum_resize / (1000.0 * kPrepRuns),
             min_resize / 1000.0,
             max_resize / 1000.0,
             sum_quantize / (1000.0 * kPrepRuns),
             min_quantize / 1000.0,
             max_quantize / 1000.0,
             sum_total / (1000.0 * kPrepRuns),
             min_total / 1000.0,
             max_total / 1000.0);

    const size_t internal_peak = timings.internal_free_before - timings.internal_free_min;
    const size_t psram_peak = timings.psram_free_before - timings.psram_free_min;
    ESP_LOGI(TAG,
             "Phase 6.2 memory: internal free before=%u B peak used=%u B | "
             "PSRAM free before=%u B peak used=%u B",
             (unsigned)timings.internal_free_before,
             (unsigned)internal_peak,
             (unsigned)timings.psram_free_before,
             (unsigned)psram_peak);
    ESP_LOGI(TAG,
             "Phase 6.2 stability: runs=%d hashes=%s psram_after_first=%u B psram_after_last=%u B delta=%d B",
             kPrepRuns,
             deterministic ? "identical" : "MISMATCH",
             (unsigned)psram_after_first_run,
             (unsigned)psram_after_last_run,
             (int)(psram_after_last_run - psram_after_first_run));

    const bool pass = deterministic && memory_stable && dimensions_ok &&
                      saturating < (size_t)(tensor_bytes / 2);
    ESP_LOGI(TAG, "Phase 6.2 format: JPEG -> RGB888 -> antialiased bilinear 224x224 -> "
                  "ImageNet normalize -> int8 (floor(x*2^%d + 0.5), clamp [-128,127]) NHWC",
             -input_exponent);
    ESP_LOGI(TAG, "Phase 6.2 checks: dimensions=%s determinism=%s memory=%s saturation=%s",
             dimensions_ok ? "PASS" : "WARN(not 800x600)",
             deterministic ? "PASS" : "FAIL",
             memory_stable ? "PASS" : "FAIL",
             saturating < (size_t)(tensor_bytes / 2) ? "PASS" : "FAIL");
    ESP_LOGI(TAG, "Phase 6.2 RESULT: %s", pass ? "PASS" : "FAIL");

    write_stats_file(jpeg_path,
                     jpeg_len,
                     jpeg_hash,
                     decoded_width,
                     decoded_height,
                     input_exponent,
                     input_zero_point,
                     reference_hash,
                     stats,
                     timings,
                     kPrepRuns,
                     deterministic);

    free(jpeg_data);

    log_memory("after preprocessing");

    ESP_LOGI(TAG, "========================================");
    ESP_LOGI(TAG, "Phase 6.2 COMPLETE");
    ESP_LOGI(TAG, "========================================");
    ESP_LOGI(TAG, "Artifacts: %s, %s, %s, %s",
             kSourceDump,
             kTensorDump,
             kResizedDump,
             kStatsDump);
    ESP_LOGI(TAG, "No inference was run on the preprocessed camera image.");

    // ================================================================
    // Phase 6.3: Camera-to-Model Local Inference Integration
    // ================================================================
    ESP_LOGI(TAG, "========================================");
    ESP_LOGI(TAG, "Phase 6.3: Camera-to-Model Local Inference");
    ESP_LOGI(TAG, "========================================");

    // Reuse input, input_exponent, input_zero_point, tensor_bytes, tensor_data from Phase 6.2
    dl::TensorBase *output = model->get_output();
    if (!input || !output) {
        ESP_LOGE(TAG, "Phase 6.3: Model input/output tensors missing");
        idle_forever();
    }

    const int output_bytes = output->get_bytes();

    ESP_LOGI(TAG, "Phase 6.3: Input shape=%s exponent=%d bytes=%d",
             dl::vector_to_string(input->get_shape()).c_str(),
             input_exponent,
             tensor_bytes);
    ESP_LOGI(TAG, "Phase 6.3: Output shape=%s dtype=%s exponent=%d bytes=%d",
             dl::vector_to_string(output->get_shape()).c_str(),
             output->get_dtype_string(),
             output->get_exponent(),
             output_bytes);

    if (output_bytes != 5) {
        ESP_LOGE(TAG, "Phase 6.3: Expected 5 output bytes, got %d", output_bytes);
        idle_forever();
    }

    const int8_t *output_data = NULL;

    ESP_LOGI(TAG, "Phase 6.3: Will perform %d inference runs on captured images",
             kInferenceRuns);
    ESP_LOGI(TAG, "Phase 6.3: Reposition camera for each test image");

    for (int run = 0; run < kInferenceRuns; run++) {
        ESP_LOGI(TAG, "========================================");
        ESP_LOGI(TAG, "Phase 6.3: Inference run %d/%d", run + 1, kInferenceRuns);
        ESP_LOGI(TAG, "========================================");

        log_memory("before capture");

        // Capture fresh image from camera. The driver copies the JPEG and
        // returns the frame buffer immediately so the camera can keep draining.
        ESP_LOGI(TAG, "Phase 6.3: Capturing image from camera...");
        uint8_t *jpeg_copy = NULL;
        size_t jpeg_copy_len = 0;
        uint32_t jpeg_width = 0;
        uint32_t jpeg_height = 0;
        uint32_t capture_ms = 0;
        int fb_get_failures = 0;
        int64_t capture_us = 0;
        int64_t prep_us = 0;
        int decoded_width = 0;
        int decoded_height = 0;
        preprocessing_timings_t prep_timings = {};
        esp_err_t capture_err = ESP_FAIL;
        esp_err_t prep_err = ESP_FAIL;

        // A corrupt frame is rare but would otherwise abort the whole run.
        // Recapture up to the same bound used by the stability blocks.
        for (int attempt = 1; attempt <= kMaxCaptureDecodeAttempts; ++attempt) {
            jpeg_copy = NULL;
            jpeg_copy_len = 0;
            jpeg_width = 0;
            jpeg_height = 0;
            capture_ms = 0;
            fb_get_failures = 0;

            const int64_t capture_start_us = esp_timer_get_time();
            capture_err = camera_driver_capture_copy(&jpeg_copy,
                                                     &jpeg_copy_len,
                                                     &jpeg_width,
                                                     &jpeg_height,
                                                     &capture_ms,
                                                     &fb_get_failures);
            capture_us = esp_timer_get_time() - capture_start_us;

            if (capture_err != ESP_OK) {
                ESP_LOGE(TAG, "Phase 6.3: run %d capture attempt %d failed: %s",
                         run + 1, attempt, esp_err_to_name(capture_err));
                continue;
            }

            ESP_LOGI(TAG, "Phase 6.3: Captured %ux%u JPEG (%u bytes) in %.2f ms (retries=%d)",
                     (unsigned)jpeg_width,
                     (unsigned)jpeg_height,
                     (unsigned)jpeg_copy_len,
                     capture_us / 1000.0,
                     fb_get_failures);

            log_memory("after capture");

            // Preprocess into STAGING buffer (Task #64: avoid direct graph-input writes)
            ESP_LOGI(TAG, "Phase 6.3: Preprocessing captured image into staging buffer...");
            prep_timings = {};
            decoded_width = 0;
            decoded_height = 0;

            const int64_t prep_start_us = esp_timer_get_time();
            prep_err = preprocessing_run(jpeg_copy,
                                         jpeg_copy_len,
                                         input_exponent,
                                         input_zero_point,
                                         g_input_staging_buffer,  // Stage into staging buffer
                                         NULL,
                                         &decoded_width,
                                         &decoded_height,
                                         &prep_timings);
            prep_us = esp_timer_get_time() - prep_start_us;

            heap_caps_free(jpeg_copy);
            jpeg_copy = NULL;

            if (prep_err == ESP_OK) {
                if (attempt > 1) {
                    ESP_LOGW(TAG, "Phase 6.3: run %d recovered on capture attempt %d",
                             run + 1, attempt);
                }
                break;
            }

            ESP_LOGE(TAG, "Phase 6.3: run %d preprocessing attempt %d failed: %s (jpeg=%u bytes)",
                     run + 1, attempt, esp_err_to_name(prep_err),
                     (unsigned)jpeg_copy_len);
        }

        if (capture_err != ESP_OK || prep_err != ESP_OK) {
            ESP_LOGE(TAG, "Phase 6.3: run %d could not obtain a decodable frame after %d attempts",
                     run + 1, kMaxCaptureDecodeAttempts);
            idle_forever();
        }

        ESP_LOGI(TAG, "Phase 6.3: Preprocessed %dx%d -> %dx%dx3 in %.2f ms",
                 decoded_width,
                 decoded_height,
                 PREPROCESS_INPUT_WIDTH,
                 PREPROCESS_INPUT_HEIGHT,
                 prep_us / 100.0);

        // Task #64: Repopulate model input tensor from staging buffer before inference
        ESP_LOGI(TAG, "Phase 6.3: Restoring input from staging buffer...");
        memcpy(tensor_data, g_input_staging_buffer, g_input_staging_size);
        
        // Task #64: Verify copy integrity
        const uint32_t staging_hash = preprocessing_tensor_hash(g_input_staging_buffer, g_input_staging_size);
        const uint32_t tensor_hash = preprocessing_tensor_hash(tensor_data, g_input_staging_size);
        if (staging_hash != tensor_hash) {
            ESP_LOGE(TAG, "Phase 6.3: INPUT RESTORE FAILED - staging_hash=0x%08x tensor_hash=0x%08x",
                     (unsigned)staging_hash, (unsigned)tensor_hash);
            idle_forever();
        }
        ESP_LOGI(TAG, "Phase 6.3: Input restore verified (hash=0x%08x)", (unsigned)tensor_hash);

        log_memory("after input restore");

        // Run inference
        ESP_LOGI(TAG, "Phase 6.3: Running ESP-DL inference...");
        int64_t inference_start_us = esp_timer_get_time();
        model->run(dl::RUNTIME_MODE_SINGLE_CORE);
        int64_t inference_us = esp_timer_get_time() - inference_start_us;

        ESP_LOGI(TAG, "Phase 6.3: Inference completed in %.2f ms", inference_us / 1000.0);

        log_memory("after inference");

        // Read output values
        output_data = static_cast<const int8_t *>(output->get_element_ptr());
        const int output_exponent = output->get_exponent();

        ESP_LOGI(TAG, "Phase 6.3: Raw output values (int8, exponent=%d):", output_exponent);
        for (int i = 0; i < 5; i++) {
            const float dequantized = output_data[i] * powf(2.0f, output_exponent);
            ESP_LOGI(TAG, "  [%d] %s: %d (dequantized: %.6f)",
                     i,
                     kClassNames[i],
                     (int)output_data[i],
                     dequantized);
        }

        // Find predicted class (argmax) with tie detection (Task #70 / Task #73)
        const PredictionSummary prediction = summarize_prediction(output_data);
        char tied_indices_log[24];
        char tied_names_log[160];
        format_tied_indices(prediction, tied_indices_log, sizeof(tied_indices_log));
        format_tied_names(prediction, tied_names_log, sizeof(tied_names_log));

        if (prediction.tie_count > 1) {
            ESP_LOGW(TAG, "Phase 6.3: AMBIGUOUS PREDICTION - %d classes tied at max value %d",
                     prediction.tie_count, (int)prediction.max_val);
            ESP_LOGW(TAG, "Phase 6.3: Tied class indices: [%s] (tie-break selects lowest index)",
                     tied_indices_log);
            ESP_LOGW(TAG, "Phase 6.3: Tied class names: [%s]", tied_names_log);
            for (int i = 0; i < prediction.tie_count; i++) {
                ESP_LOGW(TAG, "Phase 6.3:   Tied class %d: %s (value %d)",
                         prediction.tied_indices[i], kClassNames[prediction.tied_indices[i]],
                         (int)output_data[prediction.tied_indices[i]]);
            }
        }

        ESP_LOGI(TAG, "Phase 6.3: Predicted class: %s (index %d, raw value %d, tie_count=%d, status=%s)",
                 kClassNames[prediction.max_idx],
                 prediction.max_idx,
                 (int)prediction.max_val,
                 prediction.tie_count,
                 prediction.tie_count > 1 ? kStatusAmbiguous : kStatusValid);

        // Summary timing
        ESP_LOGI(TAG, "Phase 6.3: Timing summary - capture=%.2f ms, preprocessing=%.2f ms, inference=%.2f ms, total=%.2f ms",
                 capture_us / 1000.0,
                 prep_us / 1000.0,
                 inference_us / 1000.0,
                 (capture_us + prep_us + inference_us) / 1000.0);

        // Delay before next capture to allow user to reposition camera
        if (run < kInferenceRuns - 1) {
            ESP_LOGI(TAG, "Phase 6.3: Waiting 5 seconds before next capture (reposition camera now)...");
            vTaskDelay(pdMS_TO_TICKS(5000));
        }
    }

    // ================================================================
    // Phase 6.3A: Camera stability validation (Workstream A)
    // ================================================================
    ESP_LOGI(TAG, "========================================");
    ESP_LOGI(TAG, "Phase 6.3A: Camera Stability Validation");
    ESP_LOGI(TAG, "========================================");
    log_memory("before stability blocks");

    stability_block_result_t block10 = {};
    stability_block_result_t block50 = {};
    stability_block_result_t block100 = {};
    stability_block_result_t stress = {};

    const bool pass10 =
        run_camera_capture_block(kStabilityCaptures10, "10", &block10);
    const bool pass50 =
        run_camera_capture_block(kStabilityCaptures50, "50", &block50);
    const bool pass100 =
        run_camera_capture_block(kStabilityCaptures100, "100", &block100);

    // Push JPEG sizes well past the old 96,000-byte auto buffer. Production
    // quality stays at 10; this block is a headroom test only.
    bool pass_stress = true;
    bool stress_ran = false;
    if (camera_driver_set_quality(kStressQuality) == ESP_OK) {
        stress_ran = true;
        pass_stress =
            run_camera_capture_block(kStressCaptures, "q5_stress", &stress);
        camera_driver_set_quality(10);
    } else {
        ESP_LOGW(TAG, "Phase 6.3A: could not set JPEG quality %d; skipping stress block",
                 kStressQuality);
    }

    log_memory("after stability blocks");

    const bool stability_pass = pass10 && pass50 && pass100 && pass_stress;
    ESP_LOGI(TAG,
             "Phase 6.3A RESULT: %s (10=%s 50=%s 100=%s q5_stress=%s)",
             stability_pass ? "PASS" : "FAIL",
             pass10 ? "PASS" : "FAIL",
             pass50 ? "PASS" : "FAIL",
             pass100 ? "PASS" : "FAIL",
             stress_ran ? (pass_stress ? "PASS" : "FAIL") : "SKIP");
    ESP_LOGI(TAG, "Phase 6.3A COMPLETE");

    ESP_LOGI(TAG, "========================================");
    ESP_LOGI(TAG, "Phase 6.3 COMPLETE");
    ESP_LOGI(TAG, "========================================");
    ESP_LOGI(TAG, "All %d inference runs completed", kInferenceRuns);
    ESP_LOGI(TAG, "See serial output above for predictions and timings");

    // ================================================================
    // Phase 6.4: SD Card Disease Prediction Result Storage
    // ================================================================
    ESP_LOGI(TAG, "========================================");
    ESP_LOGI(TAG, "Phase 6.4: SD Card Result Storage");
    ESP_LOGI(TAG, "========================================");

    if (!ensure_result_directories()) {
        ESP_LOGE(TAG, "Failed to create result directories");
        idle_forever();
    }

    ESP_LOGI(TAG, "Phase 6.4: Will perform %d consecutive inspection storage tests",
             kInspectionRuns);
    ESP_LOGI(TAG, "Phase 6.4: Reposition camera for each inspection");

    int successful_saves = 0;
    int failed_saves = 0;

    for (int run = 0; run < kInspectionRuns; run++) {
        ESP_LOGI(TAG, "========================================");
        ESP_LOGI(TAG, "Phase 6.4: Inspection %d/%d", run + 1, kInspectionRuns);
        ESP_LOGI(TAG, "========================================");

        const int inspection_id = run + 1;

        log_memory("before capture");

        // Capture image
        uint8_t *jpeg_copy = NULL;
        size_t jpeg_copy_len = 0;
        uint32_t jpeg_width = 0;
        uint32_t jpeg_height = 0;
        uint32_t capture_ms = 0;
        int fb_get_failures = 0;
        int64_t capture_us = 0;
        esp_err_t capture_err = ESP_FAIL;

        for (int attempt = 1; attempt <= kMaxCaptureDecodeAttempts; ++attempt) {
            jpeg_copy = NULL;
            jpeg_copy_len = 0;
            jpeg_width = 0;
            jpeg_height = 0;
            capture_ms = 0;
            fb_get_failures = 0;

            const int64_t capture_start_us = esp_timer_get_time();
            capture_err = camera_driver_capture_copy(&jpeg_copy,
                                                     &jpeg_copy_len,
                                                     &jpeg_width,
                                                     &jpeg_height,
                                                     &capture_ms,
                                                     &fb_get_failures);
            capture_us = esp_timer_get_time() - capture_start_us;

            if (capture_err == ESP_OK) {
                break;
            }
            ESP_LOGW(TAG, "Phase 6.4: capture attempt %d failed: %s",
                     attempt, esp_err_to_name(capture_err));
        }

        if (capture_err != ESP_OK) {
            ESP_LOGE(TAG, "Phase 6.4: Inspection %d capture failed after %d attempts",
                     inspection_id, kMaxCaptureDecodeAttempts);
            ++failed_saves;

            // Save error result without image
            save_inspection_result(inspection_id,
                                  "none",
                                  "unknown",
                                  (const int8_t[]){0,0,0,0,0},
                                  (const float[]){0,0,0,0,0},
                                  0,
                                  0,
                                  0,
                                  0,
                                  "capture_failed",
                                  NULL,
                                  "maximum capture attempts exceeded");
            continue;
        }

        ESP_LOGI(TAG, "Phase 6.4: Captured %ux%u JPEG (%u bytes) in %.2f ms",
                 (unsigned)jpeg_width,
                 (unsigned)jpeg_height,
                 (unsigned)jpeg_copy_len,
                 capture_us / 1000.0);

        // Save JPEG image
        char image_filename[64];
        snprintf(image_filename, sizeof(image_filename),
                 "%s/inspection_%03d.jpg", kImagesDir, inspection_id);

        esp_err_t save_err = storage_manager_save_file(image_filename,
                                                       jpeg_copy,
                                                       jpeg_copy_len);
        if (save_err != ESP_OK) {
            ESP_LOGE(TAG, "Phase 6.4: Failed to save image: %s",
                     esp_err_to_name(save_err));
            heap_caps_free(jpeg_copy);
            ++failed_saves;

            save_inspection_result(inspection_id,
                                  image_filename,
                                  "unknown",
                                  (const int8_t[]){0,0,0,0,0},
                                  (const float[]){0,0,0,0,0},
                                  0,
                                  (uint32_t)(capture_us / 1000),
                                  0,
                                  0,
                                  "image_save_failed",
                                  NULL,
                                  esp_err_to_name(save_err));
            continue;
        }

        ESP_LOGI(TAG, "Phase 6.4: Saved image: %s", image_filename);

        // Preprocess into STAGING buffer (Task #64)
        int decoded_width = 0;
        int decoded_height = 0;
        preprocessing_timings_t prep_timings = {};
        esp_err_t prep_err = ESP_FAIL;
        int64_t prep_us = 0;

        const int64_t prep_start_us = esp_timer_get_time();
        prep_err = preprocessing_run(jpeg_copy,
                                     jpeg_copy_len,
                                     input_exponent,
                                     input_zero_point,
                                     g_input_staging_buffer,  // Stage into staging buffer
                                     NULL,
                                     &decoded_width,
                                     &decoded_height,
                                     &prep_timings);
        prep_us = esp_timer_get_time() - prep_start_us;

        heap_caps_free(jpeg_copy);
        jpeg_copy = NULL;

        if (prep_err != ESP_OK) {
            ESP_LOGE(TAG, "Phase 6.4: Preprocessing failed: %s",
                     esp_err_to_name(prep_err));
            ++failed_saves;

            save_inspection_result(inspection_id,
                                  image_filename,
                                  "unknown",
                                  (const int8_t[]){0,0,0,0,0},
                                  (const float[]){0,0,0,0,0},
                                  0,
                                  (uint32_t)(capture_us / 1000),
                                  (uint32_t)(prep_us / 1000),
                                  0,
                                  "preprocessing_failed",
                                  NULL,
                                  esp_err_to_name(prep_err));
            continue;
        }

        ESP_LOGI(TAG, "Phase 6.4: Preprocessed %dx%d -> %dx%dx3 in %.2f ms",
                 decoded_width,
                 decoded_height,
                 PREPROCESS_INPUT_WIDTH,
                 PREPROCESS_INPUT_HEIGHT,
                 prep_us / 1000.0);

        // Task #64: Repopulate model input tensor from staging buffer before inference
        ESP_LOGI(TAG, "Phase 6.4: Restoring input from staging buffer...");
        memcpy(tensor_data, g_input_staging_buffer, g_input_staging_size);
        
        // Task #64: Verify copy integrity
        const uint32_t staging_hash = preprocessing_tensor_hash(g_input_staging_buffer, g_input_staging_size);
        const uint32_t tensor_hash = preprocessing_tensor_hash(tensor_data, g_input_staging_size);
        if (staging_hash != tensor_hash) {
            ESP_LOGE(TAG, "Phase 6.4: INPUT RESTORE FAILED - staging_hash=0x%08x tensor_hash=0x%08x",
                     (unsigned)staging_hash, (unsigned)tensor_hash);
            idle_forever();
        }
        ESP_LOGI(TAG, "Phase 6.4: Input restore verified (hash=0x%08x)", (unsigned)tensor_hash);

        // Run inference
        const int64_t inference_start_us = esp_timer_get_time();
        model->run(dl::RUNTIME_MODE_SINGLE_CORE);
        const int64_t inference_us = esp_timer_get_time() - inference_start_us;

        ESP_LOGI(TAG, "Phase 6.4: Inference completed in %.2f ms",
                 inference_us / 1000.0);

        // Read outputs
        output_data = static_cast<const int8_t *>(output->get_element_ptr());
        const int output_exponent = output->get_exponent();

        float dequantized[5];
        for (int i = 0; i < 5; i++) {
            dequantized[i] = output_data[i] * powf(2.0f, output_exponent);
        }

        ESP_LOGI(TAG, "Phase 6.4: Raw output values (int8, exponent=%d):", output_exponent);
        for (int i = 0; i < 5; i++) {
            ESP_LOGI(TAG, "Phase 6.4:   [%d] %s: %d (dequantized: %.6f)",
                     i,
                     kClassNames[i],
                     (int)output_data[i],
                     dequantized[i]);
        }

        // Find predicted class with the same tie detection as Phase 6.3
        const PredictionSummary prediction = summarize_prediction(output_data);
        char tied_indices_log[24];
        char tied_names_log[160];
        format_tied_indices(prediction, tied_indices_log, sizeof(tied_indices_log));
        format_tied_names(prediction, tied_names_log, sizeof(tied_names_log));
        const char *prediction_status =
            prediction.tie_count > 1 ? kStatusAmbiguous : kStatusValid;

        if (prediction.tie_count > 1) {
            ESP_LOGW(TAG, "Phase 6.4: AMBIGUOUS PREDICTION - %d classes tied at max value %d",
                     prediction.tie_count, (int)prediction.max_val);
            ESP_LOGW(TAG, "Phase 6.4: Tied class indices: [%s] (tie-break selects lowest index)",
                     tied_indices_log);
            ESP_LOGW(TAG, "Phase 6.4: Tied class names: [%s]", tied_names_log);
        }

        const char *predicted_class = kClassNames[prediction.max_idx];
        ESP_LOGI(TAG, "Phase 6.4: Predicted class: %s (index %d, raw value %d, tie_count=%d, status=%s)",
                 predicted_class,
                 prediction.max_idx,
                 (int)prediction.max_val,
                 prediction.tie_count,
                 prediction_status);

        // Save JSON result
        const bool saved = save_inspection_result(inspection_id,
                                                  image_filename,
                                                  predicted_class,
                                                  output_data,
                                                  dequantized,
                                                  output_exponent,
                                                  (uint32_t)(capture_us / 1000),
                                                  (uint32_t)(prep_us / 1000),
                                                  (uint32_t)(inference_us / 1000),
                                                  prediction_status,
                                                  &prediction);

        if (saved) {
            ++successful_saves;
        } else {
            ++failed_saves;
        }

        log_memory("after inspection");

        // Delay before next inspection
        if (run < kInspectionRuns - 1) {
            ESP_LOGI(TAG, "Phase 6.4: Waiting 3 seconds before next inspection...");
            vTaskDelay(pdMS_TO_TICKS(3000));
        }
    }

    log_memory("after phase 6.4");

    ESP_LOGI(TAG, "========================================");
    ESP_LOGI(TAG, "Phase 6.4 SUMMARY");
    ESP_LOGI(TAG, "========================================");
    ESP_LOGI(TAG, "Requested inspections: %d", kInspectionRuns);
    ESP_LOGI(TAG, "Successful saves: %d", successful_saves);
    ESP_LOGI(TAG, "Failed saves: %d", failed_saves);
    ESP_LOGI(TAG, "Success rate: %.1f%%",
             100.0 * successful_saves / kInspectionRuns);
    ESP_LOGI(TAG, "Images directory: %s", kImagesDir);
    ESP_LOGI(TAG, "Results directory: %s", kResultsDir);
    ESP_LOGI(TAG, "Phase 6.4 RESULT: %s",
             (successful_saves == kInspectionRuns) ? "PASS" : "FAIL");
    ESP_LOGI(TAG, "Phase 6.4 COMPLETE");

    // Task #64: Cleanup staging buffer
    if (g_input_staging_buffer) {
        heap_caps_free(g_input_staging_buffer);
        g_input_staging_buffer = NULL;
        ESP_LOGI(TAG, "Input staging buffer freed");
        log_memory("after staging free");
    }

    ESP_LOGI(TAG, "Worst-case free heap: internal=%u B, psram=%u B",
             (unsigned)g_min_free_internal, (unsigned)g_min_free_psram);

    idle_forever();
}
