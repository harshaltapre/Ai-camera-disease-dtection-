#include "history_stats.h"
#include "storage_manager.h"
#include "crop_registry.h"
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <sys/stat.h>
#include <dirent.h>
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

static const char *TAG = "hist_stats";

static bool s_cache_valid = false;
static history_view_t s_cached_hist = {0};
static stats_summary_t s_cached_stats = {0};

typedef struct {
    char path[300];
    uint32_t id;
    bool is_legacy;
} record_file_t;

#define MAX_DISCOVERED_RECORDS 128
static record_file_t s_discovered_records[MAX_DISCOVERED_RECORDS];

void history_stats_init(void)
{
    s_cache_valid = false;
    memset(&s_cached_hist, 0, sizeof(s_cached_hist));
    memset(&s_cached_stats, 0, sizeof(s_cached_stats));
    s_cached_hist.filter_crop = -1;
    s_cached_hist.filter_disease = -1;
}

void history_stats_invalidate_cache(void)
{
    s_cache_valid = false;
}

static crop_id_t parse_crop_id(const char *crop_name)
{
    if (!crop_name) return CROP_COTTON;
    if (strstr(crop_name, "Tomato") || strstr(crop_name, "tomato")) return CROP_TOMATO;
    if (strstr(crop_name, "Chilli") || strstr(crop_name, "chilli")) return CROP_CHILLI;
    if (strstr(crop_name, "Soybean") || strstr(crop_name, "soybean")) return CROP_SOYBEAN;
    return CROP_COTTON;
}

static scan_mode_t parse_scan_mode(const char *mode_name)
{
    if (!mode_name) return SCAN_MODE_STANDARD;
    if (strstr(mode_name, "Precision")) return SCAN_MODE_PRECISION;
    if (strstr(mode_name, "LowLight") || strstr(mode_name, "Low-Light")) return SCAN_MODE_LOW_LIGHT;
    if (strstr(mode_name, "Batch")) return SCAN_MODE_BATCH;
    return SCAN_MODE_STANDARD;
}

static void parse_json_str(const char *json, const char *key, char *out, size_t max_len, const char *def_val)
{
    out[0] = '\0';
    char needle[40];
    snprintf(needle, sizeof(needle), "\"%s\":", key);
    const char *p = strstr(json, needle);
    if (!p) {
        if (def_val) {
            strncpy(out, def_val, max_len - 1);
            out[max_len - 1] = '\0';
        }
        return;
    }
    p += strlen(needle);
    while (*p == ' ' || *p == '\t') p++;
    if (*p == '\"') {
        p++;
        size_t idx = 0;
        while (*p && *p != '\"' && idx < max_len - 1) {
            out[idx++] = *p++;
        }
        out[idx] = '\0';
    } else {
        if (def_val) {
            strncpy(out, def_val, max_len - 1);
            out[max_len - 1] = '\0';
        }
    }
}

static float parse_json_float(const char *json, const char *key, float def_val)
{
    char needle[40];
    snprintf(needle, sizeof(needle), "\"%s\":", key);
    const char *p = strstr(json, needle);
    if (!p) return def_val;
    p += strlen(needle);
    while (*p == ' ' || *p == '\t') p++;
    return (float)atof(p);
}

static int parse_json_int(const char *json, const char *key, int def_val)
{
    char needle[40];
    snprintf(needle, sizeof(needle), "\"%s\":", key);
    const char *p = strstr(json, needle);
    if (!p) return def_val;
    p += strlen(needle);
    while (*p == ' ' || *p == '\t') p++;
    return atoi(p);
}

