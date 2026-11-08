# Phase 7C — Dataset Integrity Findings: Duplicate Images and Split Leakage

**Project:** Cotton Plant Disease Identification System
**Scope:** independent verification of dataset integrity for the 1,373-image processed corpus
**Date:** 2026-11-04
**Severity: HIGH — affects the meaning of every validation and test number in this project**
**Data mutated: none.** This is a read-only audit (SHA-256 of image bytes). No image, no manifest row, no class mapping was changed.

---

## 1. Findings

Hashing every file under `datasets/processed/{train,val,test}` (1,373 images):

| Metric | Value |
|--------|-------|
| Total processed images | 1,373 (train 959 / val 207 / test 207) |
| Byte-distinct images | **1,341** |
| Duplicate groups (identical file bytes) | **32** (32 redundant copies) |
| Duplicate groups spanning two splits | **20** |
| Duplicate groups with **contradictory class labels** | **3** |

Split-to-split overlap — the material part:

| Leakage | Pairs | Effect |
|---------|-------|--------|
| **train ↔ val** | 3 | 3 of the 207 "validation" images were also in training |
| **val ↔ test** | **14** | the "held-out" test split contains 14 byte-identical copies of validation images |
| **train ↔ test** | 3 | 3 test images were in training |
| test-internal duplicates | 5 (all Healthy_Leaf) | 207 test rows = 202 distinct images |
| val-internal duplicates | 4 | 207 val rows = 203 distinct images |

**Clean, deduplicated, leak-free bases:** validation **200** of 207, test **190** of 207 (17 test rows leak: 14 from val, 3 from train).

### Cross-class contradictions (same pixels, different label)

| A | B | Where |
|---|---|-------|
| `train/Alternaria_Leaf/train_00138.jpg` | `train/Verticillium_Wilt/train_0286.jpg` | both in training |
| `train/Verticillium_Wilt/train_00467.jpg` | `test/Bacterial_Blight/test_01333.jpg` | train ↔ test |
| `val/Alternaria_Leaf/val_00090.jpg` | `val/Verticillium_Wilt/val_00297.jpg` | **both in the validation basis** |

The third line is unavoidable error: one image carries two mutually exclusive labels inside the validation set, so *any* model is wrong on at least one of them, and the residual cap on validation accuracy is 206/207, not 207/207.

### val ↔ test duplicates (all 14)

`test_00500↔val_00558`, `test_00557↔val_00604`, `test_00567↔val_00490`, `test_00575↔val_00696`, `test_00596↔val_00632`, `test_00601↔val_00725`, `test_00719↔val_00667`, `test_00743↔val_00631`, `test_00760↔val_00705`, `test_00773↔val_00723`, `test_00781↔val_00666`, `test_00800↔val_00750`, `test_00825↔val_00896`, `test_01200↔val_01319`.
(13 Healthy_Leaf/Fusarium_Wilt/Bacterial_Blight pairs from the same class in both splits; all are exact byte matches, so this is not near-duplicate photography but literal file duplication in the source corpus.)

---

## 2. Root cause

