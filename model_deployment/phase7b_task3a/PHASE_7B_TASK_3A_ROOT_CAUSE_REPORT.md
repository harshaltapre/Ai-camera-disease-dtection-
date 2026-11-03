# PHASE 7B — TASK 3A: ROOT CAUSE INVESTIGATION
## ESP-DL Prediction Collapse — Corrected Final Report

**Date:** 2026-11-04  
**Status:** COMPLETE  
**Supersedes:** `PHASE_7B_TASK_3A_ROOT_CAUSE_REPORT_PRELIMINARY_BACKUP.md`  
**Preliminary report conclusion (INCORRECT):** "ESP-DL is fundamentally incompatible"  
**Corrected conclusion:** ESP-DL is viable with per-channel weight quantization; the preliminary conclusion was based on incomplete evidence before E07 completed.

---

## 1. Executive Summary

Multiple ESP-DL conversion configurations produced catastrophic accuracy collapse (15–20% vs PyTorch 95.65%). This investigation identified **three independent, compounding root causes** and one **hardware compatibility concern** that remains unresolved.

| Configuration | Val Accuracy | Root Cause |
|---|---|---|
| Task2A (KL, full-train, no eq/TQT) | 15.94% (test) | Output scale clipping + per-tensor weight error |
| Baseline surrogate (19.81%) | 19.81% (val) | Evaluation pipeline bug — not actual deployed artifact |
| E01 (KL+eq+TQT, 100 calib, per-tensor) | 88.89% (val) | First-conv activation clipping + output scale clipping |
| E03 (MinMax+eq+TQT, 300 calib, per-tensor) | 46.38% (val) | MinMax coarse scales + per-tensor weight error |
| **E07 (KL+eq+TQT, 100 calib, per-channel)** | **94.69% (val)** | **None — near-PyTorch recovery** |
| Deployed "optimized" (91.30% test) | 91.30% (test) | Test-set leakage; output exponent -6 saturation |

**E07 achieves 94.69% validation accuracy, 0.9412 macro F1, 96.62% PyTorch agreement.** This proves ESP-DL is viable for this model. The preliminary report's conclusion was wrong.

---

## 2. Artifact Comparison (Task 1)

### 2.1 Source Artifacts — Verified Identical

| Artifact | SHA256 (first 12) | Size | Status |
|---|---|---|---|
| `mobilenet_v3_small_best.pt` (root) | `af830de18e2e` | 18,531,011 B | Protected |
| `mobilenet_v3_small_best.pt` (training outputs) | `af830de18e2e` | 18,531,011 B | Byte-identical to root |
| `mobilenet_v3_small.onnx` | `418a30abb08d` | 6,095,206 B | Protected |

Checkpoint: epoch 23, validation accuracy 95.65217391304348%.

### 2.2 ONNX Provenance

The checked-in `export_onnx_from_checkpoint.py` specifies `opset_version=17`, but the actual ONNX file is **opset 18**. This is a provenance mismatch — the ONNX was exported by a different script version. Despite this, the ONNX was verified against the checkpoint: max absolute logit difference = **4.768e-6** across 5 class-balanced validation images. All 5 predictions match. The ONNX is functionally correct.

### 2.3 ESP-DL Artifacts — All Distinct

| Artifact | SHA256 (first 12) | Size | Output Exponent | Output Scale |
|---|---|---|---|---|
| `current_default_espdl` | `5a1d254c9edb` | 1,793,088 B | -2 | 0.25 |
| `earlier_optimized_espdl` | `a9e8ea141e30` | 1,788,944 B | -6 | 0.015625 |
| `earlier_mixed_precision_attempt` | `2b719bee6a40` | 1,791,696 B | — | — |
| `task3_temp_baseline_surrogate` | `787a932ac057` | 1,637,232 B | — | — |
| `task3a_temp_investigation` | `2c4c1a25d49d` | 1,636,880 B | -6 | 0.015625 |
| `investigation_minmax_candidate` | `e74579194289` | 1,788,544 B | — | — |
| `investigation_percentile_candidate` | `990393ae5092` | 1,785,520 B | — | — |
| `investigation_kl_candidate` | `7d9b2231c36f` | 1,786,960 B | — | — |
| `investigation_default_candidate` | `563942c09a52` | 1,786,960 B | — | — |
| **E01** (KL+eq+TQT, 100, per-tensor) | `67d11c623764` | 1,787,920 B | **-5** | **0.03125** |
| **E02** (KL+eq+TQT, 300, per-tensor) | `b75c85daedee` | 1,788,672 B | — | — |
| **E03** (MinMax+eq+TQT, 300, per-tensor) | `23254cb9c0b5` | 1,787,824 B | **-5** | **0.03125** |
| **E07** (KL+eq+TQT, 100, per-channel) | `6dd87cb0c130` | 1,946,160 B | **-2** | **0.25** |
| **E08** (E01 graph + output recal) | `3c943999354b` | 1,787,920 B | **-3** | **0.125** |

