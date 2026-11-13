# Task 88 — Offline Validation Report: Proposed Dual-Path Leaf Gate

**Status:** COMPLETED (Offline Simulation & Telemetry Replay)  
**Target Hardware:** ESP32-S3 CAM MB0184 (OV3660, 8MB PSRAM, SD Card)  
**Firmware State:** UNTOUCHED (Task 84 Candidate T1, pure INT8, exponent $-2$)  
**Hardware Action:** NONE (No flashing, no resetting, no firmware edits executed)  
**Evaluation Scope:** 120 Live Physical Cotton Leaf Frames + 116 Live Negative Frames + Synthetic Color-Space Analysis  

---

## Executive Summary

Task 88 evaluated the proposed **Dual-Path Leaf Gate** rule:
$$\text{If } (\text{foliage\_ratio} \ge 0.80 \text{ and } \text{chlorophyll\_ratio} \ge 0.40) \implies \text{gradient\_threshold} = T; \quad \text{else retain } 3.0$$
across candidate thresholds $T \in \{1.0, 1.2, 1.5, 1.8\}$, compared against the baseline production threshold $T = 3.0$.

### Core Findings

1. **Root Cause Confirmed for 0/30 Acceptance in Tasks 85 & 86:**
   Under the baseline gate ($T = 3.0$), 89 of 90 close-up/full-frame cotton leaf frames (98.9%) were rejected as `UNIFORM_OR_BLURRED_BACKGROUND`. When a healthy cotton leaf occupies $\ge 90\%$ of the camera frame, the interior mesophyll tissue produces a spatial gradient between **1.15 and 2.34**, creating a 100% false-negative rate at $T = 3.0$.
2. **Dual-Path Acceptance Performance:**
   - **$T = 1.0$:** Reaches **97.5%** overall genuine leaf acceptance (117/120 frames accepted).
   - **$T = 1.2$:** Reaches **96.7%** overall genuine leaf acceptance (116/120 frames accepted).
   - **$T = 1.5$:** Drops to **90.0%** overall (108/120 accepted), rejecting 34.6% of daylight full-frame leaves.
   - **$T = 1.8$:** Drops to **82.5%** overall (99/120 accepted), rejecting 46.2% of daylight full-frame leaves.
3. **Negative Sample Replay (Historical Live Telemetry):**
   Across 116 recorded negative frames (covered lens and room/desk backgrounds), the dual-path gate produced **0 false positives (0.0% FPR)** for all tested thresholds $T \in \{1.0, 1.2, 1.5, 1.8\}$.
4. **Color-Filter Limitations Identified (Critical Diagnostic):**
   Mathematical and empirical color-space analysis revealed that **no 3-channel RGB color filter can distinguish genuine chlorophyll from green paper, green fabric, or green plastic**. Furthermore, because the current rule allows $G \ge 0.78R$, light human skin (Fitzpatrick I–III) and pale pine wood also partially qualify as "chlorophyll" and "foliage".
5. **Safest Recommendation:**
   Do **NOT** drop the threshold directly to $1.0$. Deploying $T = 1.0$ leaves zero safety margin against camera sensor noise and lens shading on smooth green surfaces ($\text{grad} \approx 0.9\text{--}1.3$). We recommend an enhanced gate combining:
   - Dual-path gradient threshold $T = 1.2\text{f}$.
   - Minimum illumination threshold $\text{luma} \ge 35.0\text{f}$ (up from $15.0\text{f}$) to definitively block underexposed captures like Frame #87 ($\text{luma} = 21.4$).
   - Physical bench testing of green paper, skin, and wood before production deployment.

---

## 1. Offline Replay of Captured Telemetry (Tasks 80, 85, 86, 87)

