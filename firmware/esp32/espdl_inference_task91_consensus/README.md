# Task 91: Multi-Image Capture and Consensus-Based Cotton Disease Identification

## Overview
This directory (`firmware/esp32/espdl_inference_task91_consensus/`) provides an isolated experimental workspace branched from Task 84 reference firmware (`firmware/esp32/espdl_inference_task84_t1/`).
Its objective is to implement and validate an episodic multi-image capture and margin-weighted consensus pipeline on the ESP32-S3 (OV3660 camera sensor) to increase field classification reliability and reject non-cotton objects.

## Architectural Specifications

1. **Episodic Capture Workflow**:
   - **Camera Sensor**: OV3660 (2048x1536 native active array, configured for 800x600 SVGA capture).
   - **Pre-Diagnostic Stabilization**: 1000 ms initial stabilization period after sensor wake/init prior to acquisition sequence.
   - **Target Valid Images**: Exactly 5 valid images passing image quality assessment.
   - **Inter-Frame Interval**: 1000 ms delay between successive capture attempts.
   - **Capture Budget**: Maximum of 7 capture attempts to acquire 5 valid images.
   - **Minimum Quorum**: Minimum of 3 valid images required to compute consensus. If $< 3$ valid images out of 7 attempts, session outputs `UNCERTAIN` (insufficient valid frames).
   - **Selective Inference**: Deep learning inference (ESP-DL Candidate T1) is executed **only** on frames that pass all image quality gates. Rejected frames consume 0 inference cycles.

2. **Model & Inference**:
   - **Candidate T1**: MobileNetV2 $\alpha = 0.35$, input resolution $224 \times 224 \times 3$, loaded from `/sdcard/plant_ai/model/candidate_t1.espdl`.
   - **INT8 Quantization**: Output exponent $E_{\text{out}} = -2$ ($\Delta = 0.25$). A real-logit value of $1.00$ corresponds to 4 INT8 quantization steps.
   - **Per-Frame Output**: 5 signed INT8 logits, converted to real-valued logits $z_c = q_c \cdot 2^{-2}$, top-1 predicted class $c^*$, and top-1 margin $M = z_{(1)} - z_{(2)}$.

3. **Margin-Weighted Consensus Engine**:
   - **Frame Weighting**: $w_i = \max(0.5, M^{(i)})$ for frame $i$, giving higher weight to confident classifications while preserving contributions from valid low-margin frames.
   - **Weighted Mean Logit**: $\bar{z}_c = \frac{\sum_{i=1}^K w_i \cdot z_c^{(i)}}{\sum_{i=1}^K w_i}$ for each class $c \in \{0, \dots, 4\}$.
   - **Consensus Margin**: $\bar{M} = \bar{z}_{(1)} - \bar{z}_{(2)}$.
   - **Modal Agreement**: $A = \frac{\text{count}(c_i^* = c_{\text{modal}})}{K}$.
   - **Explicit UNCERTAIN Criteria**:
     - Insufficient valid images ($K < 3$).
     - Weak consensus margin ($\bar{M} < 1.00$ real logit, i.e., 4 INT8 steps).
     - Weak modal agreement ($A < 0.60$, or $< 3/5$ agreement).

4. **Experimental Status of Image-Quality Filters**:
   - **Candidate Gating Features**:
     - *Exposure Window*: Mean luminance $Y \in [35, 248]$.
     - *True Green Dominance*: $G \ge R + 10$ and $G \ge B + 8$.
     - *Directional Gradient Isotropy*: $G_x / G_y \in [0.45, 2.2]$ across Sobel horizontal and vertical kernels.
     - *Spatial Gradient Texture*: $S \ge 1.2$ for high-foliage frames ($S \ge 3.0$ for framed/boundary views).
   - **CRITICAL NOTE**: Per empirical findings in Task 89, the green bottle negative specimen produced $G - R \approx +60\text{--}110\text{ DN}$ and high spatial gradient ($6.61\text{--}6.92$), passing baseline gates. Therefore, these image-quality filters are **experimental candidate features under active validation**, NOT proven object classifiers. They must be validated through rigorous multi-object physical testing.

## Workspace Isolation & Provenance
- **Reference Parent**: `firmware/esp32/espdl_inference_task84_t1/` (commit/state at Task 84 completion).
- **Candidate T1 Model**: SHA-256 `168b08e6f07b850f149200c867ebb30ae816dc288f5d6692f97934ef18a3e603` (1,636,464 bytes).
- **Integrity**: Task 84 source, model binaries, SD card partitions, and COM27 flash state remain unmodified.
