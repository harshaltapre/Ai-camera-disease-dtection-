# Task 62 item 6 — Gate A root cause: ESP-DL ignores the int32 bias exponent

Date: 2026-11-05. Method: **offline only** — ESP-DL v3.3.14 source, the two build
trees' generated tables, and the three `.espdl` artifacts. Nothing was flashed,
no model or quantization parameter was modified, no SD card content was touched.

## Verdict

Gate A fails because `E01_shift_fixed.espdl` is **internally inconsistent in its bias
scales**, and the ESP32-S3 s8 kernels have no way to notice.

ESP-DL adds the int32 bias payload straight into the int32 accumulator with no
scale correction:

- `dl/base/dl_base_conv_args.hpp:413` — `args.bias_element = bias->get_element_ptr()`
  (the bias tensor's exponent is never read; a component-wide search for a bias
  exponent read finds exactly one hit, in `dl_module_layer_normalization.hpp:222`,
  which is not a conv path).
- `dl/base/isa/tie728/dl_tie728_s8.S:325-329` — `tie728_s8_conv2d_bias`
  `EE.VLD.128.IP bias_v, bias_ptr, 16` then `EE.VADDS.S8 output_v, output_v, bias_v`.

So the device computes `bias_effective = bias_int32 * 2 ** (data_exp + filter_exp)`,
while ESP-PPQ's `TorchExecutor` (and `QuantVariableToIntPattern`,
`espdl/parser/espdl/export_patterns.py:485-517`) uses the bias's **own** scale
`2 ** bias_exp`. The two agree only while

> **invariant: `bias_exp == data_exp + filter_exp` for every Conv/Gemm.**

## Measurements (`audit_bias_scale_consistency.py`)

| artifact | Conv/Gemm with int32 bias | invariant violations | device outcome |
|---|---|---|---|
| `cotton_disease_espdl_w8a8_optimized` (`a9e8ea14…`) | 54 | **0** | `model->test()` **Pass** (`phase63a_serial.log:85-104`) |
| E01 pre-fix (`67d11c62…`) | 54 | **0** | never run on device |
| `E01_shift_fixed` (`45cff79b…`) | 54 | **2** | `test()` Fail, output `[127,-57,-128,-105,-56]` vs `[-2,127,-128,-128,-3]` |

The two violations are exactly the two nodes `fix_e01_shifts.py` edited — it raised
the activation exponents `relu_1: -27 -> -21` and `relu_6: -27 -> -10` without
re-baking the biases of the convs that consume them:

| node | data | filter | acc scale | bias exp | delta | bias payload |
|---|---|---|---|---|---|---|
| `[005] node_conv2d_3` | −21 | −12 | 2^−33 | −39 | **+6** | 16/16 channels at the ±2^19 export clip rails |
| `[023] node_conv2d_14` | −10 | −6 | 2^−16 | −33 | **+17** | 96/96 channels at the ±2^19 export clip rails |

Impact, in output LSBs:

- `conv2d_3`: `2^19 * 2^−33 = 6.1e-5` against an output step of `2^−7` → 0.008 LSB. **Harmless.**
- `conv2d_14`: `2^19 * 2^−16 = 8.0` against a full scale of `127 * 2^−6 = 1.98`.
  After `mac_shift = 10` the bias alone is `524288 >> 10 = 512` counts, so every
  channel of `conv2d_14` is pinned to ±127 by its own bias. The PC reads the same
  payload as `6.1e-5`, i.e. bias ≈ 0. **This is the divergence**, and it is why the
  failure looks like mid-network saturation rather than a small rounding drift.

## Confounds eliminated on the way

1. **The local `spec/select/Conv.yml` rewrite cannot be responsible.** The vendored
   spec adds 96 rules and changes 0 shared rules; all 96 additions carry
   `per_ch=true`. The *generated* table proves it:
   `espdl_inference/build/.../dl_conv_select.inc` (210 rows) vs
   `espdl_diag_61/build/.../dl_conv_select.inc` (306 rows) differ by 96 pure
   insertions, `0` removed or modified, and every added key has bit 8 (per-channel)
   set. `dl_base_conv_select.cpp:26-37` is an exact-key binary search
   (`it->key != key -> false`), and E01 is entirely per-tensor (`per_ch` bit clear),
   so no added row can shadow a row E01 uses.