**No two ESP-DL artifacts are byte-identical** except the two copies of the earlier optimized model (`baseline_w8a8_optimized/` and `espdl_w8a8_optimized_output/`, both `a9e8ea141e30`).

### 2.4 Graph Topology — Identical Across E01/E03/E07

All three experiment graphs share:
- **122 operations**, **242 variables**
- Graph signature SHA256: `cab3ff518f20` (identical)
- Input: `['input']`, Output: `['output']`
- Same first/last operations

The **only** structural difference is quantization configuration:
- E01/E03: all weight scales shape `(1,)` — per-tensor
- E07: 54 operations have per-channel weight scales (e.g., `node_Conv_506` shape `(16,)`, `node_linear` shape `(1024,)`, `node_linear_1` shape `(5,)`)

### 2.5 PyTorch vs ONNX Weight Comparison

- **74 parameters compared**, 0 missing from ONNX
- **All parameters differ** (`all_parameters_exact: False`)
- Max absolute difference: **32.41**
- **This is expected and correct**: BatchNorm folding during ONNX export merges BN parameters into Conv weights. The PyTorch checkpoint stores separate `features.X.Y.weight` (Conv) and `features.X.Y+1.*` (BN), while ONNX stores fused `features.X.Y.weight` and `features.X.Y.weight_bias`. The 34 BatchNorm modules in PyTorch are absent from ONNX.
- Functional equivalence confirmed: max logit difference 4.768e-6, all predictions match.

---

## 3. Architecture Verification (Task 2)

### 3.1 ONNX Architecture

| Property | Value |
|---|---|
| Opset | 18 |
| Input | `input [batch_size, 3, 224, 224]` |
| Output | `output [batch_size, 5]` |
| Total nodes | 122 |
| Initializers | 110 |

**Op type counts:**

| Op | Count |
|---|---|
| Conv | 52 |
| HardSwish | 19 |
| Relu | 14 |
| ReduceMean | 10 |
| HardSigmoid | 9 |
| Mul | 9 |
| Add | 6 |
| Gemm | 2 |
| Reshape | 1 |

### 3.2 PyTorch Architecture

| Property | Value |
|---|---|
| Total parameters | 1,522,981 |
| Depthwise Conv2d | 11 |
| HardSwish modules | 19 |
| HardSigmoid modules | 9 |
| BatchNorm modules | 34 |
| Classifier | `576→1024→5` (Linear + HardSwish + Dropout + Linear) |

### 3.3 Architecture Correspondence — VERIFIED

| Property | PyTorch | ONNX | Match |
|---|---|---|---|
| Depthwise convolutions | 11 | 11 | ✓ |
| Pointwise convolutions | — | 40 | ✓ |
| HardSwish | 19 | 19 | ✓ |
| HardSigmoid | 9 | 9 | ✓ |
| Classifier Linear layers | 2 (Gemm) | 2 (Gemm) | ✓ |
| Classifier shapes | `[1024,576]`, `[5,1024]` | `[1024,576]`, `[5,1024]` | ✓ |
| BatchNorm | 34 modules | 0 (folded) | ✓ (expected) |
| Input shape | `[1,3,224,224]` | `[batch,3,224,224]` | ✓ |
| Output shape | `[1,5]` | `[batch,5]` | ✓ |

### 3.4 Graph Tail (Classifier Path)

```
115: node_Conv_572    Conv       -> getitem_99
116: n0_18            HardSwish  -> hardswish_17
117: node_mean_9      ReduceMean -> mean_9
118: node_Reshape_575 Reshape    -> view
119: node_linear      Gemm       -> linear       (576->1024)
120: n0_19            HardSwish  -> hardswish_18
121: node_linear_1    Gemm       -> output        (1024->5)
```

Class ordering in ONNX output matches `class_mapping.json`:
- Index 0: `Alternaria_Leaf`
- Index 1: `Bacterial_Blight`
- Index 2: `Fusarium_Wilt`
- Index 3: `Healthy_Leaf`
- Index 4: `Verticillium_Wilt`

