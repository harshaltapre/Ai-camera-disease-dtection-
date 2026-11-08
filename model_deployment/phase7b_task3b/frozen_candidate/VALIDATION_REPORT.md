# Frozen Candidate Validation Report — Corrected E07

**Freeze ID:** E07_SHIFT_FIXED_FROZEN_2026_11_04
**Frozen:** 2026-11-04 (UTC)
**Model:** `candidate.espdl` — SHA-256 `8fabbb832c6d0195fe86aff5ac91f5bc201dc4d8996001219b96ab4c88a042f9` (1,946,160 bytes)
**Derived from:** E07 (`E07_kl_eq_tqt_100_per_channel`, SHA-256 `6dd87cb0c130e5afac97279e5d552df7b2926745265937a845e53f61b4da3141`, preserved unmodified)

## Correction applied

| Op | Tensor | Exponent before | Exponent after | Shift violations |
|---|---|---|---|---|
| node_conv2d_2 (SE1 fc1) | relu_1 | -27 | -17 | -10 min → 0 |
| node_conv2d_13 (SE2 fc1) | relu_6 | -27 | -11 | -16 min → 0 |

Mechanism: dominator (`node_relu_1` / `node_relu_6` ACTIVATED output quantization config) `_scale` replaced with the minimal power-of-two scale satisfying
`output_exponent ≥ input_exponent + max(weight_exponent)` (ESP-DL constraint `output_exponent - input_exponent - weight_exponent ≥ 0`).
No other layer touched. Output scale (0.25, exponent -2) unchanged. Reproduction script: `fix_negative_shifts.py`; details: `fix_report.json`.

## Full validation (207/207 val images, fake-quant TorchExecutor)

| Metric | Corrected E07 | Original E07 | Δ |
|---|---|---|---|
| Accuracy | 0.9468599034 (94.6860%) | 0.9468599034 | 0.0 |
| Macro precision | 0.9380207402 | 0.9380207402 | 0.0 |
| Macro recall | 0.9453398916 | 0.9453398916 | 0.0 |
| Macro F1 | 0.9412077801 | 0.9412077801 | 0.0 |
| PyTorch agreement | 0.9661835749 | 0.9661835749 | 0.0 |
| Logit correlation (Pearson) | 0.9786541171 | 0.9786541171 | 0.0 |

Confusion matrix (rows = true, cols = predicted; order: Alternaria, Bacterial Blight, Fusarium Wilt, Healthy, Verticillium Wilt):

```
[[25, 0, 0, 0, 1],
 [ 1, 30, 0, 0, 2],
 [ 0, 2, 48, 0, 1],
 [ 0, 0, 0, 50, 0],
 [ 2, 2, 0, 0, 43]]
```

Targets: accuracy ≥ 93% ✔, macro F1 ≥ 0.93 ✔, no prediction collapse ✔.

## SE block analysis (Task 3C-1 requirements)

- **relu_1 all-zero:** 207/207 images (100%). **relu_6 all-zero:** 207/207 images (100%).
- Pre-ReLU ranges: conv2d_2 ∈ [-0.0866, -2.75e-5] (never positive); conv2d_13 ∈ [-3.4785, 0.0].
- Downstream SE gates conv2d_3 (SE1 fc2) and conv2d_14 (SE2 fc2): all-zero on 207/207 images — the SE blocks are functionally dead in this trained model, and the correction changes nothing downstream (0 × any scale = 0).
- SE pool inputs healthy: mean ∈ [0.0625, 2.84375], mean_1 ∈ [-0.3125, 3.96875] — no upstream collapse feeding the dead gates.
- **Numerical instability detected: false.**

## Output saturation

Output quantization: scale 0.25, exponent -2, representable [-32.0, 31.75]. Observed logits ∈ [-11.25, 30.5]. Saturated high: 0, saturated low: 0, positive-rail images: 0.

## Freeze status

- Original E07 preserved; nothing overwritten.
- Test split NOT evaluated (`test_split_evaluated: false`).
- Hardware parity test pending (`firmware/esp32/espdl_test_3b`); SD-card path `/sdcard/plant_ai/model/E07_shift_fixed.espdl`.
- Full machine-readable results: `full_verification.json`; provenance/checksums: `freeze_manifest.json`.
