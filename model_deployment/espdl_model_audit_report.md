# ESP-DL Model Audit Report

## Versions
- **ESP-PPQ version:** 1.3.14 (from pip install, __version__ not exposed)
- **ESP-DL target platforms:** Available (ESPDL_S3_INT8, ESPDL_S3_W8A16, ESPDL_S3_INT16, etc.)

## ONNX Model Audit

### Model Metadata
- **Source:** mobilenet_v3_small.onnx
- **ONNX opset:** 18
- **Producer:** pytorch
- **Producer version:** 2.15.0+cpu

### Operator Summary
- **Total operators:** 122
- **Unique operator types:** 9

| Operator Type | Count |
|---------------|-------|
| Conv | 52 |
| HardSwish | 19 |
| Relu | 14 |
| ReduceMean | 10 |
| HardSigmoid | 9 |
| Mul | 9 |
| Add | 6 |
| Gemm | 2 |
| Reshape | 1 |

### Input/Output
- **Input:** `input` [0, 3, 224, 224] (batch dimension is dynamic)
- **Output:** `output` [0, 5] (batch dimension is dynamic)

### Initializers
- **Total initializers:** 110
- **Data types:**
  - FLOAT: 108
  - INT64: 2

### Convolution Analysis
- **Total convolutions:** 52
- **Standard convolutions (group=1):** 38
- **Depthwise convolutions (group>1):** 14

**Depthwise convolutions:**
- node_Conv_508: group=16
- node_Conv_514: group=72
- node_Conv_520: group=88
- node_Conv_526: group=96
- node_Conv_532: group=240
- node_Conv_538: group=240
- node_Conv_544: group=120
- node_Conv_550: group=144
- node_Conv_556: group=288
- node_Conv_562: group=576
- node_Conv_568: group=576

**Standard convolutions:** 38 (including node_conv2d_2, node_conv2d_3, node_conv2d_13, node_conv2d_14, node_conv2d_18, node_conv2d_19, node_conv2d_23, node_conv2d_24, node_conv2d_28, node_conv2d_29, node_conv2d_33, node_conv2d_34, node_conv2d_38, node_conv2d_39, node_conv2d_43, node_conv2d_44, node_conv2d_48, node_conv2d_49)

### MobileNetV3-Small Specific Features
- **HardSwish activations:** 19 occurrences (quantization-sensitive)
- **HardSigmoid activations:** 9 occurrences (quantization-sensitive)
- **Depthwise convolutions:** 14 (per-tensor quantization on ESP32-S3, worse than per-channel)
- **SE modules:** Implicit in architecture (squeeze-and-excite blocks)

## Existing ESP-DL Files

### W8A8 Model
- **Path:** model_deployment/espdl_output/cotton_disease_espdl.espdl
- **Size:** 1,793,088 bytes (1.71 MB)
- **.info file:** Exists
- **.json file:** Exists (keys: configs, dispatchings, values)

### W8A16 Model
- **Path:** model_deployment/espdl_w8a16_output/cotton_disease_espdl_w8a16.espdl
- **Size:** 1,794,384 bytes (1.71 MB)
- **.info file:** Exists
- **.json file:** Exists (keys: configs, dispatchings, values)

### W8A16 .info File Inspection
- **Total lines:** 138,995
- **Input:** INT8, 1x224x224x3, exponents: [-6]
- **HardSwish LUTs:** 12 (INT8, 256 elements each)
- **HardSigmoid LUTs:** 3 (INT8, 256 elements each)
- **Weights:** INT8 (per-tensor quantization)

**Key observation:** ESP-DL uses LUTs (look-up tables) for HardSwish and HardSigmoid activations. This is the quantization mechanism for these operators.

## Quantization Error Analysis (from W8A16 conversion)

**High-error layers:**
- node_conv2d_3: 32.934% noise:signal power ratio (extremely high)
- node_Conv_506: 3.517%
- node_conv2d_14: 1.998%

**Most layers:** <1% error

**Hypothesis:** node_conv2d_3's extremely high error (32.934%) is likely the primary cause of accuracy loss in W8A16. This layer may have an unusual weight distribution or activation range that is incompatible with per-tensor quantization.

## Key Differences from Official MobileNetV2

1. **Activation functions:**
   - MobileNetV2: ReLU6 (replaced with ReLU for quantization)
   - MobileNetV3-Small: HardSwish and HardSigmoid (implemented via LUTs in ESP-DL)

2. **Depthwise convolutions:**
   - MobileNetV2: ~13 depthwise layers
   - MobileNetV3-Small: 14 depthwise layers (similar count)

3. **Quantization sensitivity:**
   - MobileNetV2: Well-studied, quantization-friendly
   - MobileNetV3-Small: HardSwish/HardSigmoid LUTs may introduce quantization error

## Previous Quantization Settings

### W8A8 (Default Settings)
- **Calibration algorithm:** Default (likely MinMax)
- **Weight equalization:** Not enabled
- **TQT optimization:** Not enabled
- **Result:** 24.64% accuracy (class collapse)

### W8A16 (Default Settings)
- **Calibration algorithm:** Default (likely MinMax)
- **Weight equalization:** Not applicable (mixed precision)
- **TQT optimization:** Not enabled
- **Result:** 42.51% accuracy (unacceptable)

## Recommendations for Phase 3

### Candidate A: Optimized W8A8
Apply official MobileNetV2 settings:
1. **KL calibration algorithm** (instead of MinMax)
2. **Weight equalization** (4 iterations, threshold 0.1, opt_level 2)
3. **TQT optimization** (lr=5e-5, steps=800, block_size=4)
4. **Do NOT replace HardSwish** (LUTs are the correct approach)
5. **Export test values** for hardware verification

### Candidate B: W8A16 with KL Calibration
- Use KL calibration algorithm (if supported for W8A16)
- Same calibration dataset
- No weight equalization (not applicable)
- No TQT (not needed for 16-bit activations)

### Candidate C: W16A16 Reference
- Target platform: ESPDL_S3_INT16
- Establish upper bound on quantized accuracy
- Measure memory/latency costs

## Critical Unknowns

1. **Why does node_conv2d_3 have 32.934% error?**
   - Unusual weight distribution?
   - Activation range issue?
   - Calibration data bias?

2. **Do HardSwish/HardSigmoid LUTs introduce error?**
   - LUTs are INT8 with 256 elements
   - May not capture fine-grained activation details

3. **Will KL calibration + weight equalization + TQT help?**
   - Official MobileNetV2 uses these successfully
   - May balance weight ranges and optimize scales
   - Worth testing despite architecture differences
