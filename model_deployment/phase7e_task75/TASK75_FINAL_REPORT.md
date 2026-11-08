# Task #75 — Production W8A8 Model Compatibility and Gate A Investigation

Target artifact: `cotton_disease_espdl_w8a8_optimized.espdl`  |  SHA-256 `a9e8ea141e300f4aa79cdebe36f9d275b6ba030740cb5d2790d1e24d777c9840`

Scope note: read-only investigation. No model was modified or re-exported, no firmware was changed or built, nothing was flashed, no SD card was written, no touchscreen or Gemini work was done. All parsing ran against copies.

## 1. Model integrity and hash

| Item | Value |
|---|---|
| Filename | `cotton_disease_espdl_w8a8_optimized.espdl` |
| SHA-256 | `a9e8ea141e300f4aa79cdebe36f9d275b6ba030740cb5d2790d1e24d777c9840` |
| Expected SHA-256 from the task brief | match |
| Size | 1,788,944 bytes |
| Container | magic `EDL2`, fbs 1,788,928 B + 16 B header = 1,788,944 B |
| Container fully accounted for | True |
| Producer/version metadata inside the artifact | True (so provenance comes from the hash, not the file) |
| Re-verified in Step 4b | True |

Preserved before any analysis ran, and re-hashed afterwards unchanged:

| Artifact | Size | SHA-256 (first 24) |
|---|---:|---|
| task73_firmware / `espdl_inference.bin` | 1,410,544 | `1c1bd4c973b6e38e1edb2de2` |
| task73_firmware / `bootloader.bin` | 20,464 | `be24e180025b1afe58ac649d` |
| task74_firmware / `espdl_inference.bin` | 1,410,544 | `2a007eff4ecf79d732ae2077` |
| task74_firmware / `bootloader/bootloader.bin` | 20,464 | `85b2455b72cce77fc0409372` |
| task74_firmware / `partition_table/partition-table.bin` | 3,072 | `fd8026bff850ca0dee41c413` |
| production_model / `cotton_disease_espdl_w8a8_optimized.espdl` | 1,788,944 | `a9e8ea141e300f4aa79cdebe` |
| production_model_baseline_copy / `cotton_disease_espdl_w8a8_optimized.espdl` | 1,788,944 | `a9e8ea141e300f4aa79cdebe` |

Step 1 checks: `True` copies match source, `True` sources untouched by the copy, 16 files preserved.

## 2. Full operator quantization table

Graph: 112 nodes, op histogram Add=6, Conv=52, Gemm=2, HardSigmoid=9, HardSwish=19, Mul=9, ReduceMean=10, RequantizeLinear=3, Reshape=1, Transpose=1.

Tensor input
- Input: dims `[1, 224, 224, 3]`, dtype INT8, exponent [-6], 150528 elements, zero point 0 (forced: espdl.fbs carries exponents only — no zero_point field False, no scale field False).
- Output: dims `[1, 5]`, dtype INT8, exponent [-6], representable logits [-2, 1.98438].
- Embedded test vectors: 1 input / 1 output, expected bytes `[-128, 127, -128, -128, 127]`.
- Per-tensor quantization parameters: 54 Conv/Gemm operators audited below; 28 LUTs, 0 authored at a wrong exponent; PPQ recorded zero_point 0 for all parameters (True) and every scale a power of two (True). No per-channel exponent anywhere (True).