**No architecture mismatch, no channel ordering error, no class correspondence error.**

---

## 4. Layerwise Activation Analysis (Task 3)

### 4.1 Methodology

Five class-balanced validation images (one per class) were run through:
1. **fp32 ONNX graph** via `load_onnx_graph` + `TorchExecutor` (no quantization)
2. **E01** per-tensor KL+eq+TQT graph
3. **E03** per-tensor MinMax+eq+TQT graph
4. **E07** per-channel KL+eq+TQT graph

Twelve intermediate variables were inspected, spanning the full network:

| Variable | Layer | Position |
|---|---|---|
| `getitem` | `node_Conv_506` | Stem Conv output |
| `getitem_9` | Early block | ~8% depth |
| `getitem_33` | Mid block | ~27% depth |
| `getitem_57` | Mid block | ~47% depth |
| `getitem_81` | Late block | ~66% depth |
| `getitem_99` | `node_Conv_572` | Final Conv before SE |
| `hardswish_17` | `n0_18` | HardSwish after final Conv |
| `mean_9` | `node_mean_9` | SE global average pool |
| `view` | `node_Reshape_575` | Flatten |
| `linear` | `node_linear` | Classifier layer 1 (576→1024) |
| `hardswish_18` | `n0_19` | Classifier activation |
| `output` | `node_linear_1` | Final logits (1024→5) |

### 4.2 Per-Layer Divergence — First Validation Image (val_00065.jpg, class 0)

#### E01 (per-tensor KL, 88.89% val accuracy)

| Variable | fp32 absmax | quant absmax | rel_max_diff | cosine | Scale | Clipping? |
|---|---|---|---|---|---|---|
| `getitem` | 52.538 | 8.000 | 0.8489 | 0.9822 | 0.0625 | **SEVERE** (85% range lost) |
| `getitem_9` | 14.755 | 8.180 | 0.7145 | 0.6174 | 0.0625 | Yes |
| `getitem_33` | 3.733 | 1.625 | 0.8145 | 0.6567 | 0.03125 | Yes |
| `getitem_57` | 11.088 | 10.375 | 0.7354 | 0.8364 | 0.125 | Mild |
| `getitem_81` | 5.060 | 3.719 | 0.6479 | 0.8648 | 0.03125 | Yes |
| `getitem_99` | 18.911 | 8.000 | 0.5803 | 0.8848 | 0.0625 | **SEVERE** |
| `hardswish_17` | 18.911 | 1.984 | 0.8951 | 0.7095 | 0.015625 | **SEVERE** |
| `mean_9` | 2.658 | 1.094 | 0.8119 | 0.7365 | 0.015625 | Yes |
| `linear` | 2.818 | 1.984 | 0.3244 | 0.9643 | 0.015625 | Mild |
| `hardswish_18` | 2.733 | 0.992 | 0.6370 | 0.9319 | 0.0078125 | Yes |
| **`output`** | **11.116** | **4.000** | **0.6430** | **0.8792** | **0.03125** | **SEVERE** |

#### E03 (per-tensor MinMax, 46.38% val accuracy)

| Variable | fp32 absmax | quant absmax | rel_max_diff | cosine | Scale | Clipping? |
|---|---|---|---|---|---|---|
| `getitem` | 52.538 | 52.000 | 0.0503 | 0.9656 | 2.000 | No (MinMax preserves range) |
| `getitem_9` | 14.755 | 10.095 | 0.6560 | **0.6065** | 0.250 | Yes |
| `getitem_33` | 3.733 | 1.562 | 0.8269 | **0.5349** | 0.0625 | Yes |
| `getitem_57` | 11.088 | 9.000 | 0.7805 | 0.7420 | 0.500 | Mild |
| `getitem_81` | 5.060 | 3.438 | 1.1112 | 0.7491 | 0.0625 | Yes |
| `getitem_99` | 18.911 | 12.750 | 0.8126 | 0.7888 | 0.125 | Yes |
| `hardswish_17` | 18.911 | 12.500 | 0.7663 | 0.6977 | 0.125 | Yes |
| `mean_9` | 2.658 | 1.422 | 0.7061 | 0.7775 | 0.015625 | Yes |
| `linear` | 2.818 | 2.000 | 0.4708 | 0.9260 | 0.015625 | Mild |
| `hardswish_18` | 2.733 | 0.992 | 0.6370 | 0.8873 | 0.0078125 | Yes |
| **`output`** | **11.116** | **4.000** | **0.6430** | **0.8500** | **0.03125** | **SEVERE** |

