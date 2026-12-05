# Task 95: Selective External Cotton Dataset Acquisition & Authentication Report

## Executive Summary

This report documents the verification, authentication requirements, directory isolation, and acquisition workflow for the approved external cotton disease datasets identified in Task 94.

In strict adherence to the project guidelines:
> *Never defeat or bypass an access control, permission check, credential requirement... If Kaggle authentication is unavailable, stop and report the required setup rather than attempting to bypass it.*

We investigated direct access to the approved external sources. Because official Kaggle API access requires user-level authentication credentials, Antigravity has established the segregated directory structure, verified the exact classes to acquire, and reported the straightforward credential configuration required.

---

## 1. External Dataset Authentication Audit & Status

### Source A: Janmejay Bhoi – Kaggle (`janmejaybhoi/cotton-disease-dataset`)
- **Status**: Authentication Required (`HTTP 401 / Authentication required to call the Kaggle API`).
- **Target Class for Acquisition**:
  - `fresh cotton leaf` $\implies$ **`Healthy_Leaf`** (Class 3)
- **Excluded Classes (quarantined/discarded upon download)**:
  - `diseased cotton leaf` (conflated diseases without specific labels)
  - `fresh cotton plant` (canopy view)
  - `diseased cotton plant` (canopy view)

### Source B: Ravirajsinh – Kaggle (`ravirajsinh45/crop-plant-disease-dataset`)
- **Status**: Authentication Required (`HTTP 401`).
- **Target Classes for Acquisition**:
  - `Cotton - Bacterial Blight` $\implies$ **`Bacterial_Blight`** (Class 1)
  - `Cotton - Healthy` $\implies$ **`Healthy_Leaf`** (Class 3)
- **Excluded Classes**:
  - `Aphids`, `Army worm`, `Powdery Mildew`, `Target spot`

### Source C: PlantVillage
- **Status**: **NOT DOWNLOADED** (per Task 94 verification, benchmark PlantVillage contains zero cotton images).

---

## 2. Segregated Storage Hierarchy Established

The destination hierarchy for external datasets is safely established at:
`datasets/external/cotton/`

```text
datasets/external/cotton/
├── janmejaybhoi_cotton_disease/
│   ├── fresh_cotton_leaf/              <-- Destination for verified Healthy_Leaf images
│   └── raw_download/                   <-- Temporary staging during extraction
├── ravirajsinh_cotton_plant_disease/
│   ├── bacterial_blight/               <-- Destination for verified Bacterial_Blight images
│   ├── healthy/                        <-- Destination for verified Healthy_Leaf images
│   └── raw_download/                   <-- Temporary staging during extraction
└── metadata/
    ├── external_manifest.csv           <-- To record SHA-256, source, resolution, and duplicate status
    └── class_mapping.json              <-- Formal mapping schema
```

> [!IMPORTANT]
> The primary dataset in `datasets/processed/` (1,373 stratified images in `train/`, `val/`, `test/`) remains **100% frozen, unmodified, and segregated**. No external images will be merged into the existing splits.

---

## 3. How to Enable Kaggle Dataset Acquisition

The official Kaggle CLI tool (`kaggle 2.2.5`) has been successfully installed in the Python environment. To authorize downloading the approved datasets, Kaggle requires one of the following two standard authentication methods:

### Option A: Place `kaggle.json` in User Profile (Recommended)
1. Log into your account at [kaggle.com](https://www.kaggle.com).
2. Go to **Settings** (`https://www.kaggle.com/settings/api`) and click **"Create New Token"**.
3. A file named `kaggle.json` will be downloaded.
4. Place this file in your user directory:
   `<LOCAL_USER_DIR>\.kaggle\kaggle.json`

### Option B: Set Environment Variables
Alternatively, in your PowerShell or system environment:
```powershell
$env:KAGGLE_USERNAME = "your_kaggle_username"
$env:KAGGLE_KEY = "your_kaggle_api_key"
```

Once either credential is in place, Antigravity will automatically run the selective download script, filter exclusively for the accepted classes (`fresh cotton leaf`, `Cotton - Bacterial Blight`, `Cotton - Healthy`), verify hashes, detect duplicates against the existing 1,373 images, and catalog the SHA-256 manifest.

---

## 4. Integrity and Safety Confirmation

- **No Training Performed**: Model training and fine-tuning pipelines were not touched.
- **Model Checkpoints Intact**: Candidate T1 (`candidate_tqt_t1.espdl`) SHA-256 `168b08e6f0...` and FP32 baseline checkpoints remain untouched.
- **Task 84 & Task 91 Firmware Preserved**: Source trees and binaries in `firmware/esp32/` are unmodified.
- **SD Card & COM27 Hardware Untouched**: `COM27` was neither flashed nor reset; SD card contents were not altered.
- **Zero Data Leakage**: No external files have been merged with existing processed splits.
