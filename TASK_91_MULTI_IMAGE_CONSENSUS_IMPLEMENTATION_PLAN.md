# Task 91A: Revised Technical Implementation Plan — Multi-Image Capture and Consensus-Based Cotton Leaf Disease Identification

**Target Platform:** ESP32-S3 CAM MB0184 (OmniVision OV3660 sensor, 8MB PSRAM, Micro-SD)  
**Execution Environment:** Isolated Experimental Project (`firmware/esp32/espdl_inference_task91_consensus`) — *Creation deferred pending approval*  
**Reference Firmware:** Task 84 Experimental Firmware (`firmware/esp32/espdl_inference_task84_t1`) — **100% UNTOUCHED & FROZEN**  
**Model:** Candidate T1 (`candidate_t1.espdl`, pure per-tensor INT8, input exponent $-6$, output exponent $-2$, size 1,636,464 bytes, SHA-256 `168b...e603`) — **UNTOUCHED & FROZEN**  
**Operating Mode:** 100% Standalone Offline Embedded Inference  
**Document Status:** REVISED DRAFT (Task 91A Revision) — *Awaiting User Approval*  

---

## 1. Revised System Architecture & Workflow

The proposed architecture transitions the system from continuous streaming to an episodic, multi-image **Diagnostic Session**.

```mermaid
sequenceDiagram
    autonumber
    actor Operator as Operator / Plant Pathologist
    participant Cam as OV3660 Camera Driver
    participant Val as Experimental Quality Validator
    participant Pre as Preprocessor (224x224 RGB)
    participant DL as ESP-DL Inference Engine (Candidate T1)
    participant Agg as Consensus Aggregator
    participant Console as Diagnostic Serial Console

    Operator->>Console: Initiate Diagnostic Session
    Console->>Cam: Sensor Power-Up / Wakeup
    Note over Cam: 1000 ms AEC / AWB Stabilization Window
    
    loop Capture Sequence (Max 7 Attempts, Target 5 Valid Images)
        Cam->>Val: Acquire Frame (800x600 JPEG via DMA)
        Val->>Val: Evaluate Experimental Quality Filters
        alt Frame Rejected (Quality Criteria Unmet)
            Val-->>Console: Log Rejection Code & Metrics (Attempt k/7)
            Note over Val: Zero Inference Executed
        else Frame Valid (Candidate Leaf Image)
            Val->>Pre: Decode JPEG to PSRAM & Bilinear Resize (224x224)
            Pre->>DL: ImageNet Normalization & INT8 Quantization (exp=-6)
            DL->>DL: Execute Candidate T1 (MobileNetV3 Single-Core)
            DL-->>Agg: Record Raw INT8 Logits, Margins, Timings (Valid n/5)
        end
        Console->>Console: Pacing Delay: 1000 ms Interval
    end

    alt Fewer Than 3 Valid Images Obtained (After 7 Attempts)
        Agg-->>Console: Abort Session: INSUFFICIENT_VALID_IMAGES
    else 3 to 5 Valid Images Obtained
        Agg->>Agg: Compute Margin-Weighted Consensus & Agreement
        Agg-->>Console: Emit Unified Diagnostic Session Summary
    end
```

### Core Capture Scheduling Rules
1. **Stabilization Delay:** Exactly $1000\text{ ms}$ initial delay before the first capture attempt to allow the OV3660 DSP's Automatic Exposure Control (AEC) and Automatic White Balance (AWB) loops to converge.
2. **Pacing Interval:** Exactly $1000\text{ ms}$ delay between consecutive capture attempts to avoid motion blur and allow temporal variance across frames.
3. **Session Quota:** Target is exactly **5 valid images**. Maximum allowed attempts: **7 captures**.
4. **Session Minimum:** At least **3 valid images** are required to evaluate consensus. If $N_{\text{valid}} < 3$ after 7 attempts, the session terminates with an explicit error code (`ERROR_INSUFFICIENT_VALID_IMAGES`) rather than forcing a diagnosis on inadequate data.
5. **No Inference on Rejected Images:** Any frame failing the image-quality filters bypasses model execution entirely, preventing invalid logits from entering the consensus pool.
6. **Temporal Replicate Disclaimer:** Five consecutive frames captured at 1-second intervals from one leaf do **not** represent five independent biological samples; they represent five temporal observations of a single physical specimen under localized conditions.

---

## 2. Experimental Image-Quality Filters & Evaluation Methodology

