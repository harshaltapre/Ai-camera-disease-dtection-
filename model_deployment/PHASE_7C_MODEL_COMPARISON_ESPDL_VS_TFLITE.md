# Phase 7C — Model Comparison: ESP-DL E01_shift_fixed vs TFLite INT8 (and the rest of the field)

**Compared on:** PC validation accuracy, macro F1, operator compatibility, memory feasibility, hardware results, implementation complexity.
**Explicitly not a criterion:** file size. Size is reported for context only, because the two leading candidates differ by 74 KB out of 1.79 MB (4 %) — that difference decides nothing, while one artifact is input-insensitive and the other is not.
**Date:** 2026-11-04 · all numbers re-derived from the files cited.

---

## 1. Field of candidates (207-image validation split unless noted)

| Candidate | Runtime | PC acc | macro P / R / F1 | Agreement vs PyTorch | Device status | Evidence |
|---|---|---|---|---|---|---|
| PyTorch FP32 checkpoint | reference | **0.9565** | 0.9543 / 0.9535 / 0.9536 | — | not embedded | reproduced this task |
| ONNX FP32 | ORT | 0.9565 | identical | 1.0000 | not embedded | reproduced this task |
| **TFLite FP32** | LiteRT | 0.9565 | identical | 1.0000 | **infeasible on 8 MB PSRAM** | reproduced this task |
| **TFLite INT8** (`abc0fd79…`) | LiteRT | **0.1256** | 0.0251 / 0.2000 / 0.0446 | 0.1304 | never run | `phase7c_task2_results/…json` |
| **ESP-DL E01_shift_fixed** (`45cff79b…`) | ESP-DL 3.3.14 | **0.8889** | 0.8807 / 0.8807 / 0.8804 | 0.9227 | **pending** (board unreachable) | `phase7b_task3b/E01_shift_fixed/fix_report.json`, `phase7b_task3/experiments/E01_kl_eq_tqt_100/validation_metrics.json` |
| ESP-DL E07_shift_fixed (per-channel) | ESP-DL | 0.9469 | 0.9380 / 0.9453 / 0.9412 | 0.9662 | **hardware fails** — ESP-DL does not populate the per-channel scale pointer on ESP32-S3 | `phase7b_task3b/full_verification.json`, `PHASE_7D_CONSOLIDATED_DEPLOYMENT_READINESS_REPORT.md:58-67` |
| ESP-DL S01 w16a16 | ESP-DL | 0.6812 | 0.5626 / 0.7186 / 0.6231 | 0.7053 | not run | `phase7b_task3/experiments/S01_kl_100_w16a16/validation_metrics.json` |
| Production `cotton_disease_espdl_w8a8_optimized` | ESP-DL | 0.9130 | 0.9011 / 0.9137 / 0.9056 | — | runs on device, 293.6 ms avg | `model_training/outputs/espdl_w8a8_optimized_report.md:11-14`, `firmware/esp32/espdl_inference/capture_stdout.txt:133` |

E01 per-class F1 (from `fix_report.json` + its confusion matrix): Alternaria 0.923, Bacterial 0.716, Fusarium 0.929, Healthy 1.000, Verticillium 0.851. Its weakest class is **Bacterial_Blight** (7 of its 9 errors are Bacterial→Healthy confusions).

---

## 2. Head-to-head: E01_shift_fixed vs TFLite INT8

| Criterion | ESP-DL E01_shift_fixed | TFLite INT8 (delivered) | Winner |
|---|---|---|---|
| PC validation accuracy | 0.8889 (184/207) | 0.1256 (26/207, constant prediction) | **E01** |
| Macro F1 | 0.8804 | 0.0446 | **E01** |
| Faithful to the checkpoint | 92.27 % prediction agreement, logit Pearson 0.832 | input-insensitive; 0 % information about the input | **E01** |
| Artifact integrity | negative-shift violations 2 → 0 after fix; loads and infers on the same board family | 51 all-zero tensors incl. 5 SE expand convs; internally contradictory input contract | **E01** |
| Operator compatibility with the *intended* embedded runtime | ESP-DL already runs an equivalent graph on device (production w8a8 measured at 293.6 ms, 2,167,256 B PSRAM) | all 11 operators present in the TFLM library, but the app must register them and the arena size is unmeasured | **E01** (measured vs. projected) |
| Memory feasibility | measured class: ~2.4 MB PSRAM + ~41 KB internal for a same-size ESP-DL model (`serial_capture.log:99-108`) | model file fits easily, but TFLM arena 256 KB and 512 KB both crash at `AllocateTensors()`; required size unknown | **E01** |
| Implementation complexity | zero new work — the isolated test firmware `espdl_test_3b` already targets this file | new runtime, new op resolver, arena tuning, re-conversion, and a preprocessing contract that must be settled first | **E01** |
| Known defect | output exponent −5 clips logits at ±3.97 (see §3) | unusable as delivered | **E01** |
| Hardware result | **none yet** — device run pending | none | neither |

