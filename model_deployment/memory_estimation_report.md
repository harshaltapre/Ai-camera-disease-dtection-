# Memory Estimation Report

## Overview

This report estimates the memory requirements for the INT8 MobileNetV3-Small model on the ESP32-S3 with 8 MB PSRAM.

**Note:** These are estimates based on model characteristics and typical TFLM behavior. Actual memory usage must be measured on hardware.

---

## Hardware Specifications

### ESP32-S3-WROOM-1-N16R8

| Resource | Size | Type |
|----------|------|------|
| Flash | 16 MB | NOR Flash |
| PSRAM | 8 MB | Octal PSRAM |
| Internal SRAM | 512 KB | On-chip |

---

## Memory Usage Breakdown

### 1. Model Storage

#### Option A: Model in Flash
- **Size:** 1.63 MB
- **Location:** Flash
- **Usage:** Constant, not loaded into RAM
- **Advantage:** Fast access, no SD card dependency
- **Disadvantage:** Reduces available flash for firmware

#### Option B: Model on SD Card (SELECTED)
- **Size:** 1.63 MB
- **Location:** SD Card
- **Usage:** Loaded into PSRAM buffer on startup
- **Advantage:** Saves flash space, easy model updates
- **Disadvantage:** Requires SD card, load time overhead

**Decision:** Model on SD card to save flash space and enable easy updates.

---

### 2. Model Buffer (PSRAM)

When loading model from SD card:

| Parameter | Value |
|-----------|-------|
| Model file size | 1,713,248 bytes |
| PSRAM buffer size | 1,713,248 bytes (1.63 MB) |
| Allocation | `ps_malloc(1,713,248)` |
| Lifetime | Persistent (after init) |

**Notes:**
- Model buffer holds the TFLite FlatBuffer
- Read from SD card on startup
- Remains in PSRAM for duration of operation
- Can be freed if needed (but recommended to keep for fast inference)

---

### 3. Tensor Arena (PSRAM)

The tensor arena is the working memory for TFLite Micro inference.

#### Estimation Method

**Heuristic 1: Based on model size**
- For INT8 models: arena ≈ 0.7 × model size
- Estimated: 0.7 × 1.63 MB = 1.14 MB

**Heuristic 2: Based on MobileNetV3**
- MobileNetV3-Small typical arena: 200-300 KB
- Conservative estimate: 250 KB

**Heuristic 3: Based on activation sizes**
- Largest activation: ~224×224×3×2 (int8) = 300 KB
- Multiple activations: ~200-300 KB total
- Conservative estimate: 250 KB

**Selected Arena Size:** 250 KB (conservative, should be sufficient)

| Parameter | Value |
|-----------|-------|
| Tensor arena size | 250,000 bytes (250 KB) |
| Allocation | `ps_malloc(250000)` |
| Lifetime | Persistent (during inference) |
| Peak usage | During `interpreter.Invoke()` |

**Notes:**
- 250 KB is conservative; actual usage may be less
- Can be increased if needed (up to 8 MB total PSRAM)
- Must be allocated before interpreter initialization

---

### 4. Camera Frame Buffers (PSRAM)

The OV3660 camera uses frame buffers in PSRAM.

#### Current Configuration

| Parameter | Value |
|-----------|-------|
| Frame size | 800×600 (SVGA) |
| Format | JPEG |
| JPEG quality | 10 (high quality) |
| Frame buffer count | 2 |
| Estimated JPEG size | ~600 KB per frame |
| Total buffer usage | ~1.2 MB |

#### Future Configuration (for AI)

When integrating AI, we may need to capture at lower resolution:

| Parameter | Current | Proposed |
|-----------|---------|----------|
| Frame size | 800×600 | 640×480 or 800×600 |
| Format | JPEG | JPEG or RGB |
| Estimated JPEG size | ~600 KB | ~400 KB |
| Total buffer usage | ~1.2 MB | ~800 KB |

**Decision:** Keep current configuration for now. Preprocessing will resize to 224×224.

---

### 5. Image Preprocessing Buffers (PSRAM)

#### RGB Buffer (224×224×3)

| Parameter | Value |
|-----------|-------|
| Width | 224 |
| Height | 224 |
| Channels | 3 (RGB) |
| Bytes per pixel | 1 (uint8) |
| Total size | 224 × 224 × 3 = 150,528 bytes ≈ 144 KB |
| Allocation | `ps_malloc(150528)` |
| Lifetime | Temporary (during preprocessing) |

