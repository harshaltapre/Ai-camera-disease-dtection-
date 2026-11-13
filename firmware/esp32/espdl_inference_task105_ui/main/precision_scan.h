#pragma once

#include <stdbool.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define PRECISION_MAX_FRAMES 5
#define PRECISION_NUM_CLASSES 5

typedef struct {
    int total_captured;
    int accepted_frames;
    int rejected_frames;
    float sum_logits[PRECISION_NUM_CLASSES];
    int class_votes[PRECISION_NUM_CLASSES];
    int consensus_class;
    int agreement_count;
    float consensus_conf_pct;
    float logit_margin;
    bool uncertain;
} precision_session_t;

void precision_scan_reset(precision_session_t *sess);
void precision_scan_add_frame(precision_session_t *sess, const float logits[PRECISION_NUM_CLASSES]);
void precision_scan_record_reject(precision_session_t *sess);
void precision_scan_finalize(precision_session_t *sess);

#ifdef __cplusplus
}
#endif
