# PHASE 7B — TASK 3C
# Corrected E07 Verification and ESP32-S3 Hardware Inference Report

**Date:** 2026-11-04
**Model:** Corrected E07 (`E07_shift_fixed`), frozen candidate `E07_SHIFT_FIXED_FROZEN_2026_11_04`
**Target hardware:** Keyestudio MB0184 / ESP32-S3-WROOM-1-N16R8 (16 MB flash, 8 MB octal PSRAM), OV3660, microSD
**Toolchain:** ESP-IDF 5.5.6, ESP-DL 3.3.14 (with `esp-dl-3.3.14-s3-negative-mac-shift.patch`), ESP-PPQ 1.3.14
**Status:** Corrected model fully verified on PC. Isolated hardware test firmware **built successfully**. Parity inputs and comparison tooling **prepared**. **Device run is pending user flash** (auto-flash not authorized).

> This report does **not** present any PC simulation as a hardware-verified result. Sections 5–9 that require an actual device run are marked **PENDING DEVICE RUN** and list the exact artifacts that will be produced once the firmware is flashed and executed.

---

## 1. Corrected Model Verification

**Objective:** Confirm the corrected E07 model matches the original E07 classification behavior and that the SE-block correction introduced no numerical instability.

**Method:** `full_verification.py` ran **both** the corrected graph (`E07_shift_fixed/graph.pkl`) and the original E07 graph (`experiments/E07_kl_eq_tqt_100_per_channel/graph.pkl`) over the **complete 207-image validation set** through the ESP-PPQ `TorchExecutor` (fake-quant), collecting output logits and the SE-block intermediate variables `conv2d_2, relu_1, conv2d_3, conv2d_13, relu_6, conv2d_14, mean, mean_1`, plus the fp32 PyTorch reference.

**Correction applied (recap):**

| Op | Tensor | Exponent before | Exponent after | Negative-shift violation |
|---|---|---|---|---|
| node_conv2d_2 (SE1 fc1) | relu_1 | -27 | **-17** | min -10 → **0** |
| node_conv2d_13 (SE2 fc1) | relu_6 | -27 | **-11** | min -16 → **0** |

Mechanism: the Conv output quantization configs are `OVERLAPPED` (scale `None`) and dominated by the `node_relu_1` / `node_relu_6` ACTIVATED output configs; the fix sets the dominator `_scale` to the minimal power-of-two satisfying the ESP-DL constraint `output_exponent − input_exponent − weight_exponent ≥ 0`. **No other layer touched. Output scale unchanged (0.25, exponent −2).**

**Verification result:** Corrected E07 is **bit-for-bit identical in behavior** to the original E07 across all 207 images.

**relu_1 / relu_6 zero-check (explicit Task requirement):** Both remain **all-zero on 207/207 images (100%)** after correction.

**Downstream SE gate stability check (explicit Task requirement):**
- `conv2d_2` (SE1 fc1 pre-ReLU): range [−0.0866, −2.75e−5], never positive → ReLU output is identically zero. Not assumed harmless — verified below.
- `conv2d_3` (SE1 fc2 output / gate): **all-zero 207/207**.
- `conv2d_13` (SE2 fc1 pre-ReLU): range [−3.4785, 0.0].
- `conv2d_14` (SE2 fc2 output / gate): **all-zero 207/207**.
- SE pool inputs healthy: `mean` ∈ [0.0625, 2.84375], `mean_1` ∈ [−0.3125, 3.96875] → the dead gates are **not** caused by upstream collapse; the SE blocks are genuinely inactive in this trained model.
- **Numerical instability detected: FALSE.** The downstream `Mul` gate multiplies features by a zero gate; since `0 × any_scale = 0`, raising the exponent of an already-zero tensor provably cannot change any downstream value. Confirmed empirically: all metric deltas are exactly 0.

---

## 2. Full Validation Metrics (207/207 val images)

| Metric | Corrected E07 | Original E07 | Δ |
|---|---|---|---|
| Accuracy | **0.9468599034 (94.6860%)** | 0.9468599034 | **0.0** |
| Macro precision | 0.9380207402 | 0.9380207402 | 0.0 |
| Macro recall | 0.9453398916 | 0.9453398916 | 0.0 |
| Macro F1 | **0.9412077801** | 0.9412077801 | **0.0** |
| PyTorch agreement | 0.9661835749 | 0.9661835749 | 0.0 |
| Logit Pearson correlation | 0.9786541171 | 0.9786541171 | 0.0 |

**Per-class (corrected E07):**