#### Quantized Input Buffer (224×224×3)

| Parameter | Value |
|-----------|-------|
| Width | 224 |
| Height | 224 |
| Channels | 3 |
| Bytes per pixel | 1 (int8) |
| Total size | 224 × 224 × 3 = 150,528 bytes ≈ 144 KB |
| Allocation | `ps_malloc(150528)` |
| Lifetime | Temporary (during preprocessing) |

**Note:** These buffers can be reused/freed after preprocessing.

---

### 6. Output Tensor (PSRAM or SRAM)

| Parameter | Value |
|-----------|-------|
| Shape | [1, 5] |
| Data type | int8 |
| Total size | 1 × 5 × 1 = 5 bytes |
| Location | May be in SRAM (tensor arena) |

**Note:** Output tensor is small and typically part of tensor arena.

---

### 7. Other Firmware Allocations

#### WiFi Stack
- **Size:** ~100-200 KB
- **Location:** SRAM/PSRAM
- **Status:** Existing allocation

#### System Stack
- **Size:** ~50-100 KB
- **Location:** SRAM
- **Status:** Existing allocation

#### Heap
- **Size:** ~100-200 KB
- **Location:** SRAM
- **Status:** Existing allocation

#### Misc Buffers
- **Size:** ~50-100 KB
- **Location:** SRAM/PSRAM
- **Status:** Existing allocation

---

## Total Memory Requirements

### PSRAM Usage Summary

| Component | Size | Status |
|-----------|------|--------|
| Model buffer | 1.63 MB | New (AI) |
| Tensor arena | 250 KB | New (AI) |
| Camera frame buffers | 1.2 MB | Existing |
| RGB preprocessing buffer | 144 KB | New (AI) |
| Quantized input buffer | 144 KB | New (AI) |
| Other buffers | ~100 KB | Existing |
| **Total Estimated** | **~3.5 MB** | |
| **Available PSRAM** | **8 MB** | |
| **Remaining** | **~4.5 MB** | |

**Conclusion:** Model fits comfortably in PSRAM with ~4.5 MB margin.

### Flash Usage Summary

| Component | Size | Status |
|-----------|------|--------|
| Firmware (without AI) | ~500 KB | Existing |
| AI modules (estimate) | ~100 KB | New (AI) |
| Model (on SD) | 1.63 MB | SD Card |
| **Total Flash** | **~600 KB** | |
| **Available Flash** | **15.4 MB** | |

**Conclusion:** Firmware fits easily in flash with ample space remaining.

### SRAM Usage Summary

| Component | Size | Status |
|-----------|------|--------|
| WiFi stack | ~100-200 KB | Existing |
| System stack | ~50-100 KB | Existing |
| Heap | ~100-200 KB | Existing |
| Misc | ~50-100 KB | Existing |
| AI (minimal) | ~50 KB | New (AI) |
| **Total Estimated** | **~350-650 KB** | |
| **Available SRAM** | **512 KB** | |

**Conclusion:** SRAM is tight but manageable. Most AI buffers use PSRAM.

---

## Memory Optimization Strategies

### 1. Reduce Tensor Arena

If PSRAM is insufficient:

| Strategy | Reduction | Impact |
|----------|-----------|--------|
| Reduce arena to 200 KB | -50 KB | May cause allocation failure |
| Reduce arena to 150 KB | -100 KB | High risk of failure |

**Recommendation:** Start with 250 KB, measure actual usage, adjust if needed.

### 2. Single Buffer for Preprocessing

Instead of separate RGB and quantized buffers:

```cpp
// Reuse same buffer
uint8_t* buffer = ps_malloc(224 * 224 * 3);
// Use as RGB, then quantize in-place
```

**Savings:** 144 KB

### 3. Reduce Camera Frame Buffers

If camera supports it:

| Configuration | Usage | Savings |
|---------------|-------|---------|
| 2 buffers (current) | 1.2 MB | - |
| 1 buffer | 600 KB | 600 KB |

**Risk:** May cause frame drops during capture

### 4. Lower Resolution Capture

Capture at 640×480 instead of 800×600:

| Configuration | Usage | Savings |
|---------------|-------|---------|
| 800×600 (current) | 1.2 MB | - |
| 640×480 | ~800 KB | 400 KB |

