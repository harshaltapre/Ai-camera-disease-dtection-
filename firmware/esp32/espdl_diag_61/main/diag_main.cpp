/**
 * ESP-DL repeated-inference reproducibility diagnostic (Task 63 Option A: pre-fix E01)
 * ==================================================================================
 *
 * Isolated build. It reads the original, bias-consistent E01 model and the parity
 * tensor from the SD card and writes only into /sdcard/plant_ai/diag_61/. Nothing
 * here edits ESP-DL, either model artifact, the quantization exponents, the PC
 * references or the production firmware.
 *
 * Stages
 *   S0  baseline     : mount, hash + load the model once, log buffer pointers,
 *                      exponents, dtypes, memory, and hash the staged parity
 *                      input
 *   S1  reproduce    : memcpy staging -> input ONCE, verifying the copy landed,
 *                      then 10 runs. After every run: input FNV-1a + SHA-256,
 *                      the byte ranges THIS run overwrote (pre-run snapshot vs
 *                      live), cumulative drift vs the PC reference, all raw
 *                      INT8 outputs, output hash, diff vs previous run,
 *                      latency, free heap
 *   S2  control      : 10 runs, each preceded by a verified fresh memcpy
 *   S3  cold shot    : new Model instance, verified memcpy, one single run, and
 *                      the damage that one run did to its own input
 *   S4  alias map    : which runtime tensors overlap the input buffer, plus the
 *                      run-1 byte ranges from S1
 *   S5  self-test    : model->test() on another fresh instance, full vectors
 *
 * The PC reference tensor is re-hashed at every stage boundary; a measurement
 * taken after it changed in RAM is reported as invalid instead of silently used.
 * Each run yields to the scheduler so the IDLE tasks can feed the watchdog.
 */

#include "dl_model_base.hpp"
#include "fbs_model.hpp"
#include "storage_manager.h"
#include "esp_heap_caps.h"
#include "esp_log.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "mbedtls/sha256.h"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <inttypes.h>
#include <map>
#include <string>
#include <sys/stat.h>
#include <vector>

static const char *TAG = "diag61";

static constexpr const char *kModelPath =
    "/sdcard/plant_ai/model/E01_pre_fix.espdl";
static constexpr const char *kInputPathPrimary =
    "/sdcard/plant_ai/test/parity_input_00.bin";
static constexpr const char *kInputPathFallback =
    "/sdcard/plant_ai/test/parity_input.bin";
static constexpr const char *kResultsPath =
    "/sdcard/plant_ai/diag_61/task63_prefix_results.json";
static constexpr const char *kS3RawPath =
    "/sdcard/plant_ai/diag_61/task63_prefix_s3_raw_output.bin";

// Identity of the artifact and of the PC reference measurement for index 0
// (val_00002.jpg). Used only to assert we are measuring what we think we are.
static constexpr int kExpectedInputExponent = -6;
static constexpr int kExpectedOutputExponent = -5;
static constexpr const char *kModelSha256Expected =
    "67d11c623764317510b07081400027acd852d732ab13d4328790fc288af170b5";
static constexpr const char *kInputSha256Expected =
    "ed64f6c32dbea762103e36977081b96d37f272c0e5c5f3c7e50fb97baecb1d96";
static constexpr uint32_t kInputFnv1aExpected = 0x72fb1e27u;
static const int8_t kPcRawOutput[5] = {127, -5, -128, -128, 60};

static constexpr int kInputElements = 224 * 224 * 3;
static constexpr int kRuns = 10;
static constexpr int kAliasLimit = 40;
static constexpr int kRegionLimit = 32;
static constexpr int kLogRegionLimit = 3;

struct ByteRegion {
    long start = -1;
    int len = 0;
};

struct RunRec {
    int stage = 0;
    int index = 0;
    bool rememcpy = false;
    bool memcpy_verified = false;
    uint32_t fnv_before = 0;
    uint32_t fnv_after = 0;
    std::string sha_before;
    std::string sha_after;
    std::vector<int8_t> out;
    std::string out_sha;
    int out_size = 0;
    int out_diff_bytes = 0;
    std::string out_diff_desc;
    // Cumulative: live buffer vs the immutable PC staging copy.
    int input_diff_bytes = 0;
    long input_first_diff = -1;
    // Isolating: live buffer before this run vs after this run, i.e. exactly
    // what this single inference overwrote, as contiguous byte ranges.
    int input_changed_during_run = 0;
    int input_regions_total = 0;
    std::string input_region_ranges;
    long input_run_first_diff = -1;
    long input_run_last_diff = -1;
    int64_t latency_us = 0;
    uint32_t free_internal = 0;
    uint32_t free_psram = 0;
};

struct AliasRec {
    std::string name;
    uintptr_t base = 0;
    int bytes = 0;
    bool all_zero = false;
    bool overlaps_input = false;
    long overlap_bytes = 0;
};

struct LoadMem {
    std::string label;
    uint32_t before_internal = 0;
    uint32_t before_psram = 0;
    uint32_t after_internal = 0;
    uint32_t after_psram = 0;
};

struct DiagState {
    std::string error_msg;
    bool sd_mounted = false;
    bool model_hash_ok = false;
    bool input_hash_ok = false;
    std::string model_sha256;
    std::string input_path_used;
    std::string input_sha256;
    uint32_t input_fnv1a = 0;
    int input_exponent = 0;
    int output_exponent = 0;
    std::string input_dtype;
    uintptr_t input_ptr = 0;
    uintptr_t output_ptr = 0;
    int output_bytes = 0;
    std::string output_dtype;
    bool output_is_int8 = false;
    int output_size = 0;
    std::string output_sha_before_first_run;
    std::string input_sha_before_first_run;
    // The PC reference tensor must stay intact for the whole run, otherwise no
    // measurement below can be trusted. Re-hashed at every stage boundary.
    int staging_checks = 0;
    bool staging_integrity_ok = true;
    std::vector<std::string> staging_check_log;
    std::vector<LoadMem> loads;
    std::vector<AliasRec> aliases;
    std::string s4_input_sample_live;
    std::string s4_input_sample_staging;
    std::string s4_region_ranges;
    long s4_input_last_diff = -1;
    int s4_changed_at_run1 = 0;
    int s4_changed_at_end = 0;
    std::vector<RunRec> runs;
    std::vector<int8_t> s3_raw;
    std::string s3_out_sha;
    int64_t s3_latency_us = 0;
    uintptr_t s3_input_ptr = 0;
    uintptr_t s3_output_ptr = 0;
    std::string s3_input_sha_pre;
    std::string s3_input_sha_post;
    int s3_input_changed = 0;
    std::string s3_input_ranges;
    bool s5_test_passed = false;
    std::vector<int8_t> s5_infer_raw;
    std::vector<int8_t> s5_gt_raw;
    std::string s5_gt_dtype;
    bool s5_gt_read = false;
};

