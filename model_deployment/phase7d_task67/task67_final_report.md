# Task #67 — Final Audit Report
## W8A8 Model Validation Strategy and Hardware Test Preparation

Date: 2026-11-06
Model under audit: `cotton_disease_espdl_w8a8_optimized.espdl`
SHA-256 `a9e8ea141e300f4aa79cdebe36f9d275b6ba030740cb5d2790d1e24d777c9840` (1,788,944 bytes)

### Standing constraints — compliance

| Constraint from the task | Status |
|---|---|
| Retain the existing W8A8 production model | **Honoured.** Hash re-verified after every Phase 1/2/3 run: `a9e8ea14…c9840`, size unchanged. |
| Do not switch to `E01_pre_fix.espdl` | **Honoured.** Never referenced as the model under test. |
| Do not fabricate PC references or call hardware outputs independent ground truth | **Honoured.** All hardware output fields in the Phase 2 manifest are `null`; PC numbers are labelled fake-quant references. |
| Do not modify production model, bootloader, partition table or NVS | **Honoured.** `partitions.csv` unchanged; `partition-table.bin` `fd8026bf…`, `bootloader.bin` `264bf4c7…` identical to the pre-task values. |
| Do not flash during this task | **Honoured.** No write to any offset was attempted. |
| Do not integrate the touchscreen | **Honoured.** No display code touched. |
| Do not report unexecuted tests as passed | **Honoured.** Every hardware test in Phase 3 is marked *not executed*; `phase3_results_template.json` carries `"NOT RUN"` in all 13 slots. |
| Stop after audit + preparation, wait for flashing approval | This report is the stop point. |

---

## A. Quantized PC evaluation path — reconstruction status

**Verdict: the exact quantized PPQ graph IS reconstructible from the surviving artifacts.**

Two reconstructions were run against `mobilenet_v3_small.onnx` with the production calibration
recipe (`candidate_a_optimized_w8a8.py`), into an isolated output directory:

| Mode | Settings | Exponent tensors | Identical | Initializer tensors | Identical | Byte-exact file |
|---|---|---|---|---|---|---|
| plumbing | KL calibration only | 111 vs 113 | 77 | — | — | no (1,786,960 B) |
| **full** | KL + weight equalization (4 / 0.1 / 2) + TQT (lr 5e-5, 800 steps, block 4) | **113 vs 113** | **113** | **142 vs 142** | **142 (1,551,504 payload bytes, 0 differing)** | no (1,788,944 B — same size) |

The single remaining byte difference in full mode is the **embedded `TestInputsValue`**: 149,690 of
150,528 elements differ, in a uniform random pattern. That is not a quantization difference —
`espdl_quantize_onnx` writes a *randomly generated* probe input into the container
(`esp_ppq/api/espdl_interface.py:351`), and ESP-PPQ never calls `manual_seed`. The embedded
`TestOutputsValue` is identical. **All weights and all 113 per-tensor exponents match exactly**, so
the reconstructed graph is the production quantization.

Reproducibility limits worth recording:
- `espdl_quantize_onnx` **rewrites its input ONNX in place** (`espdl_interface.py:319-323`). The
  reconstruction therefore ran on a working copy; the source ONNX hash was asserted unchanged
  before and after, and `production_artifacts_unchanged = true` in both runs.
- Because the embedded test input is random, **byte-exact `.espdl` reproduction is not achievable**
  without patching the library. This does not affect numerical equivalence.

Software versions (recorded, not assumed): Python 3.11.9, Windows-10-10.0.26200, torch 2.15.0+cpu,
numpy 2.4.6, esp-ppq 1.3.14, onnx 1.19.1, onnxsim 0.8.1, onnxruntime 1.31.1, Pillow 13.0.0,
protobuf 7.36.2, flatbuffers 25.12.19. 8 threads. Quantization wall time: 47 s (plumbing),
317 s (full).

Quantization configuration recovered and verified: per-tensor, symmetric, power-of-two, 8-bit for
both weights and activations; `quant_min −128`, `quant_max 127`; input exponent −6, output
exponent −6; calibration pool = 100 images drawn from `datasets/processed/test` (first 20 files per
class in `os.listdir` order).

---

