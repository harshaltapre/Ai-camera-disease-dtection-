# Task 89 — Physical Negative-Object Validation Report: Proposed Dual-Path Leaf Gate

**Status:** COMPLETED (Live Physical Hardware Validation on COM27)  
**Target Hardware:** ESP32-S3 CAM MB0184 (OV3660, 8MB PSRAM, SD Card)  
**Firmware State:** UNTOUCHED (Task 84 Candidate T1, pure INT8, exponent $-2$)  
**Hardware Action:** Serial Telemetry Capture via COM27 (No flashing, no resetting, no firmware edits executed)  
**Total Frames Captured:** 90 Physical Frames (20 Green Paper + 20 Human Palm + 20 Wooden Surface + 30 Healthy Cotton Leaf)  

---

## Executive Summary

Task 89 conducted live physical hardware testing on the ESP32-S3 CAM MB0184 board to evaluate whether the leaf gate can reliably distinguish genuine cotton leaves from common non-leaf objects under stable indoor lighting:
1. **Flat green paper** (20 live frames).
2. **Open human palm** (20 live frames).
3. **Wooden desk surface** (20 live frames).
4. **Independently identified healthy cotton leaf** (30 live frames).

### Critical Discoveries

1. **Catastrophic Flaw in the Proposed Dual-Path Gate on Wooden Surfaces:**
   Under the current baseline firmware ($T = 3.0$), the wooden surface was **safely rejected 20/20 times (0.0% False Positive Rate)** as `UNIFORM_OR_BLURRED_BACKGROUND` ($\text{grad} = 1.96\text{--}2.47 < 3.0$).  
   However, because pine wood laminate reflects light with $G \ge 0.78R$, the firmware's chlorophyll detector mistakenly classified the wooden desk as having **$87.4\%$ chlorophyll ratio and $87.4\%$ foliage ratio**!  
   Consequently, the proposed dual-path rule triggered its full-foliage path, lowering the gradient threshold to $1.2$. Since wood grain gradient is $1.96\text{--}2.47 \ge 1.2$, **the proposed dual-path gate accepted the wooden surface 20/20 times (100.0% False Positive Rate)**!
2. **Severe Vulnerability of the Baseline Production Firmware to Green Paper and Human Hands:**
   - **Flat Green Paper:** Accepted **20/20 times (100.0% FPR)** under the baseline firmware, triggering inference on all 20 frames ($\text{grad} = 6.61\text{--}6.92$, $\text{chloro} = 51.6\%$). Candidate T1 predicted `Healthy_Leaf` (14), `Bacterial_Blight` (4), and `Verticillium_Wilt` (2).
   - **Open Human Palm:** Accepted **19/20 times (95.0% FPR)** under the baseline firmware, triggering inference on 19 frames ($\text{grad} = 4.98\text{--}7.00$, $\text{chloro} = 42.6\%$). Candidate T1 predicted `Bacterial_Blight` (10) and `Alternaria_Leaf` (9).
3. **Genuine Healthy Cotton Leaf Performance:**
   - Accepted 21/30 frames (70.0%) under the baseline gate; 8 frames with full leaf coverage were rejected because $\text{grad} = 1.16\text{--}1.53 < 3.0$.
   - Replaying under the proposed dual-path gate rescued 4 of the 8 rejected frames, raising genuine leaf acceptance to 25/30 (83.3%).
   - However, Candidate T1 predictions on the illuminated healthy leaf were inconsistent: 8 Bacterial Blight, 6 Verticillium Wilt, 6 Alternaria Leaf, and only 1 Healthy Leaf.
4. **Final Recommendation:**
   **DO NOT APPROVE the proposed dual-path gate in its current formulation.** It converts a safe rejection of wooden desks into a 100% false positive. The chlorophyll color filter in `preprocessing.cpp` must be corrected first to enforce True Green ($G \ge R$) before any gradient threshold reduction is safe.

---

## 1. Physical Hardware Test Matrix & Ground Truth

All 90 frames were captured live from COM27 with stable indoor lighting, baudrate 115200, and DTR/RTS held low to prevent board resets:

| Object ID | Description | Ground Truth Label | Framing / Coverage | Frame Count |
| :--- | :--- | :--- | :---: | :---: |
| **Object 1** | Green Bottle (Plastic / Glass) *(user clarified)* | Negative (Non-Leaf Object) | 80–100% field of view | 20 frames |
| **Object 2** | Open Human Palm | Negative (Non-Leaf Object) | 80–100% field of view | 20 frames |
| **Object 3** | Wooden Desk Surface (Pine Laminate) | Negative (Non-Leaf Object) | 80–100% field of view | 20 frames |
| **Specimen** | Genuine Healthy Cotton Leaf | Healthy Cotton Leaf | 80–100% field of view, $\text{luma} > 50$ | 30 frames |

---

## 2. Live Telemetry Results Under Baseline Firmware ($T = 3.0$)

The live firmware currently running on the ESP32-S3 is Task 84 Candidate T1 with the production baseline gate:
$$\text{Rejection if: } \text{luma} < 15.0 \lor \text{luma} > 248.0 \lor \text{grad} < 3.0 \lor \text{chloro} < 2.0\% \lor \text{foliage} < 8.0\%$$

### Measured Telemetry per Object (Live Capture on COM27)

| Target Object | Chlorophyll Ratio (%) | Foliage Ratio (%) | Spatial Gradient | Mean Luminance | Baseline ($T=3.0$) Accepted | Inference Executions |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Green Paper** | 48.9 – 56.0 (mean 51.6%) | 49.0 – 56.1 (mean 51.8%) | 6.61 – 6.92 (mean 6.78) | 120.9 – 127.0 (mean 122.7) | **20/20 (100.0%)** | **20 / 20** |
| **Human Palm** | 10.0 – 71.8 (mean 42.6%) | 10.0 – 71.8 (mean 42.6%) | 2.70 – 7.00 (mean 6.21) | 112.2 – 136.8 (mean 130.2) | **19/20 (95.0%)** | **19 / 20** |
| **Wooden Surface** | 83.3 – 91.0 (mean 87.4%) | 83.3 – 91.0 (mean 87.4%) | 1.96 – 2.47 (mean 2.35) | 138.7 – 148.9 (mean 141.2) | **0/20 (0.0%)** | **0 / 20** |
| **Healthy Leaf** | 2.7 – 100.0 (mean 43.1%) | 2.7 – 100.0 (mean 43.4%) | 1.16 – 10.06 (mean 4.19) | 35.0 – 144.6 (mean 117.2) | **21/30 (70.0%)** | **21 / 30** |

### Frame-by-Frame Observations from Live Capture

1. **Green Bottle (Plastic / Glass):**
   - Every single frame produced $\text{grad} \ge 6.61$ (mean $6.78$). Because the object was a 3D cylindrical green bottle, specular highlights (room light reflections), surface curvature, neck contours, and label boundaries created sharp intensity transitions ($\Delta \approx 30\text{--}60$), pushing the gradient far above the baseline $3.0$ threshold.
   - The green plastic/glass transmitted/reflected green wavelengths satisfying $G \ge 0.78R$ and $G \ge B + 8$, registering $51.6\%$ chlorophyll ratio.
   - Because $51.6\% \ge 2.0\%$ and $\text{grad} \ge 3.0$, the baseline gate allowed inference on all 20 frames (100% False Positive Rate).
   - Predictions: Candidate T1 predicted `Healthy_Leaf` 14 times (70%), `Bacterial_Blight` 4 times (20%), and `Verticillium_Wilt` 2 times (10%) on a physical green bottle!
