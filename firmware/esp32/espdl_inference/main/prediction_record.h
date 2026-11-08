// Task #73: the prediction and result-record logic shared by Phase 6.3 and
// Phase 6.4.  Kept free of ESP-IDF dependencies so that the same code the
// firmware compiles can also be compiled and exercised on the host (see
// model_deployment/phase7e_task73/task73_prediction_selftest.cpp).  Included
// by exactly one translation unit.
#pragma once

#include <cstdarg>
#include <cinttypes>
#include <cstdint>
#include <cstdio>
#include <cstring>

static constexpr int kNumClasses = 5;

// Class mapping (must match training)
static const char *kClassNames[kNumClasses] = {
    "Alternaria_Leaf",
    "Bacterial_Blight",
    "Fusarium_Wilt",
    "Healthy_Leaf",
    "Verticillium_Wilt"
};

static constexpr const char *kModelVersion = "cotton_disease_espdl_w8a8_optimized";

// Prediction status reported on serial and in the result JSON.  A tie at the
// maximum INT8 output is not a confident prediction, so it is reported as
// AMBIGUOUS instead of silently resolving to one class.
static constexpr const char *kStatusValid = "VALID";
static constexpr const char *kStatusAmbiguous = "AMBIGUOUS";

struct PredictionSummary {
    int max_idx;                // lowest index among the tied maxima
    int8_t max_val;
    int tie_count;
    int tied_indices[kNumClasses];
};

// Shared by both inference paths so the two cannot diverge again.
// max_idx keeps the deterministic lowest-index fallback, but tie_count makes
// the ambiguity visible rather than hiding it behind a single winner.
static PredictionSummary summarize_prediction(const int8_t *outputs)
{
    PredictionSummary summary = {};
    summary.max_idx = 0;
    summary.max_val = outputs[0];
    summary.tie_count = 1;
    summary.tied_indices[0] = 0;

    for (int i = 1; i < kNumClasses; i++) {
        if (outputs[i] > summary.max_val) {
            summary.max_val = outputs[i];
            summary.max_idx = i;
            summary.tie_count = 1;
            summary.tied_indices[0] = i;
        } else if (outputs[i] == summary.max_val) {
            summary.tied_indices[summary.tie_count] = i;
            summary.tie_count++;
        }
    }
    return summary;
}

// "0,4" — the tied indices.
static void format_tied_indices(const PredictionSummary &summary, char *out, size_t out_len)
{
    out[0] = '\0';
    size_t offset = 0;
    for (int i = 0; i < summary.tie_count && i < kNumClasses; i++) {
        const int written = snprintf(out + offset, out_len - offset, "%s%d",
                                     i == 0 ? "" : ",", summary.tied_indices[i]);
        if (written < 0 || offset + (size_t)written >= out_len) {
            break;
        }
        offset += (size_t)written;
    }
}

// "\"Alternaria_Leaf\",\"Bacterial_Blight\"" — a pre-quoted JSON/log array body.
static void format_tied_names(const PredictionSummary &summary, char *out, size_t out_len)
{
    out[0] = '\0';
    size_t offset = 0;
    for (int i = 0; i < summary.tie_count && i < kNumClasses; i++) {
        const int written = snprintf(out + offset, out_len - offset, "%s\"%s\"",
                                     i == 0 ? "" : ",", kClassNames[summary.tied_indices[i]]);
        if (written < 0 || offset + (size_t)written >= out_len) {
            break;
        }
        offset += (size_t)written;
    }
}

// snprintf reports the length it *would* have written, so accumulating its
// return value directly can push the offset past the buffer and underflow the
// remaining-size argument.  Every append is checked instead.
// The printf attribute makes -Wformat check every JSON append against the
// record's argument types at build time; without it a variadic helper accepts
// any mismatch, which is how the previous record builder shipped a format
// specifier fed a hard-coded placeholder.
#if defined(__GNUC__)
__attribute__((format(printf, 4, 5)))
#endif
static bool json_append(char *buffer, size_t capacity, size_t *offset, const char *fmt, ...)
{
    va_list args;
    va_start(args, fmt);
    const int written = vsnprintf(buffer + *offset, capacity - *offset, fmt, args);
    va_end(args);

    if (written < 0 || *offset + (size_t)written >= capacity) {
        return false;
    }
    *offset += (size_t)written;
    return true;
}