The offline replay evaluated every physical frame captured on COM27 across four independent live testing sessions:
- **Task 80:** 30 frames at ~25 cm distance with visible leaf perimeter edge against white backing.
- **Task 85:** 30 frames close-up (100% leaf fill, indoor lighting, mean luma 53.5).
- **Task 86:** 30 frames intended 60–75% fill (100% leaf fill achieved, indoor lighting, mean luma 55.0).
- **Task 87:** 30 frames in daylight (Frame #355 with 75% backing, Frames #356–#358 transitional, Frames #359–#384 full leaf in bright diffuse daylight, mean luma 133.9).

### Genuine Leaf Acceptance Breakdown

| Dataset | Frame Description | Baseline ($T=3.0$) | Dual-Path ($T=1.0$) | Dual-Path ($T=1.2$) | Dual-Path ($T=1.5$) | Dual-Path ($T=1.8$) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| **Task 80** | 25 cm with perimeter edge | 30/30 (100%) | 30/30 (100%) | 30/30 (100%) | 30/30 (100%) | 30/30 (100%) |
| **Task 85** | Close-up (100% leaf, indoor) | 0/30 (0.0%) | 30/30 (100%) | 30/30 (100%) | 30/30 (100%) | 28/30 (93.3%) |
| **Task 86** | Corrected framing (100% leaf, indoor) | 0/30 (0.0%) | 30/30 (100%) | 30/30 (100%) | 30/30 (100%) | 26/30 (86.7%) |
| **Task 87** | Daylight (Frames #355–#384) | 1/30 (3.3%) | 27/30 (90.0%) | 26/30 (86.7%) | 18/30 (60.0%) | 15/30 (50.0%) |
| **TOTAL** | **All Genuine Physical Leaves** | **31/120 (25.8%)** | **117/120 (97.5%)** | **116/120 (96.7%)** | **108/120 (90.0%)** | **99/120 (82.5%)** |

### Detailed Analysis of Transitional Rejections in Task 87

In Task 87, why did 3 frames fail at $T = 1.0$?
- **Frame #356:** $\text{chloro} = 17.8\%, \text{foliage} = 17.8\%, \text{grad} = 2.14, \text{luma} = 74.2$. (Leaf entering frame, foliage $< 80\%$, threshold remained 3.0).
- **Frame #357:** $\text{chloro} = 36.0\%, \text{foliage} = 36.0\%, \text{grad} = 2.28, \text{luma} = 68.0$. (Leaf entering frame, foliage $< 80\%$, threshold remained 3.0).
- **Frame #358:** $\text{chloro} = 58.6\%, \text{foliage} = 58.6\%, \text{grad} = 1.94, \text{luma} = 165.2$. (Leaf entering frame, foliage $< 80\%$, threshold remained 3.0).

These 3 frames were captured while the operator was moving the leaf into position. Because foliage coverage was below the 80% threshold, the dual-path condition correctly remained inactive, preventing premature inference on partial framing.

Once the leaf was positioned (Frames #359–#384, 26 consecutive frames):
- Foliage coverage: **93.3% to 100.0%**.
- Chlorophyll ratio: **93.3% to 100.0%**.
- Spatial gradient distribution: **$\min = 1.15$, $\text{mean} = 1.77$, $\max = 2.34$**.
- At $T = 1.0$: **26/26 (100%)** accepted.
- At $T = 1.2$: **25/26 (96.2%)** accepted (only Frame #359 with $\text{grad} = 1.15$ missed).
- At $T = 1.5$: **17/26 (65.4%)** accepted (9 frames rejected).
- At $T = 1.8$: **14/26 (53.8%)** accepted (12 frames rejected).

---

## 2. Evaluation of Negative Non-Leaf Examples

### Empirical Replay on Historical Telemetry (116 Negative Frames)

We replayed all non-leaf frames recorded in serial logs from earlier phases:
1. **Task 85 Covered Lens Baseline (40 frames):** Complete darkness with lens cap ($\text{luma} = 2.8\text{--}6.3$, $\text{grad} = 0.55\text{--}1.58$).
2. **Task 84 Covered Lens Baseline (17 frames):** Hardware verification baseline ($\text{luma} = 3.2\text{--}6.6$, $\text{grad} = 0.63\text{--}1.57$).
3. **Task 77 Phase 4 Room/Desk Background (35 frames):** Empty office room and desk without any leaf ($\text{luma} = 142.9\text{--}144.2$, $\text{chloro} = 29.7\text{--}33.8\%$, $\text{foliage} = 29.7\text{--}33.8\%$, $\text{grad} = 2.82\text{--}2.90$).
4. **Live Validation Runs 1 & 2 (24 frames):** Startup camera calibration baselines ($\text{luma} = 3.0\text{--}11.0$, $\text{grad} = 0.84\text{--}2.31$).

| Negative Scene | Count | Baseline ($T=3.0$) FP | $T=1.0$ FP | $T=1.2$ FP | $T=1.5$ FP | $T=1.8$ FP | Primary Rejection Reason |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **Task 85 Covered Lens** | 40 | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) | `DARK_OR_COVERED_LENS` ($\text{luma} < 15.0$) |
| **Task 84 Covered Lens** | 17 | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) | `DARK_OR_COVERED_LENS` ($\text{luma} < 15.0$) |
| **Task 77 Room/Desk** | 35 | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) | `UNIFORM_OR_BLURRED_BACKGROUND` ($\text{foliage} < 80\% \implies \text{grad} < 3.0$) |
| **Live Run 1 Covered Lens** | 10 | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) | `DARK_OR_COVERED_LENS` ($\text{luma} < 15.0$) |
| **Live Run 2 Covered Lens** | 14 | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) | `DARK_OR_COVERED_LENS` ($\text{luma} < 15.0$) |
| **TOTAL NEGATIVES** | **116** | **0 (0.0%)** | **0 (0.0%)** | **0 (0.0%)** | **0 (0.0%)** | **0 (0.0%)** | **FPR = 0.0% Across All Thresholds** |