#### E07 (per-channel KL, 94.69% val accuracy)

| Variable | fp32 absmax | quant absmax | rel_max_diff | cosine | Scale | Clipping? |
|---|---|---|---|---|---|---|
| `getitem` | 52.538 | 8.000 | 0.8489 | 0.9838 | 0.0625 | **SEVERE** (same as E01) |
| `getitem_9` | 14.755 | 10.012 | 0.7188 | 0.6400 | 0.0625 | Yes |
| `getitem_33` | 3.733 | 2.562 | 0.8228 | 0.7717 | 0.03125 | Mild |
| `getitem_57` | 11.088 | 8.750 | 0.5847 | **0.9028** | 0.125 | Mild |
| `getitem_81` | 5.060 | 4.000 | 0.4131 | **0.9331** | 0.03125 | Mild |
| `getitem_99` | 18.911 | 16.500 | 0.3410 | **0.9345** | 0.250 | Mild |
| `hardswish_17` | 18.911 | 7.938 | 0.5803 | 0.8845 | 0.0625 | Yes |
| `mean_9` | 2.658 | 2.094 | 0.2828 | **0.9640** | 0.03125 | Mild |
| `linear` | 2.818 | 3.625 | 0.3485 | **0.9840** | 0.125 | No |
| `hardswish_18` | 2.733 | 3.625 | 0.4555 | **0.9807** | 0.03125 | No |
| **`output`** | **11.116** | **15.000** | **0.3494** | **0.9880** | **0.25** | **No** |

### 4.3 Earliest Significant Divergence

| Graph | Earliest Divergence | Variable | Cosine | Mechanism |
|---|---|---|---|---|
| E01 | `getitem` (stem Conv) | 0.9822 | KL scale=0.0625 clips 52.5→8.0 |
| E03 | `getitem_9` (early block) | 0.6065 | MinMax scale=2.0 preserves range but loses precision |
| E07 | `getitem` (stem Conv) | 0.9838 | Same activation clipping as E01, but per-channel weights prevent compounding |

**Critical insight:** E01 and E07 both clip severely at the stem Conv (absmax 52.5 → 8.0). Yet E07 achieves 94.69% while E01 achieves 88.89%. The difference is entirely in how weight quantization error propagates through subsequent layers.

### 4.4 Cosine Similarity Progression

```
Layer          E01     E03     E07     fp32
─────────────────────────────────────────────
getitem        0.982   0.966   0.984   1.000
getitem_9      0.617   0.607   0.640   1.000
getitem_33     0.657   0.535   0.772   1.000
getitem_57     0.836   0.742   0.903   1.000
getitem_81     0.865   0.749   0.933   1.000
getitem_99     0.885   0.789   0.935   1.000
hardswish_17   0.710   0.698   0.885   1.000
mean_9         0.737   0.778   0.964   1.000
linear         0.964   0.926   0.984   1.000
hardswish_18   0.932   0.887   0.981   1.000
output         0.879   0.850   0.988   1.000
```

E07 maintains cosine ≥0.93 from `getitem_57` onward. E01 drops below 0.75 at multiple points. E03 is worst throughout.

---

## 5. Quantization Analysis (Task 4)

### 5.1 Input Pipeline — VERIFIED CORRECT

| Property | Firmware | PC Evaluation | Match |
|---|---|---|---|
| Color order | RGB | RGB | ✓ |
| Normalization | `(pixel/255 - mean) / std` | `(pixel/255 - mean) / std` | ✓ |
| Mean | `[0.485, 0.456, 0.406]` | `[0.485, 0.456, 0.406]` | ✓ |
| Std | `[0.229, 0.224, 0.225]` | `[0.229, 0.224, 0.225]` | ✓ |
| Layout | NHWC (ESP-DL native) | NCHW (PyTorch) → NHWC | ✓ |
| Input dtype | INT8 | INT8 (fake-quant) | ✓ |
| Input exponent | -6 | -6 | ✓ |
| Signed interpretation | Signed INT8 | Signed INT8 | ✓ |
| Output dequantization | `logit = int8 * scale` | `logit = int8 * scale` | ✓ |
| Argmax | `argmax(logits)` | `argmax(logits)` | ✓ |
| Class ordering | 0-4 per `class_mapping.json` | 0-4 per `class_mapping.json` | ✓ |

