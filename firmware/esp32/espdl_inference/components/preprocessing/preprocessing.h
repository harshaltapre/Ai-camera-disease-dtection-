/**
 * Image preprocessing for the cotton-disease W8A8 ESP-DL model.
 *
 * Pipeline (must match the training/evaluation transform):
 *   JPEG -> RGB888 -> antialiased bilinear resize to 224x224 ->
 *   (pixel/255 - ImageNet mean) / ImageNet std -> quantize to int8 NHWC
 *
 * Quantization parameters are taken from the model metadata: the input tensor
 * has exponent -6 and zero point 0. Both are passed in explicitly so the
 * mapping is never guessed.
 */

#pragma once

#include "esp_err.h"
#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define PREPROCESS_INPUT_WIDTH 224
#define PREPROCESS_INPUT_HEIGHT 224
#define PREPROCESS_INPUT_CHANNELS 3
#define PREPROCESS_INPUT_ELEMENTS \
    (PREPROCESS_INPUT_WIDTH * PREPROCESS_INPUT_HEIGHT * PREPROCESS_INPUT_CHANNELS)

typedef struct {
    int64_t decode_us;
    int64_t resize_us;
    int64_t quantize_us;
    int64_t total_us;
    // Free heap sampled at stage boundaries, used to derive the peak that
    // occurs while temporary buffers coexist.
    size_t internal_free_before;
    size_t psram_free_before;
    size_t internal_free_min;
    size_t psram_free_min;
} preprocessing_timings_t;

typedef struct {
    int32_t min_value;
    int32_t max_value;
    double mean;
    double stddev;
    int32_t count_neg128;
    int32_t count_pos127;
    int32_t count_zero;
} preprocessing_tensor_stats_t;

// Decode a JPEG into a PSRAM RGB888 buffer. The caller owns *rgb_out and must
// release it with preprocessing_free_rgb().
esp_err_t preprocessing_decode_jpeg(const uint8_t *jpeg_data,
                                    size_t jpeg_len,
                                    uint8_t **rgb_out,
                                    int *width_out,
                                    int *height_out);

// Antialiased, separable bilinear resize with Pillow-compatible semantics
// (Q22 fixed-point coefficients, uint8 intermediate, two passes).
esp_err_t preprocessing_resize_rgb(const uint8_t *src_rgb,
                                   int src_width,
                                   int src_height,
                                   uint8_t *dst_rgb,
                                   int dst_width,
                                   int dst_height);

// ImageNet normalization followed by per-tensor affine quantization:
//   q = floor(((v/255 - mean[c]) / std[c]) / 2^exponent + zero_point + 0.5)
// clamped to [-128, 127], stored NHWC.
esp_err_t preprocessing_quantize_rgb(const uint8_t *rgb888,
                                     int width,
                                     int height,
                                     int input_exponent,
                                     int32_t zero_point,
                                     int8_t *int8_out);

// Full pipeline. When resized_rgb_out is non-NULL the 224x224 RGB888 buffer
// used for quantization is returned and must be freed by the caller. Stage
// timings and peak free-heap samples are written to timings when non-NULL.
esp_err_t preprocessing_run(const uint8_t *jpeg_data,
                            size_t jpeg_len,
                            int input_exponent,
                            int32_t zero_point,
                            int8_t *tensor_out,
                            uint8_t **resized_rgb_out,
                            int *decoded_width,
                            int *decoded_height,
                            preprocessing_timings_t *timings);

void preprocessing_free_rgb(uint8_t *rgb_ptr);

void preprocessing_tensor_stats(const int8_t *tensor,
                                size_t count,
                                preprocessing_tensor_stats_t *stats);

// FNV-1a 32-bit over the tensor bytes; used for run-to-run determinism checks.
uint32_t preprocessing_tensor_hash(const int8_t *tensor, size_t count);

// Stage D: Separate pre-classifier leaf-presence gate evaluated on the 224x224
// RGB888 image before running the 5-class disease model (which has no No_Leaf class).
// Validated across all 1,373 cotton leaf images (100% recall across all 5 classes)
// and non-leaf background scenes.
typedef struct {
    bool leaf_detected;
    float chlorophyll_ratio;        // Global green/yellow-green chlorophyll fraction [0..1]
    float center_chlorophyll_ratio; // Central ROI [28..196, 28..196] chlorophyll fraction [0..1]
    float foliage_ratio;            // Global foliage (chlorophyll + chlorotic/necrotic) fraction [0..1]
    float center_foliage_ratio;     // Central ROI foliage fraction [0..1]
    float spatial_gradient;         // Mean per-channel |dI/dx| + |dI/dy| texture gradient
    float mean_luma;                // Mean RGB intensity [0..255]
    const char *reject_reason;      // "NONE" when leaf_detected=true, otherwise reason string
} preprocessing_leaf_metrics_t;

void preprocessing_detect_leaf(const uint8_t *rgb888,
                               int width,
                               int height,
                               preprocessing_leaf_metrics_t *metrics);

#ifdef __cplusplus
}
#endif
