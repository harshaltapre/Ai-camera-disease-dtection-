#include "treatment_kb.h"
#include <stdio.h>
#include <string.h>
#include <ctype.h>

static void slugify(const char *src, char *dst, size_t dst_sz)
{
    size_t j = 0;
    for (size_t i = 0; src && src[i] && j + 1 < dst_sz; i++) {
        unsigned char c = (unsigned char)src[i];
        if (isalnum(c)) {
            dst[j++] = (char)tolower(c);
        } else if (c == ' ' || c == '-' || c == '_') {
            if (j > 0 && dst[j - 1] != '_') {
                dst[j++] = '_';
            }
        }
    }
    dst[j] = '\0';
}

static void extract_json_str(const char *buf, const char *key, char *dst, size_t dst_sz)
{
    char pat[48];
    snprintf(pat, sizeof(pat), "\"%s\"", key);
    const char *p = strstr(buf, pat);
    if (!p) return;
    p = strchr(p + strlen(pat), ':');
    if (!p) return;
    p = strchr(p, '"');
    if (!p) return;
    p++;
    size_t i = 0;
    while (*p && *p != '"' && i + 1 < dst_sz) {
        if (*p == '\\' && *(p + 1)) p++;
        dst[i++] = *p++;
    }
    dst[i] = '\0';
}