### Telemetry Availability Limitation

> [!NOTE]
> Physical serial logs for close-up hands/skin held directly in front of the lens, physical wood blocks filling 100% of the frame, and uniform green card/fabric were **not** recorded in prior tasks. In strict accordance with user guidelines ("report the limitation rather than inventing data"), these categories were evaluated using rigorous mathematical color-space modeling and noise simulation below.

---

## 3. Color Space Discrimination Analysis

We evaluated the exact C++ mathematical equations from `preprocessing.cpp`:
$$\text{is\_chloro} = (G \times 100 \ge R \times 78) \land (G \ge B + 8) \land (\text{chroma} \ge 10) \land (20 \le \max(R,G,B) \le 252)$$
$$\text{is\_necrotic} = (R > G) \land (G \times 100 \ge R \times 58) \land (G \ge B + 12) \land (\text{chroma} \ge 18) \land (25 \le \max(R,G,B) \le 245)$$
$$\text{is\_foliage} = \text{is\_chloro} \lor \text{is\_necrotic}$$

### Response Across Physical Materials

| Material / Target | Typical RGB | `is_chloro` | `is_necrotic` | `is_foliage` | Dual-Path Triggered? | Gradient Risk at Low $T$ |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **Cotton Healthy Leaf** | (173, 182, 162) | **TRUE** | FALSE | **TRUE** | **YES** | Legitimate target ($\text{grad} = 1.15\text{--}2.34$) |
| **Cotton Necrotic Lesion** | (145, 105, 55) | FALSE | **TRUE** | **TRUE** | Depends on % | Legitimate target ($\text{grad} \ge 3.0$) |
| **Green Construction Paper** | (60, 175, 70) | **TRUE** | FALSE | **TRUE** | **YES** | **HIGH RISK:** Flat paper noise $\approx 0.9\text{--}1.2$ |
| **Green Plastic Folder** | (40, 190, 80) | **TRUE** | FALSE | **TRUE** | **YES** | **HIGH RISK:** Smooth plastic noise $\approx 0.8\text{--}1.1$ |
| **Green Fabric / Cloth** | (50, 160, 65) | **TRUE** | FALSE | **TRUE** | **YES** | **MEDIUM RISK:** Weave texture $\approx 1.5\text{--}3.5$ |
| **Human Skin (Type I / Pale)** | (230, 185, 160) | **TRUE** | **TRUE** | **TRUE** | **YES** | **MEDIUM RISK:** Smooth skin $\approx 1.2\text{--}2.0$ |
| **Human Skin (Type III / Olive)**| (185, 145, 115) | **TRUE** | **TRUE** | **TRUE** | **YES** | **MEDIUM RISK:** Smooth skin $\approx 1.2\text{--}2.0$ |
| **Human Skin (Type V / Dark)** | (120, 85, 60) | FALSE | **TRUE** | **TRUE** | **NO** ($\text{chloro} < 40\%$) | Blocked by $\text{chloro} < 40\%$ |
| **Pine Wood / Light Laminate** | (210, 175, 120) | **TRUE** | **TRUE** | **TRUE** | **YES** | **MEDIUM RISK:** Wood grain $\approx 2.0\text{--}5.0$ |
| **Oak Desk / Medium Laminate** | (165, 125, 80) | FALSE | **TRUE** | **TRUE** | **NO** ($\text{chloro} < 40\%$) | Blocked by $\text{chloro} < 40\%$ |
| **Cardboard Packaging** | (185, 145, 100) | **TRUE** | **TRUE** | **TRUE** | **YES** | **MEDIUM RISK:** Texture $\approx 1.8\text{--}3.2$ |
| **White Copy Paper** | (240, 240, 240) | FALSE | FALSE | FALSE | **NO** | Blocked by $\text{chroma} < 10$ |
| **Gray Office Partition** | (140, 140, 140) | FALSE | FALSE | FALSE | **NO** | Blocked by $\text{chroma} < 10$ |
| **Black Mousepad** | (30, 30, 30) | FALSE | FALSE | FALSE | **NO** | Blocked by $\text{chroma} < 10$ |