| Operator | node | dtype | data exp | filter exp | bias exp | expected bias | bias result | out exp | mac_shift | kernel | arithmetic class |
|---|---:|---|---:|---:|---:|---:|---|---:|---:|---|---|
| `node_Conv_506` | 0 | S8 | -6 | -2 | -8 | -8 | PASS | -4 | 4 | `dl_tie728_s8_unaligned_conv2d_33cn` | normal |
| `node_Conv_508` | 2 | S8 | -4 | -2 | -6 | -6 | PASS | -5 | 1 | `dl_tie728_s8_unaligned_depthwise_conv2d_33c1` | normal |
| `node_conv2d_2 **` | 4 | S8 | -5 | -12 | -17 | -17 | PASS | -27 | -10 | `dl_tie728_s8_unaligned_conv2d_11cn` | left_shift_needed_and_rails_on_any_nonzero |
| `node_conv2d_3 **` | 5 | S8 | -27 | -12 | -39 | -39 | PASS | -7 | 32 | `dl_tie728_s8_unaligned_conv2d_11cn` | provably_zero_bias_inclusive |
| `node_Conv_510` | 8 | S8 | -5 | -6 | -11 | -11 | PASS | -5 | 6 | `dl_tie728_s8_conv2d_11cn` | normal |
| `node_Conv_512` | 9 | S8 | -5 | -6 | -11 | -11 | PASS | -4 | 7 | `dl_tie728_s8_unaligned_conv2d_11cn` | normal |
| `node_Conv_514` | 10 | S8 | -4 | -6 | -10 | -10 | PASS | -4 | 6 | `dl_tie728_s8_unaligned_depthwise_conv2d_33c1` | normal |
| `node_Conv_516` | 11 | S8 | -4 | -6 | -10 | -10 | PASS | -3 | 7 | `dl_tie728_s8_unaligned_conv2d_11cn` | normal |
| `node_Conv_518` | 12 | S8 | -3 | -5 | -8 | -8 | PASS | -2 | 6 | `dl_tie728_s8_unaligned_conv2d_11cn` | normal |
| `node_Conv_520` | 14 | S8 | -2 | -5 | -7 | -7 | PASS | -5 | 2 | `dl_tie728_s8_unaligned_depthwise_conv2d_33c1` | normal |
| `node_Conv_522` | 15 | S8 | -5 | -5 | -10 | -10 | PASS | -4 | 6 | `dl_tie728_s8_unaligned_conv2d_11cn` | normal |
| `node_Conv_524` | 17 | S8 | -4 | -6 | -10 | -10 | PASS | -4 | 6 | `dl_tie728_s8_unaligned_conv2d_11cn` | normal |
| `node_Conv_526` | 19 | S8 | -4 | -2 | -6 | -6 | PASS | -3 | 3 | `dl_tie728_s8_unaligned_depthwise_conv2d_hwc1` | normal |
| `node_conv2d_13 **` | 22 | S8 | -4 | -6 | -10 | -10 | PASS | -27 | -17 | `dl_tie728_s8_unaligned_conv2d_11cn` | left_shift_needed_and_rails_on_any_nonzero |
| `node_conv2d_14 **` | 23 | S8 | -27 | -6 | -33 | -33 | PASS | -6 | 27 | `dl_tie728_s8_unaligned_conv2d_11cn` | provably_zero_bias_inclusive |
| `node_Conv_528` | 26 | S8 | -5 | -7 | -12 | -12 | PASS | -5 | 7 | `dl_tie728_s8_unaligned_conv2d_11cn` | normal |
| `node_Conv_530` | 27 | S8 | -5 | -5 | -10 | -10 | PASS | -4 | 6 | `dl_tie728_s8_unaligned_conv2d_11cn` | normal |
| `node_Conv_532` | 29 | S8 | -5 | -1 | -6 | -6 | PASS | -3 | 3 | `dl_tie728_s8_unaligned_depthwise_conv2d_hwc1` | normal |
| `node_conv2d_18` | 32 | S8 | -5 | -5 | -10 | -10 | PASS | -5 | 5 | `dl_tie728_s8_conv2d_11cn_relu` | normal |
| `node_conv2d_19` | 33 | S8 | -5 | -5 | -10 | -10 | PASS | -4 | 6 | `dl_tie728_s8_conv2d_11cn` | normal |
| `node_Conv_534` | 36 | S8 | -6 | -6 | -12 | -12 | PASS | -5 | 7 | `dl_tie728_s8_unaligned_conv2d_11cn` | normal |
| `node_Conv_536` | 38 | S8 | -5 | -6 | -11 | -11 | PASS | -4 | 7 | `dl_tie728_s8_unaligned_conv2d_11cn` | normal |
| `node_Conv_538` | 41 | S8 | -5 | -2 | -7 | -7 | PASS | -4 | 3 | `dl_tie728_s8_unaligned_depthwise_conv2d_hwc1` | normal |
| `node_conv2d_23` | 44 | S8 | -5 | -6 | -11 | -11 | PASS | -5 | 6 | `dl_tie728_s8_conv2d_11cn_relu` | normal |
| `node_conv2d_24` | 45 | S8 | -5 | -6 | -11 | -11 | PASS | -4 | 7 | `dl_tie728_s8_conv2d_11cn` | normal |
| `node_Conv_540` | 48 | S8 | -5 | -5 | -10 | -10 | PASS | -4 | 6 | `dl_tie728_s8_unaligned_conv2d_11cn` | normal |
| `node_Conv_542` | 50 | S8 | -4 | -6 | -10 | -10 | PASS | -3 | 7 | `dl_tie728_s8_unaligned_conv2d_11cn` | normal |
| `node_Conv_544` | 52 | S8 | -4 | -2 | -6 | -6 | PASS | -3 | 3 | `dl_tie728_s8_unaligned_depthwise_conv2d_hwc1` | normal |
| `node_conv2d_28` | 55 | S8 | -4 | -6 | -10 | -10 | PASS | -4 | 6 | `dl_tie728_s8_unaligned_conv2d_11cn` | normal |
| `node_conv2d_29` | 56 | S8 | -4 | -6 | -10 | -10 | PASS | -3 | 7 | `dl_tie728_s8_unaligned_conv2d_11cn` | normal |
| `node_Conv_546` | 59 | S8 | -4 | -7 | -11 | -11 | PASS | -5 | 6 | `dl_tie728_s8_unaligned_conv2d_11cn` | normal |
| `node_Conv_548` | 60 | S8 | -5 | -6 | -11 | -11 | PASS | -4 | 7 | `dl_tie728_s8_conv2d_11cn` | normal |
| `node_Conv_550` | 62 | S8 | -6 | -2 | -8 | -8 | PASS | -4 | 4 | `dl_tie728_s8_unaligned_depthwise_conv2d_hwc1` | normal |
| `node_conv2d_33` | 65 | S8 | -6 | -6 | -12 | -12 | PASS | -6 | 6 | `dl_tie728_s8_unaligned_conv2d_11cn` | normal |
| `node_conv2d_34` | 66 | S8 | -6 | -6 | -12 | -12 | PASS | -5 | 7 | `dl_tie728_s8_unaligned_conv2d_11cn` | normal |
| `node_Conv_552` | 69 | S8 | -7 | -6 | -13 | -13 | PASS | -5 | 8 | `dl_tie728_s8_conv2d_11cn` | normal |
| `node_Conv_554` | 71 | S8 | -5 | -6 | -11 | -11 | PASS | -4 | 7 | `dl_tie728_s8_conv2d_11cn` | normal |
| `node_Conv_556` | 73 | S8 | -7 | -3 | -10 | -10 | PASS | -3 | 7 | `dl_tie728_s8_unaligned_depthwise_conv2d_hwc1` | normal |
| `node_conv2d_38` | 76 | S8 | -6 | -7 | -13 | -13 | PASS | -6 | 7 | `dl_tie728_s8_unaligned_conv2d_11cn` | normal |
| `node_conv2d_39` | 77 | S8 | -6 | -7 | -13 | -13 | PASS | -5 | 8 | `dl_tie728_s8_unaligned_conv2d_11cn` | normal |
| `node_Conv_558` | 80 | S8 | -6 | -7 | -13 | -13 | PASS | -6 | 7 | `dl_tie728_s8_conv2d_11cn` | normal |
| `node_Conv_560` | 81 | S8 | -6 | -7 | -13 | -13 | PASS | -5 | 8 | `dl_tie728_s8_conv2d_11cn` | normal |
| `node_Conv_562` | 84 | S8 | -7 | -2 | -9 | -9 | PASS | -4 | 5 | `dl_tie728_s8_unaligned_depthwise_conv2d_hwc1` | normal |
| `node_conv2d_43` | 87 | S8 | -6 | -7 | -13 | -13 | PASS | -6 | 7 | `dl_tie728_s8_conv2d_11cn_relu` | normal |
| `node_conv2d_44` | 88 | S8 | -6 | -7 | -13 | -13 | PASS | -6 | 7 | `dl_tie728_s8_conv2d_11cn` | normal |
| `node_Conv_564` | 91 | S8 | -6 | -8 | -14 | -14 | PASS | -5 | 9 | `dl_tie728_s8_conv2d_11cn` | normal |
| `node_Conv_566` | 93 | S8 | -5 | -7 | -12 | -12 | PASS | -5 | 7 | `dl_tie728_s8_conv2d_11cn` | normal |
| `node_Conv_568` | 95 | S8 | -7 | -3 | -10 | -10 | PASS | -5 | 5 | `dl_tie728_s8_unaligned_depthwise_conv2d_hwc1` | normal |
| `node_conv2d_48` | 98 | S8 | -5 | -7 | -12 | -12 | PASS | -5 | 7 | `dl_tie728_s8_conv2d_11cn_relu` | normal |
| `node_conv2d_49` | 99 | S8 | -5 | -7 | -12 | -12 | PASS | -5 | 7 | `dl_tie728_s8_conv2d_11cn` | normal |
| `node_Conv_570` | 102 | S8 | -7 | -7 | -14 | -14 | PASS | -5 | 9 | `dl_tie728_s8_conv2d_11cn` | normal |
| `node_Conv_572` | 104 | S8 | -5 | -7 | -12 | -12 | PASS | -4 | 8 | `dl_tie728_s8_conv2d_11cn` | normal |
| `node_linear` | 109 | S8 | -6 | -10 | -16 | -16 | PASS | -6 | 10 | `dl_tie728_s8_conv2d_11cn` | normal |
| `node_linear_1` | 111 | S8 | -7 | -10 | -17 | -17 | PASS | -6 | 11 | `dl_tie728_s8_unaligned_conv2d_11cn` | normal |