## B. PC quantized evaluation results

> **Label: PPQ PC fake-quant evaluation. This is NOT bit-exact ESP-DL hardware parity.**
> ESP-PPQ's `TorchExecutor` runs a float graph with fake-quant nodes; ESP-DL runs integer kernels.
> No hardware output was used anywhere in this section.

Evaluated on `phase1/graph_full.pkl` (the verified reconstruction).

| Split | N | Accuracy | Macro precision | Macro recall | Macro F1 |
|---|---|---|---|---|---|
| **Held-out val** (leakage-excluded) | 185 | **0.8595** | 0.8484 | 0.8634 | **0.8508** |
| test (calibration-contaminated) | 207 | 0.9130 | 0.9002 | 0.9119 | 0.9042 |

Confusion matrix, held-out val (rows = true, cols = pred, order
Alternaria / Bacterial / Fusarium / Healthy / Verticillium):

```
Alternaria_Leaf    [24,  0,  0,  0,  1]
Bacterial_Blight   [ 4, 21,  2,  1,  4]
Fusarium_Wilt      [ 2,  2, 45,  0,  0]
Healthy_Leaf       [ 0,  0,  0, 33,  0]
Verticillium_Wilt  [ 4,  5,  1,  0, 36]
```

The test-split figure reproduces the **91.30%** published in `espdl_optimization_final_report.md`.
That reproduction is the point: the production "test" number was computed on images the quantizer
had already consumed as its calibration pool, so it is not a generalisation estimate. The honest
quantized number for this model is **85.95% accuracy / 0.8508 macro F1 on 185 leak-free val images**.

Leakage audit recomputed from file SHA-256 in the same run: 14 val images byte-identical to test,
3 identical to train, 4 duplicated inside val, 1 (`val_00065.jpg`) consumed by a calibration run —
207 → 185 usable held-out images.

Two findings that directly constrain hardware testing:

1. **Output-rail saturation.** On val, 182/185 images produce at least one `+127` and 185/185
   produce at least one `−128`; on test, 206/207 and 207/207. The output exponent of −6 gives a
   ±2.0 range that real logits routinely exceed. This is a property of the retained model and is
   accepted, not re-tuned.
2. **int8 argmax ties.** 29/185 val images (15.7%) and 24/207 test images have a tie at the maximum
   logit once quantized to int8. Float argmax and int8 argmax disagreed on 0 images in this
   evaluation, but the tie means the *device* can legitimately resolve those images by tie-break
   rule rather than by evidence. Firmware uses a strict `>`, so the lowest class index wins.

---

## C. Phase 2 dataset preparation status

**Complete.** 10 images, 2 per class, all five classes, built by
`phase2_build_hw_dataset.py`; artifacts in `phase2_hw_dataset/`.

Selection rules, all recorded in the manifest so the set rebuilds exactly:
- source split **val only** — the production export calibrated on `test`, so `test` cannot be held out;
- excluded: byte-duplicates of any train or test image, within-val duplicates, the one
  calibration-consumed val image, and any non-baseline JPEG (the device decoder is baseline-only);
- eligible pool per class: Alternaria 25, Bacterial 32, Fusarium 49, Healthy 33, Verticillium 46;
  22 val images excluded;
- ranking: evenly spaced in sorted-filename order (deterministic).

Per-image record retained (all 10 verified on disk by re-hashing):

