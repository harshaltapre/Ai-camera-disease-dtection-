#pragma once

#include "prediction_record.h"
#include <stdint.h>
#include <stdbool.h>

#ifdef __cplusplus
extern "C" {
#endif

#define CONSENSUS_MIN_VALID_FRAMES 3
#define CONSENSUS_MAX_VALID_FRAMES 5

typedef struct {
    int frame_index;            // 1-based index within the valid set
    int attempt_index;          // 1-based capture attempt index (1..7)
    int8_t raw_logits_int8[kNumClasses];
    float real_logits[kNumClasses]; // raw_logits_int8 * 0.25 (exponent -2)
    int top1_class_idx;
    int top2_class_idx;
    float top1_margin;          // real_logits[top1] - real_logits[top2]
    float weight;               // max(0.5, top1_margin)
    uint32_t capture_ms;
    uint32_t prep_ms;
    uint32_t inference_ms;
} consensus_frame_input_t;

typedef struct {
    bool decisive;                  // true if consensus criteria met, false for UNCERTAIN_DIAGNOSIS
    const char *final_diagnosis;    // class name, or "UNCERTAIN_DIAGNOSIS"
    const char *uncertain_reason;   // NULL if decisive, else reason string
    int valid_frame_count;          // K (3..5)
    int modal_class_idx;
    int modal_agreement_count;
    float modal_agreement_fraction; // modal_agreement_count / K
    float weighted_mean_logits[kNumClasses];
    int consensus_top1_idx;
    int consensus_top2_idx;
    float consensus_margin;         // weighted_mean_logits[top1] - weighted_mean_logits[top2]
    int class_histogram[kNumClasses];
} consensus_result_t;

/**
 * Computes margin-weighted consensus across 3..5 accepted frames.
 * 
 * Criteria for Decisive Result:
 * 1. valid_count >= 3
 * 2. modal_agreement_fraction >= 0.60f
 * 3. consensus_margin >= 1.00f (corresponds to 4 INT8 steps at exponent -2)
 * 
 * Otherwise, decisive = false and final_diagnosis = "UNCERTAIN_DIAGNOSIS".
 */
void consensus_compute(const consensus_frame_input_t *frames,
                       int valid_count,
                       consensus_result_t *result);

#ifdef __cplusplus
}
#endif
