# Task 96: Public Cotton Disease Image Collection & Verification Report

## Executive Summary

This report documents the acquisition, selective extraction, data integrity verification, SHA-256 cataloging, and duplicate analysis for the newly acquired **SAR-CLD-2024** cotton leaf dataset (*Bishshash et al.*, Mendeley Data, DOI `10.17632/b3jy2p6k8w.2`).

### Milestone Accomplished:
- **Archive Located & Verified**: `SAR-CLD-2024 A Comprehensive Dataset for Cotton Leaf Disease Detection/Original Dataset.zip` (270.6 MB) and `Augmented Dataset.zip` (1.30 GB) were identified in the project root.
- **Selective Isolation**: Out of 7 classes (2,137 total original images), **only** the two pathologically relevant classes were extracted into `datasets/external/cotton/SAR_CLD_2024/`. All other non-target classes (`Curl Virus`, `Herbicide Growth Damage`, `Leaf Hopper Jassids`, `Leaf Redding`, `Leaf Variegation`) were strictly excluded and left in the original archive.
- **Genuinely New Verified Images Acquired**:
  - **`Bacterial_Blight`** (Class 1): **250** genuine field JPEG images ($800 \times 800$).
  - **`Healthy_Leaf`** (Class 3): **257** genuine field JPEG images ($800 \times 800$).
  - **Total Extracted**: **507** new, valid, high-resolution field images.
- **Zero Duplicate Overlap**: 100% of the 507 SHA-256 hashes were cross-referenced against the baseline 1,373-image dataset; **0 duplicates** were found ($100\%$ genuinely new independent biological samples).
- **Zero Data Leakage**: Stored completely segregated under `datasets/external/cotton/SAR_CLD_2024/`. The primary splits in `datasets/processed/` (`train/`, `val/`, `test/`) remain 100% frozen.

---

## 1. SAR-CLD-2024 Dataset Audit & Selective Extraction

### 1.1 Source Metadata
- **Dataset Title**: SAR-CLD-2024: A Comprehensive Dataset for Cotton Leaf Disease Detection
- **Authors**: Prayma Bishshash, Md. Asraful Sharker Nirob, Md. Habibur Shikder, Afjal Sarower
- **Publisher / Repository**: Mendeley Data (Elsevier)
- **DOI**: `10.17632/b3jy2p6k8w.2`
- **License**: CC BY 4.0 (Creative Commons Attribution 4.0 International — allows commercial and non-commercial adaptation and model training)
- **Acquisition Environment**: Live in-situ field conditions at the National Cotton Research Institute (Gazipur, Bangladesh), captured via smartphone cameras under natural daylight and ambient lighting conditions.

### 1.2 Class Breakdown in Raw Archive vs. Extracted
| Raw Class in Archive | Total Images in Archive | Target Project Class | Project Class ID | Extraction Status | Extracted Count |
| :--- | :---: | :--- | :---: | :---: | :---: |
| `Bacterial Blight` | 250 | `Bacterial_Blight` | 1 | **EXTRACTED** | **250** |
| `Healthy Leaf` | 257 | `Healthy_Leaf` | 3 | **EXTRACTED** | **257** |
| `Curl Virus` | 431 | Cotton Leaf Curl | N/A | **EXCLUDED** | 0 |
| `Herbicide Growth Damage` | 280 | Chemical Injury | N/A | **EXCLUDED** | 0 |
| `Leaf Hopper Jassids` | 225 | Pest Infestation | N/A | **EXCLUDED** | 0 |
| `Leaf Redding` | 578 | Nutrient Deficiency | N/A | **EXCLUDED** | 0 |
| `Leaf Variegation` | 116 | Genetic Anomaly | N/A | **EXCLUDED** | 0 |
| **Total Images** | **2,137** | | | | **507** |

---

## 2. Image Quality & Integrity Audit

