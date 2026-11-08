# Phase 7C Deliverable 4: PC ↔ ESP32-S3 Device Parity Analysis

**Project:** Cotton Plant Disease Identification System
**Scope:** independent numerical verification of embedded inference against the PC reference
**Date:** 2026-11-04
**Author role:** model quality / conversion / quantization / dataset integrity / independent verification
**Owned by this role for the device side:** analysis only. Firmware is owned by the hardware lead and was **not modified** by this work.

---

## 1. Bottom line

| # | Candidate | Runtime | PC side | Device side | Parity verdict |
|---|-----------|---------|---------|-------------|----------------|
| 1 | E07_shift_fixed (per-channel int8, 94.69% PC val) | ESP-DL 3.3.14 | frozen, 5 per-class vectors | **ran 2026-11-04, output `[127,127,127,127,127]`** | **FAIL — root cause identified, see §4** |
| 2 | E01_shift_fixed (per-tensor int8, 88.89% PC val) | ESP-DL 3.3.14 | frozen, 5 per-class vectors + 207-image logits | **never executed** (`.espdl` absent from card, then board silent) | **NOT MEASURED** |
| 3 | TFLite INT8 (delivered `cotton_disease_int8.tflite`) | TFLite / TFLM | 12.56% — artifact is input-insensitive (see Deliverable 1) | never executed | **NOT MEASURABLE — broken artifact** |

**The project currently has no numerically verified on-device inference for any candidate.** E07's device run is the only real hardware capture that completed an inference, and it demonstrably did not compute the model (§4). Therefore no device accuracy figure exists, and none is claimed anywhere in this document.

Items of the required verification checklist that **are** genuinely verified on hardware: input-tensor identity, output determinism, quantization-parameter readback, memory footprint, and a clean failure report path (§3).

---

## 2. Parity method (what was frozen on the PC)

The comparison is byte-exact on purpose: the PC reference is produced by feeding the **dequantized exported INT8 back through the corrected graph**, so the executor's own input quantization reproduces exactly the bytes that go onto the card. Preprocessing is `PIL Resize((224,224), bilinear) → ToTensor → ImageNet Normalize`, layout NHWC `(224,224,3)` = 150,528 bytes, round-half-up, clamp [−128,127]. Class order is taken from `class_mapping.json` via the split manifest labels, never from folder names.

Five parity inputs, one per class, all from the **validation** split (the 207-image held-out test split was never used here):

| idx | file | image | true class | input FNV-1a | input sha256 (first 16) |
|-----|------|-------|-----------|--------------|--------------------------|
| 0 | `parity_input_00.bin` | val_00002.jpg | Alternaria_Leaf | `0x72fb1e27` | `ed64f6c32dbea762` |
| 1 | `parity_input_01.bin` | val_01160.jpg | Bacterial_Blight | `0x67c7870c` | `3f3c5ef0a72ebd87` |
| 2 | `parity_input_02.bin` | val_00821.jpg | Fusarium_Wilt | `0x3c0c80f8` | `dfffefcc8627bdab` |
| 3 | `parity_input_03.bin` | val_00488.jpg | Healthy_Leaf | `0x1353586a` | `a41d637cade58b01` |
| 4 | `parity_input_04.bin` | val_00179.jpg | Verticillium_Wilt | `0xd8e26967` | `bcabebda5a24601f` |

Frozen PC references (identical sample set, different output quantization):