| slot | source | true class | tensor SHA-256 (prefix) | label verdict | PC fake-quant | tie |
|---|---|---|---|---|---|---|
| t67_0_0 | val/Alternaria_Leaf/val_00031.jpg | Alternaria_Leaf | `69131c538b79…` | supported | Alternaria_Leaf | no |
| t67_0_1 | val/Alternaria_Leaf/val_00124.jpg | Alternaria_Leaf | `95b8b817a607…` | supported | Alternaria_Leaf | no |
| t67_1_0 | val/Bacterial_Blight/val_01234.jpg | Bacterial_Blight | `8082fa202851…` | partially supported | **Fusarium_Wilt** | no |
| t67_1_1 | val/Bacterial_Blight/val_01307.jpg | Bacterial_Blight | `27793000409e…` | **not supported** | Bacterial_Blight | no |
| t67_2_0 | val/Fusarium_Wilt/val_00934.jpg | Fusarium_Wilt | `d4c341030c2e…` | partially supported | Fusarium_Wilt | no |
| t67_2_1 | val/Fusarium_Wilt/val_01047.jpg | Fusarium_Wilt | `6fa587d1e667…` | supported | Fusarium_Wilt | no |
| t67_3_0 | val/Healthy_Leaf/val_00586.jpg | Healthy_Leaf | `61f167890d6a…` | supported | Healthy_Leaf | no |
| t67_3_1 | val/Healthy_Leaf/val_00694.jpg | Healthy_Leaf | `a8a27f7d5a4b…` | supported | Healthy_Leaf | no |
| t67_4_0 | val/Verticillium_Wilt/val_00266.jpg | Verticillium_Wilt | `02570dd9ba1e…` | partially supported | **Alternaria_Leaf** | **yes** |
| t67_4_1 | val/Verticillium_Wilt/val_00384.jpg | Verticillium_Wilt | `86aa9856daab…` | supported | Verticillium_Wilt | no |

Retained per image: original JPEG (and an SD-ready copy), ground-truth class, preprocessed int8
tensor (150,528 B NHWC, exponent −6, zero-point 0), tensor SHA-256 and FNV-1a, source SHA-256,
decode dimensions, baseline-JPEG flag, and a **separate** PC fake-quant block.
`hardware_output_int8`, `hardware_predicted_class`, `hardware_latency_ms`, `hardware_model_sha256`,
`hardware_tensor_sha256` and `hardware_run_id` are **`null` in all 10 records** — those are filled
only by a real device run.

Integrity check performed after the build: tensor files match their manifest SHA-256, SD copies
match their source bytes, source hashes match, 10 tensors + 10 JPEGs present, 751,986 bytes of SD
JPEG payload. No failures.

**Independent label verification** (`phase2_verify_labels.py`): each image was opened and judged
before its model output was consulted. Result: 6 supported, 3 partially supported, **1 not
supported**. `t67_1_1` is a green leaf dominated by insect-feeding holes with no visible lesion,
chlorosis or necrotic margin — its `Bacterial_Blight` label is not supported by the image. This
matters because dataset labels originate from the `label` column of
`datasets/raw/cotton/raw/*.parquet` and **no per-file label audit exists anywhere in this
repository**. A structural observation: the Alternaria and Verticillium images in this set share the
same reddish-purple interveinal blotch signature, so those two classes are not reliably separable by
appearance from a detached-leaf photo — consistent with the val confusion matrix above.

---

## D. Hardware test design

Deliverables: `phase3_hardware_validation_protocol.md` (13 tests, H-01…H-13),
`phase3_expected_device_values.py` → `phase3_expected_device_values.json`, and
`phase3_results_template.json`.

Concrete expected values computed for the device, so a run has numbers to hit rather than
expectations in prose:
- model file: EDL2 magic, FNV-1a **`0xbf9f40a5`** (the firmware hashes the SD copy with FNV-1a at
  `espdl_inference_main.cpp:160`; it does **not** compute SHA-256), 1,788,944 bytes;
- per-slot expected device tensor SHA-256/FNV-1a, and the per-slot SD JPEG hashes.

Executability against the current firmware:

| Test | Covered by | Executable now? |
|---|---|---|
| H-01 model identity | `check_model_header()` | yes |
| H-02 embedded reference vector | `model->test()` | yes |
| H-03 repeated-inference determinism | Phase 5 benchmark, `output_variations` | yes |
| H-04 identical input tensor PC↔device | Phase 6.2 tensor dump | yes (10 boots, no firmware change) |
| H-05 input staging integrity | per-run FNV compare | yes |
| **H-06 all five classes on device** | — | **no — needs a firmware change** |
| **H-07 PC-vs-device classification** | — | **no — depends on H-06** |
| **H-08 accuracy / confusion / macro F1** | — | **no — depends on H-06** |
| H-09 int8 tie reporting | output vectors | yes |
| H-10 camera-to-prediction | Phase 6.3/6.4 + JSON | yes |
| H-11 SD storage | readback on PC | yes |
| H-12 memory incl. staging checkpoints | `log_memory` | yes |
| H-13 camera stability | Phase 6.3A blocks | yes |