> [!IMPORTANT]
> **Engineering Correction (Task 91A):**  
> All filters described below are **experimental candidate features**, not validated object classifiers.  
> As proven in Task 89, the physical green bottle exhibited green dominance ($G - R \approx +60\text{ to }+110\text{ DN}$) and high spatial gradient ($6.61\text{--}6.92$), allowing it to bypass both baseline and proposed gates.  
> Therefore, no claim is made that color or gradient rules completely eliminate green bottles, wood, or human skin. Each filter must be treated as a hypothesis requiring rigorous physical measurement.

### 2.1 Candidate Feature Definitions & Measurement

| Feature Metric | Exact Measurement Formula | Theoretical Intent | Known Vulnerabilities & Failure Modes |
| :--- | :--- | :--- | :--- |
| **Mean Luminance ($\text{luma}$)** | $\frac{1}{3HW} \sum_{x,y} (R + G + B)$ on $224\times 224$ RGB | Rejects underexposed frames ($\text{luma} < 35.0$) and washed-out frames ($\text{luma} > 248.0$). | Ambient shadows or dark backgrounds may trigger false rejection of genuine leaves. |
| **Green Dominance Ratio** | Fraction of pixels where: $G \ge R \land G \ge B + 8 \land \text{chroma} \ge 10$ | Intended to separate green foliage from reddish-brown surfaces (wood, dark skin). | **Fails on Green Bottles:** Green plastic/glass exhibits strong green dominance ($G \gg R$). Fails on chlorotic/necrotic leaves where $R > G$. |
| **Spatial Gradient ($\text{grad}$)** | $\text{mean}(|\Delta_x|) + \text{mean}(|\Delta_y|)$ across adjacent pixels on $224\times 224$ | Rejects uniform/blurred surfaces. Evaluated at $1.20$ for high foliage vs $3.00$ default. | Smooth leaf interiors naturally produce $\text{grad} \approx 1.15\text{--}1.53$, causing false rejections. Textured non-leaves (wood, palms) easily exceed $3.0$. |
| **Directional Gradient Ratio** | $R_{\text{dir}} = \frac{\sum |\Delta_x|}{\sum |\Delta_y|}$ across $224\times 224$ | **Hypothesis:** 3D cylindrical objects (bottles) exhibit strong curvature gradient horizontally ($R_{\text{dir}} \gg 1.0$), while leaves exhibit isotropic reticulate venation ($R_{\text{dir}} \approx 1.0$). | **Unvalidated:** Folded leaves, prominent central leaf veins, or tilted specimens may also exhibit directional anisotropy. Requires physical testing. |
| **Specular Glare Fraction** | Fraction of pixels where $\text{luma} > 240 \land \text{chroma} < 15$ | **Hypothesis:** Glass/plastic produces high-intensity specular reflection lines, whereas waxy leaves produce diffuse scattering. | Wet leaves, dew, or direct flash reflection will also produce specular highlights, causing false leaf rejections. |

### 2.2 Feature Evaluation Protocol
Each filter will be measured independently across all frames without short-circuiting. The firmware and test scripts will log the numerical values of all five metrics for every attempt. Threshold approval will be based strictly on physical validation confusion matrices, never on historical replay alone.

---

## 3. Mathematical Specification of Consensus Calculations

Candidate T1 outputs a raw INT8 logit vector $\mathbf{y} \in [-128, 127]^5$ with fixed output exponent $E_{\text{out}} = -2$.

### 3.1 Step-by-Step Mathematical Derivations

#### 1. Conversion to Real-Valued Logits:
Because $E_{\text{out}} = -2$, the quantization scale step size is $\Delta = 2^{E_{\text{out}}} = 2^{-2} = 0.25$.  
For each valid frame $i \in \{1, \dots, N_{\text{valid}}\}$ and class $c \in \{0, \dots, 4\}$:
$$z_c^{(i)} = y_c^{(i)} \cdot 2^{-2} = 0.25 \cdot y_c^{(i)}$$

> *Quantization Step Note:* A real-valued logit difference of $1.00$ corresponds to **exactly four INT8 quantization steps** ($4 \times 0.25 = 1.00$).

#### 2. Per-Frame Top-1 Prediction and Margin:
- Top-1 Class:
  $$C^{(i)} = \arg\max_{c \in \{0..4\}} z_c^{(i)}$$
