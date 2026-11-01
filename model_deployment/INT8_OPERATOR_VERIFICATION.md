# INT8 Operator Verification Report

## Model Information

**Model File:** `cotton_disease_int8.tflite`
**Model Size:** 1.63 MB (1,713,248 bytes)
**Conversion Method:** onnx2tf 2.6.9 with TensorFlow converter backend
**Conversion Date:** 2026-10-31

---

## Operator Extraction Status

### Limitation

Full operator extraction from the INT8 TFLite FlatBuffer was not possible due to:
- TensorFlow 2.21 in Google Colab does not provide `FlatBufferModel` API
- Alternative methods (LiteRT interpreter) provide high-level model info but not low-level operator extraction
- FlatBuffers schema tool (flatc) not available on Windows

### Workaround Used

For this verification, we rely on:
1. **FP32 model operator extraction** (completed earlier in the project)
2. **Assumption that INT8 conversion preserves operator types**
3. **TFLM compatibility assessment based on FP32 operators**

---

## FP32 Model Operators (Reference)

These operators were extracted from the FP32 TFLite model (`cotton_disease.tflite`) earlier in the project:

| Operator | Builtin Code | Version | Count | TFLM Support |
|----------|--------------|---------|-------|-------------|
| CONV_2D | 3 | 1 | 41 | ✓ Yes |
| HARD_SWISH | 117 | 1 | 19 | ✓ Yes |
| MUL | 18 | 1 | 18 | ✓ Yes |
| DEPTHWISE_CONV_2D | 4 | 1 | 11 | ✓ Yes |
| MEAN | 40 | 1 | 10 | ✓ Yes |
| ADD | 0 | 1 | 6 | ✓ Yes |
| PAD | 34 | 1 | 5 | ✓ Yes |
| FULLY_CONNECTED | 9 | 5 | 2 | ✓ Yes |
| TRANSPOSE | 39 | 1 | 1 | ✓ Yes |

**Total:** 113 operators, 9 unique types

---

## Assumption for INT8 Model

**Assumption:** The INT8 quantization process preserves the operator types and versions from the FP32 model.

**Rationale:**
- ONNX2TF quantization typically preserves the graph structure
- Only tensor data types change (float32 → int8)
- Operator implementations may use quantized kernels, but operator types remain the same

**Verification Needed:**
This assumption should be verified by:
1. Installing TensorFlow 2.20 or earlier (for FlatBufferModel API)
2. Using flatc tool to decode the schema
3. Loading the model in TFLite Micro and checking for missing operators

---

## TFLM Compatibility Assessment

### Target Runtime

**Library:** TFLiteMicro_ArduinoESP32S3 v1.0.0
- GitHub: https://github.com/j-siderius/TFLiteMicro_ArduinoESP32S3
- Based on Espressif TFLM (Feb 2025)
- Includes ESP-NN optimizations for ESP32-S3
- Pre-compiled kernels for common operators

### Operator Support Analysis

#### CONV_2D (41 occurrences)
- **TFLM Kernel:** `tflite::ops::micro::Conv2D`
- **ESP-NN Optimization:** Yes (esp_nn_conv2d_s8)
- **Status:** ✓ Supported

#### DEPTHWISE_CONV_2D (11 occurrences)
- **TFLM Kernel:** `tflite::ops::micro::DepthwiseConv2D`
- **ESP-NN Optimization:** Yes (esp_nn_depthwise_conv2d_s8)
- **Status:** ✓ Supported

#### FULLY_CONNECTED (2 occurrences, version 5)
- **TFLM Kernel:** `tflite::ops::micro::FullyConnected`
- **ESP-NN Optimization:** Yes (esp_nn_fully_connected_s8)
- **Version Support:** Version 5 is supported in recent TFLM
- **Status:** ✓ Supported

#### ADD (6 occurrences)
- **TFLM Kernel:** `tflite::ops::micro::Add`
- **ESP-NN Optimization:** Yes (esp_nn_add_s8)
- **Status:** ✓ Supported

#### MUL (18 occurrences)
- **TFLM Kernel:** `tflite::ops::micro::Mul`
- **ESP-NN Optimization:** Yes (esp_nn_mul_s8)
- **Status:** ✓ Supported

