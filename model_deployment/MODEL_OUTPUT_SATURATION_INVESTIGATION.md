# Phase 2 — ESP-DL Output Saturation Investigation

Date: 2026-11-03
Model under investigation: `model_deployment/baseline_w8a8_optimized/cotton_disease_espdl_w8a8_optimized.espdl` (1,788,944 bytes)
Status: **PC-side investigation complete. No production model, firmware or SD-card file was modified. No flashing was performed. All measurements below are PC (ESP-PPQ / PyTorch) results unless explicitly labelled "hardware".**

---

## 1. Root cause of output saturation

**The output tensor's quantization scale is calibrated *before* the TQT pass, and TQT then inflates the classifier logits by more than 10× without the output scale ever being re-calibrated.**

Measured sequence inside the deployed recipe (KL calibration + layerwise equalization + TQT):

| Stage | Observed classifier logit range | Output tensor scale |
|---|---|---|
| During `RuntimeCalibrationPass` (KL), before TQT | −2.76 … +2.26 (abs max 2.76) | **0.015625 = 2⁻⁶** chosen here |
| During TQT optimization (same graph, same images) | −15.81 … **+32.01** | unchanged (still 2⁻⁶) |
| Final exported graph, 207 test images | clips at **−2.000 / +1.984** | 2⁻⁶ |
| Same graph with output scale widened to 0.25 | −6.75 … +13.75 | 2⁻² |

Evidence: `model_deployment/investigation_observed_range_notqt.log`, `model_deployment/investigation_observed_range_tqt.log` (instrumented `TorchExecutor.forward`, 201 calls without TQT, 6401 calls with TQT).

Consequences:

- The int8 output tensor with exponent −6 can only represent **[−2.000, +1.984]**. Real logits reach **+32**, so the winning logit is pinned at **+127 on effectively every image** (mean per-image abs max = 2.000 across the test set).
- On **25 of 207** test images **two or more** logits sit at the +127 rail simultaneously, so `argmax` is decided by index tie-breaking rather than by the model.
- Confidence values derived from these outputs are meaningless; the output is **logits, not probabilities**.
- This explains the hardware symptom in Phase 6.4: repeated `raw value 127` and predictions collapsing onto classes 1/3/4 only.

Secondary contributor: KL calibration itself chose a ±2 range for a tensor that already spanned ±2.76 before TQT, i.e. it clips even without TQT. Without TQT the effect is mild (logits only reach ±2.5); with TQT it becomes severe. TQT cannot simply be dropped — removing it collapses accuracy to 20% (single-class predictions), so the correction must fix the output scale, not the recipe.

Ruled out as root causes:

- **Calibration data coverage** — calibration logits reach ±32 during TQT; the data is consumed and representative (`investigation_calib_consumption.log`).
- **Camera / preprocessing** — previously validated against the PC reference; saturation is already present in the PC export's own embedded test output.
- **ESP-DL inference kernel** — saturation exists in the PC-generated `.info` test values before any hardware runs.
- **Calibration algorithm choice alone** — `kl`, `minmax`, `percentile` and the default all produce 0.015625–0.03125, all far too small (`investigation_output_scale.log`).

---

## 2. PC versus ESP32-S3 comparison with identical input tensors

### 2.1 Identical embedded test vector (same `.espdl` file, same embedded int8 input)

| Source | Raw int8 output | Dequantized (×0.015625) | Argmax |
|---|---|---|---|
| PC export `.info` (deployed model) | `[-128, 127, -128, -128, 127]` | `[-2.0, 1.984, -2.0, -2.0, 1.984]` | class 1 (tied with class 4) |
| ESP32-S3 `model->test()` (hardware log) | `[-24, 127, -128, -128, -6]` | `[-0.375, 1.984, -2.0, -2.0, -0.09375]` | class 1 |

Both agree on the class for this vector, but the **individual logit values differ substantially** (−128 vs −24 on class 0, +127 vs −6 on class 4). Output clipping alone cannot explain this: the pre-clip logits must differ between PC fake-quant execution and the ESP32-S3 int8 execution.

### 2.2 Real camera capture (hardware)

`[-128, -36, -128, 101, 127]` → `[-2.0, -0.5625, -2.0, 1.578125, 1.984375]` → reported `Verticillium_Wilt`. The two largest logits are saturated; class 3 and class 4 are separated by a value that the ±2 range cannot represent faithfully.

### 2.3 Open issue (independent of saturation)