void history_stats_apply_filter(history_view_t *hist)
{
    if (!hist) return;
    hist->filtered_count = 0;

    for (int i = 0; i < hist->total_count; i++) {
        const history_entry_t *e = &hist->entries[i];
        if (hist->filter_crop >= 0 && (int)e->crop != hist->filter_crop) continue;

        if (hist->filter_disease >= 0) {
            const crop_model_entry_t *cm = crop_registry_get(CROP_COTTON);
            if (cm && hist->filter_disease < cm->num_classes) {
                if (strcmp(e->class_name, cm->class_names[hist->filter_disease]) != 0) continue;
            }
        }

        hist->filtered_indices[hist->filtered_count++] = i;
    }

    int max_pages = (hist->filtered_count + 1) / 2;
    if (max_pages < 1) max_pages = 1;
    if (hist->current_page >= max_pages) hist->current_page = max_pages - 1;
}

static int compare_records_desc(const void *a, const void *b)
{
    const record_file_t *ra = (const record_file_t *)a;
    const record_file_t *rb = (const record_file_t *)b;
    if (ra->is_legacy != rb->is_legacy) {
        return ra->is_legacy ? 1 : -1; /* Modern records first */
    }
    if (rb->id > ra->id) return 1;
    if (rb->id < ra->id) return -1;
    return 0;
}

