# Task #76 Step 1 - Production Model Verification

## Model Artifact
- **Path:** `model_deployment/espdl_w8a8_optimized_output/cotton_disease_espdl_w8a8_optimized.espdl`
- **Size:** 1,788,944 bytes
- **SHA-256:** `a9e8ea141e300f4aa79cdebe36f9d275b6ba030740cb5d2790d1e24d777c9840`
- **Status:** VERIFIED - matches expected production artifact

## Target Tensors for Option A Changes

### relu_1 (SE branch in features.1.block.1)
- **Operator:** Conv[activation='Relu'](%mean, %features.1.block.1.fc1.weight, %features.1.block.1.fc1.bias)
- **Output shape:** [1x1x1x8]
- **Current exponent:** -27
- **Proposed exponent:** -17
- **Input tensor:** %mean (ReduceMean output)
- **Weight tensor:** %features.1.block.1.fc1.weight
  - Shape: [1, 1, 16, 8]
  - Current exponent: -12
  - Bias tensor: %features.1.block.1.fc1.bias
  - Shape: [8]
  - Current exponent: -17

### relu_6 (SE branch in features.4.block.2)
- **Operator:** Conv[activation='Relu'](%mean_1, %features.4.block.2.fc1.weight, %features.4.block.2.fc1.bias)
- **Output shape:** [1x1x1x24]
- **Current exponent:** -27
- **Proposed exponent:** -10
- **Input tensor:** %mean_1 (ReduceMean output)
- **Weight tensor:** %features.4.block.2.fc1.weight
  - Shape: [1, 1, 96, 24]
  - Current exponent: -6
  - Bias tensor: %features.4.block.2.fc1.bias
  - Shape: [24]
  - Current exponent: -10

## Graph Connections

### relu_1 graph path:
1. %relu (Conv features.1.block.0.0) → %mean (ReduceMean) → %relu_1 (Conv features.1.block.1.fc1)
2. %relu_1 → %conv2d_3 (Conv features.1.block.1.fc2)
3. %conv2d_3 → %hardsigmoid → %mul_119 (Mul with %relu)
4. %mul_119 → %getitem_6 (Conv features.1.block.2.0)

### relu_6 graph path:
1. %hardswish_2 (HardSwish) → %mean_1 (ReduceMean) → %relu_6 (Conv features.4.block.2.fc1)
2. %relu_6 → %conv2d_14 (Conv features.4.block.2.fc2)
3. %conv2d_14 → %hardsigmoid_1 → %mul_381 (Mul with %hardswish_2)
4. %mul_381 → %getitem_33 (Conv features.4.block.3.0)

## Quantization Configuration
- **Bit width:** 8 (INT8)
- **Quantization type:** S8 (signed 8-bit)
- **Policy:** PER_TENSOR, LINEAR, SYMMETRICAL, POWER_OF_2
- **Quant range:** [-128, 127]

## Producer/Export Configuration
- **Tool:** ESP-PPQ (esp_ppq)
- **Version:** 1.3.14 (from Task #67 report)
- **Target platform:** ESPDL_S3_INT8
- **Quantization recipe:** KL calibration + weight equalization (4/0.1/2) + TQT (lr 5e-5, 800 steps, block 4)
- **Calibration dataset:** First 20 files per class from datasets/processed/test (per Task #67 report)

## Production Model Status
- **Original artifact preserved:** YES (no modifications made)
- **Task #67 reconstruction verified:** 142/142 initializer tensors byte-identical, 113/113 exponents identical
- **Ready for experimental copy generation:** YES