2. **The patched `dl_tie728_s8.S` is not a differentiator either.** All three
   vendored copies — `espdl_inference`, its phase-5 backup, and `espdl_test_3b`
   (which `espdl_diag_61` shares by `CMakeLists.txt` design) — contain the same
   3-line patch. It replaces upstream's `bltz \mac_shift` per-channel test with
   `mac_shift == INT_MIN`, matching what the C++ side actually writes
   (`dl_base_conv_args.hpp:405`, `dl_base_conv_select.hpp:49`). That is why the
   production model can carry `mac_shift = -10` and `-17` and still pass.
3. **Every documented device arithmetic constraint is met *better* by E01 than by
   the model that passes** (`compare_artifact_shift_profiles.py`): E01 conv
   `mac_shift` spans 0…26 with no left shifts, production spans −17…32. So
   "negative shift" / "too-large shift" / "per-channel unsupported on S3" cannot
   explain Gate A.
4. **The exporter's own guard does not cover this.** `espdl_exporter.py:456-468`
   only checks `output_exponent - input0 - input1 >= 0` for Conv/Gemm/MatMul/Mul;
   nothing checks bias consistency, and `fix_e01_shifts.py`'s `shift_violations()`
   inspected only `{"Conv","Gemm"}`. That gap is why a "PC-verified" repair could
   still ship an artifact the device cannot honor.

## What this does *not* change

Items 1-2 and 3-5 of the authorized scope stand on their own: ESP-DL's
`MemoryManagerGreedy` does alias the graph input and output buffers, and the input
must be preserved and re-supplied before every run (Task 61's non-determinism is a
separate, real defect). Bias-scale inconsistency explains the **deterministic**
`test()` mismatch; it does not excuse the buffer-lifetime problem, and fixing one
does not fix the other.

## Options for the user's decision

**A — device A/B, no quantization change (recommended first).** Run the *pre-fix*
E01 (`67d11c62…`, bias invariant holds 54/54, own embedded vector
`[127,-50,-128,-110,-75]`) through `model->test()` on the same firmware. Needs one
build only because `espdl_diag_61/main/diag_main.cpp:650-698` hard-aborts on a
model-hash mismatch; the model file itself is already on the card path convention.
Prediction: pre-fix E01 passes `test()` while `E01_shift_fixed` fails. That confirms
the root cause on hardware without touching the model or its quantization.

**B — consistency repair of `E01_shift_fixed`.** Re-bake the two stale biases so
`bias_exp == data_exp + filter_exp` (for `conv2d_14` the float bias then needs
`1.87 * 2^16 = 1.2e5`, comfortably inside the ±2^19 clip — the raised activation
exponent makes the bias *more* representable, it just has to be re-encoded).
This changes an exported artifact's quantization data, so it needs an explicit
decision, and per the standing constraint it is justified only as repairing an
inconsistent artifact, not as tuning to force a match.

Both options need a firmware build approval, and flashing needs separate approval.

## Scripts and evidence

- `audit_bias_scale_consistency.py` → `task62_bias_scale_consistency.json`
- `diff_conv_selection_spec.py` (rule-level spec diff), `compare_artifact_shift_profiles.py` → `task62_shift_profile_comparison.json`
- `audit_espdl_exponents.py` (run per artifact) → `task62_exponent_audit_*.json`
- `emulate_device_bias_rescale.py` → `task62_device_bias_emulation.json` — **negative
  result, recorded deliberately**: the PC simulator re-quantizes parameter values
  with their own TQC (`QuantVariableToIntPattern`), so injecting the device's
  reinterpretation into `graph.pkl` is a no-op. The quantified impact above is
  therefore derived from the artifact payloads and the kernel arithmetic, not from
  this simulation.
- Baseline reproduction still holds: `task62_embedded_testvalue_repro.json` shows
  the embedded input is byte-exactly `val_00065.jpg` under both rounding
  conventions, i.e. exporter and PC agree and the device was the only outlier.