The blocking gap is that **the firmware runs inference only on camera frames**. The SD-JPEG path
preprocesses and dumps the exact tensor but deliberately skips inference
(`espdl_inference_main.cpp:892`). Two remedies are documented: Option A (no code change; ten boots
to prove input identity only) and Option B (add an SD-JPEG inference loop — the only way to get
device classifications for the prepared set). Option B changes production firmware source and
therefore needs its own build and flash approval.

Comparison rule adopted, per the task: classification-level comparison where possible, numerical
deltas documented, and **no bit-exactness requirement** except on the input tensors, where both
sides apply the same uint8→int8 LUT to the same decoded pixels and equality is the right criterion.

---

## E. Remaining blockers

1. **No faithful PC executor for the ESP-DL binary.** Accepted as the task's premise. Consequence:
   there is no offline reference for what the device *must* output, only what PPQ fake-quant
   outputs. Every PC↔device delta will therefore be ambiguous between "executor differs" and
   "model is wrong".
2. **No SD-JPEG inference path in firmware** → H-06/H-07/H-08 cannot run on the prepared set without
   a firmware change (Option B).
3. **Ground-truth quality.** Labels are unverified at source; 1 of 10 selected images is
   label-disputed and 3 more are only partially supported. Accuracy computed against them measures
   agreement with an unverified label source and must be reported that way.
4. **int8 output saturation and ties.** ~16% of held-out val images tie at the int8 argmax, and
   essentially all images hit both rails. Device predictions on those images are tie-break
   artifacts, not measurements.
5. **Calibration contamination of the `test` split.** The headline 91.30% in the production report
   is not a generalisation estimate. Any future validation must use the val split with the
   documented exclusions.
6. **No verified pre-flash backup of the flashed device state.** The Task #63 `read_flash` attempt
   failed to connect, so the only app image on hand is a *build* backup, not a device-read backup.
   A fresh non-destructive `read_flash` must succeed before any flash.
7. **Flashing approval is not granted.** This gates every item in Phase 3 that needs hardware.
8. Out of scope here but unresolved: the Gate A arithmetic root cause (ESP-DL ignores the bias
   exponent; parity needs `bias_exp == data_exp + filter_exp`, broken at 2 nodes in
   `E01_shift_fixed`). The retained W8A8 model was not modified for this.
9. **No authoritative record of the SD card's contents.** `model_deployment/SD_CARD_FILES/` is a
   stale tflite-era placeholder without the deployed model, so the only way to know what the device
   will actually load is to read the card back and hash it (H-01 prerequisite).

---

## F. Firmware build status (Phase 4 quality gate)

**Clean rebuild performed; no flash.**

- `idf.py fullclean build` via `build_task67_clean.bat`. The fullclean destroyed `build/` and
  `managed_components/`; the ComponentManager cache restored exactly the versions pinned in
  `dependencies.lock`, so the rebuild is faithful.
- One **transient GCC internal compiler error** inside ESP-IDF's own `esp_lcd/rgb/esp_lcd_panel_rgb.c:731`
  (`Segmentation fault during RTL pass: ira`) — not in project code. A resume build without
  fullclean recompiled that file cleanly and completed.
- **Compiler warnings: 0** in both logs (`-Wall -Wextra -Werror=all` in effect).
- `espdl_inference.bin`: **1,408,592 bytes** (`0x157e50`). App partition `0x400000`;
  **0x2a81b0 bytes (66%) free** — capacity verified.
- Bootloader: `0x4ff0` bytes, 38% free.
- SHA-256 — bin `28bd61c6f62151d321921f41ccbed86e5f0290ef555780d6972dd69a721d0f47`,
  elf `966e603d0d3fdc6a8ac0b15745d5db739c2b505b088794adc13a419fc56a0d70`,
  partition-table `fd8026bff850ca0dee41c41305160317fffe604dda30a9bd5a701ac82d96fa17`,
  bootloader `264bf4c71808906676e70815746cc60021a2fe44f66d7b24e494cc2d37cd8b92`.
