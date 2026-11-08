# Task #67 — Phase 3: Hardware Validation Protocol

**Status: DESIGN ONLY. No test in this document has been executed against hardware in Task #67.**
Every "Expected" value below was computed on the PC. Every "Result" field is empty by
design and must be filled from a real device log before anything can be called a pass.

Model under test: `cotton_disease_espdl_w8a8_optimized.espdl`
SHA-256 `a9e8ea141e300f4aa79cdebe36f9d275b6ba030740cb5d2790d1e24d777c9840`, 1,788,944 bytes,
input exponent −6, output exponent −6. Retained unchanged; `E01_pre_fix.espdl` is not used.

Firmware under test: `firmware/esp32/espdl_inference`, built 2026-11-06 in this task.
`espdl_inference.bin` SHA-256 `28bd61c6f62151d321921f41ccbed86e5f0290ef555780d6972dd69a721d0f47`,
`espdl_inference.elf` SHA-256 `966e603d0d3fdc6a8ac0b15745d5db739c2b505b088794adc13a419fc56a0d70`.

---

## 1. Evidence rules

1. A test is **PASS** only when a serial log or an SD file produced by the device is
   archived and its value matches the Expected column.
2. PC fake-quant numbers are a *reference*, never ground truth. Where a device value and a
   PPQ value differ, the difference is recorded, not explained away.
3. **Bit-exact equality between PC and device is NOT required** and must not be demanded:
   the two execution paths are not proven equivalent. ESP-PPQ's `TorchExecutor` evaluates a
   float graph with fake-quant nodes; ESP-DL runs integer kernels with per-tensor
   power-of-two scales and its own intermediate rounding. Only the *input tensors* are
   comparable bit-for-bit (H-04). Outputs are compared at the classification level, with
   numerical deltas documented.
4. Dataset directory labels are not independently verified ground truth (see H-08).
5. Nothing is flashed as part of this protocol's preparation. Execution requires the
   separate hardware-flashing approval the task explicitly waits for.

---

## 2. What the current firmware can already measure

All hooks below exist in the built binary; no source change is needed for H-01 through H-05
and H-09 through H-12.

| Capability | Where |
|---|---|
| EDL2 magic + FNV-1a hash of the model file on SD | `espdl_inference_main.cpp:137-164` |
| ESP-DL embedded reference-vector self-check | `model->test()` at `:824-825` |
| 3 warm-up + 20 measured inferences on one identical synthetic input, with output-change counter | `:205-267`, `fill_deterministic_input` `:173-180`, `:251-253` |
| Staging buffer allocation region + memory checkpoint | `:819-821` |
| Preprocessing determinism over 10 runs of one SD JPEG, with mismatch counter | `:985-1070` |
| Device-side int8 input tensor dumped to SD | `:1031-1040` → `/sdcard/plant_ai/test/phase62_tensor_int8.bin` |
| Per-run staging→input memcpy plus FNV compare, abort on mismatch | `:1334-1345` (Phase 6.3), `:1621-1628` (Phase 6.4) |
| Raw int8 outputs, dequantized values, output exponent, argmax | `:1360-1386`, `:1652-1663` |
| Per-inspection JSON on SD | `save_inspection_result()` `:668-741` |
| Camera stability blocks 10/50/100 + 20 stress captures | `:44-51`, `:1408-1436` |
| Memory checkpoints and worst-case free heap | `log_memory()` throughout, `:1713-1716` |

## 3. The one gap that limits Phase 3

The firmware runs inference **only on camera frames**. The SD-JPEG path (Phase 6.2)
preprocesses and dumps the tensor but deliberately skips inference
(`:892`, "no inference on this tensor"). Consequences:

- Input equality between PC and device **is** provable per image (H-04), because the device
  writes the exact tensor it built to SD.
- Device *classification* for those same 10 prepared JPEGs is **not** obtainable without one of:
  - **Option A — no firmware change.** Ten device boots, each with one Phase 2 image copied to
    `/sdcard/plant_ai/test/ov3660_800x600.jpg`. Cheap and safe, but it still yields only the
    tensor dump, not a classification. It closes H-04, not H-06.
  - **Option B — firmware change (recommended, separate approval).** Add an SD-JPEG inference
    loop: for each `plant_ai/test/t67_*.jpg`, preprocess → stage → restore → `model->run()` →
    log raw int8 outputs + argmax + latency, and write the existing per-inspection JSON.
    This is the only way to satisfy "all five classes" and "accuracy vs labels" on real ESP-DL
    kernels. It changes production firmware source, so it needs its own build + flash approval.

Until Option B exists, H-06/H-07/H-08 can be run only on camera frames of a leaf held in front
of the device, which cannot be byte-matched to the PC tensors.

---

## 4. Test cases

