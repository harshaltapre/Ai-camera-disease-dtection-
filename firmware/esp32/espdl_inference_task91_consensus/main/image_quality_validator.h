#pragma once

#include "preprocessing.h"
#include <stdint.h>
#include <stdbool.h>

#ifdef __cplusplus
extern "C" {
#endif

/**
 * Image Quality Evaluation Results (Experimental Candidate Features).
 * 
 * NOTE: These features are experimental candidates designed to reject gross
 * blur, extreme lighting, non-green objects, and highly directional reflections.
 * Per Task 89 empirical findings, green plastic bottles exhibited G >> R and
 * high spatial gradient (6.61-6.92); these filters do NOT guarantee complete
 * leaf vs non-leaf discrimination and must be evaluated on live physical hardware.
 */
typedef struct {
    bool passed;
    const char *reject_reason;  // "NONE", "DARK_OR_COVERED_LENS", "OVEREXPOSED_FRAME", 
                                // "INSUFFICIENT_TRUE_GREEN", "ANISOTROPIC_SURFACE_GLARE", 
                                // "LOW_TEXTURE_BLUR", "INSUFFICIENT_LEAF_AREA"
    float mean_luma;
    float chlorophyll_ratio;
    float foliage_ratio;
    float true_green_ratio;     // fraction of pixels where G >= R + 10 and G >= B + 8
    float spatial_gradient;     // mean texture gradient |dI/dx| + |dI/dy|
    float grad_x;               // horizontal gradient mean
    float grad_y;               // vertical gradient mean
    float anisotropy_ratio;     // grad_x / (grad_y + 1e-4f)
} image_quality_metrics_t;

/**
 * Configurable thresholds for experimental image quality assessment.
 */
typedef struct {
    float min_luma;             // default: 35.0f
    float max_luma;             // default: 248.0f
    float min_true_green_ratio; // default: 0.15f (15% pixels must be true green)
    float min_foliage_ratio;    // default: 0.08f (8% foliage area)
    float min_anisotropy;       // default: 0.45f
    float max_anisotropy;       // default: 2.20f
    float min_spatial_gradient_full_foliage; // default: 1.20f (when foliage >= 0.80)
    float min_spatial_gradient_framed;       // default: 3.00f (when foliage < 0.80)
} image_quality_config_t;

// Get default experimental configuration
image_quality_config_t image_quality_default_config(void);

/**
 * Evaluates image quality on a 224x224 RGB888 buffer.
 * 
 * @param rgb888 Pointer to 224x224x3 RGB888 image buffer.
 * @param width Width of image (expected 224).
 * @param height Height of image (expected 224).
 * @param config Pointer to configuration struct (or NULL for defaults).
 * @param metrics Pointer to output metrics structure.
 */
void image_quality_evaluate(const uint8_t *rgb888,
                            int width,
                            int height,
                            const image_quality_config_t *config,
                            image_quality_metrics_t *metrics);

#ifdef __cplusplus
}
#endif