**Reading:** TFLite INT8 currently wins on no criterion. Its only apparent advantage — a 74 KB smaller file — is exactly the comparison the master task forbade as a selection basis, and it belongs to a broken artifact anyway.

---

## 3. A defect that applies to every ESP-DL int8 output exponent (quantified)

Measured PyTorch validation logits span **[−15.55, +38.47]**, and the median top-1 minus top-2 gap is 11.48 (smallest gap 0.115, only 2 images below 0.25).

An int8 output tensor with exponent *e* can represent only ±(127 · 2ᵉ). Modelling the clipping of the FP32 val logits (directional analysis, not measured inside the exporter):

| Output exponent | scale | representable range | images whose winning logit exceeds the ceiling | images where ≥2 logits tie at the ceiling (argmax ambiguity) |
|---|---|---|---|---|
| −6 (production w8a8) | 0.015625 | ±1.98 | 206/207 | **17** |
| **−5 (E01_shift_fixed)** | 0.031250 | ±3.97 | 198/207 | **2** |
| −4 | 0.062500 | ±7.94 | 155/207 | 0 |
| −3 | 0.125000 | ±15.88 | 63/207 | 0 |
| −2 (E07) | 0.250000 | ±31.75 | 1/207 | 1 |

Independently measured on the **exported** E01 logits (`phase7b_task3/experiments/E01_kl_eq_tqt_100/validation_predictions.csv`, 207 rows): 163 images have their winning logit exactly at +3.96875 and 193 have a logit pinned at the −4.0 floor, but **0 ceiling ties** — so class decisions survive while *reported confidences do not*.

Consequences worth stating plainly:

1. **Accuracy is not the problem** — E01's argmax decisions are intact on this split.
2. **Any confidence number E01 reports is clipped**, so a "95.3 % confidence" display would be fictional. This matters for the planned offline-first UI and for the future Gemini cross-check, which must compare *agreement*, never averaged confidence.
3. **Exponent −4 (scale 0.0625, range ±7.94) is the indicated choice**: it removes every ceiling tie in the modelled set while keeping the step (0.0625) well under the smallest decision-relevant logit gap (0.115). That is a re-export on the ESP-PPQ side — my work, not a firmware change.

---

## 4. Why the alternatives stay out of the running

* **E07_shift_fixed (94.69 %)** — the best PC result available, but ESP-DL on ESP32-S3 does not populate the per-channel scale-factor pointer and the board panics (`LoadProhibited`) at inference. That is a runtime limitation, not a configuration error; a device fix is outside our control.
* **S01 w16a16 (68.12 %)** — below every target, and 3.36 MB (larger than the int8 candidates).
* **Production w8a8 (91.30 %)** — meets the ≥0.90 accuracy target on PC and does run on the board, but it is exactly the exponent −6 configuration that produces 17 modelled ceiling ties and the documented output-saturation defect (`MODEL_OUTPUT_SATURATION_INVESTIGATION.md:11`: output scale calibrated before TQT, logits inflated >10× and never re-calibrated).
* **TFLite FP32 (95.65 %)** — numerically perfect, and physically impossible: estimated 8.9–14.8 MB arena against 8 MB PSRAM (`ESP32_COMPATIBILITY_ASSESSMENT.md:102-105`).
* **Re-training** — would be the only way to raise 88.89 % toward 94.69 % without per-channel support, and it is forbidden without approval. It is also unnecessary for the immediate decision.

---

## 5. Target check

| Target | E01_shift_fixed | TFLite INT8 |
|---|---|---|
| accuracy ≥ 0.90 | **0.8889 — misses by 3 images** (184 vs the 187 needed) | 0.1256 |
| macro F1 ≥ 0.88 | **0.8804 — passes** | 0.0446 |

E01 does not clear the accuracy bar as it stands. Its 9 errors are concentrated: Bacterial_Blight (F1 0.716, 7 of them leaking to Healthy_Leaf). That is a class-pair problem in the model, not an artifact problem, and retraining is out of scope without approval.

---

## 6. Open items that could change this ranking

1. **E01 device parity** — if the ESP32-S3 output does not match the frozen PC reference, the ranking is void until explained. Nothing so far says it will or will not match: the run has not happened.
2. **A re-converted TFLite INT8** — if a correct file reaches ~88 % like its ESP-DL sibling, the comparison becomes genuinely interesting and the arena must then be sized on hardware.
3. **An E01 re-export with output exponent −4** — does not change accuracy, but makes reported confidence honest.
4. **Bacterial_Blight vs Healthy_Leaf** errors — the only realistic route to ≥0.90 without per-channel support.