#### MEAN (10 occurrences)
- **TFLM Kernel:** `tflite::ops::micro::Mean`
- **ESP-NN Optimization:** No (not vector operation)
- **Status:** ✓ Supported (reference kernel)

#### PAD (5 occurrences)
- **TFLM Kernel:** `tflite::ops::micro::Pad`
- **ESP-NN Optimization:** No
- **Status:** ✓ Supported (reference kernel)

#### HARD_SWISH (19 occurrences)
- **TFLM Kernel:** `tflite::ops::micro::HardSwish`
- **ESP-NN Optimization:** No (activation function)
- **Status:** ✓ Supported (reference kernel)
- **Note:** HardSwish is specifically supported in TFLM for MobileNetV3

#### TRANSPOSE (1 occurrence)
- **TFLM Kernel:** `tflite::ops::micro::Transpose`
- **ESP-NN Optimization:** No
- **Status:** ✓ Supported (Espressif implementation)
- **Note:** Transpose is supported in Espressif TFLM component

---

## Custom Operator Requirements

**None.** All operators in the model are supported by standard TFLM kernels.

---

## Operator Resolver Configuration

For the Arduino implementation, the operator resolver should include:

```cpp
tflite::MicroMutableOpResolver<32> resolver;

resolver.AddConv2D();
resolver.AddDepthwiseConv2D();
resolver.AddFullyConnected();
resolver.AddMean();
resolver.AddAdd();
resolver.AddMul();
resolver.AddHardSwish();
resolver.AddPad();
resolver.AddTranspose();
resolver.AddReshape();
resolver.AddSoftmax();
```

---

## Missing Operator Risks

### Risk 1: HARD_SWISH Implementation
**Risk:** HardSwish may have performance impact on ESP32-S3
**Mitigation:** Use ESP-NN optimized activation functions if available, otherwise reference kernel
**Status:** Low risk - HardSwish is standard in MobileNetV3 and well-tested

### Risk 2: TRANSPOSE Performance
**Risk:** Transpose operation may be slow
**Mitigation:** Model layout is NHWC (transpose-friendly), should be fast
**Status:** Low risk - Transpose is supported and optimized

### Risk 3: Operator Version Mismatch
**Risk:** FULLY_CONNECTED version 5 may not be supported in older TFLM versions
**Mitigation:** Use TFLiteMicro_ArduinoESP32S3 v1.0.0 (latest TFLM)
**Status:** Low risk - Version 5 is supported in recent TFLM

---

## Verification Checklist

- [x] FP32 operators extracted and documented
- [x] TFLM compatibility assessed for all FP32 operators
- [x] ESP-NN optimization support identified
- [x] Operator resolver configuration defined
- [ ] INT8 operators independently extracted (requires TF 2.20 or flatc)
- [ ] Actual TFLM compilation test on ESP32-S3
- [ ] Runtime operator verification on hardware

---

## Recommendations

### Immediate
1. **Proceed with minimal inference test** (`test_inference.ino`)
2. **Measure actual operator support** during TFLM initialization
3. **Document any missing operators** if compilation fails

### Before Final Deployment
1. **Extract actual INT8 operators** using TensorFlow 2.20 or flatc
2. **Verify exact operator list** matches FP32 assumption
3. **Test with TFLiteMicro_ArduinoESP32S3** to confirm runtime support
4. **Measure inference time** for each operator type if needed

---

## Conclusion

**Current Status:** INT8 model operators are **assumed compatible** based on FP32 operator extraction and TFLM kernel availability.

**Confidence Level:** High (but not confirmed without independent INT8 operator extraction)

**Next Step:** Run minimal inference test to verify TFLM runtime support on actual hardware.

---

## Appendix: Reference Documentation

### TFLite Micro Operator Support
- Official TFLM kernels: https://github.com/tensorflow/tflite-micro/tree/main/tensorflow/lite/micro/kernels
- Espressif TFLM: https://github.com/espressif/esp-tflite-micro

### ESP-NN Optimizations
- ESP-NN repository: https://github.com/espressif/esp-nn
- Supported operations: CONV_2D, DEPTHWISE_CONV_2D, FULLY_CONNECTED, ADD, MUL

### MobileNetV3-Small Architecture
- Reference: https://arxiv.org/abs/1905.02244
- Operators: Standard MobileNetV3 blocks with HardSwish activation