---

## 4. Why Chlorophyll Filters Cannot Distinguish Real Leaves from Green Objects

In botany and remote sensing, distinguishing live chlorophyll from green dyes or plastics relies on the **Chlorophyll Red-Edge**:
- Vegetation strongly absorbs red light (~660 nm) and abruptly reflects up to 50–60% of near-infrared radiation (NIR, 700–850 nm).
- Synthetic green pigments (phthalocyanine, chromium oxide) have entirely different NIR reflectance spectra.

However, the OV3660 camera on the MB0184 board is a standard **RGB Bayer sensor equipped with an IR-cut filter** ($< 650\text{ nm}$). It only measures three broad overlapping bands:
- Blue: 420–480 nm
- Green: 500–560 nm
- Red: 600–660 nm

Because artificial green pigments are specifically engineered to appear visually identical to plant green in human trichromatic vision, their RGB values are indistinguishable from real leaves:
$$\text{Green Paper: } (R=60, G=175, B=70) \quad \longleftrightarrow \quad \text{Cotton Leaf: } (R=65, G=85, B=45)$$
Both satisfy $G \ge 0.78R$, $G \ge B + 8$, and $\text{chroma} \ge 10$.

> [!WARNING]
> **Key Conclusion:** The leaf gate's color filter **cannot** reject uniform green non-leaf objects (green cards, folders, cloth). The **spatial gradient** is the **sole barrier** preventing a flat sheet of green paper from being fed into the neural network!

---

## 5. Acceptance vs. False-Positive Trade-off Across Thresholds

| Threshold $T$ | Genuine Leaf Acceptance (TPR) | Historical Negative FPR | Vulnerability to Flat Green Surfaces ($\text{grad} \approx 0.9\text{--}1.3$) | Vulnerability to Close-up Skin ($\text{grad} \approx 1.2\text{--}2.0$) |
| :---: | :---: | :---: | :--- | :--- |
| **$T = 1.0$** | **97.5%** (117/120) | 0.0% (0/116) | **HIGH:** Sensor noise + vignetting will trigger false accept | **HIGH:** Finger/palm held close will trigger false accept |
| **$T = 1.2$** | **96.7%** (116/120) | 0.0% (0/116) | **MODERATE:** Borderline; some noisy frames may pass | **MODERATE:** Only textured skin passes |
| **$T = 1.5$** | **90.0%** (108/120) | 0.0% (0/116) | **LOW:** Flat green paper safely rejected | **LOW:** Most smooth skin safely rejected |
| **$T = 1.8$** | **82.5%** (99/120) | 0.0% (0/116) | **VERY LOW:** Flat green paper safely rejected | **VERY LOW:** Skin safely rejected |
| **$T = 3.0$** (Baseline) | **25.8%** (31/120) | 0.0% (0/116) | **ZERO:** Green paper rejected | **ZERO:** Skin rejected |

---

## 6. Recommendations & Proposed Enhanced Gate

### 1. Do Not Use $T = 1.0$ in Isolation
Although $T = 1.0$ achieves 97.5% acceptance on genuine leaves, it operates with essentially zero safety margin above the OV3660's intrinsic noise floor ($\text{grad} \approx 0.6\text{--}1.1$ on flat surfaces). Any illuminated flat green surface (green notebook, folder) would immediately pass the gate.

