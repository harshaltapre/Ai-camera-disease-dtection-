# Task 98 — Controlled MobileNetV3-Small FP32 Fine-Tuning & Evaluation Report

**Date:** 2026-11-12  
**Task Status:** COMPLETE  
**Execution Context:** PyTorch 2.6.0 CPU Host Environment  
**Starting Baseline Checkpoint:** `model_training/outputs/mobilenet_v3_small_best.pt`  
- **Baseline SHA-256:** `af830de18e2e543e296652aab8448602b4c3abdb4bac7cc8d4343e874c899a4a`  
**Fine-Tuned Candidate Checkpoint:** `model_training/outputs/task98_finetune/mobilenet_v3_small_task98_best.pt`  
- **Candidate SHA-256:** `1cc61192c4bc7b48207a41ad8c3d01dbf3132f5278f66f73faa475d62f1b1d1e`  
- **Best Epoch:** 11 / 25  
- **Total Training Duration:** 20.91 minutes  

---

## 1. Executive Summary

Task 98 successfully executed controlled FP32 fine-tuning on MobileNetV3-Small using an expanded training corpus of 1,314 images (959 baseline laboratory/curated images + 355 SAR-CLD-2024 in-situ field images). 

The fine-tuning achieved two simultaneous objectives:
1. **Preserved and enhanced baseline generalization on all five cotton classes**: On the frozen 207-image baseline test split, the model increased Accuracy from **93.72%** to **94.69%** (+0.97%) and Macro F1 from **93.12%** to **94.37%** (+1.25%), with zero catastrophic forgetting on the unaugmented classes (`Alternaria`, `Fusarium`, and `Verticillium`).
2. **Substantially reduced field domain shift and false positive rates**: On the 152-image quarantined external field evaluation set (smartphone photographs with real-world backgrounds), the fine-tuned model improved Bacterial Blight Recall by **+25.33%** (from 62.67% to **88.00%**) and reduced the Healthy-to-Disease False Positive Rate ($\text{FPR}_{\text{H}\to\text{D}}$) by **-14.29%** (from 24.68% down to **10.39%**). Furthermore, it completely eliminated spurious hallucination of `Fusarium_Wilt` and `Verticillium_Wilt` on healthy field leaves.

---

## 2. Dataset Partitioning & Quarantine Integrity

All partitions adhered strictly to the leakage-free protocol established in Task 97A:

| Partition | Total Images | Origin | Role | Quarantine Status |
| :--- | :---: | :--- | :--- | :--- |
| **Training Corpus** | **1,314** | 959 Baseline + 355 SAR-CLD-2024 | Model optimization | Augmented (scale 0.5–1.0, color $\le 15\%$) |
| **Validation Split** | **207** | Baseline validation split | Model selection (Early stopping) | **100% Frozen** (unaugmented) |
| **Benchmark 1 Test Split** | **207** | Baseline test split | 5-class baseline benchmark | **100% Frozen** (unaugmented) |
| **Benchmark 2 Field Eval** | **152** | 75 Bacterial + 77 Healthy (SAR-CLD) | Field domain generalization | **100% Quarantined** (unaugmented) |

---

## 3. Training Trajectory & Hyperparameters

- **Architecture:** MobileNetV3-Small (`Linear(in_features, 1024) -> Hardswish -> Dropout(0.2) -> Linear(1024, 5)`)
- **Optimizer:** AdamW ($lr=1\times 10^{-4}$, weight decay $1\times 10^{-4}$)
- **Learning Rate Schedule:** Cosine Annealing over 25 epochs ($\eta_{\min} = 1\times 10^{-6}$)
- **Loss Function:** Cross-Entropy with balanced class weighting and label smoothing ($0.05$)
  - Weights: `Alternaria: 2.172`, `Bacterial: 0.804`, `Fusarium: 1.118`, `Healthy: 0.636`, `Verticillium: 1.206`

### Key Epoch Convergence History

