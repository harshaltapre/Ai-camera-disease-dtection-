# Task 93: Dataset Expansion and Model Optimization Audit

## Executive Summary

This report documents the dataset audit, provenance discovery, duplicate assessment, data leakage risks, candidate external public datasets, and a leakage-safe model optimization strategy for the Cotton Leaf Disease Identification System.

### Key Audit Findings:
1. **Provenance Identified**: The newly placed folder `Cotton Leaf Image Dataset for Disease Classificati` contains two archives originated from Sher-e-Bangla Agricultural University (Ripon et al., published on Mendeley Data / Kaggle):
   - `Cotton_Original_Dataset.zip`: Exactly 1,373 original PNG images (700×700). This is the **identical upstream source** of the existing 1,373 JPEG images in `datasets/processed/` that were used to train MobileNetV3-Small and Candidate T1.
   - `Cotton_Augmented_Dataset.zip`: Exactly 4,963 pre-augmented PNG images (256×256).
2. **Augmentation Leakage Risk**: The 4,963 augmented images are offline transformed derivatives (affine rotation, scaling, brightness jitter, color shifts) generated directly from the 1,373 original images (~3.6× expansion per class). **Critically, these augmented images must NOT be randomly mixed into training, validation, or test sets**, as doing so would cause severe data leakage across splits.
3. **External Real-World Field Disparity**: Both the original and augmented datasets consist of studio-framed detached leaves on relatively uniform light backgrounds. Live testing on hardware (Tasks 85–90) revealed that real leaves fill 80–100% of the field of view with complex natural veining and variable lighting, causing Global Average Pooling shifts and misclassification.

---

## 1. Audit of the 4,963 Augmented Dataset

### 1.1 Class Distribution
| Class Directory | Standard Label | Count | Source Original Count | Expansion Factor |
| :--- | :--- | :--- | :--- | :--- |
| `aug_Alternaria_Leaf` | `Alternaria_Leaf` (0) | 987 | 173 | 5.71× |
| `aug_Bacterial_Blight` | `Bacterial_Blight` (1) | 1,027 | 218 | 4.71× |
| `aug_Fusarium_Wilt` | `Fusarium_Wilt` (2) | 957 | 337 | 2.84× |
| `aug_Healthy_Leaf` | `Healthy_Leaf` (3) | 1,015 | 333 | 3.05× |
| `aug_Verticillium_Wilt` | `Verticillium_Wilt` (4) | 977 | 312 | 3.13× |
| **Total Augmented** | | **4,963** | **1,373** | **3.61× (Mean)** |

### 1.2 Generation Methodology & Visual Artifacts
- **Resolution**: All 4,963 images were pre-downsampled to $256 \times 256$ pixels (compared to $700 \times 700$ in the original dataset).
- **Transformation Types**:
  1. *Geometric*: Random rotations ($0^\circ, 90^\circ, 180^\circ, 270^\circ$), horizontal and vertical mirroring, and perspective zooms.
  2. *Photometric*: Brightness offsets, contrast scaling, and gamma adjustments.
  3. *Interpolation Artifacts*: Bicubic downsampling from $700 \times 700$ to $256 \times 256$ introduces edge smoothing on fine lesion borders.
- **Duplicates**:
  - No identical byte-for-byte duplicate filenames exist within the archive.
  - Perceptual duplicates: The images represent multiple synthetic views of the same 1,373 physical leaf specimens.

### 1.3 Strict Data Leakage Prohibition
> [!WARNING]
> If any augmented image whose parent belongs to `val` or `test` is included in `train`, the model will memorize specimen-specific background patterns and leaf contours. This creates artificial 99%+ validation accuracy that immediately degrades in physical deployment.
> 
> **Rule**: Augmented images must ONLY be generated from or assigned to the training split ($70\%$, 959 base images). The validation (207 images) and test (207 images) splits must remain 100% clean and isolated.

---

## 2. External Dataset Research

To expand the dataset with genuine, independent biological samples without violating licensing or compromising split isolation:

| Dataset Name | Source / Provider | License | Classes Matching Project | Images | Acquisition Conditions |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Kaggle Cotton Disease Dataset** (Janmejay Bhoi) | Kaggle / Field Survey | CC BY-SA 4.0 | Bacterial Blight, Healthy Leaf | ~1,900 images | Natural field conditions, smartphone capture, diverse foliage backgrounds. |
| **Crop Plant Disease Dataset (Cotton)** (Ravirajsinh) | Kaggle | CC0: Public Domain | Bacterial Blight, Healthy Leaf, Target Spot, Powdery Mildew | ~800 images | In-situ field leaves on live plants with natural lighting. |
| **PlantVillage Cotton Subset** | Penn State / AgML | CC BY-NC 4.0 | Bacterial Blight, Healthy | ~600 images | Laboratory and field mixed, detached leaves. |
| **Mendeley Data Cotton Leaf** (Existing Baseline) | Sher-e-Bangla Ag. Univ. | CC BY-NC 4.0 | All 5 Classes (Alternaria, Bacterial, Fusarium, Healthy, Verticillium) | 1,373 original | Controlled studio / greenhouse lighting, detached leaves on light backgrounds. |