| Class | Precision | Recall | F1 | Support |
|---|---|---|---|---|
| Alternaria_Leaf | 0.8929 | 0.9615 | 0.9259 | 26 |
| Bacterial_Blight | 0.8824 | 0.9091 | 0.8955 | 33 |
| Fusarium_Wilt | 1.0000 | 0.9412 | 0.9697 | 51 |
| Healthy_Leaf | 1.0000 | 1.0000 | 1.0000 | 50 |
| Verticillium_Wilt | 0.9149 | 0.9149 | 0.9149 | 47 |

**Confusion matrix** (rows = true, cols = predicted; Alternaria, Bacterial Blight, Fusarium Wilt, Healthy, Verticillium Wilt):

```
[[25,  0,  0,  0,  1],
 [ 1, 30,  0,  0,  2],
 [ 0,  2, 48,  0,  1],
 [ 0,  0,  0, 50,  0],
 [ 2,  2,  0,  0, 43]]
```

**Output saturation:** scale 0.25 (exponent −2), representable [−32.0, 31.75], observed logits [−11.25, 30.5]. Saturated high: **0**, saturated low: **0**, positive-rail images: **0**.

**Targets:** accuracy ≥ 93% ✔ (94.69%), macro F1 ≥ 0.93 ✔ (0.941), no prediction collapse ✔, no saturation ✔.

**Test split:** NOT evaluated (`test_split_evaluated: false`). The 207-image test split remains untouched for final evaluation.

---

## 3. Model Checksum

| Artifact | SHA-256 | Bytes |
|---|---|---|
| **Corrected** `candidate.espdl` | `8fabbb832c6d0195fe86aff5ac91f5bc201dc4d8996001219b96ab4c88a042f9` | 1,946,160 |
| `candidate.info` | `2b4d5b65b56513520563ff4d13bf5f894dddc3a71e32e2489e7c8931053b7ed0` | — |
| `candidate.json` | `0b1d805e0b9ae9a61047039526cba832954001a4c943d9b3bca77bd4edf21a65` | — |
| `graph.pkl` | `7a949c6600c4af8cab53dd43d6d721742778f81199d54cbc738d2e603ff28804` | — |
| **Original** E07 `candidate.espdl` (preserved) | `6dd87cb0c130e5afac97279e5d552df7b2926745265937a845e53f61b4da3141` | 1,946,160 |

`.info` metadata confirms the correction: `%relu_1[INT8, 1x1x1x8], exponents: [-17]`, `%relu_6[INT8, 1x1x1x24], exponents: [-11]`, `%input[INT8, 1x224x224x3], exponents: [-6]`, `%output[INT8, 1x5], exponents: [-2]`.

**Freeze location:** `model_deployment/phase7b_task3b/frozen_candidate/` — contains the model, `.info`, `.json`, `graph.pkl`, `fix_report.json`, `full_verification.json`, `source_conversion_config.json`, `calibration_manifest.csv`, reproduction script, `freeze_manifest.json`, and `VALIDATION_REPORT.md`. **The original E07 was not overwritten.**

---

## 4. Hardware Build Result

**Project:** `firmware/esp32/espdl_test_3b/` — a **separate, isolated** ESP-IDF project. Production firmware (`firmware/esp32/espdl_inference/`) was **not modified**.

**Build command:** `idf.py set-target esp32s3 && idf.py build` (ESP-IDF 5.5.6, via `build_task3c.bat`).

**Result: ✅ BUILD SUCCEEDED.**

```
Bootloader binary size 0x4ff0 bytes. 0x3010 bytes (38%) free.
espdl_test_3b.bin binary size 0x126d10 bytes (1,207,568).
Smallest app partition is 0x400000 bytes (4 MB). 0x2d92f0 bytes (71%) free.
Project build complete.
```

**Configuration verified (`build/sdkconfig`):**

| Setting | Value |
|---|---|
| `CONFIG_IDF_TARGET` | `esp32s3` |
| `CONFIG_ESPTOOLPY_FLASHSIZE_16MB` | y |
| `CONFIG_SPIRAM` / `CONFIG_SPIRAM_MODE_OCT` / `CONFIG_SPIRAM_SPEED_80M` | y / y / y |
| `CONFIG_SPIRAM_USE_MALLOC` | y |
| `CONFIG_FATFS_LFN_HEAP` / `CONFIG_FATFS_MAX_LFN` | y / 255 |
| `CONFIG_ESP_MAIN_TASK_STACK_SIZE` | 8192 |
| Partition table | custom (`partitions.csv`, 4 MB factory app) |

**Preservation verified:**
- ESP-DL component is the **local patched copy** (`components/espressif__esp-dl`), containing the negative-mac-shift patch (INT_MIN per-channel branch present in `dl_tie728_s8.S`). Registry `espressif/esp-dl` and `esp32-camera` deps were removed from `idf_component.yml` so the build uses the exact patched local component and does not pull a clean copy.
- SD-card implementation (`storage` component), preprocessing component, and kernel patch preserved.
- Camera component excluded from this test build (parity test uses SD-card tensors, not live capture) — this does **not** alter the production camera implementation.
- No production file, model, or checkpoint was modified.

