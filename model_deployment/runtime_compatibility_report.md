# Runtime Compatibility Report

## Target Hardware

**Board:** Keyestudio MB0184 ESP32-S3-CAM
**MCU:** ESP32-S3-WROOM-1-N16R8
**Flash:** 16 MB
**PSRAM:** 8 MB
**Camera:** OV3660
**Storage:** microSD

---

## TFLite Micro Runtime Options

### Option 1: TFLiteMicro_ArduinoESP32S3 (RECOMMENDED)

**Repository:** https://github.com/j-siderius/TFLiteMicro_ArduinoESP32S3
**Version:** v1.0.0
**Release Date:** February 2025

**Advantages:**
- Based on latest Espressif TFLM (Feb 2025)
- Pre-compiled kernels for faster build times
- ESP-NN optimizations enabled by default
- Automatic operator resolver generation
- Arduino IDE library manager installation
- Specifically designed for ESP32-S3

**Installation:**
1. Download ZIP from GitHub releases
2. In Arduino IDE: Sketch → Include Library → Add .ZIP Library
3. Select downloaded ZIP

**Library Structure:**
```
TFLiteMicro_ArduinoESP32S3/
├── src/
│   ├── tensorflow/
│   └── esp32_specific/
└── examples/
```

**Include in Sketch:**
```cpp
#include <TensorFlowLite.h>
#include <tensorflow/lite/micro/micro_interpreter.h>
#include <tensorflow/lite/micro/micro_mutable_op_resolver.h>
#include <tensorflow/lite/schema/schema_generated.h>
```

**Build Flags (Automatic):**
- `-DXTENSA`
- `-DESP32`
- `-DHAL_ESP32_S3`
- `-DESP_NN`

---

### Option 2: Espressif ESP-TF (Alternative)

**Repository:** https://github.com/espressif/esp-tflite-micro
**Documentation:** https://docs.espressif.com/projects/esp-tflite-micro

**Advantages:**
- Official Espressif component
- Full ESP-IDF integration
- Comprehensive documentation
- Regular updates

**Disadvantages:**
- Requires ESP-IDF (not Arduino IDE)
- More complex build system
- Less suitable for Arduino-based projects

**Recommendation:** Use Option 1 for Arduino IDE compatibility

---

## ESP-NN Optimizations

### What is ESP-NN?

ESP-NN is Espressif's neural network acceleration library for ESP32-S3.

### Supported Operations

| Operation | ESP-NN Kernel | Performance Gain |
|-----------|---------------|-----------------|
| CONV_2D | esp_nn_conv2d_s8 | 2-4x faster |
| DEPTHWISE_CONV_2D | esp_nn_depthwise_conv2d_s8 | 2-3x faster |
| FULLY_CONNECTED | esp_nn_fully_connected_s8 | 1.5-2x faster |
| ADD | esp_nn_add_s8 | 1.5-2x faster |
| MUL | esp_nn_mul_s8 | 1.5-2x faster |

### Non-Optimized Operations

- HARD_SWISH (activation function, uses reference kernel)
- MEAN (reduction operation, uses reference kernel)
- PAD (memory operation, uses reference kernel)
- TRANSPOSE (memory operation, uses reference kernel)
- RESHAPE (memory operation, uses reference kernel)
- SOFTMAX (activation function, uses reference kernel)

---

## Operator Compatibility Matrix

| Operator | TFLM Kernel | ESP-NN | Status |
|----------|-------------|--------|--------|
| CONV_2D | ✓ | ✓ | Optimized |
| DEPTHWISE_CONV_2D | ✓ | ✓ | Optimized |
| FULLY_CONNECTED v5 | ✓ | ✓ | Optimized |
| ADD | ✓ | ✓ | Optimized |
| MUL | ✓ | ✓ | Optimized |
| MEAN | ✓ | ✗ | Reference |
| PAD | ✓ | ✗ | Reference |
| HARD_SWISH | ✓ | ✗ | Reference |
| TRANSPOSE | ✓ | ✗ | Reference |
| RESHAPE | ✓ | ✗ | Reference |
| SOFTMAX | ✓ | ✗ | Reference |

**Result:** All required operators are supported. 5 out of 11 operators have ESP-NN optimizations.

---

## Memory Requirements

### PSRAM Allocation

| Component | Size | Location | Purpose |
|-----------|------|----------|---------|
| Model buffer | 1.63 MB | PSRAM | Loaded TFLite model |
| Tensor arena | 250 KB | PSRAM | Working memory for inference |
| Camera frame buffers | 1.2 MB | PSRAM | OV3660 capture (2 buffers) |
| RGB 224×224 | 144 KB | PSRAM | Preprocessed image |
| Quantized input | 144 KB | PSRAM | INT8 input tensor |
| Output tensor | 5 bytes | PSRAM | INT8 output (5 classes) |
| Other buffers | ~100 KB | PSRAM | Misc allocations |
| **Total Estimated** | **~3.5 MB** | PSRAM | |
| **Available** | **8 MB** | PSRAM | |
| **Remaining** | **~4.5 MB** | PSRAM | |

**Conclusion:** Model fits comfortably in PSRAM with margin.

### Flash Allocation

| Component | Size | Location | Purpose |
|-----------|------|----------|---------|
| Firmware | ~500 KB | Flash | Application code |
| Model (on SD) | 1.63 MB | SD Card | TFLite model file |
| **Total Flash** | **~500 KB** | Flash | |
| **Available** | **15.5 MB** | Flash | |

