/**
 * Image preprocessing and 4-Stage Intelligent Validation Pipeline
 * for the Cotton Leaf Disease W8A8 ESP-DL model.
 *
 * Stage 1: Image Quality Validation (Luma, Exposure, Gradient/Blur, JPEG Integrity)
 * Stage 2: Leaf Detection (Chlorophyll Index, ExG, Foliage Coverage, Skin Suppression)
 * Stage 3: Cotton Identity Validation (Morphological Texture & Open-Set Entropy/Margin Gating)
 * Stage 4: Cotton Disease Inference (Only executed on validated Cotton Leaf images)
 */

#pragma once

#include "esp_err.h"
#include <stddef.h>
#include <stdint.h>
#include <stdbool.h>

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

typedef enum {
    VAL_STAGE1_QUALITY = 1,
    VAL_STAGE2_LEAF_DETECTION,
    VAL_STAGE3_COTTON_IDENTITY,
    VAL_STAGE4_DISEASE_INFERENCE
} validation_stage_t;

typedef enum {
    REJECT_NONE = 0,
    /* Stage 1: Image Quality */
    REJECT_CAPTURE_FAILED,
    REJECT_JPEG_DECODE_ERROR,
    REJECT_DARK_OR_COVERED_LENS,
    REJECT_OVEREXPOSED_FRAME,
    REJECT_UNIFORM_OR_BLURRED_IMAGE,
    /* Stage 2: Leaf Presence */
    REJECT_NO_LEAF_DETECTED,
    REJECT_INSUFFICIENT_LEAF_AREA,
    REJECT_NO_LEAF_CHLOROPHYLL,
    /* Stage 3: Cotton Identity */
    REJECT_NON_COTTON_LEAF_DETECTED,
    REJECT_UNCERTAIN_CROP_IDENTITY
} validation_reject_code_t;

typedef struct {
    bool passed_stage1_quality;
    bool passed_stage2_leaf;
    bool passed_stage3_cotton;
    bool is_valid_cotton_leaf;

    validation_reject_code_t reject_code;
    const char *reject_title;
    const char *reject_message;

    /* Quantitative metrics */
    float mean_luma;
    float spatial_gradient;
    float foliage_ratio;
    float center_foliage_ratio;
    float chlorophyll_ratio;
    float center_chlorophyll_ratio;

    /* Stage 3 open-set metrics */
    float top_confidence;
    float logit_margin;
    float shannon_entropy;
} image_validation_result_t;

/* Backward compatible metrics structure for legacy consumers */
typedef struct {
    bool leaf_detected;
    float chlorophyll_ratio;
    float center_chlorophyll_ratio;
    float foliage_ratio;
    float center_foliage_ratio;
    float spatial_gradient;
    float mean_luma;
    const char *reject_reason;
} preprocessing_leaf_metrics_t;

esp_err_t preprocessing_decode_jpeg(const uint8_t *jpeg_data,
                                    size_t jpeg_len,
                                    uint8_t **rgb_out,
                                    int *width_out,
                                    int *height_out);

esp_err_t preprocessing_resize_rgb(const uint8_t *src_rgb,
                                   int src_width,
                                   int src_height,
                                   uint8_t *dst_rgb,
                                   int dst_width,
                                   int dst_height);

esp_err_t preprocessing_quantize_rgb(const uint8_t *rgb888,
                                     int width,
                                     int height,
                                     int input_exponent,
                                     int32_t zero_point,
                                     int8_t *int8_out);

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

uint32_t preprocessing_tensor_hash(const int8_t *tensor, size_t count);

/* 4-Stage Image Validation API */
void preprocessing_validate_stage1_and_2(const uint8_t *rgb888, int width, int height,
                                        image_validation_result_t *res);

void preprocessing_validate_stage3_cotton(const float logits[5],
                                         float spatial_gradient,
                                         image_validation_result_t *res);

/* Legacy wrapper */
void preprocessing_detect_leaf(const uint8_t *rgb888,
                               int width,
                               int height,
                               preprocessing_leaf_metrics_t *metrics);

#ifdef __cplusplus
}
#endif