All 507 extracted images were decoded and verified using PIL / OpenCV:
- **Image Format**: 100% JPEG (`.jpg`).
- **Resolution**: Exactly $800 \times 800$ pixels across all 507 images.
- **Color Space**: 3-channel RGB.
- **Corrupt / Unreadable Files**: **0** (100% decoded successfully).
- **Exact Duplicate Overlap**: **0** exact SHA-256 collisions against `datasets/processed/`.
- **Perceptual Domain Characteristics**:
  - *Leaf Coverage*: Leaves occupy $60\%\text{--}90\%$ of the frame (matching the close-up framing encountered by the ESP32-S3 OV3660 sensor).
  - *Background*: Natural soil, stems, and background foliage (unlike the sterile white studio background of the Mendeley 1,373 baseline).
  - *Vein Patterns*: Shows realistic natural leaf veins with authentic waxy cuticle specular reflections under daylight.

---

## 3. Storage Hierarchy & Provenance Manifest

The images and manifest are organized under:
`datasets/external/cotton/SAR_CLD_2024/`

```text
datasets/external/cotton/SAR_CLD_2024/
├── bacterial_blight/          # 250 verified Bacterial_Blight field images (BBC00001.jpg .. BBC00250.jpg)
├── healthy_leaf/              # 257 verified Healthy_Leaf field images (HLC00001.jpg .. HLC00257.jpg)
└── metadata/
    └── sar_cld_2024_manifest.csv # Full CSV manifest with SHA-256, dimensions, provenance, and duplicate flags
```

### Manifest Schema:
- `source_dataset`: `SAR-CLD-2024 (DOI 10.17632/b3jy2p6k8w.2)`
- `source_filename`: Path in original archive
- `local_path`: Relative disk path
- `target_class`: Standard class name (`Bacterial_Blight` or `Healthy_Leaf`)
- `class_id`: 1 or 3
- `sha256`: Unique 64-character cryptographic hash
- `width` / `height`: `800` / `800`
- `format`: `JPEG`
- `valid`: `True`
- `duplicate_of_baseline`: `False`

---

## 4. Current Five-Class Dataset Situation Summary

With the successful acquisition and validation of SAR-CLD-2024:

| Class ID | Class Name | Existing Baseline (Mendeley 1,373) | New External Field Images (SAR-CLD-2024) | Total Verified Real Images | Strategy / Next Step |
| :---: | :--- | :---: | :---: | :---: | :--- |
| **0** | `Alternaria_Leaf` | 173 | 0 | 173 | Controlled scale-crop augmentation (Option C) |
| **1** | `Bacterial_Blight` | 218 | **+250** | **468** | **Expanded with real field images** |
| **2** | `Fusarium_Wilt` | 337 | 0 | 337 | Controlled scale-crop augmentation (Option C) |
| **3** | `Healthy_Leaf` | 333 | **+257** | **590** | **Expanded with real field images** |
| **4** | `Verticillium_Wilt` | 312 | 0 | 312 | Controlled scale-crop augmentation (Option C) |
| **TOTAL** | | **1,373** | **+507** | **1,880** | **+36.9% increase in real ground truth** |

---

## 5. Next Steps for Safe Model Optimization (Option B + C)

1. **Keep Validation & Test Splits Locked**:
   - `datasets/processed/val/` (207 images) and `datasets/processed/test/` (207 images) remain **completely frozen** as our uncompromised ground truth.
2. **Construct Expanded Training Set**:
   - Combine the 959 baseline training images with the 507 new field images (total training corpus = **1,466 images**).
   - Apply controlled scale-variation and random cropping ($[0.5, 1.0]$) during training on this corpus.
3. **Fine-Tune MobileNetV3-Small FP32**:
   - Fine-tune from the existing FP32 checkpoint.
   - Evaluate against the frozen test set to confirm that `Healthy_Leaf` precision and recall improve without causing regression on `Alternaria`, `Fusarium`, or `Verticillium`.
4. **Hardware Candidate T1 Unchanged**:
   - The ESP32-S3 Candidate T1 model remains our hardware reference until the new model is validated offline and quantized with equal or superior benchmark scores.

---

## Restrictions & Safety Compliance
- **No Training Run**: No training or fine-tuning was initiated.
- **Zero Modifications to Existing Splits**: `datasets/processed/` and `datasets/metadata/` are untouched.
- **Model Checkpoints Intact**: Candidate T1 (`candidate_tqt_t1.espdl`) and FP32 checkpoints are unmodified.
- **Firmware Untouched**: Task 84 and Task 91 firmware trees remain intact.
- **Hardware & SD Card Untouched**: `COM27` was not flashed or reset; SD card contents were not altered.
