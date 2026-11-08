# Task #75 Step 3 - bias-exponent audit against the pinned ESP-DL runtime

Model audited: `cotton_disease_espdl_w8a8_optimized.espdl` (copy; SHA-256 `a9e8ea141e300f4aa79cdebe36f9d275b6ba030740cb5d2790d1e24d777c9840`)
Runtime: ESP-DL `3.3.14` at upstream commit `5acd1c9992af4afb0fa80c221a676982b11381b8`, 482 registry files, 1 locally modified: ['dl/base/isa/tie728/dl_tie728_s8.S']

## Required table (bias_exp == data_exp + filter_exp)

| Operator | Data exponent | Filter exponent | Bias exponent | Expected | Result |
|---|---|---|---|---|---|
| Conv #0 `node_Conv_506` (data `input`, filter `features.0.0.weight`) | -6 | -2 | -8 | -8 | PASS |
| Conv #2 `node_Conv_508` (data `hardswish`, filter `features.1.block.0.0.weight`) | -4 | -2 | -6 | -6 | PASS |
| Conv #4 `node_conv2d_2` (data `mean`, filter `features.1.block.1.fc1.weight`) | -5 | -12 | -17 | -17 | PASS |
| Conv #5 `node_conv2d_3` (data `relu_1`, filter `features.1.block.1.fc2.weight`) | -27 | -12 | -39 | -39 | PASS |
| Conv #8 `node_Conv_510` (data `mul_119`, filter `features.1.block.2.0.weight`) | -5 | -6 | -11 | -11 | PASS |
| Conv #9 `node_Conv_512` (data `getitem_6`, filter `features.2.block.0.0.weight`) | -5 | -6 | -11 | -11 | PASS |
| Conv #10 `node_Conv_514` (data `relu_2`, filter `features.2.block.1.0.weight`) | -4 | -6 | -10 | -10 | PASS |
| Conv #11 `node_Conv_516` (data `relu_3`, filter `features.2.block.2.0.weight`) | -4 | -6 | -10 | -10 | PASS |
| Conv #12 `node_Conv_518` (data `getitem_15`, filter `features.3.block.0.0.weight`) | -3 | -5 | -8 | -8 | PASS |
| Conv #14 `node_Conv_520` (data `relu_4`, filter `features.3.block.1.0.weight`) | -2 | -5 | -7 | -7 | PASS |
| Conv #15 `node_Conv_522` (data `relu_5`, filter `features.3.block.2.0.weight`) | -5 | -5 | -10 | -10 | PASS |
| Conv #17 `node_Conv_524` (data `add_51`, filter `features.4.block.0.0.weight`) | -4 | -6 | -10 | -10 | PASS |
| Conv #19 `node_Conv_526` (data `hardswish_1`, filter `features.4.block.1.0.weight`) | -4 | -2 | -6 | -6 | PASS |
| Conv #22 `node_conv2d_13` (data `mean_1`, filter `features.4.block.2.fc1.weight`) | -4 | -6 | -10 | -10 | PASS |
| Conv #23 `node_conv2d_14` (data `relu_6`, filter `features.4.block.2.fc2.weight`) | -27 | -6 | -33 | -33 | PASS |
| Conv #26 `node_Conv_528` (data `mul_381`, filter `features.4.block.3.0.weight`) | -5 | -7 | -12 | -12 | PASS |
| Conv #27 `node_Conv_530` (data `getitem_33`, filter `features.5.block.0.0.weight`) | -5 | -5 | -10 | -10 | PASS |
| Conv #29 `node_Conv_532` (data `hardswish_3`, filter `features.5.block.1.0.weight`) | -5 | -1 | -6 | -6 | PASS |
| Conv #32 `node_conv2d_18` (data `mean_2`, filter `features.5.block.2.fc1.weight`) | -5 | -5 | -10 | -10 | PASS |
| Conv #33 `node_conv2d_19` (data `relu_7`, filter `features.5.block.2.fc2.weight`) | -5 | -5 | -10 | -10 | PASS |
| Conv #36 `node_Conv_534` (data `mul_613`, filter `features.5.block.3.0.weight`) | -6 | -6 | -12 | -12 | PASS |
| Conv #38 `node_Conv_536` (data `add_126`, filter `features.6.block.0.0.weight`) | -5 | -6 | -11 | -11 | PASS |
| Conv #41 `node_Conv_538` (data `hardswish_5`, filter `features.6.block.1.0.weight`) | -5 | -2 | -7 | -7 | PASS |
| Conv #44 `node_conv2d_23` (data `mean_3`, filter `features.6.block.2.fc1.weight`) | -5 | -6 | -11 | -11 | PASS |
| Conv #45 `node_conv2d_24` (data `relu_8`, filter `features.6.block.2.fc2.weight`) | -5 | -6 | -11 | -11 | PASS |
| Conv #48 `node_Conv_540` (data `mul_849`, filter `features.6.block.3.0.weight`) | -5 | -5 | -10 | -10 | PASS |
| Conv #50 `node_Conv_542` (data `add_169`, filter `features.7.block.0.0.weight`) | -4 | -6 | -10 | -10 | PASS |
| Conv #52 `node_Conv_544` (data `hardswish_7`, filter `features.7.block.1.0.weight`) | -4 | -2 | -6 | -6 | PASS |
| Conv #55 `node_conv2d_28` (data `mean_4`, filter `features.7.block.2.fc1.weight`) | -4 | -6 | -10 | -10 | PASS |
| Conv #56 `node_conv2d_29` (data `relu_9`, filter `features.7.block.2.fc2.weight`) | -4 | -6 | -10 | -10 | PASS |
| Conv #59 `node_Conv_546` (data `mul_1085`, filter `features.7.block.3.0.weight`) | -4 | -7 | -11 | -11 | PASS |
| Conv #60 `node_Conv_548` (data `getitem_60`, filter `features.8.block.0.0.weight`) | -5 | -6 | -11 | -11 | PASS |
| Conv #62 `node_Conv_550` (data `hardswish_9`, filter `features.8.block.1.0.weight`) | -6 | -2 | -8 | -8 | PASS |
| Conv #65 `node_conv2d_33` (data `mean_5`, filter `features.8.block.2.fc1.weight`) | -6 | -6 | -12 | -12 | PASS |
| Conv #66 `node_conv2d_34` (data `relu_10`, filter `features.8.block.2.fc2.weight`) | -6 | -6 | -12 | -12 | PASS |
| Conv #69 `node_Conv_552` (data `mul_1317`, filter `features.8.block.3.0.weight`) | -7 | -6 | -13 | -13 | PASS |
| Conv #71 `node_Conv_554` (data `add_244`, filter `features.9.block.0.0.weight`) | -5 | -6 | -11 | -11 | PASS |
| Conv #73 `node_Conv_556` (data `hardswish_11`, filter `features.9.block.1.0.weight`) | -7 | -3 | -10 | -10 | PASS |
| Conv #76 `node_conv2d_38` (data `mean_6`, filter `features.9.block.2.fc1.weight`) | -6 | -7 | -13 | -13 | PASS |
| Conv #77 `node_conv2d_39` (data `relu_11`, filter `features.9.block.2.fc2.weight`) | -6 | -7 | -13 | -13 | PASS |
| Conv #80 `node_Conv_558` (data `mul_1553`, filter `features.9.block.3.0.weight`) | -6 | -7 | -13 | -13 | PASS |
| Conv #81 `node_Conv_560` (data `getitem_78`, filter `features.10.block.0.0.weight`) | -6 | -7 | -13 | -13 | PASS |
| Conv #84 `node_Conv_562` (data `hardswish_13`, filter `features.10.block.1.0.weight`) | -7 | -2 | -9 | -9 | PASS |
| Conv #87 `node_conv2d_43` (data `mean_7`, filter `features.10.block.2.fc1.weight`) | -6 | -7 | -13 | -13 | PASS |
| Conv #88 `node_conv2d_44` (data `relu_12`, filter `features.10.block.2.fc2.weight`) | -6 | -7 | -13 | -13 | PASS |
| Conv #91 `node_Conv_564` (data `mul_1785`, filter `features.10.block.3.0.weight`) | -6 | -8 | -14 | -14 | PASS |
| Conv #93 `node_Conv_566` (data `add_319`, filter `features.11.block.0.0.weight`) | -5 | -7 | -12 | -12 | PASS |
| Conv #95 `node_Conv_568` (data `hardswish_15`, filter `features.11.block.1.0.weight`) | -7 | -3 | -10 | -10 | PASS |
| Conv #98 `node_conv2d_48` (data `mean_8`, filter `features.11.block.2.fc1.weight`) | -5 | -7 | -12 | -12 | PASS |
| Conv #99 `node_conv2d_49` (data `relu_13`, filter `features.11.block.2.fc2.weight`) | -5 | -7 | -12 | -12 | PASS |
| Conv #102 `node_Conv_570` (data `mul_2021`, filter `features.11.block.3.0.weight`) | -7 | -7 | -14 | -14 | PASS |
| Conv #104 `node_Conv_572` (data `add_362`, filter `features.12.0.weight`) | -5 | -7 | -12 | -12 | PASS |
| Gemm #109 `node_linear` (data `view`, filter `classifier.0.weight`) | -6 | -10 | -16 | -16 | PASS |
| Gemm #111 `node_linear_1` (data `hardswish_18`, filter `classifier.3.weight`) | -7 | -10 | -17 | -17 | PASS |