Full machine-readable version: `task75_step3_operator_table.md` and `task75_step2_quant_metadata.json`.

Suspicious configurations found (the only two classes of it in this artifact):

1. **Two operators require a left shift.** `node_conv2d_2` mac_shift -10 and `node_conv2d_13` mac_shift -17.
2. **Two operators have a shift so large their output is always zero.** `node_conv2d_3` mac_shift 32 (bias-inclusive bound 653,320 accumulator units = 0.000152 of one output LSB) and `node_conv2d_14` mac_shift 27 (0.0068 LSB).

## 3. Bias exponent audit

Rule under test: `bias_exp == data_exp + filter_exp`, because the runtime never rescales the bias — it is handed to the kernel as a bare pointer and preloaded into the accumulator.

- Operators checked: 54
- Violations: **0**
- Re-derived independently in Step 4b from the raw metadata: 13 checks, 0 failures — Step 3's per-field values matched the recompute for all 54 operators.

  - PASS — production_artifact_still_hash_a9e8ea14
  - PASS — every_copy_and_source_of_the_model_hashes_a9e8ea14
  - PASS — bias_rule_and_mac_shift_recomputed_match_step3
  - PASS — bias_violations_zero_on_recompute
  - PASS — taps_recomputed_match_step4_for_the_four_flagged_nodes
  - PASS — provably_zero_survives_the_bias_inclusive_bound
  - PASS — rail_nodes_reach_only_0_and_plus127_after_relu
  - PASS — no_extra_degenerate_node_appeared_once_bias_was_included
  - PASS — bias_never_dominates_the_accumulator_bound_except_at_the_two_cap_nodes
  - PASS — only_the_two_zero_nodes_have_bias_pinned_at_the_20bit_cap
  - PASS — no_capture_contains_the_model_sha256
  - PASS — step4_json_now_reports_model_sha256_printed_false
  - PASS — expected_test_output_is_five_of_five_int8_rails