Two SE-block convolutions, `node_conv2d_2` and `node_conv2d_13`, violate the ESP-DL requantize constraint `output_exponent − input0_exponent − input1_exponent >= 0` in **every** quantization variant produced so far. The existing kernel patch `firmware/esp32/espdl_inference/patches/esp-dl-3.3.14-s3-negative-mac-shift.patch` handles negative `mac_shift` only in the **unaligned conv2d** assembly path; these are 1×1 convolutions and may take a different kernel.

**This PC↔hardware numerical divergence is not yet root-caused.** It must be re-measured after the output-scale correction, because saturation currently masks most of the signal. It is listed as a separate follow-up in section 5.

---

## 3. Input and output quantization details (deployed model)

| Tensor | Format | Exponent | Scale | Zero point | Representable range |
|---|---|---|---|---|---|
| Input `input` | INT8, 1×224×224×3 (NHWC) | −6 | 0.015625 | 0 | −2.000 … +1.984 |
| Classifier input `hardswish_18` | INT8 | −7 | 0.0078125 | 0 | −1.000 … +0.992 |
| `classifier.3.weight` | INT8 per-tensor, power-of-2 | −10 | 0.0009765625 | 0 | — |
| `classifier.3.bias` | INT32 storage, 20-bit quantization | — | 7.62939453125e-06 | 0 | — |
| Output `output` (current) | INT8, 1×5 | **−6** | **0.015625** | 0 | **−2.000 … +1.984** |
| Output `output` (proposed) | INT8, 1×5 | **−2** | **0.25** | 0 | **−32.000 … +31.750** |

- All activations/weights: W8A8, per-tensor, symmetric, power-of-2 scales, `ROUND_HALF_UP`, target `ESPDL_S3_INT8`.
- Requantize shift for the final linear layer changes from `−6 −(−7) −(−10) = 11` to `−2 −(−7) −(−10) = 15`; both satisfy the ESP-DL non-negative-shift constraint, so the correction does not introduce a new exponent violation.
- Preprocessing feeding the input tensor (unchanged): JPEG → RGB888 → Q22 antialiased bilinear resize to 224×224 → ImageNet normalize → int8 NHWC with exponent −6.
- Output values are **logits**. Any confidence percentage shown later must apply softmax after dequantization; raw int8 values are not confidences.

---

## 4. Actual prediction results across all five classes

Full 207-image test set, PC ESP-PPQ fake-quant execution of the deployed recipe. Only the output tensor scale differs between rows.

| Output scale | Accuracy | Alternaria_Leaf | Bacterial_Blight | Fusarium_Wilt | Healthy_Leaf | Verticillium_Wilt | Images with ≥2 logits at +rail |
|---|---|---|---|---|---|---|---|
| 0.015625 (deployed) | 91.30% | 96% | 88% | 94% | 100% | 79% | **25 / 207** |
| **0.25 (proposed)** | **91.79%** | 92% | 76% | 94% | 100% | **91%** | **0 / 207** |
| 0.5 | 91.79% | 92% | 76% | 94% | 100% | 91% | 0 / 207 |

Confusion matrices (rows = true class, columns = predicted, class order alphabetical):

- Deployed 0.015625: `[[25,0,0,0,1],[0,29,3,0,1],[0,1,48,0,2],[0,0,0,50,0],[5,5,0,0,37]]`
- Proposed 0.25: `[[24,0,0,0,2],[0,25,4,0,4],[0,1,48,0,2],[0,0,0,50,0],[4,0,0,0,43]]`
- 0.5: identical to 0.25.

Logit range with the proposed scale: **−6.75 … +13.75**, comfortably inside ±31.75, so nothing clips. 0.5 gives identical accuracy with extra headroom at coarser logit resolution (0.5 per step vs 0.25).

Reference points from earlier phases: original ONNX fp32 = 94.2%, W8A8 default recipe = 24.64%, W8A16 default recipe = 42.51%.

Interpretation: the deployed model's *weights* were already good (91.3% despite saturation). The correction mainly restores **Verticillium_Wilt** recall (79% → 91%), removes tie-broken argmax decisions, and makes logits/confidence meaningful. It does not claim a large accuracy jump.

Raw data: `model_deployment/investigation_tmp/output_scale_validation.json`, log `model_deployment/investigation_output_scale_validation.log`.

---

## 5. Proposed correction and affected files

### 5.1 Correction (validated on PC, export-feasibility proven)

Set the output tensor's quantization scale to **0.25 (exponent −2)** after quantization and before `.espdl` export:

```python
out_op = list(g.outputs.values())[0].source_op            # node_linear_1
out_op.config.output_quantization_config[0].scale = torch.tensor(0.25, dtype=torch.float32)
```

Feasibility was proven with `model_deployment/export_output_scale_fix.py`: quantize with `skip_export=True`, apply the override, then export through the official `PFL.Exporter(platform=TargetPlatform.ESPDL_S3_INT8)` with regenerated test values.

