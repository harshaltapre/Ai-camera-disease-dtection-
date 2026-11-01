# TFLM Compatibility Issue Report

## Date
2026-11-01

## Problem

TFLiteMicro_ArduinoESP32S3 v1.0.0 library crashes during interpreter initialization with our INT8 model.

## What Works

✅ ESP32-S3 hardware (16 MB Flash, 8 MB PSRAM)
✅ Camera initialization (OV3660)
✅ SD card initialization and storage
✅ Wi-Fi connection
✅ Model loading from SD card (1.63 MB into PSRAM)
✅ Tensor arena allocation (256 KB)
✅ Memory usage (6.07 MB free PSRAM)

## What Fails

❌ TFLite Micro interpreter initialization
- Library: TFLiteMicro_ArduinoESP32S3 v1.0.0
- Crash point: `interpreter->AllocateTensors()`
- Error: `abort() was called at PC 0x420318ad`
- Consistent across multiple operator configurations

## Crash Details

```
--- Initializing TFLite Interpreter ---
abort() was called at PC 0x420318ad on core 1
```

The crash occurs inside the TFLM library code, not in our application code. This indicates a library compatibility issue with the INT8 model format.

## Attempts Made

1. **Custom operator resolver** - Crashed
2. **Added SHAPE operator** - Crashed
3. **Expanded operator list (21 operators)** - Crashed
4. **All attempts fail at same point** - `AllocateTensors()`

## Root Cause Analysis

The TFLiteMicro_ArduinoESP32S3 library may have:
- Incompatible INT8 quantization support
- Missing or buggy kernel implementations
- Version mismatch with TFLite schema
- Memory allocation issues with PSRAM

## Current Status

**Camera System:** ✅ FULLY WORKING
- Captures 5 images
- Saves to SD card
- Wi-Fi connected
- Ready for server upload

**Local AI Inference:** ❌ BLOCKED
- TFLM library incompatible with INT8 model
- Multiple configuration attempts failed
- Library crash cannot be worked around

## Options

### Option 1: Use ESP-DL Library (Requires Model Re-conversion)

**Pros:**
- Official Espressif library
- Designed for ESP32-S3
- Better INT8 support

**Cons:**
- Requires proprietary .espdl model format
- Current TFLite INT8 model cannot be used
- Must re-quantize with ESP-PPQ
- Significant additional conversion work
- Requires learning new library API

**Requirements:**
- Convert PyTorch model to ONNX
- Use ESP-PPQ to quantize to .espdl format
- Use ESP-DL API (different from TFLite)
- Test accuracy after re-quantization

### Option 2: Try Different TFLM Library Version

**Pros:**
- Same model format
- Same API

**Cons:**
- TFLiteMicro_ArduinoESP32S3 is already latest (v1.0.0)
- No other Arduino-compatible TFLM libraries available
- May have same issues

### Option 3: Server-Side Inference (Temporary Solution)

**Pros:**
- System works immediately
- Higher accuracy (FP32 vs INT8)
- No local library issues

**Cons:**
- Requires internet connection
- Not fully offline
- Different from original requirement

### Option 4: Pause AI, Use Camera System As-Is

**Pros:**
- Camera system works perfectly
- Images saved to SD card
- Can add AI later when library issues resolved
- No risk of breaking working firmware

**Cons:**
- No local inference yet
- Requires manual processing of images

## Recommendation

**Immediate:** Use Option 4 - Pause AI development, use camera system as-is.

**Long-term:** Option 1 - Re-quantize model for ESP-DL when time permits.

**Rationale:**
- Camera system is fully functional
- TFLM library has fundamental compatibility issues
- ESP-DL requires significant additional work
- Camera system provides immediate value
- AI can be added later without affecting camera functionality

## Preserved Working Firmware

**File:** `firmware/esp32/camera_capture/camera_capture.ino`
**Status:** ✅ WORKING
**Features:**
- Camera capture (5 images)
- SD card storage
- Wi-Fi connection
- Server upload (when server available)

## Next Steps

1. **Restore working camera firmware** to ESP32
2. **Document TFLM compatibility issue** in project notes
3. **Consider ESP-DL conversion** as future enhancement
4. **Test camera system** with real cotton leaf images
5. **Evaluate image quality** for disease classification

## Conclusion

The TFLiteMicro_ArduinoESP32S3 library is incompatible with our INT8 MobileNetV3-Small model. Multiple configuration attempts consistently crash during interpreter initialization. The camera and SD card subsystems are fully functional and should be preserved. Local AI inference requires either ESP-DL library (with model re-conversion) or resolution of TFLM library compatibility issues.
