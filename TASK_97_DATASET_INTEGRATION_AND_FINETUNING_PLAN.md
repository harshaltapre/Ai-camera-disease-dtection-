# Task 97 — Dataset Integration and Fine-Tuning Preparation Report

## Executive Summary

This report establishes the dataset integration architecture, group-aware partitioning, data leakage prevention measures, and fine-tuning specifications for optimizing the **MobileNetV3-Small** cotton leaf disease classifier.

### Key Milestones Delivered:
1. **Preservation of the Baseline**:
   - The baseline 1,373-image dataset (`datasets/processed/`) remains **100% frozen and unmodified**.
   - Original validation split (207 images) and test split (207 images) remain completely isolated.
   - Original FP32 checkpoint (`model_training/outputs/mobilenet_v3_small_best.pt`, SHA-256 `af830de18e...`) and Candidate T1 INT8 (`168b08e6f0...`) remain untouched.
2. **Selective Group-Aware Partitioning of SAR-CLD-2024**:
   - The 507 verified field images were partitioned into two non-overlapping subsets using sequential group blocking to prevent intra-specimen cross-contamination:
     - **Expanded Training Pool**: **355 field images** (175 `Bacterial_Blight`, 180 `Healthy_Leaf`).
     - **Independent External Field Evaluation Set**: **152 field images** (75 `Bacterial_Blight`, 77 `Healthy_Leaf`).
3. **Structured Manifests Created**:
   - `datasets/metadata/train_expanded_manifest.csv`: Catalogs the composite training corpus (959 original train images + 355 SAR-CLD-2024 field images = **1,314 training images**) alongside explicit frozen validation and test references.
   - `datasets/metadata/external_field_eval_manifest.csv`: Catalogs the **152 independent field evaluation images** quarantined strictly for out-of-distribution generalization testing.
4. **Targeted Fine-Tuning Strategy Designed**:
   - Architecture: **MobileNetV3-Small** (preserving model topology and ESP-DL INT8 layout).
   - Augmentation: Scale jittering and random cropping ($[0.5, 1.0]$) to resolve the OV3660 close-up leaf coverage domain shift without removing localized necrotic symptoms.

---

## 1. SAR-CLD-2024 Audit & Group-Aware Partitioning

### 1.1 Dataset Provenance & Independence
- **Source**: *SAR-CLD-2024* (Mendeley Data DOI `10.17632/b3jy2p6k8w.2`, CC BY 4.0).
- **Physical Characteristics**: High-resolution ($800 \times 800$), smartphone-captured live field foliage from the National Cotton Research Institute (Gazipur, Bangladesh).
- **Partitioning Rationale**: In field image capture, consecutive image IDs often represent multiple photographs taken of the same plant or plot during a single session. To prevent intra-session data leakage between training and testing, sequential block partitioning (70% early sequence for training, 30% late sequence for external testing) was enforced:

| Class | Total Extracted | Training Subset (70%) | External Field Eval Subset (30%) |
| :--- | :---: | :---: | :---: |
| **Bacterial_Blight** | 250 | 175 (`BBC00001` .. `BBC00175`) | 75 (`BBC00176` .. `BBC00250`) |
| **Healthy_Leaf** | 257 | 180 (`HL00001` .. `HL00180`) | 77 (`HL00181` .. `HL00257`) |
| **TOTAL** | **507** | **355** | **152** |

---

## 2. Dataset Split & Leakage Verification Report

### 2.1 Cross-Split Leakage Prevention Matrix
1. **Validation & Test Integrity**:
   - `datasets/processed/val/` (207 images) contains 0 external images and 0 augmented images.
   - `datasets/processed/test/` (207 images) contains 0 external images and 0 augmented images.
   - **Both splits are 100% frozen as immutable baselines.**
2. **External Evaluation Independence**:
   - The 152 images in `datasets/metadata/external_field_eval_manifest.csv` will **never** be passed to `DataLoader(train=True)` or subjected to data augmentation. They serve exclusively as a secondary out-of-distribution benchmark.