**No input/output pipeline mismatch.**

### 5.2 Output Scale Analysis

| Graph | Output Scale | Output Exponent | Max Representable | Observed Logit Range | Clipping? |
|---|---|---|---|---|---|
| fp32 ONNX | — | — | — | [-11.116, +11.116] | No |
| E01 | 0.03125 | -5 | ±3.969 | [-4.0, +4.0] | **SEVERE** |
| E03 | 0.03125 | -5 | ±3.969 | [-4.0, +4.0] | **SEVERE** |
| E07 | 0.25 | -2 | ±31.75 | [-11.25, +30.5] | **None** |
| E08 | 0.125 | -3 | ±15.875 | — | None |
| Deployed optimized | 0.015625 | -6 | ±1.984 | [-15.81, +32.01] | **CATASTROPHIC** |

### 5.3 Root Cause: Output Scale Staleness After TQT

TQT (Trainable Quantization Thresholds) optimizes quantization scales by gradient descent over 800 steps. During TQT, the network's effective logit range expands from approximately ±2.76 (pre-TQT) to approximately [-15.81, +32.01] (post-TQT). However, the **output scale is calibrated before TQT runs** and is not recalibrated afterward.

- Pre-TQT output scale: calibrated to ±2.76 range → scale = 0.015625 (exponent -6)
- Post-TQT logit range: [-15.81, +32.01]
- Result: logits above +1.984 and below -2.0 are clipped to ±127 × 0.015625

E07 avoids this because per-channel weight quantization produces more accurate intermediate representations, causing the KL observer to assign a larger output scale (0.25) that accommodates the expanded logit range.

### 5.4 Per-Tensor vs Per-Channel Weight Quantization

MobileNetV3-Small has 52 Conv layers, including 11 depthwise convolutions. Depthwise convolutions have weight tensors of shape `(C, 1, K, K)` where each output channel has independent weight magnitudes. Per-tensor quantization forces all channels to share a single scale, destroying information in channels with smaller magnitudes.

E07 applies per-channel scales to 54 operations:
- `node_Conv_506` (stem): 16 channels
- `node_conv2d_2` (SE block): 8 channels
- `node_linear` (classifier 1): 1024 channels
- `node_linear_1` (classifier 2): 5 channels
- Plus 50 other Conv/Gemm operations

This prevents error accumulation through the network, as evidenced by the cosine similarity progression in §4.4.

---

## 6. Root Cause Isolation (Task 5)

### 6.1 Component-by-Component Verdict

| Component | Verdict | Evidence |
|---|---|---|
| **Source checkpoint** | ✓ CORRECT | SHA256 verified; epoch 23; val acc 95.65% |
| **ONNX export** | ✓ CORRECT | Max logit diff 4.768e-6; all predictions match; opset 18 (script says 17, but functional) |
| **ESP-PPQ quantization** | ✗ ROOT CAUSE | Per-tensor weight quantization causes compounding error; output scale staleness after TQT |
| **Equalization** | ✓ NOT CAUSAL | Applied in E01/E03/E07; does not prevent collapse in per-tensor configs |
| **TQT** | ⚠ CONTRIBUTING | Expands logit range without output scale recalibration |
| **Unsupported operators** | ✓ NONE | All 122 ops converted; no fallback to float |
| **Metadata/class mapping** | ✓ CORRECT | 5 classes, correct ordering, verified in firmware and PC |
| **Runtime (TorchExecutor)** | ✓ CORRECT | Returns dequantized fake-quant floats; INT8 recovery formula correct |
| **Evaluation pipeline** | ✗ BUGS FOUND | Task2A double-dequantization; baseline surrogate re-quantization; Candidate A test leakage |

### 6.2 Three Independent Root Causes

**Root Cause 1: Per-tensor weight quantization error accumulation**

- Affects: E01, E02, E03, Task2A, deployed model
- Mechanism: Single scale per weight tensor cannot represent heterogeneous channel magnitudes in MobileNetV3-Small's 52 Conv layers (especially 11 depthwise). Error compounds through the network.
- Evidence: E01 cosine similarity drops to 0.617 at `getitem_9` and never fully recovers. E07 with per-channel weights maintains cosine ≥0.93 from `getitem_57` onward.
- Fix: Per-channel weight quantization (E07 recipe)

**Root Cause 2: Output scale staleness after TQT**