54 operators: 54 PASS, 0 VIOLATION.

## Runtime dispatch and shift feasibility (same operators)

| Operator | Kernel selected by this build | Bias mode | mac_shift | Shift required | Runtime verdict |
|---|---|---|---|---|---|
| Conv #0 `node_Conv_506` | `dl_tie728_s8_unaligned_conv2d_33cn` | per-layer (INT_MIN test failed) | 4 | right shift (or none) | arithmetically consistent with the selected kernel (source-verified; not hardware-verified) |
| Conv #2 `node_Conv_508` | `dl_tie728_s8_unaligned_depthwise_conv2d_33c1` | per-layer (INT_MIN test failed) | 1 | right shift (or none) | arithmetically consistent with the selected kernel (source-verified; not hardware-verified) |
| Conv #4 `node_conv2d_2` | `dl_tie728_s8_unaligned_conv2d_11cn` | per-layer (INT_MIN test failed) | -10 | LEFT shift by 10 bits | reaches the patched per-layer path, so it avoids the NULL per-channel pointer, but the required left shift is not implemented by EE.SRCMB.S8.QACC rounding (dl_base_matmul.cpp:66-67 documents this); device result not measured |
| Conv #5 `node_conv2d_3` | `dl_tie728_s8_unaligned_conv2d_11cn` | per-layer (INT_MIN test failed) | 32 | right shift (or none) | arithmetically consistent with the selected kernel (source-verified; not hardware-verified) |
| Conv #8 `node_Conv_510` | `dl_tie728_s8_conv2d_11cn` | per-layer (INT_MIN test failed) | 6 | right shift (or none) | arithmetically consistent with the selected kernel (source-verified; not hardware-verified) |
| Conv #9 `node_Conv_512` | `dl_tie728_s8_unaligned_conv2d_11cn` | per-layer (INT_MIN test failed) | 7 | right shift (or none) | arithmetically consistent with the selected kernel (source-verified; not hardware-verified) |
| Conv #10 `node_Conv_514` | `dl_tie728_s8_unaligned_depthwise_conv2d_33c1` | per-layer (INT_MIN test failed) | 6 | right shift (or none) | arithmetically consistent with the selected kernel (source-verified; not hardware-verified) |
| Conv #11 `node_Conv_516` | `dl_tie728_s8_unaligned_conv2d_11cn` | per-layer (INT_MIN test failed) | 7 | right shift (or none) | arithmetically consistent with the selected kernel (source-verified; not hardware-verified) |
| Conv #12 `node_Conv_518` | `dl_tie728_s8_unaligned_conv2d_11cn` | per-layer (INT_MIN test failed) | 6 | right shift (or none) | arithmetically consistent with the selected kernel (source-verified; not hardware-verified) |
| Conv #14 `node_Conv_520` | `dl_tie728_s8_unaligned_depthwise_conv2d_33c1` | per-layer (INT_MIN test failed) | 2 | right shift (or none) | arithmetically consistent with the selected kernel (source-verified; not hardware-verified) |
| Conv #15 `node_Conv_522` | `dl_tie728_s8_unaligned_conv2d_11cn` | per-layer (INT_MIN test failed) | 6 | right shift (or none) | arithmetically consistent with the selected kernel (source-verified; not hardware-verified) |
| Conv #17 `node_Conv_524` | `dl_tie728_s8_unaligned_conv2d_11cn` | per-layer (INT_MIN test failed) | 6 | right shift (or none) | arithmetically consistent with the selected kernel (source-verified; not hardware-verified) |
| Conv #19 `node_Conv_526` | `dl_tie728_s8_unaligned_depthwise_conv2d_hwc1` | per-layer (INT_MIN test failed) | 3 | right shift (or none) | arithmetically consistent with the selected kernel (source-verified; not hardware-verified) |
| Conv #22 `node_conv2d_13` | `dl_tie728_s8_unaligned_conv2d_11cn` | per-layer (INT_MIN test failed) | -17 | LEFT shift by 17 bits | reaches the patched per-layer path, so it avoids the NULL per-channel pointer, but the required left shift is not implemented by EE.SRCMB.S8.QACC rounding (dl_base_matmul.cpp:66-67 documents this); device result not measured |
| Conv #23 `node_conv2d_14` | `dl_tie728_s8_unaligned_conv2d_11cn` | per-layer (INT_MIN test failed) | 27 | right shift (or none) | arithmetically consistent with the selected kernel (source-verified; not hardware-verified) |
| Conv #26 `node_Conv_528` | `dl_tie728_s8_unaligned_conv2d_11cn` | per-layer (INT_MIN test failed) | 7 | right shift (or none) | arithmetically consistent with the selected kernel (source-verified; not hardware-verified) |
| Conv #27 `node_Conv_530` | `dl_tie728_s8_unaligned_conv2d_11cn` | per-layer (INT_MIN test failed) | 6 | right shift (or none) | arithmetically consistent with the selected kernel (source-verified; not hardware-verified) |
| Conv #29 `node_Conv_532` | `dl_tie728_s8_unaligned_depthwise_conv2d_hwc1` | per-layer (INT_MIN test failed) | 3 | right shift (or none) | arithmetically consistent with the selected kernel (source-verified; not hardware-verified) |
| Conv #32 `node_conv2d_18` | `dl_tie728_s8_conv2d_11cn_relu` | per-layer (INT_MIN test failed) | 5 | right shift (or none) | arithmetically consistent with the selected kernel (source-verified; not hardware-verified) |
| Conv #33 `node_conv2d_19` | `dl_tie728_s8_conv2d_11cn` | per-layer (INT_MIN test failed) | 6 | right shift (or none) | arithmetically consistent with the selected kernel (source-verified; not hardware-verified) |
| Conv #36 `node_Conv_534` | `dl_tie728_s8_unaligned_conv2d_11cn` | per-layer (INT_MIN test failed) | 7 | right shift (or none) | arithmetically consistent with the selected kernel (source-verified; not hardware-verified) |
| Conv #38 `node_Conv_536` | `dl_tie728_s8_unaligned_conv2d_11cn` | per-layer (INT_MIN test failed) | 7 | right shift (or none) | arithmetically consistent with the selected kernel (source-verified; not hardware-verified) |
| Conv #41 `node_Conv_538` | `dl_tie728_s8_unaligned_depthwise_conv2d_hwc1` | per-layer (INT_MIN test failed) | 3 | right shift (or none) | arithmetically consistent with the selected kernel (source-verified; not hardware-verified) |
| Conv #44 `node_conv2d_23` | `dl_tie728_s8_conv2d_11cn_relu` | per-layer (INT_MIN test failed) | 6 | right shift (or none) | arithmetically consistent with the selected kernel (source-verified; not hardware-verified) |
| Conv #45 `node_conv2d_24` | `dl_tie728_s8_conv2d_11cn` | per-layer (INT_MIN test failed) | 7 | right shift (or none) | arithmetically consistent with the selected kernel (source-verified; not hardware-verified) |
| Conv #48 `node_Conv_540` | `dl_tie728_s8_unaligned_conv2d_11cn` | per-layer (INT_MIN test failed) | 6 | right shift (or none) | arithmetically consistent with the selected kernel (source-verified; not hardware-verified) |
| Conv #50 `node_Conv_542` | `dl_tie728_s8_unaligned_conv2d_11cn` | per-layer (INT_MIN test failed) | 7 | right shift (or none) | arithmetically consistent with the selected kernel (source-verified; not hardware-verified) |
| Conv #52 `node_Conv_544` | `dl_tie728_s8_unaligned_depthwise_conv2d_hwc1` | per-layer (INT_MIN test failed) | 3 | right shift (or none) | arithmetically consistent with the selected kernel (source-verified; not hardware-verified) |
| Conv #55 `node_conv2d_28` | `dl_tie728_s8_unaligned_conv2d_11cn` | per-layer (INT_MIN test failed) | 6 | right shift (or none) | arithmetically consistent with the selected kernel (source-verified; not hardware-verified) |
| Conv #56 `node_conv2d_29` | `dl_tie728_s8_unaligned_conv2d_11cn` | per-layer (INT_MIN test failed) | 7 | right shift (or none) | arithmetically consistent with the selected kernel (source-verified; not hardware-verified) |
| Conv #59 `node_Conv_546` | `dl_tie728_s8_unaligned_conv2d_11cn` | per-layer (INT_MIN test failed) | 6 | right shift (or none) | arithmetically consistent with the selected kernel (source-verified; not hardware-verified) |
| Conv #60 `node_Conv_548` | `dl_tie728_s8_conv2d_11cn` | per-layer (INT_MIN test failed) | 7 | right shift (or none) | arithmetically consistent with the selected kernel (source-verified; not hardware-verified) |
| Conv #62 `node_Conv_550` | `dl_tie728_s8_unaligned_depthwise_conv2d_hwc1` | per-layer (INT_MIN test failed) | 4 | right shift (or none) | arithmetically consistent with the selected kernel (source-verified; not hardware-verified) |
| Conv #65 `node_conv2d_33` | `dl_tie728_s8_unaligned_conv2d_11cn` | per-layer (INT_MIN test failed) | 6 | right shift (or none) | arithmetically consistent with the selected kernel (source-verified; not hardware-verified) |
| Conv #66 `node_conv2d_34` | `dl_tie728_s8_unaligned_conv2d_11cn` | per-layer (INT_MIN test failed) | 7 | right shift (or none) | arithmetically consistent with the selected kernel (source-verified; not hardware-verified) |
| Conv #69 `node_Conv_552` | `dl_tie728_s8_conv2d_11cn` | per-layer (INT_MIN test failed) | 8 | right shift (or none) | arithmetically consistent with the selected kernel (source-verified; not hardware-verified) |
| Conv #71 `node_Conv_554` | `dl_tie728_s8_conv2d_11cn` | per-layer (INT_MIN test failed) | 7 | right shift (or none) | arithmetically consistent with the selected kernel (source-verified; not hardware-verified) |
| Conv #73 `node_Conv_556` | `dl_tie728_s8_unaligned_depthwise_conv2d_hwc1` | per-layer (INT_MIN test failed) | 7 | right shift (or none) | arithmetically consistent with the selected kernel (source-verified; not hardware-verified) |
| Conv #76 `node_conv2d_38` | `dl_tie728_s8_unaligned_conv2d_11cn` | per-layer (INT_MIN test failed) | 7 | right shift (or none) | arithmetically consistent with the selected kernel (source-verified; not hardware-verified) |
| Conv #77 `node_conv2d_39` | `dl_tie728_s8_unaligned_conv2d_11cn` | per-layer (INT_MIN test failed) | 8 | right shift (or none) | arithmetically consistent with the selected kernel (source-verified; not hardware-verified) |
| Conv #80 `node_Conv_558` | `dl_tie728_s8_conv2d_11cn` | per-layer (INT_MIN test failed) | 7 | right shift (or none) | arithmetically consistent with the selected kernel (source-verified; not hardware-verified) |
| Conv #81 `node_Conv_560` | `dl_tie728_s8_conv2d_11cn` | per-layer (INT_MIN test failed) | 8 | right shift (or none) | arithmetically consistent with the selected kernel (source-verified; not hardware-verified) |
| Conv #84 `node_Conv_562` | `dl_tie728_s8_unaligned_depthwise_conv2d_hwc1` | per-layer (INT_MIN test failed) | 5 | right shift (or none) | arithmetically consistent with the selected kernel (source-verified; not hardware-verified) |
| Conv #87 `node_conv2d_43` | `dl_tie728_s8_conv2d_11cn_relu` | per-layer (INT_MIN test failed) | 7 | right shift (or none) | arithmetically consistent with the selected kernel (source-verified; not hardware-verified) |
| Conv #88 `node_conv2d_44` | `dl_tie728_s8_conv2d_11cn` | per-layer (INT_MIN test failed) | 7 | right shift (or none) | arithmetically consistent with the selected kernel (source-verified; not hardware-verified) |
| Conv #91 `node_Conv_564` | `dl_tie728_s8_conv2d_11cn` | per-layer (INT_MIN test failed) | 9 | right shift (or none) | arithmetically consistent with the selected kernel (source-verified; not hardware-verified) |
| Conv #93 `node_Conv_566` | `dl_tie728_s8_conv2d_11cn` | per-layer (INT_MIN test failed) | 7 | right shift (or none) | arithmetically consistent with the selected kernel (source-verified; not hardware-verified) |
| Conv #95 `node_Conv_568` | `dl_tie728_s8_unaligned_depthwise_conv2d_hwc1` | per-layer (INT_MIN test failed) | 5 | right shift (or none) | arithmetically consistent with the selected kernel (source-verified; not hardware-verified) |
| Conv #98 `node_conv2d_48` | `dl_tie728_s8_conv2d_11cn_relu` | per-layer (INT_MIN test failed) | 7 | right shift (or none) | arithmetically consistent with the selected kernel (source-verified; not hardware-verified) |
| Conv #99 `node_conv2d_49` | `dl_tie728_s8_conv2d_11cn` | per-layer (INT_MIN test failed) | 7 | right shift (or none) | arithmetically consistent with the selected kernel (source-verified; not hardware-verified) |
| Conv #102 `node_Conv_570` | `dl_tie728_s8_conv2d_11cn` | per-layer (INT_MIN test failed) | 9 | right shift (or none) | arithmetically consistent with the selected kernel (source-verified; not hardware-verified) |
| Conv #104 `node_Conv_572` | `dl_tie728_s8_conv2d_11cn` | per-layer (INT_MIN test failed) | 8 | right shift (or none) | arithmetically consistent with the selected kernel (source-verified; not hardware-verified) |
| Gemm #109 `node_linear` | `dl_tie728_s8_conv2d_11cn` | per-layer (INT_MIN test failed) | 10 | right shift (or none) | arithmetically consistent with the selected kernel (source-verified; not hardware-verified) |
| Gemm #111 `node_linear_1` | `dl_tie728_s8_unaligned_conv2d_11cn` | per-layer (INT_MIN test failed) | 11 | right shift (or none) | arithmetically consistent with the selected kernel (source-verified; not hardware-verified) |