- Top-1 versus Top-2 Margin:
  $$M^{(i)} = z_{\text{top1}}^{(i)} - z_{\text{top2}}^{(i)} = 0.25 \cdot (y_{\text{top1}}^{(i)} - y_{\text{top2}}^{(i)})$$
  where $y_{\text{top1}}^{(i)}$ and $y_{\text{top2}}^{(i)}$ are the highest and second-highest INT8 logits.

#### 3. Per-Frame Margin Weight:
To prevent low-confidence predictions from unduly skewing the ensemble, each frame is assigned a weight based on its margin, bounded by a minimum baseline weight of $0.50$:
$$w_i = \max\left(0.50, \; M^{(i)}\right)$$

#### 4. Weighted Mean Logit Vector:
The ensemble logit for each class $c$ is computed as the normalized weighted average across all $N_{\text{valid}}$ frames:
$$\bar{z}_c = \frac{\sum_{i=1}^{N_{\text{valid}}} w_i \cdot z_c^{(i)}}{\sum_{i=1}^{N_{\text{valid}}} w_i}$$

#### 5. Consensus Decision & Margins:
- Consensus Top-1 Class:
  $$C_{\text{consensus}} = \arg\max_{c \in \{0..4\}} \bar{z}_c$$
- Consensus Margin:
  $$M_{\text{consensus}} = \bar{z}_{\text{top1}} - \bar{z}_{\text{top2}}$$
- Modal Agreement Fraction ($A$):
  $$A = \frac{\max_{c} \sum_{i=1}^{N_{\text{valid}}} \mathbb{I}\left(C^{(i)} == c\right)}{N_{\text{valid}}}$$

### 3.2 Provisional Consensus Decision Matrix

> [!NOTE]
> The thresholds below ($A \ge 60\%$ and $M_{\text{consensus}} \ge 1.00$) are **provisional engineering heuristics** subject to physical verification. They do not constitute a proven accuracy guarantee.

| Modal Agreement ($A$) | Consensus Margin ($M_{\text{consensus}}$) | Status Output | Diagnostic Interpretation |
| :---: | :---: | :---: | :--- |
| $\ge 80\%$ (4/5 or 5/5) | $\ge 1.50$ (6 INT8 steps) | `DIAGNOSIS_DEFINITIVE` | High agreement and decisive logit separation. |
| $\ge 60\%$ (3/5 or 2/3) | $\ge 1.00$ (4 INT8 steps) | `DIAGNOSIS_MODERATE` | Majority consensus with adequate separation. |
| $\ge 60\%$ (3/5) | $0.50 \le M < 1.00$ | `DIAGNOSIS_BORDERLINE` | Majority agreement but weak logit margin. |
| $< 60\%$ (Split vote) | Any | **`UNCERTAIN_SPLIT_DECISION`** | **Inconclusive:** Model predictions disagree across frames. Emits top two candidates; requests re-inspection. |
| Any | $< 0.50$ (2 INT8 steps) | **`UNCERTAIN_WEAK_MARGIN`** | **Inconclusive:** Logits are too close to distinguish disease reliably. |

---

## 4. Comprehensive Dataset & Domain-Shift Investigation

The disparity in framing between dataset images and live OV3660 captures is a **potential contributing factor**, not a proven single root cause. A comprehensive investigation must account for multiple interrelated domain variables.

### 4.1 Multi-Factor Domain Comparison

```
                    Domain Gap Hypotheses Under Investigation
┌────────────────────────────────┬──────────────────────────────────────────┐
│  Dataset Training Distribution │      Live OV3660 Hardware Operation      │
├────────────────────────────────┼──────────────────────────────────────────┤
│ 1. Framing: Detached leaves    │ 1. Framing: Leaf fills 80-100% of FOV    │
│    covering mean 35.5% of frame│    (Mesophyll covers global pool cells)  │
│ 2. Studio Lighting: Balanced   │ 2. Uncontrolled Ambient Light: Fluorescent│
│    diffuse D65 illumination    │    or room lamp with directional shadows │
│ 3. Camera Optics: Flat scanner │ 3. Wide-Angle Camera: OV3660 barrel      │
│    or DSLR macro lens          │    distortion and lens shading falloff   │
│ 4. Fixed Balance: Neutral tone │ 4. Dynamic DSP: Active AEC, AGC, and AWB │
│    with consistent white base  │    shifting color temperature dynamically │
│ 5. Clean Specimen: Stationary, │ 5. Specimen Presentation: Wrinkled,      │
│    pressed flat on background  │    curled, tilted, adaxial vs abaxial    │
└────────────────────────────────┴──────────────────────────────────────────┘
```