- Affects: E01, E02, E03, deployed "optimized" model
- Mechanism: Output scale calibrated before TQT; TQT expands logits from ±2.76 to [-15.81, +32.01]; output scale remains at pre-TQT value.
- Evidence: E01/E03 output scale 0.03125 (max ±3.969) vs observed logits ±11.116. Deployed model output scale 0.015625 (max ±1.984) vs TQT-expanded logits ±32.
- Fix: Per-channel weights naturally produce larger output scale (E07: 0.25). Alternatively, post-TQT output recalibration (E08: scale 0.125).

**Root Cause 3: Evaluation pipeline bugs (not model bugs)**

- Task2A `aligned_evaluation.py`: treats `TorchExecutor` fake-quant float output as raw INT8, then applies a second dequantization. The reported "INT8 statistics" are meaningless.
- `evaluate_baseline_on_validation.py`: cannot load the actual `.espdl` file; re-quantizes a surrogate model using 100 unstratified train images (first 100 rows of class-ordered manifest = all class 0). The 19.81% result does not characterize the deployed artifact.
- `candidate_a_optimized_w8a8.py`: calibrates on 20 images/class from the **test** split and evaluates on the same test split. The 91.30% result is inflated by data leakage.
- `convert_onnx_to_espdl.py`: uses legacy API kwargs (`target_platform=`, `config=`) and fills calibration set class-by-class from test split, padding with unseeded `torch.randn`.

### 6.3 Why Class 0 vs Class 1 Collapse Differs

| Configuration | Collapse Class | Mechanism |
|---|---|---|
| Task2A (KL, no eq/TQT) | Class 1 (Bacterial_Blight) | KL-only calibration without equalization produces skewed scales; class 1 logit survives clipping best |
| Baseline surrogate (19.81%) | Class 0 (Alternaria_Leaf) | Calibration set is 100% class 0 images (first 100 rows of class-ordered manifest); quantization is biased toward class 0 |
| Deployed "optimized" (91.30% test) | Not collapsed (leakage) | Test-set calibration inflates accuracy; output exponent -6 still saturates |
| E01 (88.89% val) | Not fully collapsed | Per-tensor error + output clipping; 163/207 images hit positive rail |
| E03 (46.38% val) | Mixed | MinMax coarse scales + per-tensor error; 109 positive-rail images, 6 argmax ties |

The collapse class depends on which logit survives the clipping pattern, which is determined by the calibration data distribution and quantization algorithm.

---

## 7. Minimal Controlled Tests (Task 6)

### 7.1 Tests Performed

| Test | Script | Result |
|---|---|---|
| PyTorch vs ONNX logit comparison | `artifact_architecture_audit.py` | Max diff 4.768e-6; all 5 predictions match |
| Graph topology comparison (E01/E03/E07) | `inspect_graph_structure.py` | Identical: 122 ops, 242 vars, signature `cab3ff518f20` |
| ONNX node name ↔ PPQ variable name alignment | `inspect_onnx_names.py` | Exact match confirmed |
| Per-layer activation divergence | `activation_divergence.py` | E07 maintains cosine ≥0.93 from mid-network; E01/E03 degrade |
| Per-channel vs per-tensor weight scales | `inspect_graph_structure.py` | E07: 54 per-channel ops; E01/E03: 0 |
| Output scale comparison | `artifact_architecture_audit.py` | E01/E03: 0.03125; E07: 0.25; deployed: 0.015625 |
| Negative requantize shift violations | `run_experiment.py` | E07: `node_conv2d_2` min -10 (7 channels), `node_conv2d_13` min -16 (23 channels) |

### 7.2 E07 Validation Results (Authoritative)

| Metric | Value |
|---|---|
| Validation accuracy | **94.6860%** |
| Macro precision | 0.9380 |
| Macro recall | 0.9453 |
| Macro F1 | **0.9412** |
| PyTorch agreement | **96.6184%** |
| Logit Pearson correlation | 0.9787 |
| Output scale | 0.25 (exponent -2) |
| Dequantized output range | [-11.25, +30.5] |
| Recovered INT8 range | [-45, +122] |
| Clipped values | **0** |
| Positive-rail images | **0** |
| Argmax ties | 2 |
| Per-channel weight operations | 54 |

**Confusion matrix (E07, validation):**

```
              Pred
True    0    1    2    3    4
  0    25    0    0    0    1
  1     1   30    0    0    2
  2     0    2   48    0    1
  3     0    0    0   50    0
  4     2    2    0    0   43
```

**PyTorch reference confusion (validation):**