### H-01 — Model identity on SD
- **Procedure:** boot device; capture the `check_model_header` lines.
- **Expected:** `Model magic: 'EDL2'`; `Model FNV-1a hash: 0xbf9f40a5`.
- **Pass:** both match.
- **Does not prove:** SHA-256 identity. FNV-1a is 32-bit. Confirm the SD copy's SHA-256 by
  reading the card on a PC, or accept a weaker guarantee and say so.
- **Result:** _not executed_

### H-02 — ESP-DL embedded reference vector
- **Procedure:** capture the `model->test()` block.
- **Expected:** no error; ESP-DL compares its own embedded input/output pair.
- **Pass:** the library reports success for the retained model.
- **Does not prove:** anything about real images — it is the model's self-consistency check.
- **Result:** _not executed_

### H-03 — Repeated inference determinism on identical input
- **Procedure:** capture the Phase 5 benchmark summary.
- **Expected:** `output_variations=0` across 20 measured runs on the same synthetic input;
  warm-up and final output vectors identical; min/max/avg latency recorded.
- **Pass:** `output_variations=0`. Any non-zero value reproduces the Task #61 class of failure
  and blocks the rest of the protocol.
- **Result:** _not executed_

### H-04 — Identical input tensor, PC vs device (per image)
- **Procedure (Option A):** for each of the 10 slots, copy `sd_card/plant_ai/test/t67_*.jpg` to
  `ov3660_800x600.jpg`, boot, read back `phase62_tensor_int8.bin`, SHA-256 it.
- **Expected:** the device dump equals `preprocessed_tensor_sha256` in
  `phase3_expected_device_values.json` — e.g. `t67_0_0` → `69131c538b7946de…68b5`,
  150,528 bytes, NHWC int8.
- **Pass:** byte-identical for all 10. This is the one place bit-exactness *is* the criterion,
  because both sides are the same uint8→int8 LUT applied to the same decoded pixels.
- **Known failure mode:** a JPEG that the device decoder handles differently, or a non-baseline
  JPEG. All 10 were pre-screened as baseline 700×700, so a mismatch here is a real bug, not a
  format artifact.
- **Result:** _not executed_

### H-05 — Input staging integrity
- **Procedure:** during any camera inference run, capture the restore lines.
- **Expected:** `Phase 6.3: Input restore verified (hash=0x…)` with staging hash == tensor hash;
  no `INPUT RESTORE FAILED`.
- **Pass:** verified on every run in the session.
- **Result:** _not executed_

### H-06 — All five classes through real ESP-DL inference
- **Requires:** Option B firmware change.
- **Procedure:** run the 10 SD images; record raw int8 5-tuple, output exponent, argmax, latency.
- **Expected:** five distinct classes represented (2 images each); output exponent −6.
- **Pass criteria must account for saturation:** Phase 1 showed the int8 output rails are hit on
  182/185 val images (positive rail) and 185/185 (negative rail), so several classes will
  legitimately show `127` / `-128` entries. A saturated vector is not a failure; a
  *non-deterministic* one is.
- **Result:** _not executable with current firmware_

### H-07 — PC PPQ vs device, classification level
- **Requires:** H-06.
- **Procedure:** join device argmax with `pc_fakequant_predicted_class` per slot.
- **Expected (PC reference, from `phase2_hw_dataset/manifest.json`):**

  | slot | true class | PC fake-quant | int8 tie |
  |---|---|---|---|
  | t67_0_0 | Alternaria_Leaf | Alternaria_Leaf | no |
  | t67_0_1 | Alternaria_Leaf | Alternaria_Leaf | no |
  | t67_1_0 | Bacterial_Blight | **Fusarium_Wilt** | no |
  | t67_1_1 | Bacterial_Blight | Bacterial_Blight | no |
  | t67_2_0 | Fusarium_Wilt | Fusarium_Wilt | no |
  | t67_2_1 | Fusarium_Wilt | Fusarium_Wilt | no |
  | t67_3_0 | Healthy_Leaf | Healthy_Leaf | no |
  | t67_3_1 | Healthy_Leaf | Healthy_Leaf | no |
  | t67_4_0 | Verticillium_Wilt | **Alternaria_Leaf** | **yes** |
  | t67_4_1 | Verticillium_Wilt | Verticillium_Wilt | no |

- **Pass:** agreement is reported as a count, not asserted as parity. Numerical deltas per
  element are recorded even when argmax agrees.
- **Interpretation rule:** where PC and device disagree on an image whose input tensor matched
  byte-for-byte in H-04, the difference is in the executors, not the preprocessing. Record it as
  an open numerical divergence; do not call the device wrong or the PC right.
- **Result:** _not executed_