### 4.2 Potential Factors Contributing to Healthy-Leaf Inconsistency

1. **Leaf Framing and Area Coverage:** In `datasets/processed/train/Healthy_Leaf`, mean leaf coverage is only $35.5\%$ (range $20.8\%\text{--}46.9\%$). The MobileNetV3 Global Average Pooling (GAP) layer averages activations over a $7\times 7$ spatial grid. When mesophyll fills $100\%$ of the cells, background activations are completely absent, altering feature map distributions.
2. **Perimeter Contrast vs. Lesion Kernels:** When an operator holds a leaf such that its outer boundary is visible against a bright background, the sharp high-contrast boundary activates edge-detection filters that the network may confuse with angular necrotic lesions (such as *Xanthomonas citri* Bacterial Blight).
3. **Sensor DSP Processing:** The OV3660 camera module performs on-chip automatic gain control (AGC), auto-exposure (AEC), and auto-white-balance (AWB). Under indoor lighting, gain boosts increase high-frequency sensor noise, elevating spatial gradients.
4. **Specular Sheen & Leaf Angle:** Live cotton leaves have a natural cuticular wax layer. Depending on the illumination angle, localized specular sheen alters local RGB ratios.
5. **Specimen & Surface Variation:** Physical cotton leaves exhibit biological variability: adaxial (upper) vs. abaxial (lower) leaf surfaces, age, nutrient status, and micro-chlorosis that may not be apparent to the human eye.

### 4.3 Policy on Training and Data
- **Candidate T1 weights and quantization remain 100% frozen.**
- **The original training/validation dataset remains untouched.**
- Post-Task 91 recommendations will evaluate whether an augmented dataset (incorporating OV3660 camera profiles and full-frame imagery) is warranted.

---

## 5. Comprehensive Physical Validation Matrix

Before any candidate quality gate or consensus threshold is considered production-ready, it must undergo systematic physical bench testing across diverse object categories:

| Target Category | Specific Physical Test Objects | Presentation Variations | Frame Count | Primary Target Metric |
| :--- | :--- | :--- | :---: | :--- |
| **1. Healthy Cotton Leaves** | Independently verified healthy cotton leaves ($N \ge 3$ specimens) | 10 cm, 15 cm, 20 cm distance; flat, tilted $30^\circ$; daylight and indoor light | 30 frames per specimen | **True Positive Rate (TPR)**: Target $\ge 90\%$ gate acceptance. |
| **2. Diseased Cotton Leaves** | Physical leaves with verified lesions (Alternaria, Bacterial, Verticillium) | Varying lesion density; center-framed vs perimeter-framed | 20 frames per class | **Gating & Logit Sanity**: Gate must accept diseased tissue. |
| **3. Green Plastic & Glass Bottles** | Translucent green bottle, opaque green plastic container | Cylindrical axis vertical, tilted; distance 10–20 cm; specular reflections | 20 frames per object | **False Positive Rate (FPR)**: Target $0\%$ acceptance. |
| **4. Human Skin & Palms** | Open palm, back of hand, fingers (multiple skin tones) | 10–15 cm distance; flat palm, curved hand; indoor lighting | 20 frames per subject | **False Positive Rate (FPR)**: Target $0\%$ acceptance. |
| **5. Wooden Surfaces** | Pine laminate desk, oak wood block, brown cardboard | Flat surface filling 80–100% of FOV; varied room lighting | 20 frames per surface | **False Positive Rate (FPR)**: Target $0\%$ acceptance. |
| **6. Other Green Non-Leaves** | Green fabric/cloth, green paper notebook, green ceramic mug | Matte vs glossy surfaces; 80–100% coverage | 20 frames per object | **False Positive Rate (FPR)**: Target $0\%$ acceptance. |

### Evaluation Criteria:
- False-positive and false-negative rates will be reported **separately for every object category**.
- The gate will only be considered viable if non-leaf false-positive rates remain strictly below acceptable safety bounds across all test categories.

---

## 6. Resource and Timing Measurement Plan

The implementation will incorporate high-resolution hardware timers (`esp_timer_get_time()`) and FreeRTOS heap query APIs (`heap_caps_get_free_size()`) to record exact performance metrics for every diagnostic session.

### 6.1 Telemetry Metrics & Acquisition Methods