void history_stats_refresh(history_view_t *hist, stats_summary_t *stats)
{
    if (!hist || !stats) return;

    if (s_cache_valid) {
        int saved_fc = hist->filter_crop;
        int saved_fd = hist->filter_disease;
        int saved_pg = hist->current_page;

        *hist = s_cached_hist;
        *stats = s_cached_stats;

        hist->filter_crop = saved_fc;
        hist->filter_disease = saved_fd;
        hist->current_page = saved_pg;
        history_stats_apply_filter(hist);
        return;
    }

    int saved_fc = hist->filter_crop;
    int saved_fd = hist->filter_disease;
    int saved_pg = hist->current_page;

    memset(hist, 0, sizeof(history_view_t));
    memset(stats, 0, sizeof(stats_summary_t));
    hist->filter_crop = saved_fc;
    hist->filter_disease = saved_fd;
    hist->current_page = saved_pg;

    if (!storage_manager_is_mounted()) {
        history_stats_apply_filter(hist);
        return;
    }

    int count = 0;

    /* 1. Discover modern records in /sdcard/plant_ai/records */
    DIR *dir = opendir("/sdcard/plant_ai/records");
    if (dir) {
        struct dirent *ent;
        while ((ent = readdir(dir)) != NULL && count < MAX_DISCOVERED_RECORDS) {
            if (ent->d_type == DT_REG || ent->d_type == DT_UNKNOWN) {
                if (strncmp(ent->d_name, "rec_", 4) == 0 && strstr(ent->d_name, ".json")) {
                    snprintf(s_discovered_records[count].path, sizeof(s_discovered_records[count].path),
                             "/sdcard/plant_ai/records/%s", ent->d_name);
                    s_discovered_records[count].id = (uint32_t)strtoul(ent->d_name + 4, NULL, 10);
                    s_discovered_records[count].is_legacy = false;
                    count++;
                }
            }
        }
        closedir(dir);
    }

    /* 2. Discover legacy records in /sdcard/plant_ai/logs if space permits */
    if (count < MAX_DISCOVERED_RECORDS) {
        DIR *dir_leg = opendir("/sdcard/plant_ai/logs");
        if (dir_leg) {
            struct dirent *ent;
            while ((ent = readdir(dir_leg)) != NULL && count < MAX_DISCOVERED_RECORDS) {
                if (ent->d_type == DT_REG || ent->d_type == DT_UNKNOWN) {
                    if (strncmp(ent->d_name, "insp_", 5) == 0 && strstr(ent->d_name, ".json")) {
                        snprintf(s_discovered_records[count].path, sizeof(s_discovered_records[count].path),
                                 "/sdcard/plant_ai/logs/%s", ent->d_name);
                        s_discovered_records[count].id = (uint32_t)strtoul(ent->d_name + 5, NULL, 10);
                        s_discovered_records[count].is_legacy = true;
                        count++;
                    }
                }
            }
            closedir(dir_leg);
        }
    }

    /* 3. Sort records descending (newest / highest ID first) */
    if (count > 1) {
        qsort(s_discovered_records, count, sizeof(record_file_t), compare_records_desc);
    }

    /* 4. Parse discovered records */
    for (int i = 0; i < count; i++) {
        if ((i % 10) == 0) {
            vTaskDelay(pdMS_TO_TICKS(1));
        }

        const record_file_t *rf = &s_discovered_records[i];
        FILE *f = fopen(rf->path, "rb");
        if (!f) continue;

        static char s_hist_buf[640];
        size_t n = fread(s_hist_buf, 1, sizeof(s_hist_buf) - 1, f);
        fclose(f);
        if (n < 10) continue;
        s_hist_buf[n] = '\0';

        history_entry_t entry = {0};
        entry.slot_id = rf->id;

        char crop_str[24];
        parse_json_str(s_hist_buf, "crop", crop_str, sizeof(crop_str), "Cotton");
        entry.crop = parse_crop_id(crop_str);

        char mode_str[24];
        parse_json_str(s_hist_buf, "scan_mode", mode_str, sizeof(mode_str), "Standard");
        entry.mode = parse_scan_mode(mode_str);

        /* Parse scan ID */
        parse_json_str(s_hist_buf, "scan_id", entry.scan_id_str, sizeof(entry.scan_id_str), "");
        if (entry.scan_id_str[0] == '\0') {
            if (rf->is_legacy) {
                snprintf(entry.scan_id_str, sizeof(entry.scan_id_str), "INSP_%03u", (unsigned)rf->id);
            } else {
                snprintf(entry.scan_id_str, sizeof(entry.scan_id_str), "REC_%06u", (unsigned)rf->id);
            }
        }

        /* Disease / Class */
        parse_json_str(s_hist_buf, "predicted_disease", entry.class_name, sizeof(entry.class_name), "");
        if (entry.class_name[0] == '\0') {
            parse_json_str(s_hist_buf, "predicted_class", entry.class_name, sizeof(entry.class_name), "Unknown");
        }

        entry.confidence_pct = parse_json_float(s_hist_buf, "confidence_pct", 0.0f);
        entry.total_ms = (uint32_t)parse_json_int(s_hist_buf, "total_ms", 0);
        entry.is_uncertain = (parse_json_int(s_hist_buf, "uncertain", 0) != 0 ||
                              parse_json_int(s_hist_buf, "is_uncertain", 0) != 0);
        entry.is_healthy = (strcmp(entry.class_name, "Healthy Leaf") == 0 ||
                            parse_json_int(s_hist_buf, "is_healthy", 0) != 0);
        parse_json_str(s_hist_buf, "timestamp", entry.timestamp_str, sizeof(entry.timestamp_str), "N/A (No RTC)");

        /* Image resolution */
        char img_file[48] = {0};
        parse_json_str(s_hist_buf, "image_filename", img_file, sizeof(img_file), "");
        parse_json_str(s_hist_buf, "image_path", entry.image_path, sizeof(entry.image_path), "");

        if (entry.image_path[0] == '\0') {
            if (img_file[0] != '\0') {
                snprintf(entry.image_path, sizeof(entry.image_path), "/sdcard/plant_ai/records/images/%.40s", img_file);
            } else if (rf->is_legacy) {
                snprintf(entry.image_path, sizeof(entry.image_path), "/sdcard/plant_ai/images/insp_%03lu.jpg", (unsigned long)rf->id);
            } else {
                snprintf(entry.image_path, sizeof(entry.image_path), "/sdcard/plant_ai/records/images/img_%06lu.jpg", (unsigned long)rf->id);
            }
        }

        struct stat st;
        entry.image_exists = (stat(entry.image_path, &st) == 0 && st.st_size > 0);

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

    /* Store into cache */
    s_cached_hist = *hist;
    s_cached_stats = *stats;
    s_cache_valid = true;
    ESP_LOGI(TAG, "History refreshed: discovered %d records, parsed %d, filtered %d",
             count, hist->total_count, hist->filtered_count);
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