## Source evidence (each line re-verified against the pinned file)

| File:line | Status | Snippet | Why it matters |
|---|---|---|---|
| `dl/base/dl_base_conv_args.hpp:410` | VERIFIED | `args.mac_shift = output->exponent - filter->exponent - input->exponent;` | per-tensor requantization shift is derived only from output/filter/input exponents |
| `dl/base/dl_base_conv_args.hpp:413` | VERIFIED | `args.bias_element = bias ? bias->get_element_ptr() : NULL;` | bias reaches the kernel as a bare pointer; its exponent is never read |
| `dl/base/dl_base_conv_args.hpp:406` | VERIFIED | `args.tie_filter_channel_factor = NULL;` | on ESP32-S3 (no CONFIG_PIE_V2_BOOST) the per-channel factor pointer is left NULL |
| `dl/base/dl_base_conv_args.hpp:59` | VERIFIED | `int mac_shift;` | ConvArgsType field index 16 -> byte offset 64 |
| `dl/base/dl_base_conv_args.hpp:61` | VERIFIED | `const void *bias_element = nullptr;` | ConvArgsType field index 17 -> byte offset 68 |
| `dl/base/dl_base_conv_args.hpp:72` | VERIFIED | `void *tie_filter_channel_factor = nullptr;` | ConvArgsType field index 26 -> byte offset 104 |
| `dl/base/isa/tie728/dl_tie728_s8_conv2d.S:1064` | VERIFIED | `l32i a8, a4, 64 // mac_shift` | unaligned 1x1 kernel loads mac_shift from offset 64 |
| `dl/base/isa/tie728/dl_tie728_s8_conv2d.S:1065` | VERIFIED | `l32i a11, a4, 68 // bias` | unaligned 1x1 kernel loads bias from offset 68 |
| `dl/base/isa/tie728/dl_tie728_s8_conv2d.S:1071` | VERIFIED | `tie728_s8_unaligned_conv2d_operation_type a10, a8, a11, a13, a12, a4` | mode flags (per-layer vs per-channel, bias, activation) are computed from mac_shift |
| `dl/base/isa/tie728/dl_tie728_s8.S:392` | VERIFIED | `beq \mac_shift, \operation_type, 1f` | PATCHED: per-channel is detected as mac_shift == INT_MIN, not mac_shift < 0 |
| `dl/base/isa/tie728/dl_tie728_s8.S:389` | VERIFIED | `otherwise this reads the never-allocated compare pointer (NULL).` | the project's own reason for patching this macro |
| `dl/base/isa/tie728/dl_tie728_s8.S:396` | VERIFIED | `l32i \mac_shift, \args, 104 // filter_channel_factor address` | the per-channel branch is the only place offset 104 is consumed |
| `dl/base/isa/tie728/dl_tie728_s8.S:312` | VERIFIED | `.macro tie728_s8_conv2d_128b_vector_bias bias_ptr` | bias is preloaded into the accumulator, before requantization |
| `dl/base/isa/tie728/dl_tie728_s8.S:151` | VERIFIED | `EE.SRCMB.S8.QACC \output_v, \mac_shift, 0` | per-layer requantization is a single SRCMB right-shift of the accumulator |
| `dl/base/isa/tie728/dl_tie728_s8.S:156` | VERIFIED | `beqz \mac_shift, 500f` | vector round routine: only the zero-shift case skips the rounding constants |
| `dl/base/isa/tie728/dl_tie728_s8.S:168` | VERIFIED | `addi \tmp, \mac_shift, -1` | non-zero shift path feeds mac_shift-1 into SRCMB, i.e. still a right-shift primitive |
| `dl/base/isa/tie728/dl_tie728_s8.S:169` | VERIFIED | `EE.SRCMB.S8.QACC \output_v, \tmp, 0` | no left-shift instruction appears anywhere in the rounding macro |
| `dl/base/isa/tie728/dl_tie728_s8_conv2d.S:105` | VERIFIED | `blti a8, 0, .L11cn_per_channel` | UNPATCHED aligned kernel still treats any negative mac_shift as per-channel |
| `dl/base/isa/tie728/dl_tie728_s8_conv2d.S:140` | VERIFIED | `l32i a8, a4, 104 # filter_channel_factor address` | and then loads the per-channel factor pointer that is NULL on this artifact |
| `dl/base/dl_base_conv_loop.cpp:84` | VERIFIED | `if (args.mac_shift < 0) {` | S3 guard inside conv_loop_pie_tiled; it only declines tiling, it does not replace the kernel |
| `dl/base/dl_base_conv_loop.cpp:103` | VERIFIED | `const bool per_channel = args.mac_shift == INT_MIN && args.tie_filter_channel_factor;` | C++ side uses the exact INT_MIN sentinel, matching the patched assembly |
| `dl/base/dl_base_conv_select.hpp:49` | VERIFIED | `args.mac_shift == INT_MIN ? 1 : 0, c_align)` | dispatch key per-channel bit is INT_MIN-exact, so a negative per-tensor shift selects a per-layer kernel |
| `dl/base/dl_base_matmul.cpp:66` | VERIFIED | `Negative mac_shift is a left shift that the TIE728 rounding macros` | the runtime documents its own rounding macros as unable to left-shift |
| `dl/base/dl_base_matmul.cpp:68` | VERIFIED | `return args.k > 0 && args.n >= vector_elements && args.mac_shift >= 0;` | matmul keeps negative shifts off the SIMD path; conv has no equivalent guard |
| `dl/module/include/dl_module_gemm.hpp:112` | VERIFIED | `dl_conv_ensure_kernels(m_fn, m_args.get_args(0), 0, quant_type, "Gemm")` | Gemm dispatches through the Conv kernel table, so it shares the conv rounding behaviour |
| `dl/module/include/dl_module_conv.hpp:143` | VERIFIED | `dl_conv_ensure_kernels(m_fn, m_args.get_args(0), m_group != 1, quant_type, "Conv")` | group != 1 selects the depthwise kernel family |

## Checks

```json
{
  "audited_copy_is_the_production_model": true,
  "only_expected_espdl_file_is_modified": true,
  "patch_orig_baseline_is_pristine_upstream": true,
  "every_quoted_source_line_verified": true,
  "struct_offsets_agree_with_assembly": true,
  "all_matmul_bias_exponents_satisfy_rule": true,
  "every_matmul_node_resolved_to_a_kernel": true,
  "no_node_is_dispatched_as_per_channel": true,
  "no_per_channel_rows_in_build_dispatch_table": true,
  "negative_shift_nodes_use_the_patched_unaligned_kernel": true,
  "no_negative_shift_node_uses_an_unpatched_aligned_kernel": true,
  "patched_runtime_is_identical_in_the_test_build": true
}
```