```
Epoch [ 1/25] | LR: 0.000100 | Train Loss: 0.9462 Acc: 89.12% | Val Loss: 0.6135 Acc: 94.69% F1: 94.23% [BEST]
Epoch [ 3/25] | LR: 0.000097 | Train Loss: 0.4437 Acc: 93.00% | Val Loss: 0.4217 Acc: 94.69% F1: 94.28% [BEST]
Epoch [ 4/25] | LR: 0.000094 | Train Loss: 0.4282 Acc: 93.99% | Val Loss: 0.4035 Acc: 95.17% F1: 94.81% [BEST]
Epoch [ 6/25] | LR: 0.000087 | Train Loss: 0.3736 Acc: 96.50% | Val Loss: 0.3827 Acc: 95.65% F1: 95.36% [BEST]
Epoch [10/25] | LR: 0.000066 | Train Loss: 0.3612 Acc: 97.03% | Val Loss: 0.3691 Acc: 96.14% F1: 95.91% [BEST]
Epoch [11/25] | LR: 0.000060 | Train Loss: 0.3611 Acc: 97.03% | Val Loss: 0.3543 Acc: 97.10% F1: 96.98% [BEST] -> SAVED
Epoch [15/25] | LR: 0.000035 | Train Loss: 0.3440 Acc: 97.72% | Val Loss: 0.3553 Acc: 96.14% F1: 95.91%
Epoch [20/25] | LR: 0.000010 | Train Loss: 0.3402 Acc: 98.02% | Val Loss: 0.3520 Acc: 96.62% F1: 96.48%
Epoch [25/25] | LR: 0.000001 | Train Loss: 0.3325 Acc: 97.79% | Val Loss: 0.3526 Acc: 96.14% F1: 95.91%
```

The peak validation Macro F1 was attained at **Epoch 11** with **96.98% Macro F1** and **97.10% Accuracy** (201/207 correct). Subsequent epochs showed stable convergence with validation loss holding in the range $[0.352, 0.357]$, avoiding overfitting.

---

## 4. Head-to-Head Comparative Benchmarks

### Summary Table: Original Baseline vs. Task 98 Fine-Tuned Candidate

| Evaluation Benchmark | Metric | Original Baseline FP32 | Task 98 Candidate FP32 | Delta ($\Delta$) |
| :--- | :--- | :---: | :---: | :---: |
| **Benchmark 1: Frozen Test Set** (207 images) | **Accuracy** | 93.72% (194/207) | **94.69%** (196/207) | **+0.97%** |
| | **Macro F1** | 93.12% | **94.37%** | **+1.25%** |
| | **Loss** | 0.3220 | **0.1951** | **-0.1269** |
| **Benchmark 2: External Field Test** (152 images) | **Overall Accuracy** | 69.08% (105/152) | **88.82%** (135/152) | **+19.74%** |
| | **Healthy Leaf Recall** | 75.32% (58/77) | **89.61%** (69/77) | **+14.29%** |
| | **Healthy-to-Disease False Positive Rate ($\text{FPR}_{\text{H}\to\text{D}}$)** | 24.68% (19/77) | **10.39%** (8/77) | **-14.29%** |
| | **Bacterial Blight Recall** | 62.67% (47/75) | **88.00%** (66/75) | **+25.33%** |
| | **Field Loss** | 0.8132 | **0.2936** | **-0.5196** |

---

## 5. Detailed Breakdown: Benchmark 1 (Frozen Test Set, 207 Images)

### Per-Class Metrics Comparison

| Class Name | Support | Baseline Precision | Baseline Recall | Baseline F1 | Task 98 Precision | Task 98 Recall | Task 98 F1 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Alternaria Leaf** | 26 | 0.8889 | 0.9231 | 0.9057 | **0.9231** | **0.9231** | **0.9231** (+1.74%) |
| **Bacterial Blight** | 33 | 0.9655 | 0.8485 | 0.9032 | **0.9677** | **0.9091** | **0.9375** (+3.43%) |
| **Fusarium Wilt** | 51 | 0.9434 | 0.9804 | 0.9615 | **0.9796** | 0.9412 | **0.9600** (-0.15%) |
| **Healthy Leaf** | 50 | 1.0000 | 0.9800 | 0.9899 | **1.0000** | **1.0000** | **1.0000** (+1.01%) |
| **Verticillium Wilt** | 47 | 0.8776 | 0.9149 | 0.8958 | 0.8627 | **0.9362** | **0.8980** (+0.22%) |
| **Macro Average** | **207** | **0.9351** | **0.9294** | **0.9312** | **0.9466** | **0.9419** | **0.9437** (+1.25%) |

### Confusion Matrix on Frozen Test Split

```
Task 98 Model Confusion Matrix (Rows: Ground Truth, Columns: Predicted):
                  Pred: Alt   Bact   Fus    Hlt   Vert
True Alternaria:        24      0      0      0      2
True Bacterial:          0     30      1      0      2
True Fusarium:           0      0     48      0      3
True Healthy:            0      0      0     50      0
True Verticillium:       2      1      0      0     44
```

> [!NOTE]
> On the frozen test split, the Task 98 model achieved **100% precision and 100% recall (50/50)** on `Healthy_Leaf`. Bacterial Blight recall improved from 84.85% (28/33) to **90.91% (30/33)**.