3. **Training Corpus Composition**:
   - Total base training images: 959 (original) + 355 (SAR-CLD-2024) = **1,314 images**.
   - Class representation in expanded training set:
     - `Alternaria_Leaf`: 121 (original)
     - `Bacterial_Blight`: 152 (original) + 175 (external) = **327**
     - `Fusarium_Wilt`: 235 (original)
     - `Healthy_Leaf`: 233 (original) + 180 (external) = **413**
     - `Verticillium_Wilt`: 218 (original)

---

## 3. Fine-Tuning Pipeline Configuration (Proposed for Task 98)

```python
# Fine-Tuning Hyperparameters for MobileNetV3-Small
training_config = {
    "model_architecture": "mobilenet_v3_small",
    "pretrained_weights": "model_training/outputs/mobilenet_v3_small_best.pt", # Existing FP32 checkpoint
    "num_classes": 5,
    "input_resolution": (224, 224),
    "batch_size": 32,
    "epochs": 25,
    "base_learning_rate": 1e-4,              # Conservative rate to preserve backbone features
    "min_learning_rate": 1e-6,
    "optimizer": "AdamW",
    "weight_decay": 1e-4,
    "lr_scheduler": "CosineAnnealingLR",
    "loss_function": "CrossEntropyLoss(label_smoothing=0.05)",
    
    # Preprocessing & Augmentation Pipeline
    "augmentation": {
        "random_resized_crop": {
            "size": 224,
            "scale": (0.50, 1.00),          # Teaches model to classify close-up leaves (80-100% FOV)
            "ratio": (0.85, 1.15)
        },
        "random_horizontal_flip": {"p": 0.5},
        "random_vertical_flip": {"p": 0.5},
        "random_rotation": {"degrees": 25},
        "color_jitter": {
            "brightness": 0.15,             # Simulates varying ambient field lighting
            "contrast": 0.15,
            "saturation": 0.10,
            "hue": 0.05
        },
        "normalization": {
            "mean": [0.485, 0.456, 0.406],  # Standard ImageNet normalization matching ESP32 firmware
            "std":  [0.229, 0.224, 0.225]
        }
    }
}
```

### Pathological Preservation:
- The minimum crop scale is restricted to **$0.50$** (preventing crops from zooming into an uninformative sub-region of a leaf without necrotic lesions or veins).
- Color jitter is tightly constrained ($\le 15\%$) to prevent distorting diagnostic chlorotic yellow halos or necrotic dark margins into unphysical hues.

---

## 4. Multi-Dataset Evaluation Protocol

When fine-tuning is executed (Task 98), the resulting model candidate will be evaluated across two independent benchmarks:

### Benchmark A: Frozen Benchmark (207 Images)
- Evaluates backwards compatibility against the original test split.
- **Criteria**:
  - Macro F1 $\ge 93.0\%$ (must not regress below the baseline FP32 score of $94.6\%$).
  - Per-class Recall $\ge 88.0\%$ across all 5 classes.
  - Zero degradation on `Alternaria`, `Fusarium`, or `Verticillium`.

### Benchmark B: External Field Benchmark (152 Images)
- Evaluates real-world field generalization on unseen in-situ camera captures.
- **Criteria**:
  - `Healthy_Leaf` Recall $\ge 90.0\%$ (must correctly classify live healthy foliage without false-positive disease triggers).
  - `Bacterial_Blight` Recall $\ge 90.0\%$ on real smartphone field photographs.
  - Healthy-to-Disease False Positive Rate $\le 5.0\%$.

---

## Restrictions & Safety Compliance
- **No training executed**: No PyTorch fine-tuning was initiated.
- **Zero Modifications to Existing Datasets**: `datasets/processed/` and raw archives remain untouched.
- **Model Checkpoints Intact**: Candidate T1 (`candidate_tqt_t1.espdl`) and FP32 checkpoints are unmodified.
- **Hardware & SD Card Untouched**: `COM27` was not flashed or reset; SD card contents were not altered.
- **Temporary Scripts Cleaned**: Temporary manifest generation scripts were safely deleted.