- Inherited E01 finding: **does not transfer.** The `E01_shift_fixed` defect was a bias-scale mismatch at two nodes; this artifact has none, and that was established by reading this file rather than by assuming the earlier conclusion.

One caveat worth stating: because `bias_exp` is consumed only as a *value-scale* declaration and the kernel ignores it entirely, satisfying the rule proves the bias magnitudes are interpretable — it does not make the bias the correct number. Two nodes show that distinction directly:

- PPQ quantizes every bias of this graph to a 20-bit signed range (quant_min -524288 / quant_max 524287). No other bias in the artifact comes near that limit; only node 5 and node 23 - the same two SE fc2 layers proven to output zero above - sit on the rail, so their stored int bias is the clamp value rather than the value the exporter computed. Two independent faults, identical two nodes.
- measured here: every one of the 54 bias tensors in this artifact declares `quant_min -524288`, and only nodes [5, 23] — pinned magnitude 524,288 = 2^19, power-of-two check True — actually sit on it.

## 4. ESP-DL runtime source evidence

Runtime identity — the exact code this firmware compiles:

- Component: `espressif__esp-dl` at version **3.3.14**, upstream commit `5acd1c9992af4afb0fa80c221a676982b11381b8`.
- 482 files tracked; 1 modified locally: `dl/base/isa/tie728/dl_tie728_s8.S`.
- Patch provenance: baseline `dl_tie728_s8.S.orig` hash `ef0f85a3bc5ebdcc` equals the upstream registry hash (`True`); patch file `81d6231e6bd19dd5`; patched file `c1cb547caff0db0f`.
- The same patched runtime is used by the parity test build: True.
- Generated dispatch table for this target: 210 rows, 0 generic-C conv rows, 0 per-channel rows — so per-channel s8 conv is not available in this build at all, and no operator here is dispatched as per-channel (True).

Load-bearing source facts, quoted and line-checked (Step 3 verified 26/26 evidence lines):

| Source location | What it establishes |
|---|---|
| `dl/base/dl_base_conv_args.hpp:410` | `mac_shift = output->exponent - filter->exponent - input->exponent` — the whole requantization contract |
| `dl/base/dl_base_conv_args.hpp:413` | bias is passed as a pointer only; its exponent is never read, which is what makes the Step 3 rule binding |
| `dl/base/dl_base_conv_args.hpp:386-413` | on non-PIE-v2 targets `mac_shift = INT_MIN` marks per-channel and `tie_filter_channel_factor = NULL` is never allocated |
| `dl/base/isa/tie728/dl_tie728_s8.S:150-177` | `tie728_s8_vector_round_result` is `addi tmp, mac_shift, -1` then `EE.SRCMB.S8.QACC` — a right-shift primitive; no left shift exists in the macro |
| `dl/base/isa/tie728/dl_tie728_s8.S:312-317` + `dl_tie728_s8_conv2d.S:1089` | bias is preloaded into QACC, so bias and products share one accumulator and one shift |
| `dl/base/isa/tie728/dl_tie728_s8.S:386-416` (locally patched) | per-channel is now detected as `mac_shift == INT_MIN` instead of `bltz`, so a legitimate negative shift stays on the per-layer path |
| `dl/base/dl_base_matmul.cpp:66-68` | the runtime's own comment: the TIE rounding macros do not implement a negative mac_shift |
| `dl/dl_define_private.hpp:51-55` | `CONFIG_ROUND_HALF_EVEN_ENABLED` is 1 only for P4/S31 — S3 rounds half-up, where PPQ defaults to half-even |
| `dl/model/src/dl_model_base.cpp:476-557` + `dl/tensor/src/dl_tensor_base.cpp:1156-1198` | `test()` compares raw int8 with epsilon 5e-4, so PASS means byte-exact equality with the artifact's embedded expectation |