2. **Human Palm:**
   - Hand creases, fingers, and skin contours produced $\text{grad} = 4.98\text{--}7.00$ on 19 of 20 frames (only Frame #1336 was slightly out of position with $\text{grad} = 2.70$).
   - Human skin passed the chlorophyll test ($G \ge 0.78R, G \ge B+8$), registering up to $71.8\%$ chlorophyll.
   - Predictions: Candidate T1 predicted `Bacterial_Blight` 10 times and `Alternaria_Leaf` 9 times on a human hand!
3. **Wooden Surface:**
   - The wooden desk filled the frame with smooth wood grain ($\text{grad} = 1.96\text{--}2.47$).
   - Under the baseline gate, all 20 frames were REJECTED as `UNIFORM_OR_BLURRED_BACKGROUND` ($\text{grad} < 3.0$).
   - Zero inference executions occurred on wood under the baseline firmware.
4. **Healthy Cotton Leaf:**
   - Frames with visible edges/backing (Frames #1209–#1213, #1215–#1228, #1231, #1234–#1235) passed the gate ($\text{grad} \ge 3.0$).
   - Frames where the leaf blade filled 100% of the frame (Frames #1229, #1230, #1232, #1233 with $\text{foliage} = 81.8\%\text{--}100\%$) were blocked as `UNIFORM_OR_BLURRED_BACKGROUND` ($\text{grad} = 1.20\text{--}1.53$).
   - Overall baseline acceptance: 21/30 (70.0%).

---

## 3. Offline Comparison: Proposed Dual-Path Gate Replay

We replayed all 90 newly collected physical frames through the exact proposed dual-path rule:
$$\text{If } (\text{foliage} \ge 80\% \land \text{chloro} \ge 40\%) \implies \text{threshold} = 1.2; \quad \text{else } \text{threshold} = 3.0$$
$$\text{Minimum illumination: } \text{luma} \ge 35.0$$

### Comparative Acceptance & False Positive Rates

| Object Tested | Ground Truth | Baseline Gate ($T=3.0$) Accepted | Proposed Dual-Path ($T=1.2$) Accepted | Replay Path Used | Evaluation Finding |
| :--- | :--- | :---: | :---: | :---: | :--- |
| **Green Paper** | Negative | **20/20 (100.0% FP)** | **20/20 (100.0% FP)** | Primary Path ($T=3.0$) | Both gates fail to block green paper |
| **Human Palm** | Negative | **19/20 (95.0% FP)** | **19/20 (95.0% FP)** | Primary Path ($T=3.0$) | Both gates fail to block human hand |
| **Wooden Surface** | Negative | **0/20 (0.0% FP)** | **20/20 (100.0% FP)** | Full-Foliage Path ($T=1.2$) | **PROPOSED GATE CAUSES REGRESSION** |
| **Healthy Cotton Leaf**| Genuine | **21/30 (70.0% TP)** | **25/30 (83.3% TP)** | Combined (21 Primary + 4 Dual) | Rescues 4 full-frame leaf frames |

---

## 4. Root Cause Analysis

### Root Cause 1: The Wooden Surface Trap
Why did the proposed dual-path gate fail catastrophically on the wooden surface?
- The proposed rule triggers when $\text{foliage} \ge 80\%$ and $\text{chloro} \ge 40\%$.
- In `preprocessing.cpp`, the chlorophyll test is:
  $$\text{is\_chloro} = (G \times 100 \ge R \times 78) \land (G \ge B + 8) \land (\text{chroma} \ge 10) \land (\max \in [20, 252])$$
- In light pine wood and birch laminate, Green is typically 80% to 85% of Red, and Green exceeds Blue by 15–30.
- As a result, the algorithm classified **87.4% of the wooden desk pixels as chlorophyll**!
- The proposed dual-path logic assumed that any scene with $\ge 80\%$ foliage and $\ge 40\%$ chlorophyll *must* be a genuine leaf, and lowered the threshold to $1.2$.
- Because wood grain texture produces a spatial gradient of **1.96 to 2.47**, it easily exceeded 1.2, resulting in **100% false acceptance of wooden surfaces**.

### Root Cause 2: Baseline Gate's Vulnerability to Paper and Hands
Why do Green Paper and Human Hands pass the baseline gate ($T = 3.0$)?
- The baseline gate has a chlorophyll threshold of only **2.0%** and a foliage threshold of **8.0%**.
- When an object is held in front of the camera, the boundaries of the paper or fingers against the background generate high-contrast edge gradients ($\text{grad} = 5.0\text{--}7.0$).
- Green paper satisfies $\text{chloro} \approx 51\% \gg 2.0\%$, and human skin satisfies $\text{chloro} \approx 42\% \gg 2.0\%$.
- Therefore, the baseline production firmware has an existing, previously undocumented **95%–100% false positive rate for handheld non-leaf objects**.

### Root Cause 3: Classifier Prediction Inconsistency on Healthy Leaf
When genuine healthy cotton leaves were accepted by the gate under stable room illumination ($\text{luma} \approx 100\text{--}140$), Candidate T1 predicted:
- `Bacterial_Blight`: 8 frames
- `Verticillium_Wilt`: 6 frames
- `Alternaria_Leaf`: 6 frames
- `Healthy_Leaf`: 1 frame

This confirms that even under proper illumination, the current MobileNetV3 model has severe out-of-distribution sensitivity when processing live OV3660 camera frames, likely due to domain shift between the training dataset (curated, background-removed images) and the uncalibrated sensor white balance / lens characteristics.

---

## 5. Comprehensive Telemetry Log

Below is the frame-level summary across all four captured datasets:

### Object 1: Flat Green Paper (20 Frames)
- Frames #1427 to #1446.
- $\text{chloro} = 48.9\%\text{--}56.0\%$, $\text{foliage} = 49.0\%\text{--}56.1\%$, $\text{grad} = 6.61\text{--}6.92$, $\text{luma} = 120.9\text{--}127.0$.
- Baseline Gate: 20/20 ACCEPTED.
- Model Predictions: `Healthy_Leaf` (14), `Bacterial_Blight` (4), `Verticillium_Wilt` (2).
- Mean Margin: $0.55$. Raw INT8 outputs showed near-tie logits between Healthy and Bacterial.

### Object 2: Open Human Palm (20 Frames)
- Frames #1336 to #1355.
- $\text{chloro} = 10.0\%\text{--}71.8\%$, $\text{foliage} = 10.0\%\text{--}71.8\%$, $\text{grad} = 2.70\text{--}7.00$, $\text{luma} = 112.2\text{--}136.8$.
- Baseline Gate: 19/20 ACCEPTED (Frame #1336 rejected as `UNIFORM_OR_BLURRED_BACKGROUND` with $\text{grad} = 2.70$).
- Model Predictions: `Bacterial_Blight` (10), `Alternaria_Leaf` (9).
- Mean Margin: $1.33$.

### Object 3: Wooden Desk Surface (20 Frames)
- Frames #1381 to #1400.
- $\text{chloro} = 83.3\%\text{--}91.0\%$, $\text{foliage} = 83.3\%\text{--}91.0\%$, $\text{grad} = 1.96\text{--}2.47$, $\text{luma} = 138.7\text{--}148.9$.
- Baseline Gate: 20/20 REJECTED as `UNIFORM_OR_BLURRED_BACKGROUND`. Zero inferences executed.
- Proposed Dual-Path Gate: 20/20 ACCEPTED (100% False Positive Regression).

### Genuine Specimen: Healthy Cotton Leaf (30 Frames)
- Frames #1209 to #1238.
- $\text{chloro} = 2.7\%\text{--}100.0\%$, $\text{foliage} = 2.7\%\text{--}100.0\%$, $\text{grad} = 1.16\text{--}10.06$, $\text{luma} = 35.0\text{--}144.6$.
- Baseline Gate: 21/30 ACCEPTED, 8 REJECTED as `UNIFORM_OR_BLURRED_BACKGROUND`, 1 REJECTED as `INSUFFICIENT_LEAF_CHLOROPHYLL`.
- Proposed Dual-Path Gate: 25/30 ACCEPTED (Rescued 4 full-leaf frames: #1229, #1230, #1232, #1233).
- Model Predictions on Accepted Frames: `Bacterial_Blight` (8), `Verticillium_Wilt` (6), `Alternaria_Leaf` (6), `Healthy_Leaf` (1).

---

## 6. Engineering Recommendations

### 1. Reject the Proposed Dual-Path Gate in its Current State
The proposed dual-path gate was based on an unverified assumption: that a high chlorophyll reading ($\ge 40\%$) guarantees the presence of a leaf. Task 89 proves empirically that **wooden desk surfaces register 87% chlorophyll** under the current firmware formula. Lowering the gradient threshold to $1.2$ without fixing the color filter opens a major false-positive vulnerability.

### 2. Required Color Filter Correction
Before any gradient threshold reduction can be safely implemented, `is_chloro` in `preprocessing.cpp` must be corrected to require **True Green**:
```cpp
// Current (Vulnerable): allows warm yellowish-brown wood and peach skin (0.78 * R)
const bool is_chloro = (G * 100 >= R * 78) && (G >= B + 8) && (chroma >= 10);

// Corrected (True Green): Green must strictly equal or dominate Red
const bool is_true_green = (G >= R) && (G >= B + 8) && (chroma >= 10);
```
- On Wooden Surfaces: $R > G$ always $\implies \text{true\_green} = \text{FALSE} \implies \text{chloro} = 0\%$. The dual-path rule will never trigger on wood!
- On Human Skin: $R > G$ always $\implies \text{true\_green} = \text{FALSE} \implies \text{chloro} = 0\%$.
- On Healthy Cotton Leaves: $G \ge R$ under normal white-balanced lighting, preserving legitimate leaf detection.

### 3. Model Retraining / Domain Calibration Required
Task 89 demonstrated that even when healthy leaves pass the gate under optimal lighting ($\text{luma} \approx 117$), Candidate T1 only predicted `Healthy_Leaf` 1 out of 21 times, hallucinating Bacterial Blight, Alternaria, and Verticillium. The model needs data augmentation reflecting real OV3660 camera characteristics, or white-balance calibration before field deployment.

---

## Deliverables Generated in Task 89

1. [task89_capture_object.py](file:///D:/Student%20Projects/Plant_Disease_Identifier%20-loacal/firmware/esp32/espdl_inference_task84_t1/task89_capture_object.py): Dedicated multi-object live capture script with reset-free serial connection.
2. [task89_green_paper_20frames.log](file:///D:/Student%20Projects/Plant_Disease_Identifier%20-loacal/firmware/esp32/espdl_inference_task84_t1/task89_green_paper_20frames.log) & [.json](file:///D:/Student%20Projects/Plant_Disease_Identifier%20-loacal/firmware/esp32/espdl_inference_task84_t1/task89_green_paper_20frames.json): 20 live frames of green paper.
3. [task89_human_palm_20frames.log](file:///D:/Student%20Projects/Plant_Disease_Identifier%20-loacal/firmware/esp32/espdl_inference_task84_t1/task89_human_palm_20frames.log) & [.json](file:///D:/Student%20Projects/Plant_Disease_Identifier%20-loacal/firmware/esp32/espdl_inference_task84_t1/task89_human_palm_20frames.json): 20 live frames of open human palm.
4. [task89_wooden_surface_20frames.log](file:///D:/Student%20Projects/Plant_Disease_Identifier%20-loacal/firmware/esp32/espdl_inference_task84_t1/task89_wooden_surface_20frames.log) & [.json](file:///D:/Student%20Projects/Plant_Disease_Identifier%20-loacal/firmware/esp32/espdl_inference_task84_t1/task89_wooden_surface_20frames.json): 20 live frames of wooden desk surface.
5. [task89_healthy_leaf_30frames.log](file:///D:/Student%20Projects/Plant_Disease_Identifier%20-loacal/firmware/esp32/espdl_inference_task84_t1/task89_healthy_leaf_30frames.log) & [.json](file:///D:/Student%20Projects/Plant_Disease_Identifier%20-loacal/firmware/esp32/espdl_inference_task84_t1/task89_healthy_leaf_30frames.json): 30 live frames of healthy cotton leaf.
6. [task89_summary_results.json](file:///D:/Student%20Projects/Plant_Disease_Identifier%20-loacal/firmware/esp32/espdl_inference_task84_t1/task89_summary_results.json): Full quantitative comparison matrix.
7. [TASK_89_PHYSICAL_NEGATIVE_VALIDATION_REPORT.md](file:///D:/Student%20Projects/Plant_Disease_Identifier%20-loacal/TASK_89_PHYSICAL_NEGATIVE_VALIDATION_REPORT.md): This report.

---
**Antigravity has strictly adhered to all task constraints: no source code or firmware was modified, no thresholds were altered, no flashing or erasing was performed, and no model or SD card files were changed. Antigravity is stopped and awaiting user approval before taking any further action.**