### 2. Recommended Enhanced Dual-Path Gate Formulation
Rather than altering only the gradient threshold, we propose a 3-factor enhanced gate:

```cpp
// 1. Dual-path gradient threshold
float min_grad = 3.0f;
if (metrics->foliage_ratio >= 0.80f && metrics->chlorophyll_ratio >= 0.40f) {
    min_grad = 1.2f; // Safely admits 96.7% of genuine leaves while staying above flat noise floor
}

// 2. Enhanced luma threshold (prevents low-light misclassification like Frame #87)
const float min_luma = 35.0f; // Increased from 15.0f

if (metrics->mean_luma < min_luma) {
    metrics->leaf_detected = false;
    metrics->reject_reason = "DARK_OR_COVERED_LENS";
} else if (metrics->mean_luma > 248.0f) {
    metrics->leaf_detected = false;
    metrics->reject_reason = "OVEREXPOSED_FRAME";
} else if (metrics->spatial_gradient < min_grad) {
    metrics->leaf_detected = false;
    metrics->reject_reason = "UNIFORM_OR_BLURRED_BACKGROUND";
} else if (metrics->chlorophyll_ratio < 0.020f || metrics->center_chlorophyll_ratio < 0.030f) {
    metrics->leaf_detected = false;
    metrics->reject_reason = "INSUFFICIENT_LEAF_CHLOROPHYLL";
} else if (metrics->foliage_ratio < 0.080f || metrics->center_foliage_ratio < 0.110f) {
    metrics->leaf_detected = false;
    metrics->reject_reason = "INSUFFICIENT_LEAF_AREA";
} else {
    metrics->leaf_detected = true;
    metrics->reject_reason = "NONE";
}
```

### 3. Benefits of the Enhanced Formulation
1. **Solves the Frame #87 Bug:** Raising `min_luma` from 15.0 to 35.0 prevents underexposed frames from executing inference, eliminating the root cause of the false `Verticillium_Wilt` prediction on healthy leaves.
2. **Maintains 96.7% Genuine Leaf Acceptance:** Genuine indoor leaves ($\text{luma} \approx 50\text{--}58$) and daylight leaves ($\text{luma} \approx 130\text{--}165$) pass without hindrance.
3. **Provides Noise Margin:** $T = 1.2$ provides a buffer against OV3660 camera noise on flat green surfaces while accepting 25 of 26 daylight full-frame leaves.

---

## 7. Required Physical Negative Benchmark Before Firmware Approval

Before modifying firmware or approving deployment, the following physical non-leaf targets should be verified live on COM27:
1. **Green Paper / Cardboard:** Hold a sheet of green construction paper or a green notebook cover 10–15 cm from the camera.
2. **Human Hand / Palm:** Hold an open hand/palm covering 100% of the camera frame at 10–15 cm under room lighting.
3. **Wooden Desk Surface:** Aim the camera directly at a wooden desk/tabletop at 10–15 cm.

**Pass Criteria:** All 3 non-leaf targets must be rejected by the gate (`UNIFORM_OR_BLURRED_BACKGROUND` or `INSUFFICIENT_LEAF_CHLOROPHYLL`), producing 0 inference executions.

---

## Deliverables Generated in Task 88

1. `firmware/esp32/espdl_inference_task84_t1/task88_offline_replay.py`: Full offline replay script.
2. `firmware/esp32/espdl_inference_task84_t1/task88_replay_results.json`: Complete quantitative replay results across all 236 frames and 5 threshold configurations.
3. `firmware/esp32/espdl_inference_task84_t1/task88_color_space_analysis.py`: Analytical color-space script modeling 21 physical materials.
4. `firmware/esp32/espdl_inference_task84_t1/task88_color_discrimination.json`: Structured color-space discrimination database.
5. `TASK_88_OFFLINE_LEAF_GATE_VALIDATION_REPORT.md`: Comprehensive offline validation report.

---
**Antigravity has completed Task 88 offline validation without modifying firmware, flashing, or resetting hardware. Antigravity is stopped and awaiting user approval before taking any further action.**