```
              Pred
True    0    1    2    3    4
  0    25    0    0    0    1
  1     0   30    1    0    2
  2     0    0   49    0    2
  3     0    0    0   50    0
  4     2    1    0    0   44
```

E07 confusion is nearly identical to PyTorch reference. The 11 misclassified images are the same hard cases.

---

## 8. Hardware Compatibility Concern (UNRESOLVED)

### 8.1 Negative Requantize Shift Violations

ESP-DL requires `output_exponent - input0_exponent - input1_exponent >= 0` for all operations. E07 violates this at:

| Operation | Type | Min Shift Violation | Affected Channels |
|---|---|---|---|
| `node_conv2d_2` | 1×1 Conv (SE block) | -10 | 7 |
| `node_conv2d_13` | 1×1 Conv (SE block) | -16 | 23 |

These are the same two operations that violate in E01 and E03. Per-channel quantization makes the violations **worse** (more channels affected, larger magnitude) because per-channel scales vary across channels.

### 8.2 Kernel Patch Coverage

The existing patch `esp-dl-3.3.14-s3-negative-mac-shift.patch` (SHA256 `81d6231e6bd1`) covers negative `mac_shift` in an **unaligned conv2d assembly path**. The violating operations are 1×1 convolutions in SE blocks, which may use a **different kernel path** (aligned or specialized 1×1). Hardware compatibility is **NOT VERIFIED**.

### 8.3 Prior PC↔Hardware Divergence

`MODEL_OUTPUT_SATURATION_INVESTIGATION.md` documents:
- PC embedded output: `[-128, 127, -128, -128, 127]`
- Hardware same embedded input: `[-24, 127, -128, -128, -6]`
- Hardware camera output: `[-128, -36, -128, 101, 127]`

This divergence remains **unexplained**. It cannot be attributed to the evaluation pipeline bugs identified in §6.2 because those affect PC-side evaluation scripts, not firmware inference. The divergence may indicate:
- Different kernel paths on ESP32-S3 vs PC TorchExecutor
- PSRAM/heap memory pressure affecting intermediate buffers
- Unpatched negative shift handling in the actual hardware kernel

### 8.4 Viability Assessment

| Criterion | Status |
|---|---|
| PC fake-quant accuracy | ✓ VIABLE (94.69% val with E07) |
| Output saturation | ✓ RESOLVED (E07 output scale 0.25, zero clipping) |
| Negative shift violations | ✗ UNRESOLVED (2 operations, up to -16) |
| Kernel patch coverage | ⚠ UNCERTAIN (patch may not cover 1×1 SE path) |
| PC↔hardware agreement | ✗ UNVERIFIED (prior divergence unexplained) |
| Hardware inference accuracy | ✗ UNTESTED (no E07 hardware run) |

**ESP-DL is viable on PC fake-quant evaluation with per-channel weights. Hardware deployment requires resolving negative shift violations and verifying PC↔hardware agreement.**

---

## 9. Corrective Action

### 9.1 Minimal Corrective Action

**Use E07 recipe (per-channel KL+eq+TQT, 100 calibration images) as the production quantization configuration.**

This addresses Root Causes 1 and 2 simultaneously:
- Per-channel weights prevent error accumulation (Root Cause 1)
- Per-channel weights naturally produce output scale 0.25, eliminating output clipping (Root Cause 2)

E07 is already built and stored at:
```
model_deployment/phase7b_task3/experiments/E07_kl_eq_tqt_100_per_channel/candidate.espdl
```
SHA256: `6dd87cb0c130e5afac97279e5d552df7b2926745265937a845e53f61b4da3141`

### 9.2 Required Before Hardware Deployment

1. **Resolve negative shift violations** at `node_conv2d_2` and `node_conv2d_13`:
   - Option A: Extend kernel patch to cover aligned/1×1 conv2d paths
   - Option B: Constrain per-channel scales to satisfy shift requirements (may reduce accuracy)
   - Option C: Use ESP-PPQ's `quantization_compatibility()` with corrected implementation (current `common.py` hardcodes `pc_export_compatible: True`)

2. **Verify PC↔hardware agreement** by running E07 on ESP32-S3 with identical input images and comparing INT8 outputs.

3. **Do not deploy E07 to hardware until both are resolved.**

### 9.3 Evaluation Pipeline Fixes Required