**Conclusion:** Storing model on SD card saves significant flash space.

---

## Compilation Configuration

### Arduino IDE Settings

**Board:** ESP32S3 Dev Module
**Partition Scheme:** Default (8MB with spiffs)
**PSRAM:** OPI PSRAM (if available) or QIO PSRAM
**CPU Frequency:** 240 MHz (default)
**Flash Mode:** QIO
**Flash Size:** 16 MB

### Required Libraries

1. **TFLiteMicro_ArduinoESP32S3** (v1.0.0)
2. **SD_MMC** (included in ESP32 Arduino core)
3. **esp_camera** (included in ESP32 Arduino core)

### Library Installation

**Via Arduino IDE Library Manager:**
- SD and esp_camera are pre-installed with ESP32 board support
- TFLiteMicro_ArduinoESP32S3: Manual ZIP installation

---

## Build Process

### Standard Arduino Build

1. Open sketch in Arduino IDE
2. Select board: ESP32S3 Dev Module
3. Select PSRAM option
4. Click Verify/Upload
5. Wait for compilation (2-5 minutes)

### Expected Build Output

```
Sketch uses 450000 bytes (2%) of program storage space.
Maximum is 16777216 bytes.
Global variables use 40000 bytes (1%) of dynamic memory,
leaving 500000 bytes for local variables.
Maximum is 524288 bytes.
```

---

## Runtime Initialization Sequence

### TFLM Initialization

```cpp
// 1. Load model from SD card
File modelFile = SD_MMC.open("/plant_ai/model/cotton_disease_int8.tflite");
size_t model_size = modelFile.size();
uint8_t* model_buffer = (uint8_t*)ps_malloc(model_size);
modelFile.read(model_buffer, model_size);
modelFile.close();

// 2. Get model
const tflite::Model* model = tflite::GetModel(model_buffer);

// 3. Create operator resolver
tflite::MicroMutableOpResolver<32> resolver;
resolver.AddConv2D();
resolver.AddDepthwiseConv2D();
resolver.AddFullyConnected();
// ... add other operators

// 4. Allocate tensor arena
uint8_t* tensor_arena = (uint8_t*)ps_malloc(TENSOR_ARENA_SIZE);

// 5. Create interpreter
static tflite::MicroInterpreter interpreter(
  model, resolver, tensor_arena, TENSOR_ARENA_SIZE
);

// 6. Allocate tensors
interpreter.AllocateTensors();
```

### Verification Points

1. **Model Loading:** Check file size matches expected (1.63 MB)
2. **Model Verification:** Check schema version matches TFLITE_SCHEMA_VERSION
3. **Tensor Arena Allocation:** Check PSRAM allocation succeeds
4. **Interpreter Allocation:** Check `AllocateTensors()` returns kTfLiteOk
5. **Input/Output Tensors:** Verify shapes and types

---

## Error Handling

### Common Errors

#### Error 1: Failed to allocate PSRAM
**Cause:** PSRAM not enabled or insufficient
**Solution:** Enable PSRAM in Arduino IDE board settings

#### Error 2: Operator not registered
**Cause:** Missing operator in resolver
**Solution:** Add missing operator to MicroMutableOpResolver

#### Error 3: Schema version mismatch
**Cause:** Model incompatible with TFLM version
**Solution:** Use compatible TFLM version (TFLiteMicro_ArduinoESP32S3 v1.0.0)

#### Error 4: Tensor arena too small
**Cause:** Insufficient memory for inference
**Solution:** Increase TENSOR_ARENA_SIZE

---

## Performance Expectations

### Inference Time Estimates

Based on ESP32-S3 (240 MHz) with ESP-NN optimizations:

| Component | Estimated Time |
|-----------|----------------|
| Model loading | ~50 ms |
| Preprocessing (JPEG decode + resize) | ~100-200 ms |
| Normalization + quantization | ~50 ms |
| Inference (with ESP-NN) | ~200-500 ms |
| Dequantization + softmax | ~10 ms |
| **Total per image** | **~400-800 ms** |

### Five-Image Workflow

**Total estimated time:** 2-4 seconds (including capture delays)

---

## Verification Checklist

- [x] TFLM library selected (TFLiteMicro_ArduinoESP32S3 v1.0.0)
- [x] All operators compatible with TFLM
- [x] ESP-NN optimizations identified
- [x] Memory requirements estimated
- [x] Build configuration documented
- [x] Initialization sequence defined
- [ ] Actual compilation test on Arduino IDE
- [ ] Actual PSRAM allocation test on hardware
- [ ] Actual inference time measurement on hardware
- [ ] Accuracy measurement on hardware

---

## Conclusion

**Status:** Runtime compatibility is **high** based on analysis.

**Confidence Level:** High (pending hardware verification)

**Next Step:** Implement minimal inference test (`test_inference.ino`) to verify:
- Model loading from SD card
- TFLM initialization
- PSRAM allocation
- Inference execution
- Performance measurement

---

## References

1. TFLiteMicro_ArduinoESP32S3: https://github.com/j-siderius/TFLiteMicro_ArduinoESP32S3
2. ESP-NN: https://github.com/espressif/esp-nn
3. Espressif TFLM: https://github.com/espressif/esp-tflite-micro
4. TFLite Micro: https://github.com/tensorflow/tflite-micro
