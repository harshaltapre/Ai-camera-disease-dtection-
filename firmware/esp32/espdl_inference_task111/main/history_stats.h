#pragma once

#include "app_state.h"

#ifdef __cplusplus
extern "C" {
#endif

void history_stats_init(void);
void history_stats_invalidate_cache(void);
void history_stats_refresh(history_view_t *hist, stats_summary_t *stats);
void history_stats_apply_filter(history_view_t *hist);
void history_stats_record_batch(batch_session_t *batch, const prediction_data_t *pred);

#ifdef __cplusplus
}
#endif