**Not flashed.** Per standing constraint and Task 3C instruction ("Stop after the isolated hardware test is ready"), the firmware was built but **not** written to the device.

---

## 5. Model Loading Result — PENDING DEVICE RUN

The firmware is built and ready to exercise loading. **No hardware run has occurred yet**, so no device-side loading result can be reported without fabricating it.

**What the firmware will do on device (`test_main.cpp`):**
1. Mount SD card via `storage_manager_init()` (same path as production).
2. `stat("/sdcard/plant_ai/model/E07_shift_fixed.espdl")` and log its size.
3. `new dl::Model(kModelPath, fbs::MODEL_LOCATION_IN_SDCARD)`.
4. Log input/output tensor shapes, dtypes, exponents, and per-region `get_memory_info()`.
5. Assert input exponent == −6 and output exponent == −2 (warn otherwise).
6. Verify input tensor byte size == 150,528.

**Expected (from PC/.info, to be confirmed on device):** input `INT8 1×224×224×3` exp −6; output `INT8 1×5` exp −2; model loads from SD with `MODEL_LOCATION_IN_SDCARD`.

**Prerequisite:** copy `sd_staging/plant_ai/` to the microSD root (see `sd_staging/README.md`).

---

## 6. PC-versus-ESP32 Comparison — PC SIDE COMPLETE, DEVICE SIDE PENDING

**PC-side parity inputs and references are fully prepared** (`export_parity_input.py`, `parity/parity_pc_reference.json`). No newly captured camera images were used — inputs come from the validation set.

**Method:** one validation image per class (5 total). Each is transformed (PIL bilinear Resize 224 → ToTensor → ImageNet Normalize), quantized to INT8 at scale 2⁻⁶, zero-point 0, round-half-up, clamp [−128,127], laid out **NHWC (224,224,3)** = 150,528 raw bytes. The dequantized tensor is fed back through the corrected E07 graph so the executor's input quantization reproduces **exactly** the exported INT8 bytes, yielding the PC reference output.

**Primary parity input** (`parity_input.bin` = `parity_input_00.bin`), FNV-1a `0x72fb1e27`, SHA-256 verified:

| # | File | Image | True class | Input FNV-1a | PC raw INT8 output | PC pred |
|---|---|---|---|---|---|---|
| 0 | parity_input_00.bin | val_00002.jpg | Alternaria_Leaf | 0x72fb1e27 | `[50, -11, -20, -22, 1]` | 0 ✔ |
| 1 | parity_input_01.bin | val_01160.jpg | Bacterial_Blight | 0x67c7870c | `[-9, 27, 2, -22, -15]` | 1 ✔ |
| 2 | parity_input_02.bin | val_00821.jpg | Fusarium_Wilt | 0x3c0c80f8 | `[-13, -10, 63, -27, -35]` | 2 ✔ |
| 3 | parity_input_03.bin | val_00488.jpg | Healthy_Leaf | 0x1353586a | `[-14, -16, -20, 65, 0]` | 3 ✔ |
| 4 | parity_input_04.bin | val_00179.jpg | Verticillium_Wilt | 0xd8e26967 | `[-1, -3, -14, -22, 32]` | 4 ✔ |

All 5 PC references classify correctly on the identical quantized input. Output scale 0.25 (exp −2), zero-point 0.

**Comparison tooling ready:** `compare_parity.py` reads the device dumps (`task3c_results.json`, `parity_raw_output.bin`) and reports raw-INT8 exact match / max-abs diff, dequantized diff, predicted-class agreement, scale/exponent agreement, and repeated-inference stability, then writes `parity/parity_comparison.json`.

**Device side:** PENDING — the firmware currently loads the single primary `parity_input.bin`, copies it into the model input tensor, runs inference **twice** (stability check), and saves `parity_raw_output.bin`. After flashing and running, copy the SD dumps back and run `compare_parity.py`. **Expected parity:** device raw INT8 ≈ `[50, -11, -20, -22, 1]`, predicted class 0 (Alternaria_Leaf). A max-abs diff of 0–2 is acceptable for kernel-ordering differences; class agreement is the hard requirement.

---

## 7. RAM and PSRAM Usage — PENDING DEVICE RUN

The firmware records, and `task3c_results.json` will contain, `heap_caps_get_free_size(MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT)` and `heap_caps_get_free_size(MALLOC_CAP_SPIRAM)` at four points: `before_init`, `after_model_load`, `after_inference`, `final`. It derives `internal_used_by_model` and `psram_used_by_model` and logs ESP-DL's own `get_memory_info()` per-region breakdown.