**Risk:** Lower input quality may affect accuracy

---

## Memory Measurement Plan

### On Hardware

Measure actual memory usage using:

```cpp
void printMemoryInfo() {
  Serial.printf("Free heap: %d bytes\n", ESP.getFreeHeap());
  Serial.printf("Free PSRAM: %d bytes\n", ESP.getFreePsram());
  Serial.printf("Total PSRAM: %d bytes\n", ESP.getPsramSize());
}
```

### Measurement Points

1. **Before model load:** Baseline
2. **After model load:** Model buffer usage
3. **After tensor arena allocation:** Arena usage
4. **During inference:** Peak usage
5. **After inference:** Remaining usage

### Expected Measurements

| Point | Expected Free PSRAM |
|-------|---------------------|
| Before model load | ~8 MB |
| After model load | ~6.3 MB (1.63 MB used) |
| After arena allocation | ~6.0 MB (250 KB used) |
| During inference | ~5.8 MB (peak) |
| After inference | ~6.0 MB |

---

## Memory Safety Margins

### Conservative Estimate

**Worst-case PSRAM usage:** 4.5 MB
**Available PSRAM:** 8 MB
**Margin:** 3.5 MB (43%)

**Conclusion:** Significant margin for unexpected allocations.

### Risk Assessment

| Risk | Probability | Impact | Mitigation |
|------|-------------|--------|------------|
| PSRAM insufficient | Low | High | Measure actual usage, optimize if needed |
| Memory fragmentation | Medium | Medium | Use ps_malloc for large allocations |
| Leak in TFLM | Low | Medium | Reboot periodically if needed |
| Camera buffer overflow | Low | Low | Validate image sizes |

---

## Recommendations

### Immediate

1. **Start with conservative estimates** (250 KB arena, 1.63 MB model buffer)
2. **Measure actual usage** on hardware using minimal test sketch
3. **Adjust allocations** based on measurements

### Optimization (if needed)

1. **Reduce tensor arena** if actual usage is less than 200 KB
2. **Reuse preprocessing buffers** to save 144 KB
3. **Reduce camera frame buffers** if acceptable for application

### Monitoring

1. **Log memory usage** during development
2. **Track peak usage** during inference
3. **Monitor free PSRAM** over time

---

## Conclusion

**Estimated Total PSRAM Usage:** ~3.5 MB
**Available PSRAM:** 8 MB
**Margin:** ~4.5 MB (56%)

**Status:** Memory requirements are comfortably within available PSRAM.

**Next Step:** Measure actual memory usage on hardware using `test_inference.ino`.

---

## Appendix: Memory Allocation Code

### Model Loading

```cpp
// Allocate model buffer in PSRAM
size_t model_size = 1713248;  // 1.63 MB
uint8_t* model_buffer = (uint8_t*)ps_malloc(model_size);
if (!model_buffer) {
  Serial.println("Failed to allocate model buffer");
  return false;
}
```

### Tensor Arena Allocation

```cpp
// Allocate tensor arena in PSRAM
#define TENSOR_ARENA_SIZE (250 * 1024)  // 250 KB
uint8_t* tensor_arena = (uint8_t*)ps_malloc(TENSOR_ARENA_SIZE);
if (!tensor_arena) {
  Serial.println("Failed to allocate tensor arena");
  return false;
}
```

### Preprocessing Buffer Allocation

```cpp
// Allocate preprocessing buffer (reusable)
#define INPUT_SIZE (224 * 224 * 3)
uint8_t* preprocessing_buffer = (uint8_t*)ps_malloc(INPUT_SIZE);
if (!preprocessing_buffer) {
  Serial.println("Failed to allocate preprocessing buffer");
  return false;
}
```

### Memory Monitoring

```cpp
void printMemoryInfo() {
  Serial.println("\n--- Memory Info ---");
  Serial.printf("Free heap: %d bytes (%.2f MB)\n",
                ESP.getFreeHeap(), ESP.getFreeHeap() / (1024.0 * 1024.0));
  Serial.printf("Free PSRAM: %d bytes (%.2f MB)\n",
                ESP.getFreePsram(), ESP.getFreePsram() / (1024.0 * 1024.0));
  Serial.printf("Total PSRAM: %d bytes (%.2f MB)\n",
                ESP.getPsramSize(), ESP.getPsramSize() / (1024.0 * 1024.0));
}
```
