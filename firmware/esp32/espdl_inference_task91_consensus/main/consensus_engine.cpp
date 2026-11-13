#include "consensus_engine.h"
#include <cmath>
#include <cstring>
#include <algorithm>

void consensus_compute(const consensus_frame_input_t *frames,
                       int valid_count,
                       consensus_result_t *result)
{
    if (!result) {
        return;
    }
    std::memset(result, 0, sizeof(*result));
    result->final_diagnosis = "UNCERTAIN_DIAGNOSIS";
    result->decisive = false;

    if (!frames || valid_count < CONSENSUS_MIN_VALID_FRAMES) {
        result->uncertain_reason = "INSUFFICIENT_VALID_FRAMES";
        return;
    }

    const int K = std::min(valid_count, CONSENSUS_MAX_VALID_FRAMES);
    result->valid_frame_count = K;

    // 1. Calculate class histogram and modal class
    for (int i = 0; i < K; i++) {
        const int cls = frames[i].top1_class_idx;
        if (cls >= 0 && cls < kNumClasses) {
            result->class_histogram[cls]++;
        }
    }

    int max_hist_count = -1;
    int modal_idx = -1;
    for (int c = 0; c < kNumClasses; c++) {
        if (result->class_histogram[c] > max_hist_count) {
            max_hist_count = result->class_histogram[c];
            modal_idx = c;
        }
    }
    result->modal_class_idx = modal_idx;
    result->modal_agreement_count = max_hist_count;
    result->modal_agreement_fraction = (float)max_hist_count / (float)K;

    // 2. Compute margin-weighted average logits
    float sum_weights = 0.0f;
    float weighted_sums[kNumClasses] = {0.0f};

    for (int i = 0; i < K; i++) {
        const float w = (frames[i].weight > 0.0f) ? frames[i].weight : std::max(0.5f, frames[i].top1_margin);
        sum_weights += w;
        for (int c = 0; c < kNumClasses; c++) {
            weighted_sums[c] += w * frames[i].real_logits[c];
        }
    }

    if (sum_weights > 0.0f) {
        for (int c = 0; c < kNumClasses; c++) {
            result->weighted_mean_logits[c] = weighted_sums[c] / sum_weights;
        }
    }

    // 3. Find top-1 and top-2 consensus classes
    int top1_idx = 0;
    for (int c = 1; c < kNumClasses; c++) {
        if (result->weighted_mean_logits[c] > result->weighted_mean_logits[top1_idx]) {
            top1_idx = c;
        }
    }
    int top2_idx = (top1_idx == 0) ? 1 : 0;
    for (int c = 0; c < kNumClasses; c++) {
        if (c == top1_idx) continue;
        if (result->weighted_mean_logits[c] > result->weighted_mean_logits[top2_idx]) {
            top2_idx = c;
        }
    }
    result->consensus_top1_idx = top1_idx;
    result->consensus_top2_idx = top2_idx;
    result->consensus_margin = result->weighted_mean_logits[top1_idx] - result->weighted_mean_logits[top2_idx];

    // 4. Evaluate Consensus Criteria
    // Condition A: Modal agreement fraction >= 0.60 (e.g. >= 3/5 or >= 2/3)
    if (result->modal_agreement_fraction < 0.60f) {
        result->decisive = false;
        result->uncertain_reason = "WEAK_MODAL_AGREEMENT";
        return;
    }

    // Condition B: Consensus margin >= 1.00 real-logit units (4 INT8 steps)
    if (result->consensus_margin < 1.00f) {
        result->decisive = false;
        result->uncertain_reason = "INSUFFICIENT_CONSENSUS_MARGIN";
        return;
    }

    // Condition C: Consensus top-1 must match modal winner
    if (result->consensus_top1_idx != result->modal_class_idx) {
        result->decisive = false;
        result->uncertain_reason = "CONSENSUS_MODAL_CONFLICT";
        return;
    }

    // All conditions satisfied: DECISIVE DIAGNOSIS
    result->decisive = true;
    result->uncertain_reason = NULL;
    result->final_diagnosis = kClassNames[top1_idx];
}
