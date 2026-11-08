# Phase 7C Deliverable 5: Final Model-Selection Recommendation

**Project:** Cotton Plant Disease Identification System — cotton leaf disease on Keyestudio ESP32-S3-CAM
**Board:** ESP32-S3-WROOM-1-N16R8 (16 MB flash, 8 MB octal PSRAM), OV3660, microSD
**Stack:** ESP-IDF 5.5.6 · ESP-DL 3.3.14 · ESP-PPQ 1.3.14 · MobileNetV3-Small (5 classes)
**Date:** 2026-11-04
**Status: PROVISIONAL.** Two gates are still open (§5). Nothing here is a hardware-accuracy claim.

---

## 1. Recommendation

| Rank | Model | Runtime | Role |
|------|-------|---------|------|
| **Selected (conditional)** | **E01_shift_fixed** — per-tensor w8a8 int8, SE negative-shifts fixed, **re-exported with output exponent −4** | ESP-DL 3.3.14 | primary candidate for the device |
| **Device-proven fallback** | **production `cotton_disease_espdl_w8a8_optimized`** — per-tensor w8a8 int8 | ESP-DL 3.3.14 | ships today if the E01 parity gate slips; needs the same exponent fix before any confidence is displayed |
| Rejected — needs rework, not just re-testing | `cotton_disease_int8.tflite` (delivered) | TFLite / TFLM | broken artifact, see §4 |
| Rejected for this board | E07_shift_fixed (per-channel int8, 94.69% PC) | ESP-DL | no per-channel s8 kernel on ESP32-S3 — proven on device |
| Rejected | S01 naive w16a16 (68.12%) | ESP-DL | accuracy |
| Rejected | TFLite FP32 / ONNX FP32 / PyTorch FP32 | — | not embeddable int8 paths; reference only |

**Both live candidates are per-tensor int8 ESP-DL models.** The selection between them is not yet closable because the *chosen* one has never run on the hardware and the *fallback* one has never had its PC↔device parity vector compared. That is exactly what the two gates in §5 resolve.

**Model file size was explicitly excluded as a selection criterion.** Every candidate lands in the 1.6–2.4 MB class and all of them fit; the ranking below turns on numerical faithfulness, device kernel availability, measured device execution, and defect severity — not on bytes.

---

## 2. Why ESP-DL per-tensor int8 wins the runtime question

The decisive evidence is that **this exact runtime, with this exact model family, has already executed correctly on the physical board**, while the TFLite path has never produced a trustworthy number on either PC or device.