Struct layout cross-check: `ConvArgsType` indices 16/17/26 map to byte offsets 64/68/104, and the assembly loads those same offsets — `True`.

Independent re-verification of the 6 claims this report leans on hardest, re-read from disk while writing this file:

- `OK` at line 410 — mac_shift = out - filter - input (`dl/base/dl_base_conv_args.hpp`)
- `OK` at line 413 — bias is handed to the kernel as an element pointer (line 413); its exponent is never read here (`dl/base/dl_base_conv_args.hpp`)
- `OK` at line 52 — half-even only on P4/S31 (`dl/dl_define_private.hpp`)
- `OK` at line 66 — the runtime itself documents that negative mac_shift is unimplemented (`dl/base/dl_base_matmul.cpp`)
- `OK` at line 479 — test() tolerance 5e-4 (`dl/model/src/dl_model_base.cpp`)
- `OK` at line 1183 — int8 comparison is in raw units (`dl/tensor/src/dl_tensor_base.cpp`)

## 5. Gate A verdict

**BLOCKED** — not PASS, not FAIL.

Why it is not PASS: Gate A requires measured bit-for-bit agreement between a PC integer reference and the device for the same input bytes. Neither side of that comparison exists for this artifact: there is no bit-exact PC emulator, and the only device runs of this file used model->test(), which checks one embedded input against the artifact's own expected output - not the five parity inputs, and not a PC re-run.

Why it is not FAIL: The metadata defect that previously failed E01 (bias exponents) is absent here: 54/54 operators satisfy bias_exp == data_exp + filter_exp, verified against this artifact rather than inherited. The device also loaded this exact-named file and its 'Test Pass!' means the final output bytes matched the artifact's expected bytes exactly. But that pass is on ONE embedded input whose expected output is 5/5 int8 rails, across only 2 distinct firmware builds, and the four degenerate operators are hidden by that saturation - so it is evidence that the runtime executes this artifact end to end, not evidence that its arithmetic agrees.

Compatibility by dimension:

| Dimension | Status |
|---|---|
| 1 container and parser | COMPATIBLE (measured indirectly) |
| 2 operator support | COMPATIBLE (source-verified) |
| 3 quantization format | COMPATIBLE |
| 4 bias handling | COMPATIBLE for all 54 Conv/Gemm operators (metadata + source) |
| 5 requantization arithmetic | NOT COMPATIBLE for 2 operators, COMPATIBLE-BUT-CONSTANT for 2 more (derived from the artifact's own exponents) |
| 6 input output interpretation | COMPATIBLE |
| 7 ppq vs espdl execution | DIVERGENCE CONFIRMED IN KIND, UNQUANTIFIED IN MAGNITUDE |

The evidence this verdict is anchored to, stated at its true strength: five device captures run this exact-named, exact-sized file, print magic `EDL2`, and end with `Test Pass!` / `Model test result: ESP_OK`. Because `compare_elements<int8_t>` uses epsilon 5e-4 on raw int8, a PASS is byte-exact. But it is **one embedded input whose expected output bytes are all five int8 rails**, across **2 distinct firmware builds** (`27d6e0f44, 78d3bdc61`), and a saturated byte is cheap to reproduce. It shows the runtime executes this artifact end to end. It does not show the arithmetic agrees.

## 6. Exact root cause

Not "the bias exponent" — that was checked and is clean. The chain is four links, and the first one is upstream of quantization entirely:

1. **SE fc1's pre-ReLU output is always negative, so ReLU zeroes the branch**
   - evidence: measured on the E07 sibling: 'all_negative (20/20 validation images)', post_relu_output 'all_zeros' (E07_shift_fixed/fix_report.json root_cause)
   - status for this artifact: same -27 signature present; not re-measured in float for this artifact
2. **an all-zero tensor gets an extreme exponent from the calibration observer (-27 here)**
   - evidence: E07 fix report: 'KL observer assigns exponent -27, violating shift constraint'
   - status for this artifact: confirmed - relu_1 and relu_6 are the only two tensors in the whole artifact at exponent -27
3. **that exponent makes fc1 need a left shift (mac_shift -10 / -17) and makes fc2's output provably zero (mac_shift +32 / +27)**
   - evidence: Step 4b closed form plus exhaustive enumeration over 6.7M accumulator values
4. **the SE gate therefore evaluates to a constant, so the residual path is scaled by a fixed number on PC and device alike**
   - evidence: Step 4b: HardSigmoid(alpha=1/6, beta=0.5) of a zero gate = 0.5 -> x0.5 on 'relu', x0.496094 on 'hardswish_2'

Restated in one paragraph: the squeeze-excitation fc1 layers of `features.1` and `features.4` produce pre-ReLU values that are negative everywhere, so after ReLU the tensors `relu_1` and `relu_6` are all zero. A zero tensor is given an arbitrary extreme exponent by the calibration observer — here −27, and those are the only two tensors in the entire 112-node graph at that exponent. fc1 then has to requantize into −27 from a much coarser accumulator, which needs a left shift the ESP32-S3 primitive does not have, and fc2 reads that −27 tensor and requantizes out of it into a far coarser output, which needs a right shift so wide that the result is 0 for every input the int8 domain can express. The gate is therefore constant, and the graph arithmetic says what it is:

- node_conv2d_3: reachable int8 outputs `[0]` → HardSigmoid(α=0.166667, β=0.5) = 0.5 → stored 64 at 2^-7 = **×0.5 applied constantly to `relu`** instead of a learned per-channel gate.
- node_conv2d_14: reachable int8 outputs `[0]` → HardSigmoid(α=0.166667, β=0.5) = 0.5 → stored 127 at 2^-8 = **×0.496094 applied constantly to `hardswish_2`** instead of a learned per-channel gate.

This was proved two ways so that no single formula can be blamed for it: the closed-form bound (bias-inclusive, `|acc| <= |bias| + taps·127·127`) and an exhaustive enumeration of every reachable accumulator for all four nodes — 6,743,670 values tested, yielding exactly `[0]` for the fc2 layers and `[0, 127]` for the fc2-with-ReLU layers.

And the distinction that determines what counts against Gate A:

- **Runtime-incompatible (2 operators):** `node_conv2d_2`, `node_conv2d_13` need mac_shift -10 / -17. Each accumulator unit is worth 2^(data_exp + filter_exp) = 2^(-5 + -12) = 2^-17 for node 4 and 2^-10 for node 22, while the output LSB is 2^(-27) / 2^(-27) — finer by 2^10 and 2^17. So a correct requantization multiplies the accumulator up, and the largest accumulator that still fits in int8 after that shift is 127 >> 10 = 0 and 127 >> 17 = 0. Nothing nonzero is representable, which is exactly what the enumeration found: reachable outputs `[0, 127]`, i.e. zero or the clamp rail. ESP-DL cannot perform these shifts at all. This is the defect.
- **Executable but informationless (2 operators):** `node_conv2d_3`, `node_conv2d_14` are performed correctly and always produce 0 — which PPQ's own simulation also produces, so they are not a PC-vs-device divergence. They are a model-quality defect, and they hide drift: a comparison whose signal passes through a constant-zero node cannot detect an arithmetic difference there.

Independent of the model, the local patch deserves a note: `patches/esp-dl-3.3.14-s3-negative-mac-shift.patch` replaced `bltz mac_shift` with an `== INT_MIN` test. That is a real fix — stock 3.3.14 would classify a negative per-tensor shift as per-channel and dereference the never-allocated NULL factor pointer (`would_be_mishandled_by_stock_espdl` is true for both nodes) — but it prevents a wrong crash path; it does not implement the left shift, so it cannot make these two operators correct. The aligned kernel family still branches on `mac_shift < 0` unpatched, which does not bite today because no node here reaches it (True).

## 7. Recommended correction

**Option A - export-time exponent fix on the two SE activation tensors (relu_1, relu_6).**

- why: 2 exponent changes take the degenerate operator count from 4 to 1 and remove every negative mac_shift, it is the same rule already applied and measured on E07_shift_fixed, and it does not touch weights, biases, calibration data or the frozen test split.
- what it does not do: it does not improve accuracy (measured zero change) and it does not prove parity - it only removes the arithmetic that ESP-DL cannot execute, which is a prerequisite for Gate A, not Gate A itself.

Measured effect on the exponent arithmetic (no re-export performed — this is the rule applied to a copy of the metadata table):

| Option | Edits | Degenerate after | Left shifts remaining | Nature of the fix |
|---|---:|---:|---:|---|
| A export-time exponent fix | 2 | 1 | 0 | re-derive 2 activation exponents at export |
| B rebuild / re-calibrate | 2 (fixed point in 2 passes) | 1 | 0 | same minimum edits, but reaches them by re-running calibration |
| C A + output exponent raised | 2 + 1 | 1 | 0 | accuracy question, not a parity question |

Option A's exact edits: `relu_1` -27 → -17; `relu_6` -27 → -10.

What it buys and what it does not:

- it removes **every** unimplementable left shift — none remain;
- it leaves `node_conv2d_3` constant-zero, because that node is dead upstream of quantization — no exponent choice revives it;
- accuracy impact of this rule was **measured** on the E07 sibling: before 0.946860, after 0.946860, diff 0.0 on 207 val images, PC fake-quant. Zero degradation is the honest expectation, and the fix should be proposed as hardware-representability work, never as an accuracy improvement.
  - caveat, so the measurement is not over-read: the E07 run applied the same rule but landed on `relu_1` -27→-17 and `relu_6` -27→-11 (its fc1 input exponent was −5, this artifact's is −4, so the rule gives −10 here). It is the same rule with one different target, not the identical edit.

Where an accuracy estimate would be unsupported, and is therefore not offered:

- removing the SE branch or pinning its gate at 0.5 and measuring accuracy
- the production W8A8 artifact scored for accuracy on device
- an int8-domain accuracy figure for the production artifact on the untouched test split

The one adjacent measurement worth quoting is the output-exponent sweep on the E01 sibling, because the production artifact's output exponent is the value the sweep measured worst at:

| exponent | accuracy | images touching a rail | argmax ties |
|---:|---:|---:|---:|
| -6 | 0.8309 | 207 | 41 |
| -5 | 0.8889 | 204 | 0 |
| -4 | 0.8841 | 95 | 1 |
| -3 | 0.8841 | 0 | 1 |
| -2 | 0.8841 | 0 | 1 |
| -1 | 0.8696 | 0 | 5 |
| 0 | 0.8792 | 0 | 11 |
| 1 | 0.8454 | 0 | 19 |
| 2 | 0.8309 | 0 | 38 |

(E01_shift_fixed, 207 val images, PC fake-quant — it bounds the direction of the effect at exponent -6, it does not predict this artifact's number.)

Explicitly not recommended:

- **per_channel_quantization** — upstream will not support per-channel s8 on ESP32-S3 (issue #298), and this build's dispatch table contains zero per-channel rows
- **rely_on_the_local_asm_patch** — patches/esp-dl-3.3.14-s3-negative-mac-shift.patch only stops the NULL-pointer per-channel misbranch; it does not implement a left shift, so it cannot make nodes 4 and 22 correct
- **leave_it_and_claim_parity_from_test_pass** — model->test() passed 5/5 captures, but on an input whose expected output is 5/5 int8 rails - that is not evidence of arithmetic agreement

## 8. Required PC and hardware tests

Nothing below was executed; this is the test plan, and its current state per item:

| # | Test | Status | What it must show |
|---:|---|---|---|
| 1 | PC integer emulation of the ESP-DL S3 s8 conv semantics (int32 accumulate, bias preload, EE.SRCMB-style half-up rounding, clamp) | ABSENT — no bit-exact emulator exists on this PC | the same integer output the device produces, per operator |
| 2 | Re-export with Option A and re-run the arithmetic audit | ABSENT (prohibited here) | 0 negative mac_shift across all Conv/Gemm |
| 3 | Parity harness pointed at the corrected artifact: 5 identical input tensors, on-device SHA-256, raw int8 dumps | MECHANISM EXISTS, BOUND TO THE WRONG MODEL | byte-identical raw int8 for all 5 indices at tolerance 0 |
| 4 | Device run of the production artifact with on-device hash confirmation | NEVER DONE — no capture contains this file's hash | the printed hash equals `a9e8ea141e300f4a` before any parity claim |
| 5 | Determinism: repeated inference on the same input | NOT MEASURED for this artifact | identical output vectors across runs |
| 6 | Per-node comparison at the four SE operators once 1-5 exist | BLOCKED — ESP-DL in this component has no per-node debug dump | where divergence first appears, if any |
| 7 | Full validation-set accuracy of the corrected artifact, split untouched | NOT DONE | accuracy consistent with the measured zero-degradation expectation |

Prerequisite detail measured in Step 5:

- **KNOWN ON PC / NEVER MEASURED ON DEVICE** — model artifact identity (SHA-256 of the exact bytes the device loads)
- **PRESENT AND CONSISTENT** — graph input tensor contract
- **PRESENT - AND IT IS THE BINDING CONSTRAINT** — graph output tensor contract
- **PRESENT AND REUSABLE** — identical input tensors for both sides
- **EXISTS FOR A DIFFERENT MODEL - NOT REUSABLE AS-IS** — a firmware that loads THIS artifact and dumps per-input raw int8 output
- **ABSENT BY DESIGN** — production firmware parity capability

The parity firmware needs exactly these constant changes (measured from `firmware/esp32/espdl_test_3b/main/test_main.cpp`):

| Constant | Current build | Production artifact needs |
|---|---|---|
| `kModelPath` | /sdcard/plant_ai/model/E01_shift_fixed.espdl | /sdcard/plant_ai/model/cotton_disease_espdl_w8a8_optimized.espdl |
| `kExpectedOutputExponent` | -5 | -6 |
| `kModelSha256Expected` | 45cff79b75040ce0291f110c14dcbd1ad82501b1096fbe675c0501c65c71fe21 | a9e8ea141e300f4aa79cdebe36f9d275b6ba030740cb5d2790d1e24d777c9840 |

The five `parity_input_0N.bin` files (150,528 B each, int8 NHWC at exponent −6) are reusable without regeneration, because the production input exponent matches the recipe they were generated with. What does not exist is any PC reference computed for this model: the two existing references are bound to `E07_shift_fixed` and `E01_shift_fixed`.

And the wording rule this task insisted on, restated so it survives into the test plan: the existing "PC reference" is a PPQ fake-quant evaluation. It is not bit-exact hardware parity, and here are the concrete reasons, not a hand-wave:

- esp_ppq/executor/op/torch/espdl.py implements only GRU/LSTM; Conv/Gemm/Mul run as float with fake-quant, so no integer accumulate/requant sequence is ever executed.
- export_parity_input.py quantizes the logits with np.rint, which is round-half-to-even, while ESP-DL on esp32s3 rounds half-up (CONFIG_ROUND_HALF_EVEN_ENABLED is 0 outside P4/S31, dl_define_private.hpp:51-55). Exact ties land on different integers by construction.
- the device repacks int32 bias through TensorBase::reset_bias_layout (S3-only) before the kernel preloads it; a float reference has no analogue.
- nodes 4 and 22 need mac_shift -10 and -17, which the TIE728 rounding macros do not implement; a float reference silently computes the ideal value instead.

## 9. Remaining blockers

1. no bit-exact PC integer emulator for ESP-DL S3 s8 conv semantics exists on this PC
2. 2 of 54 operators (nodes 4 and 22) require a left shift the S3 requantization primitive does not implement, and what the device writes there is unknown
3. 2 more (nodes 5 and 23) are provably constant-zero - executable, but carrying no signal, so a parity run through them cannot detect arithmetic drift
4. no on-device SHA-256 of the production artifact has ever been captured, so file identity on the card is inferred
5. ESP-DL in this component has no per-node debug dump helper, so divergence cannot be localised on device
6. hardware flashing is outside this task's restrictions and was not performed
7. Correction is prohibited by this task's restrictions, so the artifact under examination still contains both unimplementable operators; nothing has been fixed, only specified.
8. The SE branch is functionally dead upstream of quantization, so making the artifact runnable will not make that part of the network work — that is training territory (open task #28).

Measurement errors found and corrected during this task, recorded rather than quietly overwritten:

- model_sha256_printed was a bare SHA-256 grep that matched the bootloader ELF banner; re-measured as 'contains the 64-hex artifact hash' = False for all 5 captures.
- device_output_bytes_seen reported the Phase 5 benchmark tensor, not model->test()'s embedded reference input; relabelled device_benchmark_output_bytes.
- why_not_fail over-read Test Pass: the artifact's own expected output is 5/5 int8 rails and a saturated byte is easy to reproduce, so the pass does not demonstrate arithmetic parity.
- the 5 Test Pass captures span only 2 firmware builds (ELF prefixes 27d6e0f44, 78d3bdc61).
- the Step 4 accumulator bound ignored the preloaded bias; corrected here and re-proved by enumeration.

Confirmed facts versus assumptions:

**measured on device this pc files contain it**
- 5 captures naming the production file, its 1788944-byte size, magic EDL2, and 'Test Pass!'
- no capture contains a SHA-256 of the production file (the only SHA-256 lines are ELF build hashes)
- the artifact's own embedded expected output is 5/5 int8 rails

**source verified**
- mac_shift = out - filter - input; bias exponent never read
- bias preloaded into the accumulator then shifted once by mac_shift
- S3 rounding is EE.SRCMB.S8.QACC; no left-shift instruction in the macro
- the runtime's own matmul comment says the TIE rounding macros do not implement negative mac_shift
- exactly 1 of 482 ESP-DL files is modified, and patches/dl_tie728_s8.S.orig hashes equal to upstream

**derived from metadata without hardware**
- 4 operators with degenerate requantization shifts; 2 provably zero, 2 collapsed onto the int8 rail
- the invariant bias_exp == data_exp + filter_exp holds for all 54 operators

**assumed not verified**
- that the SD-card bytes equal the preserved copy (name/size/magic match; hash never taken on device)
- that the device's 4 degenerate operators agree with PPQ's float values
- the numeric effect of EE.SRCMB.S8.QACC on shift operands outside its documented range

Step 4b added to that ledger: 13 independent re-verification checks, all passed.

---

Analysis artifacts: `task75_step1_preserve.json`, `task75_step2_quant_metadata.json`, `task75_step3_bias_audit.json` + `task75_step3_operator_table.md`, `task75_step4_gate_a_compatibility.json`, `task75_step4b_independent_recheck.json`, `task75_step5_parity_readiness.json`, `task75_step6_correction_proposal.json`.