- **E07** — [model_deployment/phase7b_task3b/parity/parity_pc_reference.json](file:///D:/Student%20Projects/Plant_Disease_Identifier%20-loacal/model_deployment/phase7b_task3b/parity/parity_pc_reference.json): `candidate.espdl` sha256 `8fabbb83…`, input exp −6 (0.015625), **output exp −2 (0.25)**, zp 0.
  PC raw: s0 `[50,−11,−20,−22,1]`, s1 `[−9,27,2,−22,−15]`, s2 `[−13,−10,63,−27,−35]`, s3 `[−14,−16,−20,65,0]`, s4 `[−1,−3,−14,−22,32]` → all 5 predicted correctly with clear margins.
- **E01** — [model_deployment/phase7b_task3b/parity_e01/parity_pc_reference.json](file:///D:/Student%20Projects/Plant_Disease_Identifier%20-loacal/model_deployment/phase7b_task3b/parity_e01/parity_pc_reference.json): `candidate.espdl` sha256 `45cff79b…`, 1,787,920 B, input exp −6, **output exp −5 (0.03125)**, zp 0. Input bytes are byte-identical to the E07 set (same preprocessing, same input exponent — verified: same FNV-1a per sample).
  PC raw: s0 `[127,−5,−128,−128,60]`, s1 `[44,127,−57,−128,−77]`, s2 `[−67,−70,127,−121,−128]`, s3 `[−80,−128,−128,127,3]`, s4 `[−2,−15,−47,−128,127]` → all 5 correct, **but every one of the five has its winning logit pinned at the +127 ceiling (3.96875) and at least two losers pinned at the −128 floor** (see §6).

Comparison tooling: [model_deployment/phase7b_task3b/compare_parity.py](file:///D:/Student%20Projects/Plant_Disease_Identifier%20-loacal/model_deployment/phase7b_task3b/compare_parity.py) — reads the SD dumps `task3c_results.json` and `parity_raw_output.bin`, compares raw INT8 (exact match, max-abs diff), dequantized values, predicted class, output scale/exponent, and the repeated-inference stability flag; writes `parity_comparison.json`. It is ready and needs no changes to run once device dumps exist.

---

## 3. Required verification checklist — status per item

The master task defines the checklist for the hardware side. Here is the honest state of each item.

| Checklist item | Result | Evidence |
|----------------|--------|----------|
| Verify input tensor identity | **PASS (device)** | Device printed `Parity input: 150528 bytes, FNV-1a=0x72fb1e27` ([firmware/esp32/espdl_test_3b/serial_capture.log:175](file:///D:/Student%20Projects/Plant_Disease_Identifier%20-loacal/firmware/esp32/espdl_test_3b/serial_capture.log#L175)) — byte-length and hash both equal the PC sample 0 value. The card tensor is the PC tensor. |
| Inspect output quantization | **PASS (device)** | `input 'input': shape=[1,224,224,3] dtype=int8 exponent=-6 bytes=150528`, `output 'output': shape=[1,5] dtype=int8 exponent=-2 bytes=5`, and the app's own assertion lines `Input exponent: -6 (expected -6)` / `Output exponent: -2 (expected -2)` (serial_capture.log:101-110). Metadata matches the export. |
| Check repeatability | **PASS (device)** | `Repeated inference on identical input: IDENTICAL outputs` (serial_capture.log:284). Deterministic, no run-to-run jitter observed. |
| Compare raw integer outputs | **FAIL (E07)** / **NOT RUN (E01)** | Device `[127,127,127,127,127]` vs PC `[50,−11,−20,−22,1]` → per-element abs diff `[77,138,147,149,126]`. E01 has no device numbers at all. |
| Compare predicted class | **MEANINGLESS (E07)** | Device reported class 0, which matches the PC class only because a 5-way tie at +127 breaks to index 0 (`confidence=0.2000` = uniform). Agreement here is an artifact of tie-breaking, not of computation. |
| Identify numerical discrepancies | **DONE, root cause proven (§4)** | 1,404 `no Conv kernel for packed key` errors; every key decodes to `dtype=s8, per_ch=1`; the ESP-DL forward path returns without writing the output tensor. |

Additional items worth recording, both verified on device:

- **The model's own self-test fails on device.** `model->test()` compares against the reference input/output baked into the `.espdl` at export: `compare_elements: Inconsistent values, ground truth: 60.0000000000, infer: 127.0000000000, position [0,0]` (serial_capture.log:169-170). This is independent of my PC harness — the artifact disagrees with itself on the hardware.
- **Memory readback (E07, device):** `fbs_model` 1,946,144 B, `parameter` 1,550,480 B, `variable` 351,232 B, `others` 107,064 B, `total` 2,404,440 B; free internal 314,399 B and free PSRAM 5,954,520 B after load.
- **Latency is NOT usable as a performance figure.** `avg=262,829 us` was measured while the runtime emitted 54 blocking UART error lines **per inference** (26 inferences in the capture), and a task watchdog fired inside the logging path mid-benchmark (`task_wdt_timeout_handling` → `uart_tx_char` → `esp_log` → `dl_conv_ensure_kernels` at `dl_base_conv_select.hpp:90` → `Conv::forward`). The number is dominated by `ESP_LOGE`, not by convolution.

---

## 4. E07 device parity FAIL — root cause, proven from source

**Observed:** inference completes, output is the all-ceiling vector `[127,127,127,127,127]` (dequantized `[31.75 ×5]`, serial_capture.log:1564-1566), identical on repeat, and the embedded self-test fails.

**Mechanism.** Every conv/gemm layer of the model fails kernel selection:

```
E (4839) Conv: no Conv kernel for packed key 0x0320
E (4849) Conv: no Conv kernel for packed key 0x0120
E (4919) Gemm: no Conv kernel for packed key 0x0120
... 1,404 lines total
```

Counting: 1,404 error lines over 26 inferences = **54 per inference**, i.e. every Conv, DepthwiseConv and Gemm in MobileNetV3-Small. Nine distinct keys appear, and decoding them with the packer's own bit layout (`compile_finalize.py:452-477`: bits 0-1 dtype, 2 group, 3-4 kshape, 5 bias, 6-7 act, **bit 8 per-channel**, bit 9 c_align) gives:

| key | dtype | group | kshape | bias | act | **per_ch** | c_align | count |
|-----|-------|-------|--------|------|-----|-----------|---------|-------|
| 0x0120 | s8 | conv | 1x1 | 1 | linear | **1** | 0 | 416 |
| 0x0320 | s8 | conv | 1x1 | 1 | linear | **1** | 1 | 390 |
| 0x0160 | s8 | conv | 1x1 | 1 | relu | **1** | 0 | 182 |
| 0x0134 | s8 | dw | hw | 1 | linear | **1** | 0 | 26 |
| 0x0128 | s8 | conv | 3x3 | 1 | linear | **1** | 0 | 26 |
| 0x016c | s8 | dw | 3x3 | 1 | relu | **1** | 0 | 52 |
| 0x0334 | s8 | dw | hw | 1 | linear | **1** | 1 | 182 |
| 0x0360 | s8 | conv | 1x1 | 1 | relu | **1** | 1 | 104 |
| 0x036c | s8 | dw | 3x3 | 1 | relu | **1** | 1 | 26 |

**All nine keys have `dtype=s8` and `per_ch=1`, and no key has `dtype=s16` or `w8a16`.** ESP-DL 3.3.14 for ESP32-S3 ships no per-channel int8 conv kernel — the upstream limitation already recorded for this board (espressif/esp-dl issue #298: per-channel s8 will not be supported on S3).

**Why the output is `[127,127,127,127,127]` instead of a crash.** The failure is silent by design:

```cpp
// firmware/esp32/espdl_test_3b/components/espressif__esp-dl/dl/module/include/dl_module_conv.hpp:142
if (task_size < 1 ||
    !base::dl_conv_ensure_kernels(m_fn, m_args.get_args(0), m_group != 1, quant_type, "Conv")) {
    return;                       // <-- logs, then leaves the output tensor untouched
}
```

`dl_conv_ensure_kernels` (dl_base_conv_select.hpp:77-91) logs at line 90 and returns false; `Conv::forward` returns **without writing anything**. The final tensor is therefore stale PSRAM/arena content, and the pooling/head ops that *do* run propagate that buffer, landing clamped at the representable maximum. `Model::run()` reports success, so the app's error path never fires.

**Conclusions.**
1. This is **not** a quantization-accuracy result and must not be read as one. The device never evaluated the network.
2. The PC-side 94.69% for corrected E07 remains valid **as a PC number only**; E07 is not executable on ESP32-S3 with ESP-DL 3.3.14. This confirms, with device evidence, the earlier decision to move away from per-channel s8.
3. The parity failure is an executor/kernel problem, one level below numerical parity. Comparing numbers is only meaningful once kernels exist.

---

## 5. E01 device parity — prepared, blocked, not measured

The per-tensor candidate E01 is exactly the variant the kernel census in §4 says the S3 *can* run (per-channel bit clear, dtype s8). The device run did not happen:

1. **Model file not on the card.** The E01 smoke boot mounts the SD card and aborts:
   `E task3c_test: Model file not found: /sdcard/plant_ai/model/E01_shift_fixed.espdl`
   ([firmware/esp32/espdl_test_3b/serial_smoke_e01.log:86](file:///D:/Student%20Projects/Plant_Disease_Identifier%20-loacal/firmware/esp32/espdl_test_3b/serial_smoke_e01.log#L86)). Everything before that worked (IDF v5.5.6 boot, SD mount, 3,974,103,040 B free), so the firmware and reader path are healthy; the staging step was not completed.
2. **Board then became unresponsive.** `serial_capture_task3e.log` (14:53) and `serial_probe.log` (14:55) are **0 bytes**; the port had already re-enumerated COM13 → COM27 (CH343 `VID_1A86&PID_55D3`) and neither serial reads nor esptool got a reply. A separate 3D-2 attempt had already died mid-load, its log ending at `[3] Loading model...` with no further output ([firmware/esp32/espdl_test_3b/serial_capture_task3d2.log:1308](file:///D:/Student%20Projects/Plant_Disease_Identifier%20-loacal/firmware/esp32/espdl_test_3b/serial_capture_task3d2.log#L1308)).
3. **No device dumps were ever copied back.** `task3c_results.json` and `parity_raw_output.bin` exist only as paths written on the card; neither is present in the repository, so `compare_parity.py` has nothing to read.

This is a physical/handoff blocker (card staging + USB-serial recovery), and the user performs card swaps and flashing. Nothing in §5 can be resolved from the PC side. **No E01 device number exists — I will not produce one by simulation and label it hardware.**

Unblock sequence, ready as soon as the board answers again (hardware lead / user action; this role prepares files and analyses results only):

1. Copy `model_deployment/phase7b_task3b/E01_shift_fixed/candidate.espdl` to the card as `/sdcard/plant_ai/model/E01_shift_fixed.espdl` and verify sha256 `45cff79b75040ce0291f110c14dcbd1ad82501b1096fbe675c0501c65c71fe21` after copy.
2. Copy `parity_e01/parity_input.bin` + `parity_input_00..04.bin` to `/sdcard/plant_ai/test/` (each 150,528 B).
3. Run, then copy back `/sdcard/plant_ai/test/task3c_results.json` and `parity_raw_output.bin`.
4. `python compare_parity.py --device-dir <dir-with-dumps> --ref ../parity_e01/parity_pc_reference.json --index 0`.

---

## 6. Second, independent defect that parity will expose for E01: output clipping

Even if E01 runs correctly on device, its **output** quantization is too narrow for this model. Measured over the 207 validation images from the exported per-class logits ([model_deployment/phase7b_task3b/E01_shift_fixed](file:///D:/Student%20Projects/Plant_Disease_Identifier%20-loacal/model_deployment/phase7b_task3b/E01_shift_fixed) predictions): **163/207 top logits sit exactly at the +3.96875 ceiling and 193/207 sit at the −4.0 floor**; all five §2 parity samples have their winner pinned at +127. The PyTorch FP32 validation logits actually span **[−15.55, +38.47]**.

Modelled effect of the output exponent, applying each candidate range to the PyTorch FP32 validation logits (ceiling ties = argmax becomes ambiguous):

| output exponent | output scale | representable range | modelled clipped-top images | ceiling ties |
|-----------------|--------------|---------------------|------------------------------|--------------|
| −6 (reference) | 0.015625 | ±1.98 | 206/207 | 17 |
| **−5 = E01 today** | 0.03125 | ±3.97 | 198/207 | 2 |
| **−4 = recommended** | 0.0625 | ±7.94 | 155/207 | **0** |
| −3 (safer margin) | 0.125 | ±15.88 | 63/207 | 0 |
| −2 = E07 today | 0.25 | ±31.75 | 1/207 | 1 |

The modelled column and the directly measured export are different quantities and do not agree exactly: applying the ±3.97 threshold to the FP32 logits predicts 198/207 clipped, while the exported E01 per-class predictions themselves show 163/207 pinned at +3.96875 and 193/207 at the −4.0 floor. Both point the same way — the E01 output range is far too narrow for this model's logit distribution.

On PC the class decisions still survive at −5 (0 observed ties across the 207 exported images), so E01's 88.89% is not an artifact of clipping — but the reported confidences are destroyed, and any tiny device/PC rounding difference near the ceiling can flip a tie. **Targeted correction to recommend to the hardware lead, not to implement here:** re-export E01 with **output exponent −4** (the smallest change that removes ceiling ties; −3 is safer if the extra range is wanted and the negative-shift check still passes). This is an ESP-PPQ export-side parameter change producing a *new* artifact file — it does **not** modify or overwrite the existing E01/E07 artifacts and does **not** touch firmware.

**One tooling defect to note for the hardware lead:** [compare_parity.py:116](file:///D:/Student%20Projects/Plant_Disease_Identifier%20-loacal/model_deployment/phase7b_task3b/compare_parity.py#L116) prints the hardcoded label `Dequantized outputs (x 2^-2)`, inherited from the E07 reference; for E01 (exp −5) the label is wrong while the numbers themselves are read correctly from the JSON. Cosmetic only, but worth fixing before the E01 run so nobody misreads a scale.

---

## 7. TFLite INT8 parity status

The delivered TFLite INT8 artifact was proven input-insensitive on PC (single distinct output vector for all 207 images, 12.56% accuracy, wrong provenance and an internally contradictory rescale — Deliverable 1, `PHASE_7C_TASK_2_TFLITE_VALIDATION_EVIDENCE.md`). Running it on device would measure a broken file, not a runtime, so **no device run was requested and none was performed.** Operator-level feasibility for TFLite Micro was audited separately (Deliverable 2) and is not the blocker; the earlier TFLM crash was arena exhaustion, not a missing kernel.

---

## 8. Explicit scope limits

- **No hardware accuracy is reported anywhere in this document.** The only completed device inference is the E07 run, and it demonstrably did not evaluate the network. All accuracy figures quoted (94.69% E07, 88.89% E01, 95.65% PyTorch, 12.56% TFLite INT8) are **PC validation numbers**.
- **PC simulation is never presented as hardware verification.** Latency and memory in §3 are raw device readbacks; the latency figure is explicitly invalidated by log-flood contamination.
- **No firmware file was modified, flashed, or configured by this analysis.** Firmware source is read-only here and used only to establish the failure mechanism. The ESP-DL component, `main/test_main.cpp`, `sdkconfig`, and partitions are unchanged by this work.
- **No existing model artifact was overwritten or deleted.** E07, E01, TFLite FP32 and TFLite INT8 files retain their recorded sha256 values.
- **The held-out test split (207 images) was not used** for calibration, parity sample selection, or tuning. The parity inputs come from the validation split. Integrity caveat: an independent audit (`PHASE_7C_DATASET_INTEGRITY_FINDINGS.md`) found that 17 test rows are byte-identical to validation/training images and that the validation split itself holds only 203 distinct images, so "held out" describes this work's *usage*, not the dataset's construction. None of the five parity images is in a duplicate group.
- **No field/climatic claim.** Real cotton-leaf testing has not been performed.

---

## 9. Recommendations (for approval; each is a next-milestone gate)

1. **Close E07 as a device candidate.** It is per-channel s8 and has no kernel on ESP32-S3; the parity FAIL in §4 is the evidence. Keep it as a PC reference only.
2. **Run E01 device parity exactly as staged in §5** — one boot, five inputs, two files copied back, one `compare_parity.py` call. Expected device raw for sample 0 if the per-tensor kernels resolve: `[127,−5,−128,−128,60]` (max-abs diff 0–2 acceptable; predicted class 0 required).
3. **Recommend to the hardware lead: re-export with output exponent −4** as a *new* artifact (§6), then repeat step 2 and compare against a regenerated PC reference. No firmware edit is involved.
4. **Ask the hardware lead to make an unimplemented conv/gemm path loud.** ESP-DL returning silently from `Conv::forward` turned a total kernel failure into a "successful" 262 ms inference with a plausible-looking class. A one-line hard failure (or `Model::run` status check) in their test harness would have saved this whole cycle — this is their call, and it is a recommendation, not a change I will make.
5. **Do not proceed to final model selection sign-off until at least one candidate has a passing device parity vector.** See Deliverable 5, `PHASE_7C_MODEL_SELECTION_RECOMMENDATION.md`.

---

## 10. Evidence index

| Artifact | Path |
|----------|------|
| E07 device capture (the only completed device inference) | [firmware/esp32/espdl_test_3b/serial_capture.log](file:///D:/Student%20Projects/Plant_Disease_Identifier%20-loacal/firmware/esp32/espdl_test_3b/serial_capture.log) |
| E01 device smoke (model-file-missing abort) | [firmware/esp32/espdl_test_3b/serial_smoke_e01.log](file:///D:/Student%20Projects/Plant_Disease_Identifier%20-loacal/firmware/esp32/espdl_test_3b/serial_smoke_e01.log) |
| 3D-2 attempt, died at model load | [firmware/esp32/espdl_test_3b/serial_capture_task3d2.log](file:///D:/Student%20Projects/Plant_Disease_Identifier%20-loacal/firmware/esp32/espdl_test_3b/serial_capture_task3d2.log) |
| Empty captures (board unresponsive) | `serial_capture_task3e.log`, `serial_probe.log` (both 0 bytes) |
| Kernel selection / silent-return source | [dl_base_conv_select.hpp:77-91](file:///D:/Student%20Projects/Plant_Disease_Identifier%20-loacal/firmware/esp32/espdl_test_3b/components/espressif__esp-dl/dl/base/dl_base_conv_select.hpp#L77), [dl_module_conv.hpp:142-145](file:///D:/Student%20Projects/Plant_Disease_Identifier%20-loacal/firmware/esp32/espdl_test_3b/components/espressif__esp-dl/dl/module/include/dl_module_conv.hpp#L142) |
| Packed-key bit layout | [compile_finalize.py:447-477](file:///D:/Student%20Projects/Plant_Disease_Identifier%20-loacal/firmware/esp32/espdl_test_3b/components/espressif__esp-dl/cmake/compile_finalize.py#L447) |
| PC references (E07 / E01) + 150,528 B input tensors | `model_deployment/phase7b_task3b/parity/`, `model_deployment/phase7b_task3b/parity_e01/` |
| Comparison tool | [model_deployment/phase7b_task3b/compare_parity.py](file:///D:/Student%20Projects/Plant_Disease_Identifier%20-loacal/model_deployment/phase7b_task3b/compare_parity.py) |