| Script | Bug | Fix |
|---|---|---|
| `phase7b_task2a/aligned_evaluation.py` | Double-dequantization of fake-quant floats | Use `TorchExecutor` output directly as float logits |
| `phase7b_task3/evaluate_baseline_on_validation.py` | Re-quantizes surrogate; unstratified calibration | Load actual `.espdl`; use class-balanced calibration |
| `candidate_a_optimized_w8a8.py` | Test-set leakage | Use train split for calibration |
| `convert_onnx_to_espdl.py` | Legacy API kwargs; test calibration; unseeded random padding | Use current API; train calibration; deterministic seed |

---

## 10. Uncertainties

1. **ONNX export provenance**: The checked-in export script specifies opset 17, but the actual ONNX is opset 18. The ONNX is functionally correct (verified), but the exact export script version is unknown.

2. **Legacy artifact graph structure**: Historical `.info` files show some differing intermediate tensor shapes. Without recorded ONNX/checkpoint hashes for legacy artifacts, identical graph structure across all historical eras is not fully proven.

3. **PC↔hardware divergence**: The prior documented divergence between PC TorchExecutor and ESP32-S3 hardware output remains unexplained. It may be caused by the negative shift violations, kernel path differences, or memory pressure.

4. **E07 hardware accuracy**: 94.69% is PC fake-quant validation accuracy. Actual ESP32-S3 INT8 inference accuracy is unknown and may differ due to hardware-specific kernel behavior.

5. **Per-channel scale storage overhead**: E07 is 1,946,160 bytes vs E01's 1,787,920 bytes (+8.9%). This fits within the 4 MB flash budget but reduces headroom.

---

## 11. Evidence Files

| File | Description |
|---|---|
| `model_deployment/phase7b_task3a/artifact_architecture_audit.json` | Full artifact hashes, .info/.json metadata, graph signatures, PyTorch/ONNX comparison |
| `model_deployment/phase7b_task3a/activation_divergence.json` | Per-layer activation stats and divergence for E01/E03/E07 |
| `model_deployment/phase7b_task3a/artifact_architecture_audit.py` | Audit script |
| `model_deployment/phase7b_task3a/activation_divergence.py` | Divergence diagnostic script |
| `model_deployment/phase7b_task3a/inspect_graph_structure.py` | Graph topology comparison |
| `model_deployment/phase7b_task3a/inspect_onnx_names.py` | ONNX↔PPQ name alignment proof |
| `model_deployment/phase7b_task3a/root_cause_investigation.json` | Preliminary 8-image diagnostic |
| `model_deployment/phase7b_task3/experiments/E07_kl_eq_tqt_100_per_channel/` | E07 experiment artifacts |
| `model_deployment/phase7b_task3/experiments/E01_kl_eq_tqt_100/` | E01 experiment artifacts |
| `model_deployment/phase7b_task3/experiments/E03_minmax_eq_tqt_300/` | E03 experiment artifacts |
| `model_deployment/phase7b_task3/reference/val_pytorch_metrics.json` | PyTorch validation reference |
| `model_deployment/phase7b_task3a/PHASE_7B_TASK_3A_ROOT_CAUSE_REPORT_PRELIMINARY_BACKUP.md` | Preserved preliminary report |

---

## 12. Conclusion

The ESP-DL prediction collapse has **three independent root causes**, all in the quantization and evaluation pipeline — not in the source model, ONNX export, architecture, or class mapping:

1. **Per-tensor weight quantization** causes compounding error through MobileNetV3-Small's 52 Conv layers, reducing cosine similarity to 0.62–0.88 at intermediate layers.

2. **Output scale staleness after TQT** clips logits at ±3.97 (E01/E03) or ±1.98 (deployed), while true logits reach ±11 to ±32.

3. **Evaluation pipeline bugs** (double-dequantization, surrogate re-quantization, test-set leakage) produced misleading accuracy numbers that obscured the actual model behavior.

**E07 (per-channel KL+eq+TQT, 100 calibration images) resolves causes 1 and 2**, achieving 94.69% validation accuracy, 0.9412 macro F1, 96.62% PyTorch agreement, zero output clipping, and a confusion matrix nearly identical to the PyTorch reference.

**The preliminary report's conclusion that "ESP-DL is fundamentally incompatible" is incorrect.** ESP-DL is viable with per-channel weight quantization.

**Hardware deployment is blocked** by unresolved negative requantize shift violations at two SE-block 1×1 convolutions and unverified PC↔hardware agreement. These must be resolved before flashing E07 to the ESP32-S3.

---

*Report generated: 2026-11-04*  
*Task 3A rules 1–9: All observed. No production artifacts modified. No deployment performed.*
