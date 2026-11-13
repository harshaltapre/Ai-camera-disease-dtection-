#include "precision_scan.h"
#include <math.h>
#include <string.h>

void precision_scan_reset(precision_session_t *sess)
{
    if (!sess) return;
    memset(sess, 0, sizeof(*sess));
}

void precision_scan_add_frame(precision_session_t *sess, const float logits[PRECISION_NUM_CLASSES])
{
    if (!sess || !logits) return;
    sess->total_captured++;
    sess->accepted_frames++;

    int best_c = 0;
    for (int c = 0; c < PRECISION_NUM_CLASSES; c++) {
        sess->sum_logits[c] += logits[c];
        if (logits[c] > logits[best_c]) {
            best_c = c;
        }
    }
    sess->class_votes[best_c]++;
}

void precision_scan_record_reject(precision_session_t *sess)
{
    if (!sess) return;
    sess->total_captured++;
    sess->rejected_frames++;
}

void precision_scan_finalize(precision_session_t *sess)
{
    if (!sess || sess->accepted_frames <= 0) {
        if (sess) sess->uncertain = true;
        return;
    }

    float mean_logits[PRECISION_NUM_CLASSES];
    float max_l = -1e30f;
    int top1 = 0;
    for (int c = 0; c < PRECISION_NUM_CLASSES; c++) {
        mean_logits[c] = sess->sum_logits[c] / (float)sess->accepted_frames;
        if (mean_logits[c] > max_l) {
            max_l = mean_logits[c];
            top1 = c;
        }
    }

    float second_l = -1e30f;
    for (int c = 0; c < PRECISION_NUM_CLASSES; c++) {
        if (c != top1 && mean_logits[c] > second_l) {
            second_l = mean_logits[c];
        }
    }

    double sum_exp = 0.0;
    for (int c = 0; c < PRECISION_NUM_CLASSES; c++) {
        sum_exp += exp((double)(mean_logits[c] - max_l));
    }

    sess->consensus_class = top1;
    sess->agreement_count = sess->class_votes[top1];
    sess->consensus_conf_pct = (sum_exp > 0.0) ? (float)(100.0 / sum_exp) : 0.0f;
    sess->logit_margin = max_l - second_l;

    /* Flag uncertain if majority did not agree, margin is narrow, or confidence < 55% */
    bool majority_ok = (sess->agreement_count * 2 > sess->accepted_frames);
    sess->uncertain = (!majority_ok || sess->logit_margin < 0.75f || sess->consensus_conf_pct < 55.0f);
}
