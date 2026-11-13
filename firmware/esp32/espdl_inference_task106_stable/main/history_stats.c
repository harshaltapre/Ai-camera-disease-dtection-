#include "history_stats.h"
#include "storage_manager.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>

static int parse_json_int(const char *buf, const char *key, int def_val)
{
    char pat[48];
    snprintf(pat, sizeof(pat), "\"%s\"", key);
    const char *p = strstr(buf, pat);
    if (!p) return def_val;
    p = strchr(p + strlen(pat), ':');
    if (!p) return def_val;
    return atoi(p + 1);
}

static float parse_json_float(const char *buf, const char *key, float def_val)
{
    char pat[48];
    snprintf(pat, sizeof(pat), "\"%s\"", key);
    const char *p = strstr(buf, pat);
    if (!p) return def_val;
    p = strchr(p + strlen(pat), ':');
    if (!p) return def_val;
    return strtof(p + 1, NULL);
}

static void parse_json_str(const char *buf, const char *key, char *dst, size_t dst_sz, const char *def_val)
{
    char pat[48];
    snprintf(pat, sizeof(pat), "\"%s\"", key);
    const char *p = strstr(buf, pat);
    if (!p) {
        snprintf(dst, dst_sz, "%s", def_val);
        return;
    }
    p = strchr(p + strlen(pat), ':');
    if (!p) {
        snprintf(dst, dst_sz, "%s", def_val);
        return;
    }
    p = strchr(p, '"');
    if (!p) {
        snprintf(dst, dst_sz, "%s", def_val);
        return;
    }
    p++;
    size_t i = 0;
    while (*p && *p != '"' && i + 1 < dst_sz) {
        dst[i++] = *p++;
    }
    dst[i] = '\0';
}

static crop_id_t parse_crop_id(const char *crop_str)
{
    if (strcmp(crop_str, "Tomato") == 0)  return CROP_TOMATO;
    if (strcmp(crop_str, "Chilli") == 0)  return CROP_CHILLI;
    if (strcmp(crop_str, "Soybean") == 0) return CROP_SOYBEAN;
    return CROP_COTTON;
}

static scan_mode_t parse_scan_mode(const char *mode_str)
{
    if (strcmp(mode_str, "Precision") == 0) return SCAN_MODE_PRECISION;
    if (strcmp(mode_str, "Low-Light") == 0) return SCAN_MODE_LOW_LIGHT;
    if (strcmp(mode_str, "Batch") == 0)     return SCAN_MODE_BATCH;
    return SCAN_MODE_STANDARD;
}

void history_stats_apply_filter(history_view_t *hist)
{
    if (!hist) return;
    hist->filtered_count = 0;
    for (int i = 0; i < hist->total_count; i++) {
        const history_entry_t *e = &hist->entries[i];
        if (hist->filter_crop >= 0 && (int)e->crop != hist->filter_crop) {
            continue;
        }
        if (hist->filter_disease >= 0) {
            const crop_model_entry_t *cm = crop_registry_get(CROP_COTTON);
            if (cm && hist->filter_disease < cm->num_classes &&
                strcmp(e->class_name, cm->class_names[hist->filter_disease]) != 0) {
                continue;
            }
        }
        hist->filtered_indices[hist->filtered_count++] = i;
    }
    int max_pages = (hist->filtered_count + 2) / 3;
    if (max_pages < 1) max_pages = 1;
    if (hist->current_page >= max_pages) {
        hist->current_page = 0;
    }
}

void history_stats_refresh(history_view_t *hist, stats_summary_t *stats)
{
    if (!hist || !stats) return;

    int saved_fc = hist->filter_crop;
    int saved_fd = hist->filter_disease;
    int saved_pg = hist->current_page;

    memset(hist, 0, sizeof(*hist));
    memset(stats, 0, sizeof(*stats));
    hist->filter_crop = saved_fc;
    hist->filter_disease = saved_fd;
    hist->current_page = saved_pg;

    if (!storage_manager_is_mounted()) {
        history_stats_apply_filter(hist);
        return;
    }

    /* Scan slots newest-first across 0..99 */
    for (int slot = 99; slot >= 0; slot--) {
        char json_path[80];
        snprintf(json_path, sizeof(json_path), "/sdcard/plant_ai/logs/insp_%03d.json", slot);
        struct stat st;
        if (stat(json_path, &st) != 0) continue;

        FILE *f = fopen(json_path, "rb");
        if (!f) continue;

        static char s_hist_buf[640];
        size_t n = fread(s_hist_buf, 1, sizeof(s_hist_buf) - 1, f);
        fclose(f);
        if (n < 10) continue;
        s_hist_buf[n] = '\0';

        history_entry_t entry = {0};
        entry.slot_id = (uint32_t)slot;

        char crop_str[20];
        parse_json_str(s_hist_buf, "crop", crop_str, sizeof(crop_str), "Cotton");
        entry.crop = parse_crop_id(crop_str);

        char mode_str[20];
        parse_json_str(s_hist_buf, "scan_mode", mode_str, sizeof(mode_str), "Standard");
        entry.mode = parse_scan_mode(mode_str);

        parse_json_str(s_hist_buf, "predicted_class", entry.class_name, sizeof(entry.class_name), "Unknown");
        entry.confidence_pct = parse_json_float(s_hist_buf, "confidence_pct", 0.0f);
        entry.total_ms = (uint32_t)parse_json_int(s_hist_buf, "total_ms", 0);
        entry.is_uncertain = (parse_json_int(s_hist_buf, "uncertain", 0) != 0);
        entry.is_healthy = (strcmp(entry.class_name, "Healthy Leaf") == 0);
        parse_json_str(s_hist_buf, "timestamp", entry.timestamp_str, sizeof(entry.timestamp_str), "N/A (No RTC)");

        char img_path[80];
        snprintf(img_path, sizeof(img_path), "/sdcard/plant_ai/images/insp_%03d.jpg", slot);
        entry.image_exists = (stat(img_path, &st) == 0);

        /* Aggregate offline statistics */
        stats->total_inspections++;
        if (entry.crop >= 0 && entry.crop < CROP_COUNT) {
            stats->crop_counts[entry.crop]++;
        }
        if (entry.is_healthy) stats->healthy_count++;
        if (entry.is_uncertain) stats->uncertain_count++;

        const crop_model_entry_t *cm = crop_registry_get(CROP_COTTON);
        if (cm) {
            for (int c = 0; c < cm->num_classes; c++) {
                if (strcmp(entry.class_name, cm->class_names[c]) == 0) {
                    stats->cotton_disease_counts[c]++;
                    break;
                }
            }
        }

        if (stats->total_inspections == 1) {
            snprintf(stats->last_class_name, sizeof(stats->last_class_name), "%s", entry.class_name);
            stats->last_confidence_pct = entry.confidence_pct;
        }

        if (hist->total_count < HISTORY_MAX_ITEMS) {
            hist->entries[hist->total_count++] = entry;
        }
    }

    history_stats_apply_filter(hist);
}

void history_stats_record_batch(batch_session_t *batch, const prediction_data_t *pred)
{
    if (!batch || !pred) return;
    if (batch->valid_count < BATCH_MAX_ITEMS) {
        batch->slot_ids[batch->valid_count] = pred->inspection_id;
        batch->last_classes[batch->valid_count] = pred->predicted_class;
        batch->last_confs[batch->valid_count] = pred->confidence_pct;
    }
    batch->total_scanned++;
    batch->valid_count++;
    if (pred->predicted_class >= 0 && pred->predicted_class < 5) {
        batch->class_counts[pred->predicted_class]++;
    }
}