Resulting candidate (temporary, **not** deployed): `model_deployment/investigation_tmp/fixed_output_scale.espdl` (1,788,992 bytes)

- `.info`: `%output[INT8, 1x5], exponents: [-2]` (deployed model: `[-6]`)
- Embedded test output: `[37, -9, -16, -21, -4]` → `[9.25, -2.25, -4.0, -5.25, -1.0]` — no saturation, correct class for the embedded Alternaria_Leaf image (deployed model's embedded output was `[-128, 127, -128, -128, 127]`).
- `.json` confirms `output` scale = 0.25, zero point 0, all other tensors unchanged.

### 5.2 Files that would change (only after approval)

| File | Change |
|---|---|
| `model_deployment/candidate_a_optimized_w8a8.py` | Add the output-scale override and export via `PFL.Exporter` (or add a new `candidate_b_output_scale_fix.py`, keeping candidate A untouched) |
| New output directory `model_deployment/baseline_w8a8_output_scale_fix/` | New `.espdl` / `.info` / `.json`; **`baseline_w8a8_optimized/` stays untouched** |
| SD card model file | Replaced only after approval and PC/hardware validation, using the same filename so no firmware path change is needed |
| Firmware | **No code change required** — dequantization already reads the exponent from the model. Optional later improvement: softmax for displayed confidence. |
| `patches/esp-dl-3.3.14-s3-negative-mac-shift.patch` | **Unchanged** |

### 5.3 Validation plan before the fix is accepted

1. PC: re-run the 207-image evaluation on the exported candidate (expected ≈91.8%, zero rail ties).
2. Hardware: run `model->test()` on the candidate and compare against its `.info` embedded test output value-for-value.
3. Hardware: capture five real images per class and record raw int8 outputs, dequantized logits and predictions.
4. Confirm inference time and memory are unchanged (same graph, same int8 tensors; only the requantize shift changes).

### 5.4 Separate follow-up (not part of this correction)

If the PC↔hardware value mismatch from section 2.1 persists after the scale fix, investigate `node_conv2d_2` / `node_conv2d_13`:

- The earlier W8A16 dispatch attempt (`dispatching_table.append(...)`) produced bit-identical results and the same exponent errors, i.e. **the dispatch did not take effect** — this needs to be fixed before mixed precision can be used as a remedy.
- Alternative remedy: adjust those two convs' output scales so the requantize shift is non-negative, or extend the assembly patch to the 1×1/aligned kernel path if that is where the negative shift is mishandled.

---

## 6. Hardware test logs and measured performance

No new hardware runs were performed during Phase 2; the investigation was PC-only. The most recent hardware evidence remains the Phase 5/6 ESP-IDF serial log supplied for this investigation:

| Metric | Measured value (hardware) |
|---|---|
| Model file loaded from SD | 1,788,944 bytes |
| Input exponent | −6 |
| Embedded self-test output | `[-24, 127, -128, -128, -6]` |
| Average inference time (Phase 5 benchmark) | **293.24 ms** |
| Preprocessing time | ≈495 ms |
| Total per-image pipeline | ≈795–800 ms |
| Phase 6.3A camera stability | 180 captures, 0 failures |
| Phase 6.4 inspections | 10/10 completed, all showing saturated raw outputs (`127`), only classes 1/3/4 predicted |
| Free internal heap | 265,767 bytes |
| Free PSRAM | 5,888,532 bytes |

These performance figures are expected to be unchanged by the proposed correction, but that must be confirmed by the hardware validation in 5.3 rather than assumed.

---

## Investigation artifacts (all read-only with respect to production files)

- Scripts: `investigate_output_scale.py`, `investigate_calib_consumption.py`, `investigate_ppq_simulation.py`, `investigate_layerwise_snr.py`, `investigate_first_layer.py`, `investigate_trace_collapse.py`, `investigate_variants.py`, `investigate_equalization.py`, `validate_output_scale_fix.py`, `export_output_scale_fix.py`, `investigate_calib_observed_range.py` (all in `model_deployment/`)
- Logs: `model_deployment/investigation_*.log`
- Exported candidates and JSON results: `model_deployment/investigation_tmp/`

## Approval requested

1. Approve the output-scale correction (0.25 / exponent −2) and generation of a new candidate model directory, leaving `baseline_w8a8_optimized/` untouched.
2. Approve flashing the candidate onto the SD card for the hardware validation steps in 5.3 (manual flash by the user; no automatic flashing).
3. Decide whether the `node_conv2d_2` / `node_conv2d_13` PC↔hardware divergence investigation (5.4) runs before or after that hardware validation.