static uint32_t fnv1a_hash(const uint8_t *data, size_t len)
{
    uint32_t hash = 2166136261u;
    for (size_t i = 0; i < len; i++) {
        hash ^= data[i];
        hash *= 16777619u;
    }
    return hash;
}

static std::string sha256_hex(const void *data, size_t len)
{
    mbedtls_sha256_context ctx;
    mbedtls_sha256_init(&ctx);
    if (mbedtls_sha256_starts(&ctx, 0) != 0) {
        mbedtls_sha256_free(&ctx);
        return {};
    }
    if (mbedtls_sha256_update(&ctx, static_cast<const uint8_t *>(data), len) != 0) {
        mbedtls_sha256_free(&ctx);
        return {};
    }
    uint8_t digest[32];
    int rc = mbedtls_sha256_finish(&ctx, digest);
    mbedtls_sha256_free(&ctx);
    if (rc != 0) return {};

    static const char *kHex = "0123456789abcdef";
    std::string out;
    out.reserve(64);
    for (uint8_t byte : digest) {
        out.push_back(kHex[byte >> 4]);
        out.push_back(kHex[byte & 0x0f]);
    }
    return out;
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

static std::string hex_dump(const uint8_t *data, size_t data_len, size_t offset, size_t len)
{
    static const char *kHex = "0123456789abcdef";
    std::string out;
    len = std::min(len, data_len - offset);
    for (size_t i = 0; i < len; i++) {
        uint8_t byte = data[offset + i];
        out.push_back(kHex[byte >> 4]);
        out.push_back(kHex[byte & 0x0f]);
    }
    return out;
}

static std::string raw_vector_string(const std::vector<int8_t> &v)
{
    std::string out = "[";
    for (size_t i = 0; i < v.size(); i++) {
        char buf[8];
        snprintf(buf, sizeof(buf), "%d", (int)v[i]);
        out += buf;
        if (i + 1 < v.size()) out += ",";
    }
    out += "]";
    return out;
}

static bool vector_matches_pc(const std::vector<int8_t> &v)
{
    if (v.size() != 5) return false;
    for (int i = 0; i < 5; i++) {
        if (v[i] != kPcRawOutput[i]) return false;
    }
    return true;
}

static void log_memory(const char *stage, uint32_t *internal_out, uint32_t *psram_out)
{
    uint32_t internal = heap_caps_get_free_size(MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
    uint32_t psram = heap_caps_get_free_size(MALLOC_CAP_SPIRAM);
    ESP_LOGI(TAG, "%s: free internal=%" PRIu32 " B, free PSRAM=%" PRIu32 " B",
             stage, internal, psram);
    if (internal_out) *internal_out = internal;
    if (psram_out) *psram_out = psram;
}

// Every graph tensor that addresses the same memory as the input buffer is
// reported; that is the aliasing evidence for S4.
static void alias_probe(dl::Model *model, DiagState &r, uintptr_t input_base, size_t input_len)
{
    esp_log_level_set("dl::ModelContext", ESP_LOG_NONE);
    std::vector<std::string> nodes = model->get_fbs_model()->topological_sort();
    int logged = 0;
    for (const std::string &name : nodes) {
        dl::TensorBase *t = model->get_intermediate(name);
        if (!t || !t->get_element_ptr()) continue;
        uintptr_t base = reinterpret_cast<uintptr_t>(t->get_element_ptr());
        int bytes = t->get_bytes();
        if (bytes <= 0) continue;

        AliasRec a;
        a.name = name;
        a.base = base;
        a.bytes = bytes;
        const uint8_t *p = static_cast<const uint8_t *>(t->get_element_ptr());
        a.all_zero = std::all_of(p, p + bytes, [](uint8_t b) { return b == 0; });
        uintptr_t hi = std::min(base + (uintptr_t)bytes, input_base + input_len);
        uintptr_t lo = std::max(base, input_base);
        if (hi > lo) {
            a.overlaps_input = true;
            a.overlap_bytes = (long)(hi - lo);
        }
        r.aliases.push_back(a);

        if (a.overlaps_input && logged < kAliasLimit) {
            logged++;
            ESP_LOGI(TAG, "  alias '%s' @0x%08" PRIxPTR " (%d B) overlaps input by %ld B%s",
                     name.c_str(), a.base, a.bytes, a.overlap_bytes,
                     a.all_zero ? " [zeroed]" : "");
        }
    }
    esp_log_level_set("dl::ModelContext", ESP_LOG_INFO);
    ESP_LOGI(TAG, "  alias scan: %zu runtime tensors, %d overlap the input buffer",
             r.aliases.size(), logged);
}

// Byte-level comparison of the live input buffer against the immutable staging
// copy. Returns the number of differing bytes and fills first/last offsets.
static int input_delta(const uint8_t *staging, const uint8_t *live, size_t len,
                       long &first, long &last)
{
    int changed = 0;
    first = -1;
    last = -1;
    for (size_t i = 0; i < len; i++) {
        if (staging[i] != live[i]) {
            changed++;
            if (first < 0) first = (long)i;
            last = (long)i;
        }
    }
    return changed;
}

// Group the differing offsets into contiguous [start, start+len) runs, so a
// reader can tell whether one tensor was written or several scattered chunks.
// Reports at most max_regions runs but always counts every changed byte.
static int byte_regions(const uint8_t *a, const uint8_t *b, size_t len,
                        std::vector<ByteRegion> &regions, int max_regions,
                        int &regions_total)
{
    regions.clear();
    regions_total = 0;
    int changed = 0;
    size_t i = 0;
    while (i < len) {
        if (a[i] == b[i]) {
            i++;
            continue;
        }
        size_t start = i;
        while (i < len && a[i] != b[i]) i++;
        regions_total++;
        changed += (int)(i - start);
        if ((int)regions.size() < max_regions) {
            ByteRegion region;
            region.start = (long)start;
            region.len = (int)(i - start);
            regions.push_back(region);
        }
    }
    return changed;
}

static std::string regions_string(const std::vector<ByteRegion> &regions, bool truncated)
{
    std::string out = "[";
    for (size_t i = 0; i < regions.size(); i++) {
        char buf[32];
        snprintf(buf, sizeof(buf), "%ld+%d", regions[i].start, regions[i].len);
        out += buf;
        if (i + 1 < regions.size()) out += ",";
    }
    out += truncated ? ",...]" : "]";
    return out;
}

// Refuse to measure anything if the output tensor is not the INT8 buffer the
// raw-vector comparisons assume.
static bool check_output_int8(dl::TensorBase *output, DiagState &r, const char *where)
{
    r.output_dtype = output->get_dtype_string();
    r.output_is_int8 = (output->get_dtype() == dl::DATA_TYPE_INT8);
    r.output_size = output->get_size();
    ESP_LOGI(TAG, "  %s output: dtype=%s size=%d bytes=%d", where, r.output_dtype.c_str(),
             r.output_size, output->get_bytes());
    if (!r.output_is_int8) {
        ESP_LOGE(TAG, "  %s: output dtype is %s, not INT8 - raw comparison invalid",
                 where, r.output_dtype.c_str());
    } else if (r.output_size != 5) {
        ESP_LOGW(TAG, "  %s: unexpected output size %d (expected 5)", where, r.output_size);
    }
    return r.output_is_int8;
}

// Re-hash the PC reference tensor held in RAM. A corrupted staging buffer would
// silently turn every later 'input unchanged' verdict into a false negative.
static bool verify_staging(DiagState &r, const std::vector<uint8_t> &staging, const char *where)
{
    std::string sha = sha256_hex(staging.data(), staging.size());
    uint32_t fnv = fnv1a_hash(staging.data(), staging.size());
    bool ok = (sha == r.input_sha256 && fnv == r.input_fnv1a);
    r.staging_checks++;
    if (!ok) r.staging_integrity_ok = false;
    char note[96];
    snprintf(note, sizeof(note), "%s: fnv=%08" PRIx32 " %s", where, fnv,
             ok ? "OK" : "CORRUPTED");
    r.staging_check_log.push_back(note);
    ESP_LOGI(TAG, "  staging integrity [%s]: FNV=%08" PRIx32 " SHA=%s... -> %s",
             where, fnv, sha.substr(0, 16).c_str(), ok ? "INTACT" : "CORRUPTED");
    if (!ok) {
        ESP_LOGE(TAG, "  staging tensor no longer matches the PC reference - results invalid");
    }
    return ok;
}

// Populate the graph-input buffer and prove it landed before the run is timed.
// Returns false if the copy did not verify, so callers never run on a buffer
// they believe to be correct but have not checked.
static bool populate_input(DiagState &r, uint8_t *live, const std::vector<uint8_t> &staging,
                           const char *where, uint32_t *fnv_out = nullptr)
{
    memcpy(live, staging.data(), staging.size());
    uint32_t fnv = fnv1a_hash(live, staging.size());
    bool ok = (fnv == r.input_fnv1a);
    if (fnv_out) *fnv_out = fnv;
    ESP_LOGI(TAG, "  memcpy %s: %zu B, live FNV=%08" PRIx32 " -> %s", where,
             staging.size(), fnv, ok ? "VERIFIED" : "MISMATCH");
    if (!ok) {
        ESP_LOGE(TAG, "  %s: input buffer does not match the staging copy after memcpy", where);
    }
    return ok;
}

static void collect_output(dl::TensorBase *output, RunRec &rec)
{
    const int8_t *p = static_cast<const int8_t *>(output->get_element_ptr());
    int n = output->get_size();
    rec.out.assign(p, p + n);
    rec.out_size = n;
    rec.out_sha = sha256_hex(p, n);
}

static void describe_output_delta(const RunRec &prev, RunRec &cur)
{
    int changed = 0;
    std::string desc;
    for (size_t i = 0; i < cur.out.size() && i < prev.out.size(); i++) {
        if (cur.out[i] != prev.out[i]) {
            changed++;
            if (desc.empty()) {
                char buf[48];
                snprintf(buf, sizeof(buf), "out[%zu]: %d -> %d", i,
                         (int)prev.out[i], (int)cur.out[i]);
                desc = buf;
            }
        }
    }
    cur.out_diff_bytes = changed;
    cur.out_diff_desc = desc;
}

static void run_stage(dl::Model *model, DiagState &r, dl::TensorBase *input,
                      dl::TensorBase *output, const std::vector<uint8_t> &staging,
                      int stage)
{
    uint8_t *live = static_cast<uint8_t *>(input->get_element_ptr());
    const size_t len = staging.size();

    if (stage == 1) {
        if (!populate_input(r, live, staging, "S1 single memcpy")) return;
        ESP_LOGI(TAG, "  S1: input populated once, %zu bytes (ESP-DL frees graph inputs "
                      "after their first consumer)", len);
    }

    // Pre-run snapshot of the live buffer. Allocated after the model arena already
    // exists so the greedy allocator cannot hand the same memory back to us.
    uint8_t *prev_live = static_cast<uint8_t *>(
        heap_caps_malloc(len, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT));
    if (!prev_live) {
        prev_live = static_cast<uint8_t *>(heap_caps_malloc(len, MALLOC_CAP_8BIT));
    }
    if (!prev_live) {
        r.error_msg = "stage " + std::to_string(stage) + ": input snapshot allocation failed";
        ESP_LOGE(TAG, "  %s", r.error_msg.c_str());
        return;
    }
    memcpy(prev_live, live, len);

    RunRec prev;
    bool have_prev = false;
    std::vector<ByteRegion> regions;
    for (int i = 0; i < kRuns; i++) {
        RunRec rec;
        rec.stage = stage;
        rec.index = i;
        rec.rememcpy = (stage == 2);

        if (stage == 2) {
            rec.memcpy_verified = populate_input(r, live, staging, "S2 per-run memcpy");
            if (!rec.memcpy_verified) {
                r.error_msg = "S2 run " + std::to_string(i) +
                              ": input did not verify after memcpy, stage aborted";
                ESP_LOGE(TAG, "  %s", r.error_msg.c_str());
                break;
            }
            memcpy(prev_live, live, len);
        }

        rec.fnv_before = fnv1a_hash(live, len);
        rec.sha_before = sha256_hex(live, len);

        int64_t t0 = esp_timer_get_time();
        model->run(dl::RUNTIME_MODE_SINGLE_CORE);
        rec.latency_us = esp_timer_get_time() - t0;

        rec.fnv_after = fnv1a_hash(live, len);
        rec.sha_after = sha256_hex(live, len);

        // Cumulative drift vs the PC reference tensor.
        long first = -1, last = -1;
        rec.input_diff_bytes = input_delta(staging.data(), live, len, first, last);
        rec.input_first_diff = first;

        // Isolated damage from this run only, as contiguous byte ranges.
        int regions_total = 0;
        rec.input_changed_during_run =
            byte_regions(prev_live, live, len, regions, kRegionLimit, regions_total);
        rec.input_regions_total = regions_total;
        rec.input_region_ranges =
            regions_string(regions, regions_total > (int)regions.size());
        long run_first = -1, run_last = -1;
        input_delta(prev_live, live, len, run_first, run_last);
        rec.input_run_first_diff = run_first;
        rec.input_run_last_diff = run_last;

        if (stage == 1 && i == 0) {
            r.s4_changed_at_run1 = rec.input_changed_during_run;
            r.s4_input_last_diff = run_last;
            std::vector<ByteRegion> log_regions;
            int log_total = 0;
            byte_regions(prev_live, live, len, log_regions, kLogRegionLimit, log_total);
            r.s4_region_ranges = regions_string(log_regions, log_total > (int)log_regions.size());
            if (run_first >= 0) {
                r.s4_input_sample_staging = hex_dump(staging.data(), len, (size_t)run_first, 16);
                r.s4_input_sample_live = hex_dump(live, len, (size_t)run_first, 16);
            }
        }
        if (stage == 1 && i == kRuns - 1) r.s4_changed_at_end = rec.input_diff_bytes;

        // Roll the snapshot forward to the state this run left behind.
        memcpy(prev_live, live, len);

        collect_output(output, rec);
        if (have_prev) describe_output_delta(prev, rec);
        prev = rec;
        have_prev = true;

        rec.free_internal = heap_caps_get_free_size(MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
        rec.free_psram = heap_caps_get_free_size(MALLOC_CAP_SPIRAM);

        ESP_LOGI(TAG,
                 "  S%d r%02d lat=%" PRId64 "us in_fnv=%08" PRIx32 " run_dmg=%d cum_dmg=%d "
                 "regions=%d %s",
                 stage, i, rec.latency_us, rec.fnv_after, rec.input_changed_during_run,
                 rec.input_diff_bytes, rec.input_regions_total,
                 rec.fnv_after == rec.fnv_before ? "input-UNCHANGED" : "input-CHANGED");
        ESP_LOGI(TAG, "  S%d r%02d ranges=%s out=%s out_diff=%d",
                 stage, i, rec.input_region_ranges.c_str(), raw_vector_string(rec.out).c_str(),
                 rec.out_diff_bytes);

        r.runs.push_back(rec);

        // Let the IDLE tasks run so the task watchdog is fed between inferences
        vTaskDelay(pdMS_TO_TICKS(2));
    }
    heap_caps_free(prev_live);
}

static dl::Model *load_model(DiagState &r, const char *label)
{
    LoadMem snap;
    snap.label = label;
    log_memory(label, &snap.before_internal, &snap.before_psram);
    dl::Model *model = new dl::Model(kModelPath, fbs::MODEL_LOCATION_IN_SDCARD);
    if (!model || !model->get_input() || !model->get_output()) {
        ESP_LOGE(TAG, "  %s: model load failed", label);
        delete model;
        return nullptr;
    }
    log_memory(label, &snap.after_internal, &snap.after_psram);
    r.loads.push_back(snap);
    return model;
}

static void run_diagnostic(DiagState &r)
{
    // ---- S0: baseline -----------------------------------------------------
    ESP_LOGI(TAG, "[S0] mounting SD card...");
    esp_err_t sd_ret = storage_manager_init();
    if (sd_ret != ESP_OK) {
        r.error_msg = std::string("SD mount failed: ") + esp_err_to_name(sd_ret);
        ESP_LOGE(TAG, "  %s", r.error_msg.c_str());
        return;
    }
    r.sd_mounted = true;

    struct stat st;
    if (stat(kModelPath, &st) != 0) {
        r.error_msg = std::string("model not found: ") + kModelPath;
        ESP_LOGE(TAG, "  %s", r.error_msg.c_str());
        return;
    }
    ESP_LOGI(TAG, "  model: %s (%" PRId64 " B)", kModelPath, (int64_t)st.st_size);
    if (!sha256_file(kModelPath, r.model_sha256)) {
        r.error_msg = "could not hash the model file";
        ESP_LOGE(TAG, "  %s", r.error_msg.c_str());
        return;
    }
    r.model_hash_ok = (r.model_sha256 == kModelSha256Expected);
    ESP_LOGI(TAG, "  model SHA-256: %s -> %s", r.model_sha256.c_str(),
             r.model_hash_ok ? "MATCH" : "MISMATCH");
    ESP_LOGI(TAG, "  expected SHA-256: %s", kModelSha256Expected);
    if (!r.model_hash_ok) {
        r.error_msg = "staged model is not the original pre-fix E01 artifact";
        return;
    }

    std::vector<uint8_t> staging;
    if (load_file_bytes(kInputPathPrimary, staging)) {
        r.input_path_used = kInputPathPrimary;
    } else if (load_file_bytes(kInputPathFallback, staging)) {
        r.input_path_used = kInputPathFallback;
    } else {
        r.error_msg = "no parity input tensor found on the card";
        ESP_LOGE(TAG, "  %s", r.error_msg.c_str());
        return;
    }
    if (staging.size() != (size_t)kInputElements) {
        r.error_msg = "parity input has unexpected size";
        ESP_LOGE(TAG, "  %s (%zu B)", r.error_msg.c_str(), staging.size());
        return;
    }
    r.input_fnv1a = fnv1a_hash(staging.data(), staging.size());
    r.input_sha256 = sha256_hex(staging.data(), staging.size());
    r.input_hash_ok = (r.input_fnv1a == kInputFnv1aExpected &&
                       r.input_sha256 == kInputSha256Expected);
    ESP_LOGI(TAG, "  staging input: %s, %zu B, FNV-1a=%08" PRIx32 ", SHA-256=%s",
             r.input_path_used.c_str(), staging.size(), r.input_fnv1a,
             r.input_sha256.c_str());
    ESP_LOGI(TAG, "  expected       : FNV-1a=%08" PRIx32 " -> %s",
             kInputFnv1aExpected, r.input_hash_ok ? "MATCH" : "MISMATCH");
    if (!r.input_hash_ok) {
        r.error_msg = "staged parity tensor is not the PC-exported val_00002 tensor";
        return;
    }

    ESP_LOGI(TAG, "[S0] loading model (single instance for S1/S2/S4)...");
    dl::Model *model = load_model(r, "model_load");
    if (!model) {
        r.error_msg = "model load failed";
        return;
    }

    dl::TensorBase *input = model->get_input();
    dl::TensorBase *output = model->get_output();
    r.input_ptr = reinterpret_cast<uintptr_t>(input->get_element_ptr());
    r.output_ptr = reinterpret_cast<uintptr_t>(output->get_element_ptr());
    r.output_bytes = output->get_bytes();
    r.input_exponent = input->get_exponent();
    r.output_exponent = output->get_exponent();
    const uint8_t *live = static_cast<const uint8_t *>(input->get_element_ptr());
    const uint8_t *live_out = static_cast<const uint8_t *>(output->get_element_ptr());
    r.input_sha_before_first_run = sha256_hex(live, input->get_bytes());
    r.output_sha_before_first_run = sha256_hex(live_out, output->get_bytes());
    ESP_LOGI(TAG, "  input '%s' @0x%08" PRIxPTR " exp=%d (expected %d)",
             model->get_inputs().begin()->first.c_str(), r.input_ptr,
             r.input_exponent, kExpectedInputExponent);
    ESP_LOGI(TAG, "  output '%s' @0x%08" PRIxPTR " exp=%d (expected %d) %d B",
             model->get_outputs().begin()->first.c_str(), r.output_ptr,
             r.output_exponent, kExpectedOutputExponent, r.output_bytes);
    ESP_LOGI(TAG, "  pre-run buffers: input SHA=%s output SHA=%s",
             r.input_sha_before_first_run.substr(0, 16).c_str(),
             r.output_sha_before_first_run.c_str());
    for (const auto &entry : model->get_memory_info()) {
        ESP_LOGI(TAG, "  memory '%s': %" PRIu32 " bytes", entry.first.c_str(), entry.second);
    }
    if (r.input_ptr == r.output_ptr) {
        ESP_LOGE(TAG, "  input and output share one buffer");
    }
    r.input_dtype = input->get_dtype_string();
    if (input->get_dtype() != dl::DATA_TYPE_INT8 || input->get_bytes() != kInputElements) {
        r.error_msg = "input tensor is not the expected INT8 150528 B buffer";
        ESP_LOGE(TAG, "  %s (dtype=%s bytes=%d)", r.error_msg.c_str(), r.input_dtype.c_str(),
                 input->get_bytes());
        delete model;
        return;
    }
    if (!check_output_int8(output, r, "S0")) {
        r.error_msg = "output tensor is not INT8; raw vector comparisons would be invalid";
        delete model;
        return;
    }

    // ---- S4 (part A): which runtime tensors own the input buffer ----------
    ESP_LOGI(TAG, "[S4] alias map...");
    alias_probe(model, r, r.input_ptr, (size_t)kInputElements);

    // ---- S1: reproduce the divergence -------------------------------------
    ESP_LOGI(TAG, "[S1] %d runs, input populated once before the loop...", kRuns);
    run_stage(model, r, input, output, staging, 1);
    if (!r.error_msg.empty()) {
        delete model;
        return;
    }
    verify_staging(r, staging, "after S1");

    // ---- S2: control, re-populate before every run ------------------------
    ESP_LOGI(TAG, "[S2] %d runs, input re-populated before every run...", kRuns);
    run_stage(model, r, input, output, staging, 2);
    if (!r.error_msg.empty()) {
        delete model;
        return;
    }
    verify_staging(r, staging, "after S2");

    delete model;
    model = nullptr;
    if (!r.staging_integrity_ok) {
        r.error_msg = "PC reference tensor corrupted in RAM during S1/S2 - results invalid";
        ESP_LOGE(TAG, "  %s", r.error_msg.c_str());
        return;
    }

    // ---- S3: cold single-shot, the first methodologically valid parity ----
    ESP_LOGI(TAG, "[S3] fresh model, one memcpy, one run...");
    model = load_model(r, "s3_model_load");
    if (!model) {
        r.error_msg = "S3 model load failed";
        return;
    }
    input = model->get_input();
    output = model->get_output();
    r.s3_input_ptr = reinterpret_cast<uintptr_t>(input->get_element_ptr());
    r.s3_output_ptr = reinterpret_cast<uintptr_t>(output->get_element_ptr());
    ESP_LOGI(TAG, "  S3 buffers: input @0x%08" PRIxPTR " output @0x%08" PRIxPTR
                  " (S0 was input @0x%08" PRIxPTR " output @0x%08" PRIxPTR ")",
             r.s3_input_ptr, r.s3_output_ptr, r.input_ptr, r.output_ptr);
    if (!check_output_int8(output, r, "S3")) {
        r.error_msg = "S3 output tensor is not INT8";
        delete model;
        return;
    }
    verify_staging(r, staging, "before S3 memcpy");
    if (!r.staging_integrity_ok) {
        delete model;
        return;
    }
    if (!populate_input(r, static_cast<uint8_t *>(input->get_element_ptr()), staging,
                        "S3 single memcpy")) {
        r.error_msg = "S3 aborted: input did not verify after memcpy";
        delete model;
        return;
    }
    uint8_t *s3_live = static_cast<uint8_t *>(input->get_element_ptr());
    r.s3_input_sha_pre = sha256_hex(s3_live, staging.size());
    int64_t t0 = esp_timer_get_time();
    model->run(dl::RUNTIME_MODE_SINGLE_CORE);
    r.s3_latency_us = esp_timer_get_time() - t0;
    std::vector<ByteRegion> s3_regions;
    int s3_regions_total = 0;
    r.s3_input_changed = byte_regions(staging.data(), s3_live, staging.size(), s3_regions,
                                      kRegionLimit, s3_regions_total);
    r.s3_input_ranges = regions_string(s3_regions, s3_regions_total > (int)s3_regions.size());
    r.s3_input_sha_post = sha256_hex(s3_live, staging.size());
    ESP_LOGI(TAG, "  S3 input after run: changed=%d ranges=%s", r.s3_input_changed,
             r.s3_input_ranges.c_str());
    const int8_t *p = static_cast<const int8_t *>(output->get_element_ptr());
    r.s3_raw.assign(p, p + output->get_size());
    r.s3_out_sha = sha256_hex(p, output->get_size());
    ESP_LOGI(TAG, "  S3 raw=%s lat=%" PRId64 "us SHA=%s", raw_vector_string(r.s3_raw).c_str(),
             r.s3_latency_us, r.s3_out_sha.c_str());
    ESP_LOGI(TAG, "  S3 vs PC %s -> %s", raw_vector_string(std::vector<int8_t>(kPcRawOutput, kPcRawOutput + 5)).c_str(),
             vector_matches_pc(r.s3_raw) ? "MATCH" : "MISMATCH");
    FILE *sf = fopen(kS3RawPath, "wb");
    if (sf) {
        fwrite(r.s3_raw.data(), sizeof(int8_t), r.s3_raw.size(), sf);
        fclose(sf);
        ESP_LOGI(TAG, "  S3 raw vector written to %s", kS3RawPath);
    } else {
        ESP_LOGW(TAG, "  could not open %s for writing", kS3RawPath);
    }
    vTaskDelay(pdMS_TO_TICKS(2));
    delete model;
    model = nullptr;

    // ---- S5: ESP-DL's own embedded self-test, isolated instance ----------
    ESP_LOGI(TAG, "[S5] fresh model, model->test() on the embedded reference...");
    model = load_model(r, "s5_model_load");
    if (!model) {
        r.error_msg = "S5 model load failed";
        return;
    }
    esp_err_t test_rc = model->test();
    r.s5_test_passed = (test_rc == ESP_OK);
    ESP_LOGI(TAG, "  S5 model->test(): %s", r.s5_test_passed ? "PASSED" : "FAILED");

    dl::TensorBase *s5_out = model->get_output();
    if (s5_out->get_dtype() == dl::DATA_TYPE_INT8) {
        const int8_t *s5_p = static_cast<const int8_t *>(s5_out->get_element_ptr());
        r.s5_infer_raw.assign(s5_p, s5_p + s5_out->get_size());
        ESP_LOGI(TAG, "  S5 infer vector: %s", raw_vector_string(r.s5_infer_raw).c_str());
    } else {
        ESP_LOGW(TAG, "  S5: output dtype is %s, raw int8 infer vector unavailable",
                 s5_out->get_dtype_string());
    }

    // test() clears the flatbuffer name maps on its way out, so reload them
    fbs::FbsModel *fbs_model = model->get_fbs_model();
    fbs_model->load_map();
    std::vector<std::string> gt_names = fbs_model->get_test_outputs_name();
    if (!gt_names.empty()) {
        dl::TensorBase *gt = fbs_model->get_test_output_tensor(gt_names[0]);
        if (gt) {
            r.s5_gt_dtype = gt->get_dtype_string();
            if (gt->get_dtype() == dl::DATA_TYPE_INT8) {
                const int8_t *g = static_cast<const int8_t *>(gt->get_element_ptr());
                size_t n = std::min<size_t>((size_t)gt->get_size(), r.s5_infer_raw.size());
                r.s5_gt_raw.assign(g, g + n);
                r.s5_gt_read = true;
                ESP_LOGI(TAG, "  S5 ground truth : %s (%s)",
                         raw_vector_string(r.s5_gt_raw).c_str(), gt_names[0].c_str());
            } else {
                ESP_LOGW(TAG, "  S5: embedded ground truth is %s, raw int8 vector unavailable",
                         r.s5_gt_dtype.c_str());
            }
            delete gt;
        } else {
            ESP_LOGW(TAG, "  S5: no embedded ground truth tensor available");
        }
    }
    fbs_model->clear_map();
    delete model;
    model = nullptr;
    log_memory("after_all_stages", nullptr, nullptr);
}

static bool stage_all_identical(const DiagState &r, int stage)
{
    const RunRec *first = nullptr;
    for (const RunRec &rec : r.runs) {
        if (rec.stage != stage) continue;
        if (!first) {
            first = &rec;
            continue;
        }
        if (rec.out != first->out) return false;
    }
    return first != nullptr;
}

// True when no inference in the stage mutated its own input buffer. This is the
// aliasing question; a run can also leave a buffer intact that an *earlier* run
// already damaged, so the reference-equality question is asked separately.
static bool stage_input_stable(const DiagState &r, int stage)
{
    for (const RunRec &rec : r.runs) {
        if (rec.stage == stage && rec.input_changed_during_run != 0) return false;
    }
    return true;
}

static int stage_mutating_run_count(const DiagState &r, int stage)
{
    int count = 0;
    for (const RunRec &rec : r.runs) {
        if (rec.stage == stage && rec.input_changed_during_run != 0) count++;
    }
    return count;
}

static int stage_first_mutating_run(const DiagState &r, int stage)
{
    for (const RunRec &rec : r.runs) {
        if (rec.stage == stage && rec.input_changed_during_run != 0) return rec.index;
    }
    return -1;
}

// True when the live buffer still equals the PC reference tensor after every run
// of the stage (S2 re-populates, so this measures only single-run damage there).
static bool stage_input_matches_reference(const DiagState &r, int stage)
{
    for (const RunRec &rec : r.runs) {
        if (rec.stage == stage && rec.input_diff_bytes != 0) return false;
    }
    return true;
}

static void save_results_json(const DiagState &r)
{
    if (!r.sd_mounted) {
        ESP_LOGE(TAG, "SD not mounted; results not written");
        return;
    }
    mkdir("/sdcard/plant_ai/diag_61", 0777);

    FILE *f = fopen(kResultsPath, "w");
    if (!f) {
        ESP_LOGE(TAG, "cannot open %s for writing", kResultsPath);
        return;
    }

    const bool s1_identical = stage_all_identical(r, 1);
    const bool s2_identical = stage_all_identical(r, 2);
    const bool s1_input_stable = stage_input_stable(r, 1);
    const bool s2_input_stable = stage_input_stable(r, 2);
    const int s1_first_bad = stage_first_mutating_run(r, 1);
    const int s1_mutating_runs = stage_mutating_run_count(r, 1);
    const int s2_mutating_runs = stage_mutating_run_count(r, 2);

    fprintf(f, "{\n");
    fprintf(f, "  \"build\": \"espdl_diag_61_task63_prefix\",\n");
    fprintf(f, "  \"timestamp_us\": %" PRId64 ",\n", esp_timer_get_time());
    fprintf(f, "  \"model_path\": \"%s\",\n", kModelPath);
    fprintf(f, "  \"model_sha256\": \"%s\",\n", r.model_sha256.c_str());
    fprintf(f, "  \"model_sha256_matches\": %s,\n", r.model_hash_ok ? "true" : "false");
    fprintf(f, "  \"input_path\": \"%s\",\n", r.input_path_used.c_str());
    fprintf(f, "  \"input_fnv1a\": \"0x%08" PRIx32 "\",\n", r.input_fnv1a);
    fprintf(f, "  \"input_sha256\": \"%s\",\n", r.input_sha256.c_str());
    fprintf(f, "  \"input_hash_matches_pc\": %s,\n", r.input_hash_ok ? "true" : "false");
    fprintf(f, "  \"pc_raw_int8_output\": [%d, %d, %d, %d, %d],\n",
            (int)kPcRawOutput[0], (int)kPcRawOutput[1], (int)kPcRawOutput[2],
            (int)kPcRawOutput[3], (int)kPcRawOutput[4]);
    fprintf(f, "  \"input_exponent\": %d,\n", r.input_exponent);
    fprintf(f, "  \"output_exponent\": %d,\n", r.output_exponent);
    fprintf(f, "  \"input_dtype\": \"%s\",\n", r.input_dtype.c_str());
    fprintf(f, "  \"output_dtype\": \"%s\",\n", r.output_dtype.c_str());
    fprintf(f, "  \"output_is_int8\": %s,\n", r.output_is_int8 ? "true" : "false");
    fprintf(f, "  \"output_size\": %d,\n", r.output_size);
    fprintf(f, "  \"staging_checks\": %d,\n", r.staging_checks);
    fprintf(f, "  \"staging_integrity_ok\": %s,\n", r.staging_integrity_ok ? "true" : "false");
    fprintf(f, "  \"staging_check_log\": [");
    for (size_t i = 0; i < r.staging_check_log.size(); i++) {
        fprintf(f, "%s\"%s\"", i ? ", " : "", r.staging_check_log[i].c_str());
    }
    fprintf(f, "],\n");
    fprintf(f, "  \"input_ptr\": \"0x%08" PRIxPTR "\",\n", r.input_ptr);
    fprintf(f, "  \"output_ptr\": \"0x%08" PRIxPTR "\",\n", r.output_ptr);
    fprintf(f, "  \"pre_run_input_sha\": \"%s\",\n", r.input_sha_before_first_run.c_str());
    fprintf(f, "  \"pre_run_output_sha\": \"%s\",\n", r.output_sha_before_first_run.c_str());
    fprintf(f, "  \"model_loads\": [\n");
    for (size_t i = 0; i < r.loads.size(); i++) {
        const LoadMem &m = r.loads[i];
        fprintf(f, "    { \"label\": \"%s\", \"free_internal_before\": %" PRIu32
                   ", \"free_internal_after\": %" PRIu32 ", \"free_psram_before\": %" PRIu32
                   ", \"free_psram_after\": %" PRIu32 " }%s\n",
                m.label.c_str(), m.before_internal, m.after_internal,
                m.before_psram, m.after_psram, i + 1 < r.loads.size() ? "," : "");
    }
    fprintf(f, "  ],\n");

    fprintf(f, "  \"alias_overlaps\": [\n");
    bool first_alias = true;
    for (const AliasRec &a : r.aliases) {
        if (!a.overlaps_input) continue;
        fprintf(f, "    %s{ \"name\": \"%s\", \"base\": \"0x%08" PRIxPTR "\", \"bytes\": %d, "
                   "\"overlap_bytes\": %ld, \"all_zero\": %s }",
                first_alias ? "" : ",\n", a.name.c_str(), a.base, a.bytes, a.overlap_bytes,
                a.all_zero ? "true" : "false");
        first_alias = false;
    }
    fprintf(f, "%s\n  ],\n", first_alias ? "" : "");
    fprintf(f, "  \"alias_tensors_scanned\": %zu,\n", r.aliases.size());

    fprintf(f, "  \"s4\": { \"bytes_changed_by_run1\": %d, \"cumulative_changed_after_run10\": %d, "
               "\"run1_last_diff_offset\": %ld, \"run1_region_ranges\": \"%s\", "
               "\"first_diff_staging_hex16\": \"%s\", "
               "\"first_diff_live_hex16\": \"%s\" },\n",
            r.s4_changed_at_run1, r.s4_changed_at_end, r.s4_input_last_diff,
            r.s4_region_ranges.c_str(),
            r.s4_input_sample_staging.c_str(), r.s4_input_sample_live.c_str());

    fprintf(f, "  \"runs\": [\n");
    for (size_t i = 0; i < r.runs.size(); i++) {
        const RunRec &rec = r.runs[i];
        fprintf(f, "    { \"stage\": %d, \"index\": %d, \"rememcpy\": %s, "
                   "\"memcpy_verified\": %s, \"latency_us\": %" PRId64 ", "
                   "\"input_fnv_before\": \"0x%08" PRIx32 "\", "
                   "\"input_fnv_after\": \"0x%08" PRIx32 "\", \"input_sha_after\": \"%s\", "
                   "\"input_cumulative_diff_bytes\": %d, \"input_first_diff\": %ld, "
                   "\"input_changed_during_run\": %d, \"input_regions_total\": %d, "
                   "\"input_region_ranges\": \"%s\", "
                   "\"input_run_first_diff\": %ld, \"input_run_last_diff\": %ld, "
                   "\"output_size\": %d, \"output\": %s, \"output_sha\": \"%s\", "
                   "\"output_diff_vs_prev\": %d, \"output_diff_desc\": \"%s\", "
                   "\"free_internal\": %" PRIu32 ", \"free_psram\": %" PRIu32 " }%s\n",
                rec.stage, rec.index, rec.rememcpy ? "true" : "false",
                rec.memcpy_verified ? "true" : "false", rec.latency_us,
                rec.fnv_before, rec.fnv_after, rec.sha_after.c_str(), rec.input_diff_bytes,
                rec.input_first_diff, rec.input_changed_during_run, rec.input_regions_total,
                rec.input_region_ranges.c_str(), rec.input_run_first_diff,
                rec.input_run_last_diff, rec.out_size,
                raw_vector_string(rec.out).c_str(), rec.out_sha.c_str(),
                rec.out_diff_bytes, rec.out_diff_desc.c_str(),
                rec.free_internal, rec.free_psram,
                i + 1 < r.runs.size() ? "," : "");
    }
    fprintf(f, "  ],\n");

    fprintf(f, "  \"summary\": {\n");
    fprintf(f, "    \"s1_outputs_identical\": %s,\n", s1_identical ? "true" : "false");
    fprintf(f, "    \"s1_input_stable\": %s,\n", s1_input_stable ? "true" : "false");
    fprintf(f, "    \"s1_input_matches_reference\": %s,\n",
            stage_input_matches_reference(r, 1) ? "true" : "false");
    fprintf(f, "    \"s1_first_mutating_run\": %d,\n", s1_first_bad);
    fprintf(f, "    \"s1_mutating_run_count\": %d,\n", s1_mutating_runs);
    fprintf(f, "    \"s2_outputs_identical\": %s,\n", s2_identical ? "true" : "false");
    fprintf(f, "    \"s2_input_stable\": %s,\n", s2_input_stable ? "true" : "false");
    fprintf(f, "    \"s2_mutating_run_count\": %d,\n", s2_mutating_runs);
    fprintf(f, "    \"s3_output\": %s,\n", raw_vector_string(r.s3_raw).c_str());
    fprintf(f, "    \"s3_matches_pc\": %s,\n", vector_matches_pc(r.s3_raw) ? "true" : "false");
    fprintf(f, "    \"s3_latency_us\": %" PRId64 ",\n", r.s3_latency_us);
    fprintf(f, "    \"s3_input_ptr\": \"0x%08" PRIxPTR "\",\n", r.s3_input_ptr);
    fprintf(f, "    \"s3_output_ptr\": \"0x%08" PRIxPTR "\",\n", r.s3_output_ptr);
    fprintf(f, "    \"s3_input_sha_pre\": \"%s\",\n", r.s3_input_sha_pre.c_str());
    fprintf(f, "    \"s3_input_sha_post\": \"%s\",\n", r.s3_input_sha_post.c_str());
    fprintf(f, "    \"s3_input_bytes_changed_by_run\": %d,\n", r.s3_input_changed);
    fprintf(f, "    \"s3_input_region_ranges\": \"%s\",\n", r.s3_input_ranges.c_str());
    fprintf(f, "    \"s5_test_passed\": %s,\n", r.s5_test_passed ? "true" : "false");
    fprintf(f, "    \"s5_infer\": %s,\n", raw_vector_string(r.s5_infer_raw).c_str());
    fprintf(f, "    \"s5_ground_truth\": %s,\n",
            r.s5_gt_read ? raw_vector_string(r.s5_gt_raw).c_str() : "null");
    fprintf(f, "    \"s5_ground_truth_dtype\": \"%s\",\n", r.s5_gt_dtype.c_str());
    fprintf(f, "    \"staging_integrity_ok\": %s,\n", r.staging_integrity_ok ? "true" : "false");
    fprintf(f, "    \"classification_hint\": \"%s\"\n",
            !s1_input_stable && s2_identical ? "C input-buffer-reuse"
            : (!s1_input_stable ? "C plus A runtime-nondeterminism"
                                : (s1_identical ? "input-stable-and-deterministic"
                                                : "A or D: input stable but outputs differ")));
    fprintf(f, "  },\n");
    fprintf(f, "  \"error\": \"%s\"\n", r.error_msg.c_str());
    fprintf(f, "}\n");
    fclose(f);
    ESP_LOGI(TAG, "results written to %s", kResultsPath);
}

static void print_verdicts(const DiagState &r)
{
    const bool s1_identical = stage_all_identical(r, 1);
    const bool s2_identical = stage_all_identical(r, 2);
    const bool s1_stable = stage_input_stable(r, 1);
    ESP_LOGI(TAG, "----------------------------------------");
    ESP_LOGI(TAG, "S1 (memcpy once)   : runs mutating input: %d, outputs %s",
             stage_mutating_run_count(r, 1), s1_identical ? "IDENTICAL" : "DIVERGENT");
    ESP_LOGI(TAG, "S2 (memcpy each)   : runs mutate input: %s, outputs %s",
             stage_input_stable(r, 2) ? "NO" : "YES",
             s2_identical ? "IDENTICAL" : "DIVERGENT");
    ESP_LOGI(TAG, "S3 (cold, 1 run)   : %s vs PC -> %s (input damaged by that run: %d B)",
             raw_vector_string(r.s3_raw).c_str(),
             vector_matches_pc(r.s3_raw) ? "MATCH" : "MISMATCH", r.s3_input_changed);
    ESP_LOGI(TAG, "S5 (model->test)   : %s", r.s5_test_passed ? "PASSED" : "FAILED");
    ESP_LOGI(TAG, "PC reference tensor: %s over %d checks",
             r.staging_integrity_ok ? "INTACT" : "CORRUPTED", r.staging_checks);
    if (!s1_stable && s2_identical) {
        ESP_LOGW(TAG, "  => non-determinism is explained by ESP-DL reusing the graph-input buffer");
    } else if (!s1_stable) {
        ESP_LOGW(TAG, "  => input is reused AND S2 still diverges: runtime non-determinism remains");
    } else {
        ESP_LOGW(TAG, "  => input stayed intact; divergence is not buffer handling");
    }
    if (!r.error_msg.empty()) {
        ESP_LOGE(TAG, "  error: %s", r.error_msg.c_str());
    }
    ESP_LOGI(TAG, "========================================");
}

extern "C" void app_main(void)
{
    ESP_LOGI(TAG, "========================================");
    ESP_LOGI(TAG, "ESP-DL repeated-inference diagnostic");
    ESP_LOGI(TAG, "model: original pre-fix E01 (Task 63 Option A)  runs/stage: %d", kRuns);
    ESP_LOGI(TAG, "========================================");

    DiagState state;
    run_diagnostic(state);

    ESP_LOGI(TAG, "[report] saving results...");
    save_results_json(state);
    print_verdicts(state);

    while (true) {
        vTaskDelay(pdMS_TO_TICKS(1000));
    }
}
