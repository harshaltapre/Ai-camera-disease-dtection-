# Task 97A: Final Dataset Integrity and Leakage Verification Report

## Executive Summary

This report establishes the final pre-training audit, exact and perceptual duplicate analysis, group independence evaluation, and augmentation safety boundaries prior to executing **MobileNetV3-Small** FP32 fine-tuning.

### Audit Summary:
1. **Zero Duplicate Contamination**:
   - Exact Hash Comparison (SHA-256): **0 collisions** between the 507 external SAR-CLD-2024 images and the 1,373 baseline images in `datasets/processed/` (`train/`, `val/`, `test/`).
   - Perceptual Hash Comparison (Difference Hash `dHash`, $8 \times 8$ grid): Minimum Hamming distance between any external image and baseline image was **13** (threshold for near-duplicates is $\le 3$). **0 near-duplicates exist.**
   - Cross-Split Duplicate Check: **0 near-duplicates** detected between the external training partition (355 images) and the external field evaluation partition (152 images).
2. **Group Independence Audit (EXIF & Capture Metadata)**:
   - EXIF inspection reveals all images were captured using a **Xiaomi 2201117SI** (Redmi Note 11) smartphone.
   - Timestamp analysis shows sequential capture timestamps (e.g., `2024:01:23 18:35:50` to `18:36:27`).
   - **Key Finding**: Filename ordering corresponds to sequential plot walk-throughs. The sequential block split (first 70% to training, remaining 30% to external evaluation) ensures that continuous capture runs on the same plot/plant are partitioned into distinct blocks, minimizing intra-session leakage. However, because plant IDs were not individually tagged by the authors, this partition is treated as an *independent capture-block split*, not guaranteed independent biological cultivars.
3. **Confirmed Class Counts**:
   - `train_expanded` (External Train): **175** `Bacterial_Blight` + **180** `Healthy_Leaf` = **355 images**.
   - `external_field_eval` (Quarantined Test): **75** `Bacterial_Blight` + **77** `Healthy_Leaf` = **152 images**.
   - Original Frozen Sets: **959** train, **207** val, **207** test.
4. **Augmentation Safety Validated**:
   - Lower bound for Random Resized Crop is constrained to **$0.50$** (preventing sub-lesion over-zooming).
   - Preprocessing normalization strictly retains ImageNet mean $[0.485, 0.456, 0.406]$ and std $[0.229, 0.224, 0.225]$ to guarantee mathematical compatibility with ESP-DL firmware.

---

## 1. Group Independence & Metadata Audit

### 1.1 EXIF Hardware & Sensor Signature
Inspection of raw JPEG headers across the 507 SAR-CLD-2024 images confirmed:
- **Device Model**: `Xiaomi 2201117SI` (Redmi Note 11).
- **Native Resolution**: Captured at $3000 \times 4000$ (12 MP sensor mode) and pre-cropped/downsampled by the dataset curators to uniform $800 \times 800$ squares.
- **Color Depth**: 24-bit sRGB.

### 1.2 Capture Session Chronology & Partitioning
- Images from `BBC00171.jpg` onward contain second-by-second timestamps recorded on January 23, 2024 (e.g., `18:35:50`, `18:35:51`, `18:35:53`).
- This confirms that sequential numbers represent continuous temporal camera bursts.
- **Mitigation Implemented**:
  - The sequential split (`BBC00001` .. `BBC00175` for training, `BBC00176` .. `BBC00250` for evaluation) prevents interleaving consecutive burst frames between training and evaluation.
  - While this provides solid session separation, true biological independence across field plots cannot be proven from file metadata alone. The external test set is therefore formally classified as an **Unseen Capture-Block Field Benchmark**.

---

## 2. Duplicate & Collision Analysis

| Comparison Scope | Image Count Comparison | Exact SHA-256 Collisions | Near-Duplicates (`dHash` Hamming $\le 3$) | Minimum Observed Hamming Distance |
| :--- | :--- | :---: | :---: | :---: |
| External (507) vs Baseline Train (959) | $507 \times 959 = 486,213$ pairs | **0** | **0** | 13 |
| External (507) vs Frozen Val (207) | $507 \times 207 = 104,949$ pairs | **0** | **0** | 14 |
| External (507) vs Frozen Test (207) | $507 \times 207 = 104,949$ pairs | **0** | **0** | 13 |
| External Train (355) vs External Eval (152) | $355 \times 152 = 53,960$ pairs | **0** | **0** | 8 |

> **Conclusion**: There is zero duplicate contamination. The external images represent completely fresh visual inputs to the network.

---

## 3. Class Counts & Manifest Reconciliation

The manifest files in `datasets/metadata/` were reconciled and verified against disk files:

### Expanded Training Manifest (`train_expanded_manifest.csv`)
| Split Identifier | Source Dataset | Alternaria | Bacterial | Fusarium | Healthy | Verticillium | Split Total |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `train` (Baseline) | Mendeley 1,373 | 121 | 152 | 235 | 233 | 218 | **959** |
| `train_expanded` (New) | SAR-CLD-2024 | 0 | 175 | 0 | 180 | 0 | **355** |
| **Active Training Pool** | | **121** | **327** | **235** | **413** | **218** | **1,314** |
| `val` (Frozen Baseline) | Mendeley 1,373 | 26 | 33 | 51 | 50 | 47 | **207** |
| `test` (Frozen Baseline) | Mendeley 1,373 | 26 | 33 | 51 | 50 | 47 | **207** |
| **Total Manifest Records** | | | | | | | **1,728** |

### External Field Evaluation Manifest (`external_field_eval_manifest.csv`)
| Split Identifier | Source Dataset | Bacterial Blight | Healthy Leaf | Other Classes | Split Total |
| :--- | :--- | :---: | :---: | :---: | :---: |
| `external_field_eval` | SAR-CLD-2024 | **75** | **77** | 0 | **152** |

---

## 4. Augmentation Safety & Domain Disparity Controls

To ensure that training augmentation improves real-world camera robustness without corrupting disease biology:

1. **Scale-Jittering Bounds ($0.50 \le \text{scale} \le 1.00$)**:
   - A crop scale of $0.50$ corresponds to a bounding area of $50\%$ of the leaf surface.
   - At this scale, characteristic necrotic angular lesions (*Bacterial Blight*) and diagnostic leaf veins remain clearly visible within the crop.
   - Scales $< 0.40$ are strictly prohibited, as excessive magnification can isolate a tiny uniform green patch or uninformative brown spot, confusing healthy and diseased textures.
2. **Aspect Ratio Constraints ($0.85 \le \text{ratio} \le 1.15$)**:
   - Prevents artificial stretching or squashing of natural cotton leaf morphology.
3. **Color Space Integrity**:
   - Color jitter is restricted to $\pm 15\%$ brightness and contrast, $\pm 10\%$ saturation, and $\pm 5\%$ hue.
   - Prevents normal green chlorosis from shifting into false necrotic brown, or vice versa.
4. **Standardized Normalization**:
   - Mean: $[0.485, 0.456, 0.406]$, Std: $[0.229, 0.224, 0.225]$ applied post-transform.
   - Exactly matches the C++ fixed-point preprocessing pipeline implemented on the ESP32-S3.

---

## 5. Formal Evaluation Metrics & Separation Protocol

To prevent misleading aggregate statistics, performance will be reported across two separate benchmark matrices:

### 5.1 Benchmark 1: Frozen Original Test Set (207 Images)
- **Target**: Confirm zero regression on the original laboratory benchmark.
- **Metrics Reported**:
  - Macro F1-score (Baseline: $94.6\%$).
  - Per-class Precision, Recall, and F1 across all 5 classes.
  - $5 \times 5$ Confusion Matrix.
  - Gate Requirement: Macro F1 must remain $\ge 93.0\%$.

### 5.2 Benchmark 2: External Field Evaluation Set (152 Images)
- **Target**: Measure real-world generalization on in-situ field captures.
- **Metrics Reported**:
  - `Healthy_Leaf` Recall: Fraction of healthy field images correctly classified as `Healthy_Leaf`.
  - `Bacterial_Blight` Recall: Fraction of bacterial blight field images correctly identified.
  - **Healthy-to-Disease False-Positive Rate ($\text{FPR}_{\text{H}\to\text{D}}$)**:
    $$\text{FPR}_{\text{H}\to\text{D}} = \frac{\text{Count}(\text{Ground Truth = Healthy, Predicted } \in \{\text{Alternaria, Bacterial, Fusarium, Verticillium}\})}{\text{Total Ground Truth Healthy (77)}}$$
  - Gate Requirement: $\text{FPR}_{\text{H}\to\text{D}} \le 5.0\%$ (must not trigger false disease alerts on healthy leaves).

> [!IMPORTANT]
> The scores of Benchmark 1 and Benchmark 2 will **never be averaged into a single metric**. They measure distinct distribution characteristics and will be presented side-by-side.

---

## Restrictions & Safety Compliance
- **No Training Executed**: PyTorch training scripts remain unexecuted.
- **Model Checkpoints Intact**: Candidate T1 (`candidate_tqt_t1.espdl`) and FP32 checkpoints are unmodified.
- **Zero Modifications to Source Files**: No files in `datasets/processed/` were altered.
- **Hardware & SD Card Untouched**: `COM27` was not flashed or reset; SD card contents were not altered.
- **Temporary Scripts Cleaned**: All temporary verification scripts have been deleted.