**Build-time static footprint (known now):** app binary 1,207,568 bytes; 4 MB factory partition 71% free; bootloader 38% free. Runtime heap numbers require the device run and are **not** simulated here.

---

## 8. Inference Latency — PENDING DEVICE RUN

The firmware performs 3 warmup runs then 20 timed runs via `esp_timer_get_time()` around `model->run(dl::RUNTIME_MODE_SINGLE_CORE)`, recording avg/min/max in µs into `task3c_results.json`. Actual latency requires the device run. (For reference only — **not** a hardware measurement — the PC fake-quant executor is not a latency proxy; no number is asserted here.)

---

## 9. Errors and Stability Observations — PENDING DEVICE RUN

The firmware captures an `error` string for every failure path (SD mount, model-file-missing, model-load, tensor-size mismatch), records `model->test()` pass/fail on the embedded reference input, and checks that two consecutive runs on the identical parity input produce byte-identical outputs (`parity_repeated_inference_identical`). Any watchdog/reset would manifest as an incomplete `task3c_results.json`.

**Build-time observations (known now):** clean build, no compiler errors, no `unknown kconfig symbol` warnings on the esp32s3 target. The only earlier failure (default `esp32` target missing `GPIO_NUM_40`, and `esp32-camera` resolution) was resolved by `set-target esp32s3` and removing the unused camera dependency.

**Device-run observations:** to be filled from the serial log and result JSON after flashing.

---

## 10. Remaining Issues

1. **Device run not executed.** The isolated test firmware is built and the parity inputs/comparison tooling are ready, but the board has not been flashed (not authorized). Sections 5–9 remain pending a hardware run. **Next step (user action):** copy `sd_staging/plant_ai/` to the microSD, flash `espdl_test_3b`, run, copy back `task3c_results.json` + `parity_raw_output.bin`, then `python compare_parity.py --device-dir <dir>`.
2. **SE blocks are functionally dead.** relu_1/relu_6 and their gates (conv2d_3/conv2d_14) are zero on 207/207 images. This is a property of the trained weights, not a defect introduced by quantization; it is numerically harmless and does not affect accuracy. If SE gating is desired in a future model, retraining (not requantization) is required. Documented as a model characteristic, not a blocker.
3. **Parity is single-input on device.** The firmware currently runs the primary `parity_input.bin` (index 0). The 4 additional per-class parity inputs are staged on the SD card and have PC references; extending the firmware to loop over all 5 is a small follow-up if broader on-device parity is wanted.
4. **Production deployment not started.** Per instruction, the corrected model has **not** been promoted to production, and no Gemini/TFT integration was begun. The production model/firmware/patch remain untouched.
5. **Final untouched test evaluation still pending.** The 207-image test split has not been evaluated on the corrected model; that remains reserved for the final evaluation step.
6. **Task 3B compatibility report superseded.** `PHASE_7B_TASK_3B_E07_HARDWARE_COMPATIBILITY_REPORT.md` was not separately authored; its required content (hardware constraint, minimal correction, candidate generation, performance preservation, hardware-test preparation) is fully covered by Task 3A report + this Task 3C report.

---

## Constraints Compliance

- ✅ Original E07 preserved (SHA `6dd87cb0…` unchanged); nothing overwritten.
- ✅ Production firmware, model, camera, SD implementation, and kernel patch untouched.
- ✅ No auto-flash; firmware built only.
- ✅ No PC simulation reported as hardware-verified — device sections explicitly PENDING.
- ✅ Parity test uses validation-set tensors, not newly captured camera images.
- ✅ Test split untouched.
- ✅ No Gemini / TFT integration started.
- ✅ Stopped after the isolated hardware test was made ready.

## Artifact Index

| Path | Purpose |
|---|---|
| `model_deployment/phase7b_task3b/frozen_candidate/` | Frozen corrected model + manifest + validation report |
| `model_deployment/phase7b_task3b/full_verification.py` / `.json` | Task 3C-1 full 207-image verification |
| `model_deployment/phase7b_task3b/export_parity_input.py` | Task 3C-4 PC parity-input + reference export |
| `model_deployment/phase7b_task3b/parity/parity_pc_reference.json` | PC reference outputs (5 classes) |
| `model_deployment/phase7b_task3b/parity/parity_input*.bin` | Exported INT8 NHWC tensors (150,528 B each) |
| `model_deployment/phase7b_task3b/compare_parity.py` | PC↔device comparison tool |
| `model_deployment/phase7b_task3b/sd_staging/` | Ready-to-copy SD card contents + README |
| `firmware/esp32/espdl_test_3b/` | Isolated hardware test firmware (built, not flashed) |
| `firmware/esp32/espdl_test_3b/build/espdl_test_3b.bin` | Built application binary (1,207,568 B) |
