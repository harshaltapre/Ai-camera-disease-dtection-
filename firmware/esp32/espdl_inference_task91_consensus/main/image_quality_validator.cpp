#include "image_quality_validator.h"
#include <cmath>
#include <cstring>

image_quality_config_t image_quality_default_config(void)
{
    image_quality_config_t cfg;
    cfg.min_luma = 35.0f;
    cfg.max_luma = 248.0f;
    cfg.min_true_green_ratio = 0.15f;
    cfg.min_foliage_ratio = 0.08f;
    cfg.min_anisotropy = 0.45f;
    cfg.max_anisotropy = 2.20f;
    cfg.min_spatial_gradient_full_foliage = 1.20f;
    cfg.min_spatial_gradient_framed = 3.00f;
    return cfg;
}

void image_quality_evaluate(const uint8_t *rgb888,
                            int width,
                            int height,
                            const image_quality_config_t *config,
                            image_quality_metrics_t *metrics)
{
    if (!metrics) {
        return;
    }
    std::memset(metrics, 0, sizeof(*metrics));
    metrics->reject_reason = "INVALID_INPUT";
    metrics->passed = false;

    if (!rgb888 || width <= 1 || height <= 1) {
        return;
    }

    image_quality_config_t cfg;
    if (config) {
        cfg = *config;
    } else {
        cfg = image_quality_default_config();
    }

    const int total_pixels = width * height;
    int32_t chloro_count = 0;
    int32_t foliage_count = 0;
    int32_t true_green_count = 0;
    int64_t luma_sum = 0;
    int64_t grad_x_sum = 0;
    int64_t grad_y_sum = 0;

    for (int y = 0; y < height; y++) {
        const uint8_t *row = rgb888 + (size_t)y * (size_t)width * 3u;
        const uint8_t *next_row = (y + 1 < height) ? (row + (size_t)width * 3u) : NULL;

        for (int x = 0; x < width; x++) {
            const uint8_t *px = row + (size_t)x * 3u;
            const int32_t R = px[0];
            const int32_t G = px[1];
            const int32_t B = px[2];

            luma_sum += (R + G + B);

            // Chlorophyll check: G > R and G > B and G >= 30 and (G-R)>=8 and (G-B)>=8
            const bool is_chloro = (G > R) && (G > B) && (G >= 30) &&
                                   ((G - R) >= 8) && ((G - B) >= 8);
            if (is_chloro) {
                chloro_count++;
            }

            // True Green check: strict green dominance G >= R + 10 and G >= B + 8
            if ((G >= (R + 10)) && (G >= (B + 8)) && (G >= 35)) {
                true_green_count++;
            }

            // Foliage check: chlorophyll or chlorotic / necrotic foliage (G >= 0.78 * R)
            const bool is_foliage = is_chloro || ((G >= (R * 78) / 100) && ((R + G) >= 60) && (B <= 200));
            if (is_foliage) {
                foliage_count++;
            }

            // Gradients
            if (x + 1 < width) {
                const uint8_t *px_right = px + 3;
                grad_x_sum += std::abs((int32_t)px[0] - (int32_t)px_right[0]) +
                              std::abs((int32_t)px[1] - (int32_t)px_right[1]) +
                              std::abs((int32_t)px[2] - (int32_t)px_right[2]);
            }
            if (next_row) {
                const uint8_t *px_down = next_row + (size_t)x * 3u;
                grad_y_sum += std::abs((int32_t)px[0] - (int32_t)px_down[0]) +
                              std::abs((int32_t)px[1] - (int32_t)px_down[1]) +
                              std::abs((int32_t)px[2] - (int32_t)px_down[2]);
            }
        }
    }

    const float mean_gx = (float)grad_x_sum / (float)((width - 1) * height * 3);
    const float mean_gy = (float)grad_y_sum / (float)(width * (height - 1) * 3);

    metrics->mean_luma = (float)luma_sum / (float)(total_pixels * 3);
    metrics->chlorophyll_ratio = (float)chloro_count / (float)total_pixels;
    metrics->foliage_ratio = (float)foliage_count / (float)total_pixels;
    metrics->true_green_ratio = (float)true_green_count / (float)total_pixels;
    metrics->grad_x = mean_gx;
    metrics->grad_y = mean_gy;
    metrics->spatial_gradient = mean_gx + mean_gy;
    metrics->anisotropy_ratio = mean_gx / (mean_gy + 1e-4f);

    // Apply experimental gates sequentially
    if (metrics->mean_luma < cfg.min_luma) {
        metrics->passed = false;
        metrics->reject_reason = "DARK_OR_COVERED_LENS";
    } else if (metrics->mean_luma > cfg.max_luma) {
        metrics->passed = false;
        metrics->reject_reason = "OVEREXPOSED_FRAME";
    } else if (metrics->foliage_ratio < cfg.min_foliage_ratio) {
        metrics->passed = false;
        metrics->reject_reason = "INSUFFICIENT_LEAF_AREA";
    } else if (metrics->true_green_ratio < cfg.min_true_green_ratio) {
        metrics->passed = false;
        metrics->reject_reason = "INSUFFICIENT_TRUE_GREEN";
    } else if (metrics->anisotropy_ratio < cfg.min_anisotropy || metrics->anisotropy_ratio > cfg.max_anisotropy) {
        metrics->passed = false;
        metrics->reject_reason = "ANISOTROPIC_SURFACE_GLARE";
    } else {
        // Texture gradient requirement depends on foliage coverage
        const float required_gradient = (metrics->foliage_ratio >= 0.80f) ?
                                         cfg.min_spatial_gradient_full_foliage :
                                         cfg.min_spatial_gradient_framed;
        if (metrics->spatial_gradient < required_gradient) {
            metrics->passed = false;
            metrics->reject_reason = "LOW_TEXTURE_BLUR";
        } else {
            metrics->passed = true;
            metrics->reject_reason = "NONE";
        }
    }
}