struct InspectionRecord {
    int inspection_id;
    const char *image_filename;
    long long timestamp_us;
    const char *predicted_class;
    const char *status;                 // VALID / AMBIGUOUS / failure reason
    const int8_t *raw_outputs;          // kNumClasses values
    const float *dequantized_outputs;   // kNumClasses values
    int output_exponent;
    const PredictionSummary *prediction;  // NULL when no inference ran
    const char *error_msg;                // NULL when none
    uint32_t capture_ms;
    uint32_t prep_ms;
    uint32_t inference_ms;
};

// Renders one result record.  Returns false with *fail_stage set if any append
// would not fit, so a truncated record is never written to storage.
static bool build_inspection_json(char *buffer, size_t capacity, size_t *out_len,
                                  const InspectionRecord &rec, const char **fail_stage)
{
    *fail_stage = NULL;
    size_t offset = 0;

    // %03d would render 001, 002 ... and a leading zero is not a legal JSON
    // number, so the padded form is only used inside quoted strings.
    if (!json_append(buffer, capacity, &offset,
                     "{\n"
                     "  \"inspection_id\": %d,\n"
                     "  \"image_filename\": \"%s\",\n"
                     "  \"timestamp_ms\": %lld,\n"
                     "  \"predicted_class\": \"%s\",\n"
                     "  \"status\": \"%s\",\n"
                     "  \"raw_outputs_int8\": [%d,%d,%d,%d,%d],\n"
                     "  \"dequantized_outputs\": [%.6f,%.6f,%.6f,%.6f,%.6f],\n"
                     "  \"output_exponent\": %d",
                     rec.inspection_id,
                     rec.image_filename,
                     // esp_timer_get_time() is microseconds; the record and the
                     // *_ms timings beside it are milliseconds.
                     rec.timestamp_us / 1000,
                     rec.predicted_class,
                     rec.status,
                     (int)rec.raw_outputs[0], (int)rec.raw_outputs[1], (int)rec.raw_outputs[2],
                     (int)rec.raw_outputs[3], (int)rec.raw_outputs[4],
                     rec.dequantized_outputs[0], rec.dequantized_outputs[1],
                     rec.dequantized_outputs[2], rec.dequantized_outputs[3],
                     rec.dequantized_outputs[4],
                     rec.output_exponent)) {
        *fail_stage = "core fields";
        return false;
    }

    // A record for a run that never reached inference carries no prediction,
    // so those fields are JSON null rather than invented numbers.
    if (rec.prediction) {
        char tied_indices_json[32];
        char tied_names_json[192];
        format_tied_indices(*rec.prediction, tied_indices_json, sizeof(tied_indices_json));
        format_tied_names(*rec.prediction, tied_names_json, sizeof(tied_names_json));
        if (!json_append(buffer, capacity, &offset,
                         ",\n  \"max_output_int8\": %d,\n"
                         "  \"tie_count\": %d,\n"
                         "  \"tied_class_indices\": [%s],\n"
                         "  \"tied_class_names\": [%s]",
                         (int)rec.prediction->max_val,
                         rec.prediction->tie_count,
                         tied_indices_json,
                         tied_names_json)) {
            *fail_stage = "prediction fields";
            return false;
        }
    } else if (!json_append(buffer, capacity, &offset,
                            ",\n  \"max_output_int8\": null,\n"
                            "  \"tie_count\": null,\n"
                            "  \"tied_class_indices\": [],\n"
                            "  \"tied_class_names\": []")) {
        *fail_stage = "absent prediction fields";
        return false;
    }

    if (rec.error_msg &&
        !json_append(buffer, capacity, &offset, ",\n  \"error\": \"%s\"", rec.error_msg)) {
        *fail_stage = "error field";
        return false;
    }

    if (!json_append(buffer, capacity, &offset,
                     ",\n  \"capture_time_ms\": %" PRIu32 ",\n"
                     "  \"preprocessing_time_ms\": %" PRIu32 ",\n"
                     "  \"inference_time_ms\": %" PRIu32 ",\n"
                     "  \"model_version\": \"%s\"\n"
                     "}\n",
                     rec.capture_ms,
                     rec.prep_ms,
                     rec.inference_ms,
                     kModelVersion)) {
        *fail_stage = "timing fields";
        return false;
    }

    *out_len = offset;
    return true;
}