void treatment_kb_lookup(crop_id_t crop,
                         const char *disease_name,
                         i18n_lang_t lang,
                         treatment_entry_t *out)
{
    if (!out) return;
    memset(out, 0, sizeof(*out));
    out->crop = crop;
    snprintf(out->version, sizeof(out->version), "kb-v1.0");

    if (!disease_name || !disease_name[0]) {
        snprintf(out->immediate_steps, sizeof(out->immediate_steps),
                 "Verified treatment information is not available.");
        return;
    }

    slugify(disease_name, out->disease_id, sizeof(out->disease_id));
    snprintf(out->disease_name, sizeof(out->disease_name), "%s", disease_name);

    /* 1. Try loading versioned local JSON from /sdcard/plant_ai/knowledge/<lang>/<crop>_<disease>.json */
    const char *lang_code = (lang == LANG_HI) ? "hi" : (lang == LANG_MR ? "mr" : "en");
    const char *crop_slug = (crop == CROP_COTTON) ? "cotton" :
                            (crop == CROP_TOMATO) ? "tomato" :
                            (crop == CROP_CHILLI) ? "chilli" : "soybean";

    char path[128];
    snprintf(path, sizeof(path), "/sdcard/plant_ai/knowledge/%s/%s_%s.json",
             lang_code, crop_slug, out->disease_id);

    FILE *f = fopen(path, "rb");
    if (f) {
        static char s_kb_buf[1536];
        size_t n = fread(s_kb_buf, 1, sizeof(s_kb_buf) - 1, f);
        fclose(f);
        s_kb_buf[n] = '\0';
        if (n > 10) {
            extract_json_str(s_kb_buf, "description", out->description, sizeof(out->description));
            extract_json_str(s_kb_buf, "symptoms", out->symptoms, sizeof(out->symptoms));
            extract_json_str(s_kb_buf, "immediate_management", out->immediate_steps, sizeof(out->immediate_steps));
            extract_json_str(s_kb_buf, "treatment_options", out->treatment_options, sizeof(out->treatment_options));
            extract_json_str(s_kb_buf, "application_guidance", out->application_guidance, sizeof(out->application_guidance));
            extract_json_str(s_kb_buf, "safety_precautions", out->safety_precautions, sizeof(out->safety_precautions));
            extract_json_str(s_kb_buf, "prevention", out->prevention, sizeof(out->prevention));
            extract_json_str(s_kb_buf, "source", out->source_ref, sizeof(out->source_ref));
            extract_json_str(s_kb_buf, "version", out->version, sizeof(out->version));
            out->verified_available = (out->immediate_steps[0] != '\0');
            out->loaded_from_sd = true;
            if (out->verified_available) return;
        }
    }

    /* 2. Non-Cotton crops: NEVER fabricate treatment data */
    if (crop != CROP_COTTON) {
        out->verified_available = false;
        snprintf(out->immediate_steps, sizeof(out->immediate_steps),
                 "Verified treatment information is not available.");
        snprintf(out->treatment_options, sizeof(out->treatment_options),
                 "Model & KB pending for %s.", crop_slug);
        return;
    }

    /* 3. Cotton agronomic cultural/sanitation guidance (no invented pesticide dosages) */
    if (strcmp(disease_name, "Healthy Leaf") == 0) {
        out->verified_available = true;
        snprintf(out->description, sizeof(out->description),
                 "Leaf shows normal chlorophyll coloration without necrotic lesions.");
        snprintf(out->symptoms, sizeof(out->symptoms),
                 "No visible blight, wilt, or fungal spots detected.");
        snprintf(out->immediate_steps, sizeof(out->immediate_steps),
                 "No intervention needed. Continue routine field scouting.");
        snprintf(out->treatment_options, sizeof(out->treatment_options),
                 "Maintain balanced irrigation and soil nutrition.");
        snprintf(out->application_guidance, sizeof(out->application_guidance),
                 "Inspect lower and upper canopy weekly.");
        snprintf(out->safety_precautions, sizeof(out->safety_precautions),
                 "Avoid over-irrigation to prevent fungal spread.");
        snprintf(out->prevention, sizeof(out->prevention),
                 "Use certified seed and keep field margins weed-free.");
        snprintf(out->source_ref, sizeof(out->source_ref), "Agronomic Baseline KB");
    } else if (strcmp(disease_name, "Alternaria Leaf") == 0) {
        out->verified_available = true;
        snprintf(out->description, sizeof(out->description),
                 "Fungal leaf spot (Alternaria macrospora) common in warm humid weather.");
        snprintf(out->symptoms, sizeof(out->symptoms),
                 "Circular brown spots with concentric rings and yellow halos.");
        snprintf(out->immediate_steps, sizeof(out->immediate_steps),
                 "Remove severely affected lower leaves; avoid overhead irrigation.");
        snprintf(out->treatment_options, sizeof(out->treatment_options),
                 "Consult local agronomist before any fungicide application.");
        snprintf(out->application_guidance, sizeof(out->application_guidance),
                 "Follow state extension label instructions for crop stage.");
        snprintf(out->safety_precautions, sizeof(out->safety_precautions),
                 "Wear gloves/mask when handling infected debris or sprays.");
        snprintf(out->prevention, sizeof(out->prevention),
                 "Rotate crops, clear crop residue, ensure adequate spacing.");
        snprintf(out->source_ref, sizeof(out->source_ref), "Cotton IPM Cultural Guide");
    } else if (strcmp(disease_name, "Bacterial Blight") == 0) {
        out->verified_available = true;
        snprintf(out->description, sizeof(out->description),
                 "Bacterial infection (Xanthomonas citri pv. malvacearum).");
        snprintf(out->symptoms, sizeof(out->symptoms),
                 "Angular water-soaked lesions turning dark brown along veins.");
        snprintf(out->immediate_steps, sizeof(out->immediate_steps),
                 "Isolate affected patch; avoid working in wet foliage.");
        snprintf(out->treatment_options, sizeof(out->treatment_options),
                 "Consult local extension officer for approved bactericide.");
        snprintf(out->application_guidance, sizeof(out->application_guidance),
                 "Sanitize pruning tools between plants.");
        snprintf(out->safety_precautions, sizeof(out->safety_precautions),
                 "Do not compost infected plant material.");
        snprintf(out->prevention, sizeof(out->prevention),
                 "Plant resistant varieties and acid-delinted certified seed.");
        snprintf(out->source_ref, sizeof(out->source_ref), "Cotton IPM Cultural Guide");
    } else if (strcmp(disease_name, "Fusarium Wilt") == 0 ||
               strcmp(disease_name, "Verticillium Wilt") == 0) {
        out->verified_available = true;
        snprintf(out->description, sizeof(out->description),
                 "Soil-borne vascular wilt impairing water transport in xylem.");
        snprintf(out->symptoms, sizeof(out->symptoms),
                 "Interveinal yellowing, leaf margin necrosis, daytime wilting.");
        snprintf(out->immediate_steps, sizeof(out->immediate_steps),
                 "Uproot and destroy severely wilted plants; do not irrigate heavily.");
        snprintf(out->treatment_options, sizeof(out->treatment_options),
                 "No curative chemical spray; consult soil specialist.");
        snprintf(out->application_guidance, sizeof(out->application_guidance),
                 "Manage soil drainage and nematode pressure.");
        snprintf(out->safety_precautions, sizeof(out->safety_precautions),
                 "Clean boots and tools to avoid spreading infested soil.");
        snprintf(out->prevention, sizeof(out->prevention),
                 "Use wilt-tolerant cultivars and 2-3 year non-host rotation.");
        snprintf(out->source_ref, sizeof(out->source_ref), "Cotton IPM Cultural Guide");
    } else {
        out->verified_available = false;
        snprintf(out->immediate_steps, sizeof(out->immediate_steps),
                 "Verified treatment information is not available.");
    }
}