| Metric | Measurement Method | Unit | Baseline / Estimated Expectation |
| :--- | :--- | :---: | :--- |
| **Total Session Duration** | $\Delta t$ from session trigger to final consensus output | $\text{ms}$ | *Estimated:* $10,000\text{--}14,000\text{ ms}$ |
| **Camera Capture Latency** | `esp_camera_fb_get()` execution duration | $\text{ms}$ | *Measured in Task 89:* $17.5\text{--}18.5\text{ ms}$ |
| **Preprocessing Latency** | JPEG decode + resize + normalization + quality validation | $\text{ms}$ | *Measured in Task 89:* $505\text{--}515\text{ ms}$ |
| **Inference Latency** | `model->run()` single-core INT8 execution | $\text{ms}$ | *Measured in Task 89:* $288\text{--}292\text{ ms}$ |
| **Consensus Aggregation Time** | Weighted logit averaging and decision matrix evaluation | $\mu\text{s}$ | *Estimated:* $< 500\ \mu\text{s}$ |
| **Peak Internal SRAM Usage** | `heap_caps_get_minimum_free_size(MALLOC_CAP_INTERNAL)` | $\text{Bytes}$ | *Measured in Task 89:* Free internal $\ge 179\text{ KB}$ |
| **Minimum Free PSRAM** | `heap_caps_get_minimum_free_size(MALLOC_CAP_SPIRAM)` | $\text{Bytes}$ | *Measured in Task 89:* Free PSRAM $\ge 5.70\text{ MB}$ |
| **Attempt & Validity Counts** | Counter variables: $N_{\text{attempts}}$ and $N_{\text{valid}}$ | Integer | 5 valid out of $\le 7$ attempts |
| **Consensus Agreement** | Modal class count divided by $N_{\text{valid}}$ | $\%$ | Target: $\ge 60.0\%$ |

### 6.2 Distinction Between Estimates and Measurements
- **Measured Values:** Camera capture ($18\text{ ms}$), Preprocessing ($510\text{ ms}$), Inference ($290\text{ ms}$), Free internal SRAM ($179\text{ KB}$), and Free PSRAM ($5.7\text{ MB}$) are confirmed empirical measurements from Task 89 hardware logs.
- **Estimated Values:** Total session duration ($10\text{--}14\text{ s}$), consensus calculation time ($< 0.5\text{ ms}$), and directional gradient latency ($+1\text{--}2\text{ ms}$) are analytical estimates that must be verified on live hardware.

---

## 7. Outstanding Risks & Acceptance Criteria

### 7.1 Outstanding Technical Risks
1. **Green Bottle Bypassing Filter:** A glossy green bottle satisfies green dominance ($G \gg R$) and exhibits high surface gradients. If directional gradient asymmetry ($G_x / G_y$) is insufficient to reject it under all lighting angles, the bottle will still reach inference.
2. **Vein Directionality False Rejections:** Cotton leaves with strong primary veins might be falsely flagged as anisotropic if the leaf is oriented parallel to the camera axes.
3. **Classifier Hallucinations on Edge Captures:** If leaf edges remain visible within the 224×224 crop, Candidate T1 may continue to fire on Bacterial Blight regardless of consensus voting.

### 7.2 Gate Acceptance Criteria Before Production Adoption
A candidate firmware will only be recommended for deployment if:
1. **Zero False Positives on Wooden Surfaces ($0/20$).**
2. **Zero False Positives on Human Palms ($0/20$).**
3. **$\le 5\%$ False Positives on Green Bottles ($ \le 1/20$).**
4. **$\ge 85\%$ True Positive Acceptance on Properly Lit Healthy Leaves.**
5. **Session Stability:** 10 consecutive 5-image diagnostic sessions complete without memory leakage, FreeRTOS stack overflow, or PSRAM degradation.

---

## Deliverables Generated in Task 91A

1. [TASK_91_MULTI_IMAGE_CONSENSUS_IMPLEMENTATION_PLAN.md](file:///D:/Student%20Projects/Plant_Disease_Identifier%20-loacal/TASK_91_MULTI_IMAGE_CONSENSUS_IMPLEMENTATION_PLAN.md): Revised implementation plan incorporating all engineering corrections.
2. Preserved all previous artifacts from Tasks 84 through 90.

---

**Antigravity has completed the revision of the Technical Implementation Plan and has strictly adhered to all restrictions: no firmware source code was written or modified, no project directory was created, no models were altered, and no hardware was flashed or reset. Antigravity is stopped and awaiting explicit user review and approval.**