### H-08 — Accuracy and confusion matrix vs independent labels
- **Requires:** H-06.
- **Label status (from `phase2_verify_labels.py`, recorded in the manifest):** 6 of 10 supported,
  3 partially supported, **1 not supported**. `t67_1_1`
  (`val/Bacterial_Blight/val_01307.jpg`) is a green leaf with insect-feeding holes and no visible
  disease lesion — its directory label is disputed.
- **Procedure:** score twice — all 10, and the 9 excluding the disputed slot.
- **Pass:** report accuracy, macro precision/recall/F1 and the 5×5 confusion matrix with n=10 and
  n=9 side by side. With 2 images per class, one error moves accuracy 10 points; state that
  explicitly rather than implying statistical strength.
- **Honesty constraint:** these labels were verified by agent visual inspection, not a certified
  pathologist. Report them as "visually screened labels", never as independent ground truth.
- **Result:** _not executed_

### H-09 — int8 argmax ties
- **Why:** Phase 1 found ties on 29/185 held-out val images and 24/207 test images. Firmware
  argmax uses a strict `>` comparison (`:1374-1380`, `:1652-1657`), so on a tie the **lowest
  class index wins** — deterministic but arbitrary.
- **Procedure:** for every device output vector, count ties at the maximum and flag them.
- **Expected:** `t67_4_0` is already a tie in the PC reference, so it is the natural probe.
- **Pass:** ties are reported as ambiguous predictions, not silently counted as correct or wrong.
- **Result:** _not executed_

### H-10 — Camera-to-prediction path
- **Procedure:** run the Phase 6.3/6.4 blocks against a real leaf; capture capture → preprocess →
  restore → inference → JSON.
- **Expected:** 10 inspections, each with a per-inspection JSON in `/sdcard/plant_ai/results/`,
  `status` recorded, and latency triple (capture / preprocessing / inference).
- **Pass:** every inspection produces a readable JSON whose `raw_outputs_int8` matches the serial
  log for the same `inspection_id`.
- **Result:** _not executed_

### H-11 — SD storage
- **Procedure:** after a run, remove and re-read the card on a PC; verify each JSON parses, tensor
  dumps are 150,528 bytes, and no file is truncated.
- **Expected:** `total sd bytes` for the 10 prepared JPEGs is 751,986; each tensor file 150,528.
- **Pass:** 100% parse rate, sizes exact.
- **Result:** _not executed_

### H-12 — Memory usage
- **Procedure:** capture all `log_memory` lines, including the Task #67 checkpoints
  `after staging alloc` and `after staging free`, plus `Worst-case free heap`.
- **Expected:** staging buffer reports its region (`psram` normally); no monotonic decline across
  the 10 preprocessing runs; worst-case internal and PSRAM free recorded.
- **Pass:** the `after staging alloc` / `after staging free` checkpoints added during Phase 4 of
  this task appear in the log, and free heap returns to its pre-run baseline after the staging
  buffer is freed.
- **Result:** _not executed_

### H-13 — Camera stability
- **Procedure:** run the Phase 6.3A blocks (10 / 50 / 100 consecutive captures, then 20 stress
  captures at JPEG quality 5).
- **Expected:** zero unrecovered capture failures; recaptures within `kMaxCaptureDecodeAttempts=3`
  are logged but do not fail the block.
- **Pass:** all 180 captures produce a usable frame; no brownout or reboot in the log.
- **Result:** _not executed_ (previously characterized in Task #63A on an older build; that is
  not evidence for this build)

---

## 5. Run record template

For each execution, archive:

```
task67_hw_run_<YYYYMMDD>_<nn>/
  serial_boot.log              # H-01, H-02, H-03, H-05, H-12
  serial_camera.log            # H-10, H-13
  sd/phase62_tensor_int8.bin   # per boot, for H-04
  sd/plant_ai/results/*.json   # H-10, H-11
  device_values.json           # values parsed out of the above
  run_meta.json                # bin/elf SHA-256, model SHA-256, IDF version, COM port,
                               # device MAC 1c:db:d4:45:96:10, operator, timestamp
  comparison.json              # H-04/H-07/H-08/H-09 joined against the PC manifest
```

A run is only comparable to this protocol if `run_meta.json` records the same firmware bin hash
as above; a rebuilt firmware invalidates every Expected value that depends on code paths.

## 6. Prerequisites before any hardware run

1. Explicit flashing approval — not granted in Task #67.
2. Fresh non-destructive `read_flash` backup, hash-verified, before flashing (the Task #63
   attempt never connected, so no backup from it exists).
3. SD card content verified: model file FNV-1a `0xbf9f40a5`, the 10 `t67_*.jpg` files, and
   `plant_ai/results/` writable.
4. COM27 identified and responding (Task #57 procedure).
5. If H-06/H-07/H-08 are in scope: Option B firmware implemented, reviewed, and rebuilt —
   which changes the bin hash above and requires this document to be re-issued.