Device evidence for the production per-tensor w8a8 model — [firmware/esp32/espdl_inference/capture_stdout.txt](file:///D:/Student%20Projects/Plant_Disease_Identifier%20-loacal/firmware/esp32/espdl_inference/capture_stdout.txt), the only fully hardware-verified inference in the project:

| Item | Measured on device |
|------|--------------------|
| Model file | `cotton_disease_espdl_w8a8_optimized.espdl`, 1,788,944 B, magic `EDL2` |
| Load | 3,550.99 ms from SD |
| I/O contract | input `[1,224,224,3]` int8 exp −6 (150,528 B) → output `[1,5]` int8 exp −6 (5 B) |
| Kernel resolution | **0** `no Conv kernel` errors (all conv/gemm kernels found) |
| Self-test | `dl::Model: Test Pass!` (model's own baked reference, max_error 0.0005) |
| Latency | 20 iterations, min 293.56 / max 293.64 / **avg 293.60 ms**, 3.4 FPS |
| Determinism | `output_variations=0`; warm-up output == final output `[-24,127,-128,-128,-6]` |
| Memory | total internal **35,680 B**, PSRAM **2,167,256 B** (parameter 1,551,504 + variable 351,232 + fbs 1,788,928 + others); free PSRAM after load 6,191,704 B |
| Camera co-existence | OV3660 init succeeds after model load; 2 × 262,144 B frame buffers allocated, free internal 268,175 B, free PSRAM 5,626,328 B |

Against that, the TFLite Micro path has: every operator present in the installed Arduino TFLM library (Deliverable 2), **but** a delivered INT8 artifact that is input-insensitive on PC, no completed device inference, and two arena sizes (256 KB, 512 KB) that crash at `AllocateTensors()` with the required size still unmeasured. Choosing it now would mean accepting a new runtime, a new op-resolver, arena tuning, a re-conversion, *and* an unresolved preprocessing contract — on top of a re-conversion whose numerical result is unknown.

---

## 3. Why E01_shift_fixed over the production model *as the primary*

| Criterion | E01_shift_fixed | production w8a8_optimized |
|-----------|-----------------|---------------------------|
| PC val accuracy (207 images) | 0.8889 (184/207) | **0.9130** |
| PC macro F1 | 0.8804 | 0.9056 |
| Agreement with PyTorch predictions | 0.9227 | not measured as a parity set |
| Known export defect (negative Mac shifts) | **fixed: 2 → 0 violations** ([phase7b_task3b/E01_shift_fixed/fix_report.json](file:///D:/Student%20Projects/Plant_Disease_Identifier%20-loacal/model_deployment/phase7b_task3b/E01_shift_fixed/fix_report.json)) | not audited at the op level |
| Output exponent | −5 (±3.97): 198/207 modelled clipped, 2 ceiling ties | −6 (±1.98): **206/207 clipped, 17 ceiling ties** — clipping confirmed on device (`127` and `−128` pins in `[-24,127,-128,-128,-6]`) |
| Device execution | **not yet run** | proven, self-test PASS |
| F1 ≥ 0.88 target | passes (0.8804) | passes (0.9056) |
| Accuracy ≥ 0.90 target | misses by 3 images | passes |

E01 is preferred as *primary* because it is the candidate this role audited and repaired at the operator level — it is the only artifact whose hardware-blocking defects were enumerated and fixed (the SE negative-shift violations) — and because its output range is already one step wider than production's. But the honest reading of this table is that **production is the stronger artifact today on PC accuracy and on the one piece of real device proof available.** That is why it is ranked as the fallback rather than discarded, and why the recommendation is provisional.

Do not read the 0.8889 vs 0.9130 gap as a quality verdict between quantization recipes: both are ~4–7 points below the FP32 checkpoint's 0.9565, and the ranking could change after the exponent −4 re-export (which can only help the argmax, never hurt it, since it removes ceiling ties).

---

## 4. Why the TFLite INT8 artifact is rejected rather than "tuned"

From Deliverable 1 ([PHASE_7C_TASK_2_TFLITE_VALIDATION_EVIDENCE.md](file:///D:/Student%20Projects/Plant_Disease_Identifier%20-loacal/model_deployment/PHASE_7C_TASK_2_TFLITE_VALIDATION_EVIDENCE.md)), on the same 207 validation images:

- Accuracy **0.1256** = exactly 26/207 = the Alternaria_Leaf support — it predicts one class for every image.
- **One distinct output vector across all 207 images** and across both candidate feeding conventions ⇒ the artifact is input-insensitive. Its 12.56% measures a broken file, not quantization loss.
- Three independent root causes: provenance mismatch (Keras-style tensor names vs the torchvision/ONNX-derived FP32 sibling — it is not a quantization of the delivered checkpoint); an internal `x/127.5 − 1` rescale that contradicts its own declared input range (any legal input maps into a 0.037-wide band → constant activations); and 51 all-zero tensors including 5 whole squeeze-excite convs with scales ~100× their siblings.
- The checked-in conversion script requested `inference_input_type = uint8`, while the delivered file is int8 with a normalized range — it was produced by an unrecorded path.

It is rejected **as delivered**. If a TFLite route is wanted later, it requires a fresh, fully recorded conversion, PC re-validation, and only then a TFLM device run — three steps, not a tuning exercise.

---

## 5. Two gates before this selection can be frozen

**Gate A — device parity for the selected candidate (blocking).**
Per Deliverable 4, no candidate has a passing PC↔device numerical parity vector. E01's run is staged and blocked only on physical actions the hardware lead/user perform: stage `candidate.espdl` (sha256 `45cff79b…`) to `/sdcard/plant_ai/model/E01_shift_fixed.espdl`, stage the five 150,528 B parity inputs, run, copy back `task3c_results.json` + `parity_raw_output.bin`, then `compare_parity.py --ref ../parity_e01/parity_pc_reference.json`. Acceptance: model loaded, `model->test()` PASS, zero `no Conv kernel` lines, input FNV-1a `0x72fb1e27` echoed, repeated inference identical, raw output matching PC `[127,−5,−128,−128,60]` within max-abs 2, predicted class 0.

**Gate B — the untouched test-split evaluation (once, at the end).**
No model may be declared final before the 207-image held-out test split is run exactly once, after all selection and tuning are complete. The split has stayed untouched through this entire phase; the parity and validation sets are all from `val`.
**Added requirement from the dataset-integrity audit** ([PHASE_7C_DATASET_INTEGRITY_FINDINGS.md](file:///D:/Student%20Projects/Plant_Disease_Identifier%20-loacal/model_deployment/PHASE_7C_DATASET_INTEGRITY_FINDINGS.md)): 17 of the 207 test rows are byte-identical to images the model has already seen (14 to validation, 3 to training), so a raw test score can overstate generalization by up to 8.2 pp. Gate B must therefore report **two** numbers on the same single inference pass — the 207-row manifest basis and the derived 190-row dedup-and-leak-free basis — with the difference published. No image or manifest row is to be deleted.

A third item is a *correction request*, not a gate this role owns: re-export E01 (and, separately, any production replacement) with **output exponent −4** — the smallest change that removes ceiling ties (0 ties vs 2 at −5, 17 at −6). That is an ESP-PPQ export-side parameter producing a **new** file; it does not modify or overwrite the existing E01/E07/production artifacts and involves **no firmware change**.

---

## 6. Conditions attached to this recommendation

1. **No hardware accuracy figure exists for the selected candidate.** All accuracies are PC validation numbers on 207 images. 293.60 ms is a real device measurement, but it belongs to the *production* model, not to E01; E01's device latency is unknown until Gate A completes.
2. **No field accuracy claim.** Real cotton-leaf testing under field conditions has not been done; validation-set images are not a substitute.
3. **Existing artifacts stay frozen.** E07_shift_fixed, E01_shift_fixed, the production `.espdl`, TFLite FP32 and TFLite INT8 files are not modified, renamed, or overwritten; the exponent −4 export is a new file.
4. **Firmware is not modified by this role.** Discrepancies are reported with evidence and a targeted correction recommendation to the hardware lead — per Deliverable 4 §9.
5. **No retraining** was performed or implied; every candidate derives from the same frozen checkpoint (sha256 `af830de1…`).
6. **Confidence values from any per-tensor int8 export must not be shown to users as calibrated probabilities** until the exponent fix lands; at −5/−6 the reported numbers are clipping artifacts, not probabilities.
7. **The validation ranking is robust to the dataset-integrity defect**, but the test split is not independent of it: recomputing every candidate on a deduplicated, leak-free validation basis (200 instead of 207 images) moves accuracy by ≤0.44 pp and changes no ranking. The same audit found 17 test rows duplicated from validation/training, which is why Gate B scores two bases. See `PHASE_7C_DATASET_INTEGRITY_FINDINGS.md`.
8. **The Gemini assistant path stays server-side** and offline-first: cloud failure must not interrupt local inference, local and cloud results are stored separately, and the UI shows agreement/disagreement rather than an averaged confidence. Model selection here changes nothing about that requirement.

---

## 7. Decision in one paragraph

Keep the embedded runtime as **ESP-DL per-tensor int8** — it is the only path with a hardware-verified, self-test-passing, 293.6 ms inference on this board, and its operator/quantization requirements are already satisfied. Freeze **E01_shift_fixed with output exponent −4** as the intended production model **only after** it produces a passing parity vector on the device; keep the **existing production `w8a8_optimized`** as the fallback that actually runs today, and raise its output exponent in a *new* export before any confidence is surfaced. **Reject the delivered TFLite INT8 artifact** — its 12.56% is an input-insensitivity measurement, not a quantization result — and reject per-channel int8 (E07) on this board because ESP-DL 3.3.14 has no per-channel s8 kernel for any of the model's 54 conv/gemm layers, which is now proven by a real device capture, not by an upstream issue reference.

---

## 8. Evidence index

| Claim | Source |
|-------|--------|
| Device-verified production inference (self-test PASS, 293.60 ms, 2,167,256 B PSRAM, zero missing kernels) | [firmware/esp32/espdl_inference/capture_stdout.txt:90-131](file:///D:/Student%20Projects/Plant_Disease_Identifier%20-loacal/firmware/esp32/espdl_inference/capture_stdout.txt#L90) |
| PC metrics for all candidates | [PHASE_7C_MODEL_COMPARISON_ESPDL_VS_TFLITE.md](file:///D:/Student%20Projects/Plant_Disease_Identifier%20-loacal/model_deployment/PHASE_7C_MODEL_COMPARISON_ESPDL_VS_TFLITE.md) §1 |
| TFLite INT8 input-insensitivity + root causes | [PHASE_7C_TASK_2_TFLITE_VALIDATION_EVIDENCE.md](file:///D:/Student%20Projects/Plant_Disease_Identifier%20-loacal/model_deployment/PHASE_7C_TASK_2_TFLITE_VALIDATION_EVIDENCE.md); raw data `phase7c_task2_results/phase7c_task2_validation_report.json` |
| TFLM operator/kernel availability | [PHASE_7C_TASK_2_OPERATOR_COMPATIBILITY_REPORT.md](file:///D:/Student%20Projects/Plant_Disease_Identifier%20-loacal/model_deployment/PHASE_7C_TASK_2_OPERATOR_COMPATIBILITY_REPORT.md) §3 |
| E07 device parity FAIL, per-channel key census, E01 run blocked | [PHASE_7C_PC_DEVICE_PARITY_ANALYSIS.md](file:///D:/Student%20Projects/Plant_Disease_Identifier%20-loacal/model_deployment/PHASE_7C_PC_DEVICE_PARITY_ANALYSIS.md) §4-§6 |
| E01 negative-shift fix | [phase7b_task3b/E01_shift_fixed/fix_report.json](file:///D:/Student%20Projects/Plant_Disease_Identifier%20-loacal/model_deployment/phase7b_task3b/E01_shift_fixed/fix_report.json) |
| Output-exponent clipping table | Deliverable 3 §3 and Deliverable 4 §6 |
| Duplicate images / split leakage / three-basis recompute | [PHASE_7C_DATASET_INTEGRITY_FINDINGS.md](file:///D:/Student%20Projects/Plant_Disease_Identifier%20-loacal/model_deployment/PHASE_7C_DATASET_INTEGRITY_FINDINGS.md); `phase7c_task2_results/dataset_integrity_recompute.json` |
