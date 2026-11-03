# Phase 6.2: PC vs ESP32 Preprocessing Validation

## Summary

**Date:** 1793694013.65808
**JPEG Source:** phase62_source.jpg
**ESP32 Tensor:** phase62_tensor_int8.bin
**ESP32 RGB:** phase62_resized_rgb.bin

## Configuration

- Input size: 224x224x3
- ImageNet mean: [0.485, 0.456, 0.406]
- ImageNet std: [0.229, 0.224, 0.225]
- Input exponent: -6
- Input zero point: 0
- Quantization formula: `floor(((v/255 - mean) / std) / 2^exponent + zero_point + 0.5)`

## ESP32 Statistics (from device)

- jpeg_path: /sdcard/phase61_test_capture.jpg
- jpeg_bytes: 13994
- jpeg_hash: 0x7f77f560
- decoded: 800x600
- resized: 224x224x3
- input_exponent: -6
- input_zero_point: 0
- tensor_bytes: 150528
- tensor_hash: 0x8829b167
- tensor_min: -113
- tensor_max: 127
- tensor_mean: -23.984428
- tensor_stddev: 49.692450
- tensor_neg128: 0
- tensor_pos127: 559
- tensor_zero: 118
- runs: 10
- deterministic: 1
- decode_ms: 101.863
- resize_ms: 369.043
- quantize_ms: 19.627
- total_ms: 490.596
- internal_free_before: 253911
- psram_free_before: 5958616
- internal_peak_used: 0
- psram_peak_used: 1591560

## RGB888 Comparison (224x224x3)

### PC Statistics
- Min: 22
- Max: 255
- Mean: 94.118842
- Std: 46.208893

### ESP32 Statistics
- Min: 21
- Max: 255
- Mean: 92.715050
- Std: 46.862955

### Comparison Metrics
- MSE: 3.379159
- MAE: 1.479884
- Max absolute error: 7
- Exact matches: 32215 / 150528 (21.40%)
- Different elements: 118313
- SHA-256 match: NO
- FNV-1a match: NO
  - PC: 0x05b64734
  - ESP32: 0xf4389e2e


## INT8 Tensor Comparison (224x224x3, NHWC)

### PC Statistics
- Min: -111
- Max: 127
- Mean: -22.437473
- Std: 48.969460

### ESP32 Statistics
- Min: -113
- Max: 127
- Mean: -23.984428
- Std: 49.692450

### Comparison Metrics
- MSE: 4.231811
- MAE: 1.629916
- Max absolute error: 8
- Exact matches: 32437 / 150528 (21.55%)
- Different elements: 118091
- SHA-256 match: NO
- FNV-1a match: NO
  - PC: 0x49ef7417
  - ESP32: 0x8829b167


## Analysis

### RGB888 Match
[FAIL] RGB tensors differ. Max error: 7
Possible causes:
- Resize interpolation method differences
- Rounding/clip differences in fixed-point implementation
- Anti-aliasing filter parameter differences

### INT8 Tensor Match
[FAIL] INT8 tensors differ. MSE: 4.231811
Possible causes:
- RGB differences propagated through quantization
- Normalization constant differences
- Quantization rounding/clip differences

## Conclusion

[OVERALL: FAIL]

The ESP32 preprocessing pipeline does not match the PC reference implementation.
Investigation required to identify and fix the differences.