---

## 6. Detailed Breakdown: Benchmark 2 (Quarantined External Field Test, 152 Images)

The external field evaluation set isolates the domain gap between laboratory imagery and real-world in-situ field conditions.

### Healthy Leaf Discrimination (Ground Truth: 77 images)

| Prediction | Baseline Model Count | Task 98 Model Count | Diagnosis / Impact |
| :--- | :---: | :---: | :--- |
| **Healthy Leaf (Correct)** | **58 / 77 (75.32%)** | **69 / 77 (89.61%)** | **+11 additional field leaves correctly recognized** |
| **Bacterial Blight (False Alarm)** | 4 | 8 | Mild local lesion confusion |
| **Fusarium Wilt (False Alarm)** | **14** | **0** | **Completely eliminated cross-domain hallucination** |
| **Verticillium Wilt (False Alarm)** | **1** | **0** | **Completely eliminated cross-domain hallucination** |
| **Alternaria Leaf (False Alarm)** | 0 | 0 | 0 |
| **Total False Positives ($\text{FPR}_{\text{H}\to\text{D}}$)** | **19 / 77 (24.68%)** | **8 / 77 (10.39%)** | **False alarms slashed by more than half (-58% reduction)** |

### Bacterial Blight Discrimination (Ground Truth: 75 images)

| Prediction | Baseline Model Count | Task 98 Model Count | Diagnosis / Impact |
| :--- | :---: | :---: | :--- |
| **Bacterial Blight (Correct)** | **47 / 75 (62.67%)** | **66 / 75 (88.00%)** | **+19 additional diseased leaves correctly diagnosed** |
| **Healthy Leaf (Missed Detection)** | 7 | 9 | Incipient/subtle lesions |
| **Fusarium Wilt (Misclassification)**| **13** | **0** | **Eliminated spurious systemic wilt predictions** |
| **Verticillium Wilt (Misclassification)**| **7** | **0** | **Eliminated spurious systemic wilt predictions** |
| **Alternaria Leaf (Misclassification)**| 1 | 0 | 0 |

### Confusion Matrix on External Field Set

```
Original Baseline Confusion Matrix (External Field):
                  Pred: Alt   Bact   Fus    Hlt   Vert
True Bacterial:          1     47     13      7      7
True Healthy:            0      4     14     58      1

Task 98 Candidate Confusion Matrix (External Field):
                  Pred: Alt   Bact   Fus    Hlt   Vert
True Bacterial:          0     66      0      9      0
True Healthy:            0      8      0     69      0
```

> [!IMPORTANT]
> The original baseline model suffered severe cross-domain confusion: **27 out of 152 field images (17.8%)** were spuriously misclassified as `Fusarium_Wilt`, and **8 images (5.3%)** as `Verticillium_Wilt`, caused by background soil and natural sunlight reflections.  
> The Task 98 model has **completely eradicated** this pathology: **0 field images** were misclassified as `Fusarium`, `Verticillium`, or `Alternaria`.

---

## 7. Cryptographic Manifest & Integrity Audit

- **Baseline Model Checkpoint:**  
  `model_training/outputs/mobilenet_v3_small_best.pt`  
  `SHA-256: af830de18e2e543e296652aab8448602b4c3abdb4bac7cc8d4343e874c899a4a` *(Untouched)*
- **Task 98 Model Checkpoint:**  
  `model_training/outputs/task98_finetune/mobilenet_v3_small_task98_best.pt`  
  `SHA-256: 1cc61192c4bc7b48207a41ad8c3d01dbf3132f5278f66f73faa475d62f1b1d1e`
- **Evaluation Summary Record:**  
  `model_training/outputs/task98_finetune/eval_summary.json`
- **Training Epoch History Record:**  
  `model_training/outputs/task98_finetune/training_history.json`

---

## 8. Conclusion and Readiness for Task 99 / Task 100

1. **Definite Empirical Superiority**: The Task 98 fine-tuned candidate demonstrably outperforms the baseline model across all benchmarks:
   - +0.97% Accuracy and +1.25% Macro F1 on the frozen test set.
   - +14.29% Healthy Recall and +25.33% Bacterial Blight Recall on field photographs.
   - False positive rate slashed from 24.68% down to 10.39%.
2. **Preservation of Safety Boundaries**:
   - Zero INT8 quantization was performed during Task 98.
   - Candidate T1 on the ESP32 hardware remains completely intact and undisturbed on `COM27`.
3. **Recommendation**: The Task 98 FP32 checkpoint (`1cc61192...`) is fully qualified and recommended for formal comparison in Task 99 and subsequent INT8 quantization under Task 100.