- **Model hash verified unchanged**: `a9e8ea14…c9840`. The two on-disk copies
  (`espdl_w8a8_optimized_output/` and `baseline_w8a8_optimized/`) are byte-identical.
- Caveat for the hardware session: `model_deployment/SD_CARD_FILES/` is a stale tflite-era
  placeholder (its `plant_ai/model/README.txt` lists files that were never generated) and does
  **not** contain the deployed model. There is no authoritative PC-side staging copy of what is on
  the card, so the SD contents must be read back and hashed before any run — H-01 depends on it.
- The pending memory checkpoint is resolved: `after staging alloc`, `after staging free` and
  `Worst-case free heap` were added and are confirmed present in the source, the built ELF **and**
  the built bin (byte search, not inference).
- Backup preserved: `firmware/esp32/flash_backups/20261106_task67_production_build/` holds the
  **previous** production build (bin 1,408,144 B, `7d447b4e…`, source without the new checkpoints)
  plus `build_artifact_sha256.txt` and `source_uncommitted.diff`. It is a valid rollback point and
  is deliberately **not** identical to the new build — the size difference (1,408,144 → 1,408,592)
  is the checkpoint logging.
- Partition table, bootloader and NVS untouched. **No flash executed.**

---

## G. Readiness decision

**Decision: NOT READY for hardware validation execution. READY for PC-side and preparatory work
only. Awaiting explicit hardware-flashing approval.**

Reasoning:

1. The model is retained, verified, and its quantization is fully reproduced on PC — so the
   quantization itself is no longer an unknown.
2. A faithful ESP-DL PC executor still does not exist, so no offline expected-output vector can be
   produced for the device. Per the task's own terms this is accepted, and it means Phase 3 must be
   read as *characterisation*, not *verification*.
3. The most valuable Phase 3 tests (H-01, H-02, H-03, H-04, H-05, H-09…H-13) **are** executable on
   the current firmware with no further code change, and they cover the real historical failure
   modes: determinism, staging integrity, input identity, memory, camera stability.
4. The tests that would produce an accuracy number on real ESP-DL kernels (H-06/H-07/H-08) are
   **not** executable without the Option B firmware change, and the labels they would be scored
   against are themselves only visually screened. Reporting a device accuracy today would be
   misleading on both counts, so it is not done.
5. No verified pre-flash device backup exists yet; that is a hard prerequisite, independent of
   approval.

**Recommended next actions, in order, each requiring separate approval:**
1. Approve the Option B firmware change (SD-JPEG inference loop) if device accuracy on the
   prepared set is actually wanted; otherwise scope the hardware session to H-01…H-05 and H-09…H-13.
2. Rebuild, re-verify hashes, and re-issue this protocol with the new bin hash.
3. Perform and verify a non-destructive `read_flash` backup on COM27.
4. Obtain flashing approval, flash app-only at `0x10000`, execute the protocol, and fill
   `phase3_results_template.json` from real logs.
5. Separately: commission a real label audit of the cotton dataset, since no verification of the
   label source exists.

**Nothing in this report that required hardware was executed, and nothing unexecuted is reported
as passed.**

---

### Artifact index

| Path | What |
|---|---|
| `phase1_reconstruct_w8a8.py` + `phase1/` | reconstruction runs, graphs, calibration manifest, findings |
| `phase1_diff_espdl_tensors.py` + `phase1/espdl_tensor_diff.json` | flatbuffer-level weight/exponent/test-vector comparison |
| `phase1_evaluate_pc.py` + `phase1_eval/` | PPQ fake-quant evaluation, leakage audit, per-split predictions |
| `firmware_preprocess.py` | PC mirror of `preprocessing.cpp` |
| `phase2_build_hw_dataset.py` + `phase2_hw_dataset/` | 10-image set, tensors, SD copies, manifest |
| `phase2_verify_labels.py` | visual label verification records folded into the manifest |
| `phase3_hardware_validation_protocol.md` | 13-test protocol, gaps, run-record template |
| `phase3_expected_device_values.py` + `.json` | device-observable expected hashes |
| `phase3_results_template.json` | all 13 tests, every status `NOT RUN` |
| `task67_clean_build.log`, `task67_build_retry1.log` | Phase 4 build evidence |