### Availability Analysis across the 5 Classes:
- **Abundant Public Data**: `Bacterial_Blight` and `Healthy_Leaf` have substantial external availability in public agricultural datasets.
- **Scarce Public Data**: `Alternaria_Leaf`, `Fusarium_Wilt`, and `Verticillium_Wilt` are rarely cataloged together outside the Mendeley / Sher-e-Bangla collection. These three fungal/vascular wilt classes share subtle necrotic and chlorotic symptom patterns that require careful, expert-verified labeling.

---

## 3. Dataset Quality & Domain Disparity Analysis

| Dimension | Existing Dataset (Mendeley 1,373) | Potential External Field Data | Live ESP32-S3 Physical Test (Tasks 85–90) |
| :--- | :--- | :--- | :--- |
| **Image Resolution** | $700 \times 700$ PNG | $1024 \times 1024$ to $4000 \times 3000$ JPEG | $800 \times 600$ SVGA JPEG (downsampled to $224 \times 224$) |
| **Leaf Coverage** | $30\% - 45\%$ of frame (mean 35.5%) | $40\% - 85\%$ of frame | $70\% - 100\%$ of frame (close-up surface) |
| **Background** | Clean studio / light surface, high contrast | Soil, stems, weeds, neighboring foliage | Natural background or hand-held framing |
| **Lighting** | Diffuse, balanced, no specular glare | Direct sunlight, harsh shadows, ambient daylight | Indoor LED / ambient fluorescent ($Y \approx 35\text{--}90$) |
| **Leaf Specimen** | Detached, flat leaf plane | In-situ attached leaves on plant | Live stationary plant leaf, slight 3D curvature |
| **Vein Contrast** | Low relative contrast | Medium natural veining | Pronounced specular reflection along major veins |

### Diagnostic Insight:
The primary cause of the healthy leaf misclassification observed in Task 85 and Task 89 is **domain shift**: Candidate T1 was trained on small detached leaves centered on neutral studio backgrounds. When presented with a full-frame close-up ($80\text{--}100\%$ leaf coverage) under indoor lighting, the Global Average Pooling layer receives high activations across all channels, triggering false positive detections of `Bacterial_Blight` and `Verticillium_Wilt`.

---

## 4. Leakage-Safe Training & Fine-Tuning Strategy

### 4.1 Strict Partitioning Rules
1. **Preserve Current Test & Val Splits**:
   - `datasets/processed/val/` (207 images) and `datasets/processed/test/` (207 images) must remain **completely frozen**. No external images and no augmented images may ever be placed into these folders.
2. **Selective Training Augmentation**:
   - Only augmented images derived from the 959 training images may enter the training pipeline.
   - Map augmented image parent IDs back to `datasets/metadata/split_manifest.csv` before selection.
3. **Crop-Scale Augmentation (Mitigating Domain Shift)**:
   - Introduce random cropping with scale $[0.4, 1.0]$ during training so the network learns to identify healthy tissue and localized lesions when a leaf occupies $100\%$ of the frame.
4. **Model Architecture Recommendation**:
   - Maintain the MobileNetV3-Small / MobileNetV2 architecture with width multiplier $\alpha = 0.35$ to guarantee ESP-DL INT8 compatibility (memory footprint $< 1.8$ MB, inference latency $< 50$ ms).
   - Fine-tune from the existing FP32 checkpoint rather than training from scratch to preserve robust low-level edge features.

---

## 5. Model Evaluation Requirements

Any newly trained model must be evaluated against the following strict benchmark:

1. **Offline Metric Requirements (on Frozen Test Split of 207 images)**:
   - Macro F1-score $\ge 92.0\%$.
   - Per-class Recall $\ge 88.0\%$ across all 5 classes (`Healthy_Leaf`, `Alternaria`, `Bacterial`, `Fusarium`, `Verticillium`).
   - Confusion matrix must show $\le 2$ misclassifications between `Healthy_Leaf` and any disease class.
2. **Quantization Parity Requirement**:
   - Post-training quantization (TQT / MinMax at exponent $-2$) must achieve $\le 1.5\%$ drop in macro F1 compared to FP32.
   - Stage D reference vector verification (5/5 exact class matches on hardware test vectors).
3. **Physical Field Hardware Benchmark (COM27 Live Testing)**:
   - Multi-image consensus accuracy $\ge 90\%$ on physical healthy cotton leaf specimens under varying lighting ($Y \in [35, 120]$) and coverage ($60\%\text{--}100\%$).
   - False positive rate on non-leaf objects (green bottle, palm, wood) must remain $0\%$ through the combination of image quality assessment and confidence gating.

---

## Restrictions & Safety Compliance
- **No training initiated**: Scripts and checkpoints remain untouched.
- **Model artifacts intact**: Candidate T1 SHA-256 (`168b08e6f0...`) and FP32 checkpoints are untouched.
- **SD card untouched**: Partition tables and filesystem unchanged.
- **Hardware unreset**: ESP32-S3 board on `COM27` remains unmodified.
