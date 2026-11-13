/**
 * Image preprocessing implementation.
 *
 * The resize path reproduces Pillow's antialiased bilinear resampler, which is
 * what torchvision's Resize((224, 224)) uses for PIL images during training and
 * evaluation: separable two-pass filtering, triangle filter with support scaled
 * by the downscale factor, Q22 fixed-point coefficients and a uint8
 * intermediate. The local emulation matches Pillow 12.2 bit-for-bit.
 */

#include "preprocessing.h"

#include "dl_image_jpeg.hpp"
#include "esp_heap_caps.h"
#include "esp_log.h"
#include "esp_memory_utils.h"
#include "esp_timer.h"

#include <cmath>
#include <cstring>

static const char *TAG = "preprocessing";

namespace {

constexpr int kQ22Bits = 22;
constexpr int32_t kQ22One = 1 << kQ22Bits;
constexpr int kMaxTaps = 128;

const double kMean[3] = {0.485, 0.456, 0.406};
const double kStd[3] = {0.229, 0.224, 0.225};

struct Coeff {
    int32_t start;
    int32_t count;
    const int32_t *weights;
};

struct CoeffTable {
    Coeff *items = nullptr;
    int32_t *pool = nullptr;
    int count = 0;

    ~CoeffTable()
    {
        if (items) {
            heap_caps_free(items);
        }
        if (pool) {
            heap_caps_free(pool);
        }
    }
};

void *alloc_preferred(size_t size, uint32_t caps)
{
    void *ptr = heap_caps_malloc(size, caps);
    if (!ptr && (caps & MALLOC_CAP_SPIRAM)) {
        ptr = heap_caps_malloc(size, MALLOC_CAP_8BIT);
    }
    return ptr;
}

size_t free_internal()
{
    return heap_caps_get_free_size(MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
}

size_t free_psram()
{
    return heap_caps_get_free_size(MALLOC_CAP_SPIRAM);
}

void track_min(preprocessing_timings_t *timings)
{
    if (!timings) {
        return;
    }
    const size_t internal = free_internal();
    const size_t psram = free_psram();
    if (internal < timings->internal_free_min) {
        timings->internal_free_min = internal;
    }
    if (psram < timings->psram_free_min) {
        timings->psram_free_min = psram;
    }
}

bool build_coeff_table(int src, int dst, CoeffTable *table)
{
    if (src <= 0 || dst <= 0) {
        return false;
    }

    const double scale = (double)src / (double)dst;
    const double filterscale = scale < 1.0 ? 1.0 : scale;
    const double support = 1.0 * filterscale;
    const double ss = 1.0 / filterscale;
    const int max_taps = (int)std::ceil(2.0 * support) + 2;
    if (max_taps > kMaxTaps) {
        ESP_LOGE(TAG, "Resample support too wide: %d taps", max_taps);
        return false;
    }

    int total_taps = 0;
    for (int i = 0; i < dst; i++) {
        const double center = (i + 0.5) * scale;
        int lo = (int)(center - support + 0.5);
        int hi = (int)(center + support + 0.5);
        if (lo < 0) {
            lo = 0;
        }
        if (hi > src) {
            hi = src;
        }
        total_taps += hi - lo;
    }

    const uint32_t hint = MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT;
    table->items = (Coeff *)heap_caps_malloc((size_t)dst * sizeof(Coeff), hint);
    table->pool = (int32_t *)heap_caps_malloc((size_t)total_taps * sizeof(int32_t), hint);
    if (!table->items || !table->pool) {
        ESP_LOGE(TAG, "Failed to allocate resample coefficients");
        return false;
    }
    table->count = dst;

    double raw[kMaxTaps];
    int32_t *cursor = table->pool;
    for (int i = 0; i < dst; i++) {
        const double center = (i + 0.5) * scale;
        int lo = (int)(center - support + 0.5);
        int hi = (int)(center + support + 0.5);
        if (lo < 0) {
            lo = 0;
        }
        if (hi > src) {
            hi = src;
        }

        double total = 0.0;
        const int count = hi - lo;
        for (int k = 0; k < count; k++) {
            const double offset = (lo + k - center + 0.5) * ss;
            double w = 1.0 - std::fabs(offset);
            if (w < 0.0) {
                w = 0.0;
            }
            raw[k] = w;
            total += w;
        }

        for (int k = 0; k < count; k++) {
            const double normalized = total != 0.0 ? raw[k] / total : 0.0;
            cursor[k] = (int32_t)(normalized * (double)kQ22One + 0.5);
        }

        table->items[i].start = lo;
        table->items[i].count = count;
        table->items[i].weights = cursor;
        cursor += count;
    }

    return true;
}

// Pillow's clip8 for Q22 accumulators: clamp first, then round half up.
inline uint8_t clip8_q22(int32_t acc)
{
    if (acc <= 0) {
        return 0;
    }
    if (acc >= (255 << kQ22Bits)) {
        return 255;
    }
    return (uint8_t)((acc + (1 << (kQ22Bits - 1))) >> kQ22Bits);
}

void resample_horizontal(const uint8_t *src,
                         int src_width,
                         int src_height,
                         uint8_t *dst,
                         int dst_width,
                         const CoeffTable &coeffs)
{
    const size_t src_stride = (size_t)src_width * 3;
    const size_t dst_stride = (size_t)dst_width * 3;

    for (int y = 0; y < src_height; y++) {
        const uint8_t *row = src + (size_t)y * src_stride;
        uint8_t *out = dst + (size_t)y * dst_stride;

        for (int x = 0; x < dst_width; x++) {
            const Coeff &c = coeffs.items[x];
            int32_t r = 0;
            int32_t g = 0;
            int32_t b = 0;

            for (int k = 0; k < c.count; k++) {
                const uint8_t *p = row + (size_t)(c.start + k) * 3;
                const int32_t w = c.weights[k];
                r += (int32_t)p[0] * w;
                g += (int32_t)p[1] * w;
                b += (int32_t)p[2] * w;
            }

            out[x * 3 + 0] = clip8_q22(r);
            out[x * 3 + 1] = clip8_q22(g);
            out[x * 3 + 2] = clip8_q22(b);
        }
    }
}

void resample_vertical(const uint8_t *src,
                       int width,
                       int src_height,
                       uint8_t *dst,
                       int dst_height,
                       const CoeffTable &coeffs)
{
    const size_t stride = (size_t)width * 3;

    for (int y = 0; y < dst_height; y++) {
        const Coeff &c = coeffs.items[y];
        uint8_t *out = dst + (size_t)y * stride;

        for (int x = 0; x < width; x++) {
            int32_t r = 0;
            int32_t g = 0;
            int32_t b = 0;

            for (int k = 0; k < c.count; k++) {
                const uint8_t *p = src + (size_t)(c.start + k) * stride + (size_t)x * 3;
                const int32_t w = c.weights[k];
                r += (int32_t)p[0] * w;
                g += (int32_t)p[1] * w;
                b += (int32_t)p[2] * w;
            }

            out[x * 3 + 0] = clip8_q22(r);
            out[x * 3 + 1] = clip8_q22(g);
            out[x * 3 + 2] = clip8_q22(b);
        }
    }
}

} // namespace

esp_err_t preprocessing_decode_jpeg(const uint8_t *jpeg_data,
                                    size_t jpeg_len,
                                    uint8_t **rgb_out,
                                    int *width_out,
                                    int *height_out)
{
    if (!jpeg_data || jpeg_len == 0 || !rgb_out || !width_out || !height_out) {
        return ESP_ERR_INVALID_ARG;
    }

    dl::image::jpeg_img_t jpeg = {};
    jpeg.data = const_cast<uint8_t *>(jpeg_data);
    jpeg.data_len = jpeg_len;

    dl::image::img_t img =
        dl::image::sw_decode_jpeg(jpeg, dl::image::DL_IMAGE_PIX_TYPE_RGB888);
    if (!img.data) {
        ESP_LOGE(TAG, "sw_decode_jpeg failed");
        return ESP_FAIL;
    }

    ESP_LOGI(TAG, "Decoded %ux%u RGB888 (%u bytes, %s)",
             (unsigned)img.width,
             (unsigned)img.height,
             (unsigned)img.bytes(),
             esp_ptr_external_ram(img.data) ? "PSRAM" : "internal RAM");

    *rgb_out = (uint8_t *)img.data;
    *width_out = img.width;
    *height_out = img.height;
    return ESP_OK;
}

esp_err_t preprocessing_resize_rgb(const uint8_t *src_rgb,
                                   int src_width,
                                   int src_height,
                                   uint8_t *dst_rgb,
                                   int dst_width,
                                   int dst_height)
{
    if (!src_rgb || !dst_rgb || src_width <= 0 || src_height <= 0 || dst_width <= 0 ||
        dst_height <= 0) {
        return ESP_ERR_INVALID_ARG;
    }

    CoeffTable horizontal;
    CoeffTable vertical;
    if (!build_coeff_table(src_width, dst_width, &horizontal) ||
        !build_coeff_table(src_height, dst_height, &vertical)) {
        return ESP_ERR_NO_MEM;
    }

    const size_t intermediate_size = (size_t)dst_width * (size_t)src_height * 3;
    uint8_t *intermediate =
        (uint8_t *)alloc_preferred(intermediate_size, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
    if (!intermediate) {
        ESP_LOGE(TAG, "Failed to allocate resize intermediate (%u bytes)",
                 (unsigned)intermediate_size);
        return ESP_ERR_NO_MEM;
    }

    resample_horizontal(src_rgb, src_width, src_height, intermediate, dst_width, horizontal);
    resample_vertical(intermediate, dst_width, src_height, dst_rgb, dst_height, vertical);

    heap_caps_free(intermediate);
    return ESP_OK;
}

esp_err_t preprocessing_quantize_rgb(const uint8_t *rgb888,
                                     int width,
                                     int height,
                                     int input_exponent,
                                     int32_t zero_point,
                                     int8_t *int8_out)
{
    if (!rgb888 || !int8_out || width <= 0 || height <= 0) {
        return ESP_ERR_INVALID_ARG;
    }
    if (input_exponent < -30 || input_exponent > 30) {
        ESP_LOGE(TAG, "Unsupported input exponent: %d", input_exponent);
        return ESP_ERR_INVALID_ARG;
    }

    int8_t lut[3][256];
    const double inv_scale = std::ldexp(1.0, -input_exponent);
    for (int c = 0; c < 3; c++) {
        for (int v = 0; v < 256; v++) {
            const double pixel = (double)v / 255.0;
            const double normalized = (pixel - kMean[c]) / kStd[c];
            const double qf = normalized * inv_scale + (double)zero_point + 0.5;
            int q = (int)std::floor(qf);
            if (q < -128) {
                q = -128;
            }
            if (q > 127) {
                q = 127;
            }
            lut[c][v] = (int8_t)q;
        }
    }

    const size_t pixels = (size_t)width * (size_t)height;
    for (size_t i = 0; i < pixels; i++) {
        const uint8_t *p = rgb888 + i * 3;
        int8_out[i * 3 + 0] = lut[0][p[0]];
        int8_out[i * 3 + 1] = lut[1][p[1]];
        int8_out[i * 3 + 2] = lut[2][p[2]];
    }

    return ESP_OK;
}

esp_err_t preprocessing_run(const uint8_t *jpeg_data,
                            size_t jpeg_len,
                            int input_exponent,
                            int32_t zero_point,
                            int8_t *tensor_out,
                            uint8_t **resized_rgb_out,
                            int *decoded_width,
                            int *decoded_height,
                            preprocessing_timings_t *timings)
{
    if (!jpeg_data || jpeg_len == 0 || !tensor_out) {
        return ESP_ERR_INVALID_ARG;
    }

    preprocessing_timings_t local = {};
    local.internal_free_before = free_internal();
    local.psram_free_before = free_psram();
    local.internal_free_min = local.internal_free_before;
    local.psram_free_min = local.psram_free_before;
    const int64_t start_us = esp_timer_get_time();

    uint8_t *rgb_full = nullptr;
    int src_width = 0;
    int src_height = 0;
    int64_t stage_us = esp_timer_get_time();
    esp_err_t err =
        preprocessing_decode_jpeg(jpeg_data, jpeg_len, &rgb_full, &src_width, &src_height);
    local.decode_us = esp_timer_get_time() - stage_us;
    track_min(&local);
    if (err != ESP_OK) {
        return err;
    }
    if (decoded_width) {
        *decoded_width = src_width;
    }
    if (decoded_height) {
        *decoded_height = src_height;
    }

    const size_t resized_size =
        (size_t)PREPROCESS_INPUT_WIDTH * PREPROCESS_INPUT_HEIGHT * 3;
    uint8_t *resized =
        (uint8_t *)alloc_preferred(resized_size, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
    if (!resized) {
        ESP_LOGE(TAG, "Failed to allocate resized RGB buffer");
        heap_caps_free(rgb_full);
        return ESP_ERR_NO_MEM;
    }
    track_min(&local);

    stage_us = esp_timer_get_time();
    err = preprocessing_resize_rgb(rgb_full,
                                   src_width,
                                   src_height,
                                   resized,
                                   PREPROCESS_INPUT_WIDTH,
                                   PREPROCESS_INPUT_HEIGHT);
    local.resize_us = esp_timer_get_time() - stage_us;

    heap_caps_free(rgb_full);
    track_min(&local);
    if (err != ESP_OK) {
        heap_caps_free(resized);
        return err;
    }

    stage_us = esp_timer_get_time();
    err = preprocessing_quantize_rgb(resized,
                                     PREPROCESS_INPUT_WIDTH,
                                     PREPROCESS_INPUT_HEIGHT,
                                     input_exponent,
                                     zero_point,
                                     tensor_out);
    local.quantize_us = esp_timer_get_time() - stage_us;

    if (resized_rgb_out) {
        *resized_rgb_out = resized;
    } else {
        heap_caps_free(resized);
    }
    track_min(&local);

    local.total_us = esp_timer_get_time() - start_us;
    if (timings) {
        *timings = local;
    }

    return err;
}

void preprocessing_free_rgb(uint8_t *rgb_ptr)
{
    if (rgb_ptr) {
        heap_caps_free(rgb_ptr);
    }
}

void preprocessing_tensor_stats(const int8_t *tensor,
                                size_t count,
                                preprocessing_tensor_stats_t *stats)
{
    if (!tensor || !stats || count == 0) {
        return;
    }

    int32_t min_value = 127;
    int32_t max_value = -128;
    int32_t neg128 = 0;
    int32_t pos127 = 0;
    int32_t zeros = 0;
    double sum = 0.0;
    double sum_sq = 0.0;

    for (size_t i = 0; i < count; i++) {
        const int32_t v = tensor[i];
        if (v < min_value) {
            min_value = v;
        }
        if (v > max_value) {
            max_value = v;
        }
        if (v == -128) {
            ++neg128;
        } else if (v == 127) {
            ++pos127;
        } else if (v == 0) {
            ++zeros;
        }
        sum += (double)v;
        sum_sq += (double)v * (double)v;
    }

    const double mean = sum / (double)count;
    double variance = sum_sq / (double)count - mean * mean;
    if (variance < 0.0) {
        variance = 0.0;
    }

    stats->min_value = min_value;
    stats->max_value = max_value;
    stats->mean = mean;
    stats->stddev = std::sqrt(variance);
    stats->count_neg128 = neg128;
    stats->count_pos127 = pos127;
    stats->count_zero = zeros;
}

uint32_t preprocessing_tensor_hash(const int8_t *tensor, size_t count)
{
    uint32_t hash = 2166136261u;
    for (size_t i = 0; i < count; i++) {
        hash ^= (uint8_t)tensor[i];
        hash *= 16777619u;
    }
    return hash;
}

void preprocessing_validate_stage1_and_2(const uint8_t *rgb888, int width, int height,
                                         image_validation_result_t *res)
{
    if (!res) return;
    std::memset(res, 0, sizeof(*res));
    res->reject_code = REJECT_CAPTURE_FAILED;
    res->reject_title = "CAPTURE ERROR";
    res->reject_message = "Invalid frame buffer pointer or dimensions.";

    if (!rgb888 || width <= 1 || height <= 1) {
        return;
    }

    const int total_pixels = width * height;
    const int roi_x0 = width / 8;          // 28 for 224
    const int roi_x1 = width - roi_x0;     // 196 for 224
    const int roi_y0 = height / 8;         // 28 for 224
    const int roi_y1 = height - roi_y0;    // 196 for 224
    const int center_pixels = (roi_x1 - roi_x0) * (roi_y1 - roi_y0);

    int32_t chloro_count = 0;
    int32_t center_chloro_count = 0;
    int32_t foliage_count = 0;
    int32_t center_foliage_count = 0;
    int64_t luma_sum = 0;
    int64_t grad_x_sum = 0;
    int64_t grad_y_sum = 0;

    for (int y = 0; y < height; y++) {
        const bool in_y = (y >= roi_y0 && y < roi_y1);
        const uint8_t *row = rgb888 + (size_t)y * (size_t)width * 3u;
        const uint8_t *next_row = (y + 1 < height) ? (row + (size_t)width * 3u) : NULL;

        for (int x = 0; x < width; x++) {
            const uint8_t *px = row + (size_t)x * 3u;
            const int32_t R = px[0];
            const int32_t G = px[1];
            const int32_t B = px[2];

            luma_sum += (R + G + B);

            int32_t max_c = R > G ? R : G;
            if (B > max_c) max_c = B;
            int32_t min_c = R < G ? R : G;
            if (B < min_c) min_c = B;
            const int32_t chroma = max_c - min_c;
            const int32_t exg = 2 * G - R - B;

            /* Human skin suppression to prevent hands holding leaf from counting as leaf */
            const bool is_skin = (R > G) && (G > B) &&
                                 (R - G >= 18) && (G - B >= 12) &&
                                 (B >= 65) && (chroma >= 25);

            /* Green/yellow-green chlorophyll plant tissue */
            const bool is_chloro = !is_skin &&
                                   (G * 100 >= R * 78) &&
                                   (G >= B + 8) &&
                                   (exg >= 8) &&
                                   (chroma >= 10) &&
                                   (max_c >= 20) &&
                                   (max_c <= 250);

            /* Chlorotic / necrotic leaf lesion tissue (low blue absorption, yellow-brown, not skin) */
            const bool is_necrotic = !is_skin &&
                                     (R > G) &&
                                     (G * 100 >= R * 55) &&
                                     (G >= B + 16) &&
                                     (B * 100 < G * 65) &&
                                     (chroma >= 20) &&
                                     (max_c >= 25) &&
                                     (max_c <= 245);

            const bool is_foliage = is_chloro || is_necrotic;
            const bool in_center = in_y && (x >= roi_x0 && x < roi_x1);

            if (is_chloro) {
                ++chloro_count;
                if (in_center) {
                    ++center_chloro_count;
                }
            }
            if (is_foliage) {
                ++foliage_count;
                if (in_center) {
                    ++center_foliage_count;
                }
            }

            if (x + 1 < width) {
                const uint8_t *px_right = px + 3u;
                grad_x_sum += std::abs((int)R - (int)px_right[0]) +
                              std::abs((int)G - (int)px_right[1]) +
                              std::abs((int)B - (int)px_right[2]);
            }
            if (next_row) {
                const uint8_t *px_down = next_row + (size_t)x * 3u;
                grad_y_sum += std::abs((int)R - (int)px_down[0]) +
                              std::abs((int)G - (int)px_down[1]) +
                              std::abs((int)B - (int)px_down[2]);
            }
        }
    }

    const float inv_total = 1.0f / (float)total_pixels;
    const float inv_center = center_pixels > 0 ? (1.0f / (float)center_pixels) : 0.0f;
    const float mean_gx = (float)grad_x_sum / (float)((width - 1) * height * 3);
    const float mean_gy = (float)grad_y_sum / (float)(width * (height - 1) * 3);

    res->chlorophyll_ratio = (float)chloro_count * inv_total;
    res->center_chlorophyll_ratio = (float)center_chloro_count * inv_center;
    res->foliage_ratio = (float)foliage_count * inv_total;
    res->center_foliage_ratio = (float)center_foliage_count * inv_center;
    res->spatial_gradient = mean_gx + mean_gy;
    res->mean_luma = (float)luma_sum / (float)(total_pixels * 3);

    /* Stage 1: Quality Validation */
    if (res->mean_luma < 25.0f) {
        res->passed_stage1_quality = false;
        res->reject_code = REJECT_DARK_OR_COVERED_LENS;
        res->reject_title = "TOO DARK";
        res->reject_message = "Lens covered or lighting insufficient.";
        return;
    }
    if (res->mean_luma > 242.0f) {
        res->passed_stage1_quality = false;
        res->reject_code = REJECT_OVEREXPOSED_FRAME;
        res->reject_title = "OVEREXPOSED";
        res->reject_message = "Excessive glare or direct sunlight.";
        return;
    }
    if (res->spatial_gradient < 3.2f) {
        res->passed_stage1_quality = false;
        res->reject_code = REJECT_UNIFORM_OR_BLURRED_IMAGE;
        res->reject_title = "BLURRED / UNIFORM";
        res->reject_message = "Hold steady and refocus on leaf.";
        return;
    }
    res->passed_stage1_quality = true;

    /* Stage 2: Leaf Detection */
    if (res->foliage_ratio < 0.080f || res->center_foliage_ratio < 0.120f) {
        res->passed_stage2_leaf = false;
        res->reject_code = REJECT_NO_LEAF_DETECTED;
        res->reject_title = "NO LEAF DETECTED";
        res->reject_message = "No valid leaf detected. Please capture a leaf image.";
        return;
    }
    if (res->chlorophyll_ratio < 0.015f && res->center_chlorophyll_ratio < 0.020f) {
        res->passed_stage2_leaf = false;
        res->reject_code = REJECT_NO_LEAF_CHLOROPHYLL;
        res->reject_title = "NO CHLOROPHYLL";
        res->reject_message = "Surface does not contain live plant tissue.";
        return;
    }
    res->passed_stage2_leaf = true;
    res->reject_code = REJECT_NONE;
    res->reject_title = "LEAF DETECTED";
    res->reject_message = "Leaf passed stage 1 and stage 2 validation.";
}

void preprocessing_validate_stage3_cotton(const float logits[5],
                                         float spatial_gradient,
                                         image_validation_result_t *res)
{
    if (!res) return;

    /* Compute Softmax probabilities */
    float max_l = logits[0];
    for (int i = 1; i < 5; i++) {
        if (logits[i] > max_l) max_l = logits[i];
    }
    float sum_exp = 0.0f;
    float probs[5];
    for (int i = 0; i < 5; i++) {
        probs[i] = expf(logits[i] - max_l);
        sum_exp += probs[i];
    }
    float inv_sum = sum_exp > 0.0f ? (1.0f / sum_exp) : 1.0f;
    for (int i = 0; i < 5; i++) {
        probs[i] *= inv_sum;
    }

    /* Sort logits to calculate margin (z1 - z2) */
    float sorted_l[5];
    memcpy(sorted_l, logits, sizeof(sorted_l));
    for (int i = 0; i < 4; i++) {
        for (int j = i + 1; j < 5; j++) {
            if (sorted_l[j] > sorted_l[i]) {
                float tmp = sorted_l[i];
                sorted_l[i] = sorted_l[j];
                sorted_l[j] = tmp;
            }
        }
    }
    res->logit_margin = sorted_l[0] - sorted_l[1];

    /* Top confidence */
    float top_conf = probs[0];
    for (int i = 1; i < 5; i++) {
        if (probs[i] > top_conf) top_conf = probs[i];
    }
    res->top_confidence = top_conf;

    /* Shannon Entropy: H(p) = -sum(p * log2(p)) */
    float entropy = 0.0f;
    for (int i = 0; i < 5; i++) {
        if (probs[i] > 1e-6f) {
            entropy -= probs[i] * (logf(probs[i]) / 0.693147f);
        }
    }
    res->shannon_entropy = entropy;

    /* Stage 3 Decision Gates:
     * 1. Texture Gradient Discordance: Cotton leaves have smooth blades (3.5..16.0);
     *    serrated trichome non-cotton leaves like tomato exceed 18.0.
     */
    if (spatial_gradient > 18.0f) {
        res->passed_stage3_cotton = false;
        res->is_valid_cotton_leaf = false;
        res->reject_code = REJECT_NON_COTTON_LEAF_DETECTED;
        res->reject_title = "NON-COTTON LEAF";
        res->reject_message = "Non-cotton leaf detected. Crop not supported.";
        return;
    }

    /* 2. Open-Set Margin & Confidence Gating:
     *    Out-of-distribution leaves or arbitrary objects produce diffuse activations.
     */
    if (res->top_confidence < 0.58f || res->logit_margin < 0.85f) {
        res->passed_stage3_cotton = false;
        res->is_valid_cotton_leaf = false;
        res->reject_code = REJECT_UNCERTAIN_CROP_IDENTITY;
        res->reject_title = "UNCERTAIN CROP";
        res->reject_message = "Unable to identify crop. Please capture again.";
        return;
    }

    /* 3. Shannon Entropy Gate */
    if (res->shannon_entropy > 1.45f) {
        res->passed_stage3_cotton = false;
        res->is_valid_cotton_leaf = false;
        res->reject_code = REJECT_UNCERTAIN_CROP_IDENTITY;
        res->reject_title = "DIFFUSE ACTIVATION";
        res->reject_message = "Prediction uncertain. Please recapture.";
        return;
    }

    res->passed_stage3_cotton = true;
    res->is_valid_cotton_leaf = true;
    res->reject_code = REJECT_NONE;
    res->reject_title = "COTTON VALIDATED";
    res->reject_message = "Cotton leaf identity verified.";
}

void preprocessing_detect_leaf(const uint8_t *rgb888,
                               int width,
                               int height,
                               preprocessing_leaf_metrics_t *metrics)
{
    if (!metrics) return;
    image_validation_result_t res;
    preprocessing_validate_stage1_and_2(rgb888, width, height, &res);

    metrics->leaf_detected = res.passed_stage2_leaf;
    metrics->chlorophyll_ratio = res.chlorophyll_ratio;
    metrics->center_chlorophyll_ratio = res.center_chlorophyll_ratio;
    metrics->foliage_ratio = res.foliage_ratio;
    metrics->center_foliage_ratio = res.center_foliage_ratio;
    metrics->spatial_gradient = res.spatial_gradient;
    metrics->mean_luma = res.mean_luma;
    metrics->reject_reason = (res.reject_code == REJECT_NONE) ? "NONE" : res.reject_title;
}