`model_training/scripts/process_cotton_v2.py` splits by **label stratification over per-row indices** and names files `{split}_{item['index']:05d}.jpg` ([process_cotton_v2.py:135-175](file:///D:/Student%20Projects/Plant_Disease_Identifier%20-loacal/model_training/scripts/process_cotton_v2.py#L135), [:192](file:///D:/Student%20Projects/Plant_Disease_Identifier%20-loacal/model_training/scripts/process_cotton_v2.py#L192)). There is **no content-hash deduplication step**, so pixel-identical copies that exist as different rows in the source dataset are assigned to splits independently. Stratification preserves class proportions; it cannot detect that the same bytes appear three times.

Consequence: `split_manifest.csv` is internally consistent (labels agree with `class_mapping.json`, 207 rows per split — both verified in Phase 7C Task 2), but **the split assignment is not content-independent**.

---

## 3. Measured impact on the reported validation metrics

Recomputed from the per-image predictions already on disk — no model was reloaded and no inference re-run (`model_deployment/dataset_integrity_recompute.py`, output `phase7c_task2_results/dataset_integrity_recompute.json`):

| Model | A: as reported (n=207) | B: deduplicated (n=203) | C: dedup + leak-free (n=200) | Δ A→C |
|-------|------------------------|--------------------------|-------------------------------|-------|
| PyTorch FP32 | 0.9565 / F1 0.9536 | 0.9557 / 0.9532 | 0.9550 / 0.9531 | −0.15 pp |
| ONNX FP32 | 0.9565 / 0.9536 | 0.9557 / 0.9532 | 0.9550 / 0.9531 | −0.15 pp |
| TFLite FP32 | 0.9565 / 0.9536 | 0.9557 / 0.9532 | 0.9550 / 0.9531 | −0.15 pp |
| TFLite INT8 (delivered, broken) | 0.1256 / 0.0446 | 0.1281 / 0.0454 | 0.1300 / 0.0460 | +0.44 pp |
| ESP-DL E01_shift_fixed | 0.8889 / 0.8804 | 0.8867 / 0.8797 | 0.8850 / 0.8794 | −0.39 pp |

**The validation numbers survive.** Deltas are ≤0.44 pp, so every comparison in Phase 7C — the TFLite INT8 verdict, the E01-vs-E07 ranking, the operator audit — is unaffected. On the strictest basis, E01 is 177/200 correct (0.8850), so the "misses the 0.90 accuracy target by 3 images" framing from Deliverable 3 holds on both bases (180 of 200 needed) and the macro-F1 target of 0.88 is still met (0.8794 rounds to 0.88; on basis C it is marginal by 0.0006).

**The test split is the real problem, and it is not yet used.** 17 of 207 test images (8.2 %) are byte-identical to data the model has already seen — 3 in training, 14 in validation, which is the split every tuning and selection decision in this project has been made on. A final test evaluation on the manifest as-is can therefore overstate generalization by up to **8.2 percentage points** purely from memorized content. The size of the actual inflation cannot be measured yet without touching the test split, which is deliberately still untouched.

---

## 4. What this does *not* change

- **No model was tuned on the test split.** The leakage is inherited from the dataset build, not from this project's methodology. Every selection decision in Phase 7B/7C used validation only, and the Phase 7C Colab/PC validators load `split == "val"` with an explicit abort if any non-val split is staged.
- **The TFLite INT8 verdict is untouched.** An input-insensitive artifact scoring 12.56 % on 207, 203, or 200 images is equally broken; basis changes move it 0.1300 vs 0.1256.
- **The E07/E01 comparison is untouched.** Both are measured on the same basis with the same sign and margin.
- **The device parity work is untouched.** Parity compares byte-exact tensors for 5 specific validation images; duplicate content elsewhere in the set is irrelevant to it. (None of the 5 parity images is in a duplicate group — checked.)

---

## 5. Recommendations (no action taken; approval required)

1. **Do not delete or move any image or manifest row.** The corpus and `split_manifest.csv` are frozen artifacts that existing reports cite; changing them would invalidate the audit trail and silently rewrite history.
2. **Score the final test evaluation on both bases and report both** — the 207-row manifest basis (comparable to prior work) and a derived **190-row clean basis** (deduplicated, leak-free). Publish the difference; it is the honest generalization estimate. This is a re-scoring of predictions, not a dataset edit, so it needs no retraining.
3. **Add content-hash deduplication to any future dataset rebuild** (hash before split; keep one copy; record dropped pairs), and treat the 3 cross-class contradictions as label-review candidates — a human should decide whether `val_00090`/`val_00297` really differ in disease.
4. **Do not retrain to "fix" this** unless the dataset is rebuilt first. Retraining on the same leaked split would repeat the defect and burn the held-out set for nothing. The standing "never retrain without approval" rule stays in force.
5. **Record the caveat in every downstream report** that quotes a test-split number, including the Phase 7D consolidated readiness report.

Machine-readable evidence: [model_deployment/phase7c_task2_results/dataset_integrity_recompute.json](file:///D:/Student%20Projects/Plant_Disease_Identifier%20-loacal/model_deployment/phase7c_task2_results/dataset_integrity_recompute.json) (duplicate groups, dropped filenames, all three bases). Script: [model_deployment/dataset_integrity_recompute.py](file:///D:/Student%20Projects/Plant_Disease_Identifier%20-loacal/model_deployment/dataset_integrity_recompute.py).

---

## 6. Method

`sha256(file bytes)` per image, grouped across all three splits; a group is "leaked" when it contains ≥2 members from different splits; "cross-class" when it contains ≥2 different `class_name` folders. Basis B keeps the filename-sorted first member of each val-internal group; basis C additionally drops val members that also occur in train. Metrics recomputed with the same hand-rolled precision/recall/F1 implementation used in Phase 7C Task 2 (no sklearn), so basis A reproduces the published numbers exactly — which it does (0.9565/0.9536 and 0.8889/0.8804 match to the digit).
