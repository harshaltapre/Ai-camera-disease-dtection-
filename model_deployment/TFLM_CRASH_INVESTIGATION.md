# TFLite Micro Crash Investigation Report

## Date
2026-11-01

## Objective
Identify the root cause of ESP32-S3 crash during TFLite Micro interpreter initialization with INT8 model.

## Crash Details

### Error
```
--- Initializing TFLite Interpreter ---
abort() was called at PC 0x420318ad on core 1
```

### Backtrace
```
Backtrace: 0x4037aded:0x3fcebe40 
          0x4037adb5:0x3fcebe60 
          0x40381025:0x3fcebe80 
          0x420318ad:0x3fcebf00 
          0x42036f2a:0x3fcebf20 
          0x4202f4ef:0x3fcebf80 
          0x42032c35:0x3fcebfc0 
          0x4201b19c:0x3fcec000 
          0x4200301d:0x3fcec030 
          0x42006839:0x3fcec080 
          0x4037b999:0x3fcec0a0
```

### Crash Point
- **Function:** `interpreter->AllocateTensors()`
- **Location:** TFLite Micro library code
- **Model:** cotton_disease_int8.tflite (1.63 MB, INT8 quantized)
- **Hardware:** ESP32-S3-WROOM-1-N16R8 (8 MB PSRAM)

## Working Components

### Before Crash
1. ✅ ESP32-S3 initialization
2. ✅ SD card mounting (3790 MB)
3. ✅ Model loading from SD card
4. ✅ Model verification (schema version check)
5. ✅ Tensor arena allocation in PSRAM (256 KB and 512 KB tested)
6. ✅ Memory available: 6.07 MB free PSRAM after model + arena

### After Crash
- ❌ Interpreter initialization fails
- ❌ ESP32 enters boot loop
- ❌ No Guru Meditation Error text
- ❌ Only abort() and backtrace

## Potential Root Causes

### 1. Unsupported Operator
**Hypothesis:** The INT8 model contains an operator not registered in the resolver or not implemented in TFLM for ESP32-S3.

**Evidence:**
- Earlier test showed missing `SHAPE` operator
- Adding operators changed the crash address (0x4202fbc9 → 0x420318ad)
- Different crash addresses suggest different failure paths

**Investigation Needed:**
- Extract actual operator list from INT8 model
- Compare with TFLM ESP32-S3 supported operators
- Verify operator versions

### 2. Insufficient Tensor Arena
**Hypothesis:** The allocated tensor arena is too small for the model's tensor requirements.

**Evidence:**
- Tested 256 KB: crash
- Tested 512 KB: crash (different address)
- Crash address changed, suggesting different allocation failure

**Counter-Evidence:**
- 6.07 MB free PSRAM after 512 KB allocation
- TFLM library should report "arena too small" error before abort

**Investigation Needed:**
- Test with 1 MB arena
- Check if TFLM provides arena size diagnostic

### 3. Model Format Incompatibility
**Hypothesis:** The INT8 model uses FlatBuffer schema or quantization format not supported by TFLM v1.0.0.

**Evidence:**
- TFLM library version: TFLiteMicro_ArduinoESP32S3 v1.0.0
- Model conversion: onnx2tf 2.6.9 with TensorFlow converter
- Schema version check passed (TFLITE_SCHEMA_VERSION)

**Investigation Needed:**
- Verify TFLM schema version
- Check quantization format compatibility
- Test with TFLM example model

### 4. PSRAM Memory Placement
**Hypothesis:** TFLM has restrictions on accessing model or arena from PSRAM.

**Evidence:**
- Model allocated in PSRAM via `ps_malloc()`
- Arena allocated in PSRAM via `ps_malloc()`
- ESP32-S3 PSRAM is external memory

**Investigation Needed:**
- Test with model/arena in regular RAM (not PSRAM)
- Check TFLM PSRAM compatibility documentation

### 5. Operator Kernel Bug
**Hypothesis:** A registered operator's kernel implementation has a bug that causes abort during initialization.

**Evidence:**
- Crash occurs during `AllocateTensors()`, which initializes operator kernels
- Adding operators changed crash address
- Abort() suggests assertion failure

**Investigation Needed:**
- Test with minimal operator set
- Remove suspect operators (HARD_SWISH, SHAPE, etc.)
- Check TFLM source for assertions

## Library Information

### TFLiteMicro_ArduinoESP32S3
- **Version:** 1.0.0
- **Location:** C:\Users\Acer\OneDrive\Pictures\Documents\Arduino\libraries\TFLiteMicro_ArduinoESP32S3-1.0.0
- **Source:** https://github.com/j-siderius/TFLiteMicro_ArduinoESP32S3
- **Includes:** TensorFlow Lite Micro, signal processing kernels, ESP32-S3 optimizations

### TFLM API Used
```cpp
tflite::MicroMutableOpResolver<64> resolver;
// Add operators...
tflite::MicroInterpreter interpreter(model, resolver, tensor_arena, TENSOR_ARENA_SIZE);
TfLiteStatus status = interpreter.AllocateTensors();
```

## Model Information

### cotton_disease_int8.tflite
- **Size:** 1,713,248 bytes (1.63 MB)
- **Format:** TFLite FlatBuffer
- **Quantization:** INT8 (input and output)
- **Input:** [1, 224, 224, 3] int8
- **Output:** [1, 5] int8
- **Architecture:** MobileNetV3-Small (transfer learning)
- **Parameters:** 1,522,981

### Known Operators (from FP32 model)
- CONV_2D
- DEPTHWISE_CONV_2D
- FULLY_CONNECTED
- MEAN
- ADD
- MUL
- HARD_SWISH
- PAD
- TRANSPOSE
- RESHAPE
- SHAPE
- STRIDED_SLICE
- PACK
- UNPACK

**Note:** FP32 operator list may differ from INT8 model.

## Investigation Steps Taken

### 1. Crash Address Decoding
**Attempt:** Use `xtensa-esp32s3-elf-addr2line` to decode `0x420318ad`
**Result:** "??:?" - ELF file lacks debug symbols
**Status:** ❌ Inconclusive

### 2. Operator Extraction via TensorFlow
**Attempt:** Install TensorFlow 2.21 to extract operators
**Result:** Installation failed (Windows path length error)
**Status:** ❌ Failed

### 3. Binary Operator Search
**Attempt:** Search for operator names in binary
**Result:** False positives (SUB, IF found, likely matches in other strings)
**Status:** ❌ Inconclusive

### 4. Tensor Arena Size Testing
**Attempt:** Increase arena from 256 KB to 512 KB
**Result:** Still crashes, different address
**Status:** ❌ Insufficient memory unlikely

## Next Investigation Steps

### Priority 1: Extract Actual Operators
**Goal:** Get definitive operator list from INT8 model

**Methods:**
1. Use TFLite Model Analyzer tool (if available in ESP32 SDK)
2. Use flatbuffers Python library with TFLite schema
3. Use onnx2tf or litert tool to extract operators
4. Install TensorFlow in WSL or Linux environment

**Required Output:**
- Operator names
- Operator versions
- Operator occurrence counts
- Input/output tensor quantization parameters

### Priority 2: Test Minimal Operator Set
**Goal:** Identify which operator causes the crash

**Method:**
1. Start with minimal resolver (only CONV_2D)
2. Add operators one at a time
3. Test each configuration
4. Identify when crash occurs

**Expected Outcome:**
- Identify problematic operator(s)
- Determine if removing operator allows initialization

### Priority 3: Test Without PSRAM
**Goal:** Determine if PSRAM placement causes the crash

**Method:**
1. Allocate model in regular RAM (if model fits)
2. Allocate arena in regular RAM
3. Test if crash persists

**Expected Outcome:**
- If crash stops: PSRAM compatibility issue
- If crash continues: PSRAM not the cause

### Priority 4: Use TFLM Example Model
**Goal:** Verify TFLM library works at all

**Method:**
1. Load hello_world_float_model.h from library examples
2. Run with same ESP32-S3 hardware
3. Test if TFLM initializes successfully

**Expected Outcome:**
- If example works: Library is functional, our model is the issue
- If example fails: Library has fundamental issue

### Priority 5: Evaluate ESP-DL Alternative
**Goal:** Assess if ESP-DL can run the model

**Requirements:**
- ESP-DL requires proprietary .espdl format
- Requires re-quantization with ESP-PPQ
- Different API than TFLite Micro

**Investigation Needed:**
- Can our ONNX model be converted to .espdl?
- What quantization does ESP-DL require?
- How much accuracy loss from re-quantization?

## Conclusion

The crash occurs during TFLite Micro interpreter initialization. The most likely causes are:

1. **Unsupported operator** in the INT8 model (highest probability)
2. **Operator kernel bug** in TFLM library
3. **Model format incompatibility** with TFLM v1.0.0

**Insufficient memory is unlikely** because:
- 6 MB free PSRAM after allocation
- Crash address changed with larger arena
- TFLM should report specific error before abort

**PSRAM placement is possible** but requires testing.

**Recommendation:** Extract actual operators from INT8 model (Priority 1) before making architectural changes. Do not declare TFLM fundamentally incompatible until operator requirements are verified.

## Preserved Working Firmware

**File:** `firmware/esp32/camera_capture/camera_capture.ino`
**Status:** ✅ Working
**COM Port:** COM27
**Restored:** 2026-11-01

This firmware successfully:
- Initializes OV3660 camera
- Mounts SD card
- Connects to Wi-Fi
- Captures 5 images
- Saves to SD card
- Uploads to server (when available)

## Artifacts Preserved

**Failing Test Firmware:**
- Source: `firmware/esp32/test_inference/test_inference.ino`
- ELF: `firmware/esp32/test_inference/build/test_inference.ino.elf`
- Crash address: 0x420318ad
- Tested with: 256 KB and 512 KB tensor arenas
