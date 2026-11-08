"""Task #75 Step 4: Gate A compatibility assessment for the production W8A8 artifact.

Assembles the compatibility picture from the Step 2 (metadata) and Step 3 (runtime) outputs,
adds one new computation that needs no hardware and no emulator - a requantization
dynamic-range audit - and separates three kinds of claim:

  MEASURED   a file on this PC contains the bytes (device captures are re-opened and grepped)
  SOURCE     a line in the pinned ESP-DL tree says it (line numbers re-verified)
  DERIVED    arithmetic on the artifact's own exponents (proof sketch given, no hardware)

Reads only. No model change, no re-export, no firmware change, no build, no flash.
"""

import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent

STEP2 = json.loads((HERE / "task75_step2_quant_metadata.json").read_text(encoding="utf-8"))
STEP3 = json.loads((HERE / "task75_step3_bias_audit.json").read_text(encoding="utf-8"))

FIRMWARE = ROOT / "firmware/esp32/espdl_inference"
COMP = FIRMWARE / "components/espressif__esp-dl"
CAPTURES = [
    FIRMWARE / "capture_stdout.txt",
    FIRMWARE / "capture_stdout2.txt",
    FIRMWARE / "capture_stdout_diag1.txt",
    FIRMWARE / "capture_stdout_diag2.txt",
    FIRMWARE / "capture_stdout_diag3.txt",
]
PRODUCTION_NAME = "cotton_disease_espdl_w8a8_optimized.espdl"

# ---------------------------------------------------------------------------
# A. Requantization dynamic-range audit.
#
# For an int8 operand pair, the largest magnitude a single dot product can reach is
#     max_acc = taps * 127 * 127            (taps = C_in/group * kH * kW)
# independent of accumulator width, because every operand is clamped to int8.
# ESP-DL requantizes with a pure shift of mac_shift bits, so the int8 result is
# non-zero only if the accumulator reaches about half an output LSB:
#     need_acc = 2 ** (mac_shift - 1)
# If need_acc > max_acc the operator CANNOT produce a non-zero int8 output for any
# possible int8 input - a property of the exported exponents, not of the hardware.
# The mirror case (mac_shift < 0) saturates: |acc| >= 1 already exceeds 127 after a
# left shift, so the output collapses onto {0, +-127}.
# ---------------------------------------------------------------------------
ops = []
for row in STEP3["operators"]:
    dims = row.get("filter_dims")
    if not dims:
        continue
    fh, fw, cin, cout = dims
    group = row.get("group") or 1
    taps = (cin // group) * fh * fw
    shift = row["mac_shift"]
    max_acc = taps * 127 * 127
    entry = {
        "node": row["node"],
        "op": row["op"],
        "name": row["name"],
        "kernel": row.get("kernel"),
        "taps": taps,
        "data_exp": row["data_exp"],
        "filter_exp": row["filter_exp"],
        "out_exp": row["out_exp"],
        "mac_shift": shift,
        "max_possible_accumulator": max_acc,
        "accumulator_bits_needed": None,
        "classification": "normal",
    }
    if shift > 0:
        need = 2 ** (shift - 1)
        entry["accumulator_magnitude_needed_for_nonzero_output"] = need
        entry["accumulator_bits_needed"] = shift - 1
        if need > max_acc:
            entry["classification"] = "provably_zero_output"
    elif shift < 0:
        left = -shift
        entry["one_lsb_after_shift"] = 2**left
        if 2**left > 127:
            entry["classification"] = "collapses_to_rail"
    ops.append(entry)

provably_zero = [o for o in ops if o["classification"] == "provably_zero_output"]
rail = [o for o in ops if o["classification"] == "collapses_to_rail"]

# ---------------------------------------------------------------------------
# B. Device evidence: re-open the captures and prove the strings are there.
# ---------------------------------------------------------------------------
device = {"captures": [], "capture_count_with_test_pass": 0}
for capture in CAPTURES:
    if not capture.exists():
        device["captures"].append({"path": str(capture), "present": False})
        continue
    text = capture.read_text(encoding="utf-8", errors="replace")
    # An earlier draft of this script scored "model_sha256_printed" with a bare r"SHA-?256" search. That matched
    # the bootloader's "ELF file SHA256:" banner - the firmware build id, not the model - and reported True for
    # every capture. A model hash would have to be a 64-hex token; the only such tokens on this device are
    # hex-dumped JPEG bytes, so the field is measured against the artifact path instead.
    artifact_hex = STEP2["sha256"]
    hex64 = re.findall(r"\b[0-9a-f]{64}\b", text)
    elf_sha = re.findall(r"ELF file SHA256:\s*([0-9a-f]+)", text)
    record = {
        "path": str(capture),
        "present": True,
        "size_bytes": capture.stat().st_size,
        "names_production_model": PRODUCTION_NAME in text,
        "reports_size_1788944": "(1788944 bytes)" in text,
        "magic_edl2": "Model magic: 'EDL2'" in text,
        "test_max_error_line": next(iter(re.findall(r"Test max_error = [^\n]*", text)), None),
        "test_pass": "Test Pass!" in text,
        "model_test ESP_OK": "Model test result: ESP_OK" in text,
        "phase4_passed": "Phase 4 model execution test PASSED" in text,
        "model_sha256_printed": artifact_hex.lower() in text.lower(),
        "any_64_hex_token_not_jpeg_dump": hex64,
        "firmware_elf_sha256_prefix": elf_sha[0] if elf_sha else None,
    }
    # The output=[...] lines are the Phase 5 benchmark run on the firmware's own staged input, which is a
    # DIFFERENT tensor from model->test()'s embedded reference input. Keep them labelled as what they are.
    bench = re.findall(r"(warm-up|final) output: output=\[([^\]]*)\][^\n]*exponent=(-?\d+)", text)
    if bench:
        record["device_benchmark_output_bytes"] = [[kind, vals, int(exp)] for kind, vals, exp in bench]
    device["captures"].append(record)
    if record.get("test_pass") and record["names_production_model"]:
        device["capture_count_with_test_pass"] += 1

device["distinct_firmware_builds_among_test_pass_captures"] = sorted(
    {c["firmware_elf_sha256_prefix"] for c in device["captures"] if c.get("test_pass") and c.get("firmware_elf_sha256_prefix")}
)
device["production_test_vectors"] = STEP2["test_vectors"]
expected_bytes = STEP2["test_vectors"]["outputs"][0]["values"]
device["test_vector_expected_output_on_int8_rails"] = {
    "values": expected_bytes,
    "count": len(expected_bytes),
    "all_values_at_minus128_or_plus127": all(v in (-128, 127) for v in expected_bytes),
    "why_it_matters": "compare_elements<int8_t> demands exact byte equality, but equality at a saturated rail is "
    "cheap: any accumulator whose requantized magnitude reaches the clamp yields the same byte. A PASS on an "
    "all-rail expected output therefore shows the graph executed end to end on this artifact, and is weak "
    "evidence about the arithmetic in between.",
}
device["embedded_test_input_vs_parity_inputs"] = (
    f"{len(STEP2['test_vectors']['inputs'])} embedded test input(s) in the artifact vs 5 parity inputs prepared "
    "on PC - these are not the same tensors and neither set has been compared against a PC integer reference."
)
device["interpretation"] = (
    "Model::test() compares the device output tensor against the artifact's own embedded expected "
    "output through TensorBase::equal -> compare_elements<int8_t>, whose tolerance test is "
    "`elements[i] - gt_elements[i] > epsilon` with epsilon = 5e-4. The difference is in RAW int8 units, "
    "so any single-LSB disagreement (|diff| = 1) fails. A PASS therefore means the device reproduced the "
    "expected bytes exactly for that one embedded input - see test_vector_expected_output_on_int8_rails for "
    "how much that can be read."
)

# ---------------------------------------------------------------------------
# C. Source evidence carried over from Step 3 (already line-verified there).
# ---------------------------------------------------------------------------
source_verified = [e for e in STEP3["evidence"] if e["status"] in ("VERIFIED", "LINE_DRIFTED")]
unverified = [e for e in STEP3["evidence"] if e not in source_verified]
accum_evidence = (COMP / "dl/base/dl_base_conv_args.hpp").read_text(encoding="utf-8", errors="replace")
accumulator_is_int32_for_s8 = "return (q == QUANT_TYPE_SYMM_8BIT) ? (int)sizeof(int32_t)" in " ".join(
    accum_evidence.split()
)

# ---------------------------------------------------------------------------
# D. Compatibility dimensions.
# ---------------------------------------------------------------------------
io = STEP2["io"]
schema = STEP2["schema"]
runtime = STEP3["runtime_identity"]
checks = STEP2["checks"]

dimensions = {
    "1_container_and_parser": {
        "status": "COMPATIBLE (measured indirectly)",
        "evidence": {
            "magic": STEP2["container"]["magic"],
            "fbs_size_plus_header": STEP2["container"]["fbs_size_bytes"] + 16,
            "file_size": STEP2["container"]["file_size"],
            "container_fully_accounted_for": checks["container_fully_accounted_for"],
            "device_loaded_this_file": device["capture_count_with_test_pass"],
            "device_printed_magic_EDL2": any(c.get("magic_edl2") for c in device["captures"]),
            "loader_note": "fbs_loader is shipped as a prebuilt per-target static library (fbs_loader/lib/esp32s3); "
            "its internal validation could be read only in the wrapper source, not in the compiled parser.",
        },
        "unresolved": "the device verified filename + byte size + magic, never a SHA-256 of this artifact; "
        "byte-identity between the SD-card file and hash a9e8ea14... is inferred, not measured.",
    },
    "2_operator_support": {
        "status": "COMPATIBLE (source-verified)",
        "evidence": {
            "op_histogram": STEP2["graph"]["op_histogram"],
            "every_matmul_node_resolved_to_a_kernel_in_this_build": STEP3["checks"][
                "every_matmul_node_resolved_to_a_kernel"
            ],
            "distinct_kernels_used": sorted({o.get("kernel") for o in STEP3["operators"] if o.get("kernel")}),
            "generic_c_rows_in_dispatch_table": runtime["generated_select_table"]["generic_c_kernel_rows"],
            "per_channel_rows_in_dispatch_table": runtime["generated_select_table"]["per_channel_rows_present"],
        },
        "unresolved": "kernel NAMES resolve; that a given kernel is numerically correct for a given tensor shape "
        "is a Step 4-quantization / hardware question, not a support question.",
    },
    "3_quantization_format": {
        "status": "COMPATIBLE",
        "evidence": {
            "schema_carries_only_exponents": schema["quantization_carried_only_as_exponents"],
            "zero_point_field_present": schema["zero_point_field_present"],
            "scale_field_present": schema["scale_field_present"],
            "ppq_recorded_all_zero_points_as_zero": checks["ppq_zero_points_all_zero"],
            "ppq_scales_all_power_of_two": checks["ppq_scales_all_power_of_two"],
            "no_per_channel_exponents_anywhere": checks["no_per_channel_exponents_anywhere"],
            "flatbuffer_matches_espdl_info_exponents": checks["flatbuffer_matches_espdl_info_exponents"],
            "flatbuffer_matches_ppq_exponents": checks["flatbuffer_matches_ppq_exponents"],
        },
        "unresolved": "none - symmetric power-of-two is the only thing the format can express, so the firmware's "
        "hard-coded input_zero_point = 0 is forced by the schema rather than chosen.",
    },
    "4_bias_handling": {
        "status": "COMPATIBLE for all 54 Conv/Gemm operators (metadata + source)",
        "evidence": {
            "rule": "bias_exp == data_exp + filter_exp",
            "bias_rule_violations": STEP3["bias_rule_violations"],
            "all_matmul_bias_exponents_satisfy_rule": STEP3["checks"]["all_matmul_bias_exponents_satisfy_rule"],
            "bias_exponent_never_read_by_runtime": "dl_base_conv_args.hpp:413 passes only a pointer",
            "bias_preloaded_into_accumulator": "dl_tie728_s8.S:312 + dl_tie728_s8_conv2d.S:1089",
            "bias_repacked_on_s3": "TensorBase::reset_bias_layout, called by Conv (dl_module_conv.hpp:119) "
            "and Gemm (dl_module_gemm.hpp:84)",
            "e01_finding_does_not_transfer": "the inherited E01_shift_fixed bias-scale defect is absent here; "
            "Step 2 verified this against the artifact rather than assuming it",
        },
        "unresolved": "the bias values themselves are correct only for the scale the kernel assumes; the kernel "
        "assumption is verified from source, not from a device run.",
    },
    "5_requantization_arithmetic": {
        "status": "NOT COMPATIBLE for 2 operators, COMPATIBLE-BUT-CONSTANT for 2 more "
        "(derived from the artifact's own exponents)",
        "evidence": {
            "mac_shift_histogram": STEP2["matmul_summary"]["mac_shift_histogram"],
            "left_shift_required_nodes_NOT_IMPLEMENTABLE_ON_S3": [o["name"] for o in rail],
            "large_right_shift_nodes_EXECUTABLE_BUT_ALWAYS_ZERO": [o["name"] for o in provably_zero],
            "class_distinction": "a negative mac_shift needs an operation the S3 primitive does not have, so "
            "those two operators are genuine runtime incompatibilities. A large positive mac_shift is "
            "something the kernel performs correctly - it just always yields 0 - so those two are a "
            "model-quality defect that PPQ's own simulation reproduces, not a PC-vs-device divergence.",
            "accumulator_is_int32_for_s8": accumulator_is_int32_for_s8,
            "runtime_documents_no_left_shift": "dl_base_matmul.cpp:66-68 says the TIE728 rounding macros do not "
            "implement a negative mac_shift",
            "local_patch_scope": "patches/esp-dl-3.3.14-s3-negative-mac-shift.patch fixes only "
            "tie728_s8_unaligned_conv2d_operation_type (bltz -> == INT_MIN); the aligned kernels still branch on "
            "mac_shift < 0 (dl_tie728_s8_conv2d.S:105)",
            "affected_nodes_all_use_the_patched_unaligned_kernel": STEP3["checks"][
                "negative_shift_nodes_use_the_patched_unaligned_kernel"
            ],
            "no_node_reaches_an_unpatched_aligned_kernel_with_a_negative_shift": STEP3["checks"][
                "no_negative_shift_node_uses_an_unpatched_aligned_kernel"
            ],
        },
        "unresolved": "what integer the device actually writes for mac_shift -10 and -17 - requires either the "
        "ESP32-S3 PIE ISA definition of EE.SRCMB.S8.QACC for out-of-range shift operands or a hardware run. "
        "For +27 and +32 there is nothing unresolved: the result is 0 for every possible int8 input, by "
        "arithmetic that does not depend on the runtime.",
    },
    "6_input_output_interpretation": {
        "status": "COMPATIBLE",
        "evidence": {
            "input": io["input"],
            "output": io["output"],
            "note": io.get("note"),
            "output_exponent": STEP2["test_vectors"]["outputs"][0]["exponents"],
            "lsb_at_output_exponent": 2 ** STEP2["test_vectors"]["outputs"][0]["exponents"][0],
            "max_abs_logit_at_output_exponent": 127 * 2 ** STEP2["test_vectors"]["outputs"][0]["exponents"][0],
        },
        "unresolved": "the classifier output exponent caps logits at +/-127*2^-6 = +/-1.984 and the artifact's own "
        "expected output [-128, 127, -128, -128, 127] is 5/5 on the rails, so this reference input is a saturated "
        "tie by construction. Saturation is a known separate issue from Gate A, but it is also what makes the "
        "device 'Test Pass!' weak evidence - see device_evidence.test_vector_expected_output_on_int8_rails.",
    },
    "7_ppq_vs_espdl_execution": {
        "status": "DIVERGENCE CONFIRMED IN KIND, UNQUANTIFIED IN MAGNITUDE",
        "evidence": {
            "ppq_quantizer_default_rounding": "RoundingPolicy.ROUND_HALF_EVEN (esp_ppq/core/quant.py:605)",
            "espdl_cpp_rounding_on_s3": "CONFIG_ROUND_HALF_EVEN_ENABLED is 0 for anything but P4/S31 "
            "(dl_define_private.hpp:51-55), so the C path rounds half-up",
            "s3_conv_rounding_is_assembly": "tie728_s8_vector_round_result, not the C++ helper; its tie-breaking "
            "was not established from source",
            "ppq_has_no_integer_conv_emulation": "esp_ppq/executor/op/torch/espdl.py implements only GRU/LSTM; "
            "Conv/Gemm run as float through TorchExecutor",
            "systematic_divergence_vectors": [
                "left-shift requantization at nodes 4 and 22",
                "shift-widened-to-zero requantization at nodes 5 and 23",
                "rounding half-even (PC) vs half-up / assembly rounding (device)",
                "int32 accumulator rounding on device vs float accumulation on PC",
                "bias layout repacking performed only on device",
            ],
        },
        "unresolved": "none of these can be sized without a bit-exact PC reference, which does not exist here.",
    },
}

gate_a = {
    "verdict": "BLOCKED",
    "why_not_pass": "Gate A requires measured bit-for-bit agreement between a PC integer reference and the "
    "device for the same input bytes. Neither side of that comparison exists for this artifact: there is no "
    "bit-exact PC emulator, and the only device runs of this file used model->test(), which checks one embedded "
    "input against the artifact's own expected output - not the five parity inputs, and not a PC re-run.",
    "why_not_fail": "The metadata defect that previously failed E01 (bias exponents) is absent here: 54/54 operators "
    "satisfy bias_exp == data_exp + filter_exp, verified against this artifact rather than inherited. The device also "
    "loaded this exact-named file and its 'Test Pass!' means the final output bytes matched the artifact's expected "
    "bytes exactly. But that pass is on ONE embedded input whose expected output is 5/5 int8 rails, across only 2 "
    "distinct firmware builds, and the four degenerate operators are hidden by that saturation - so it is evidence "
    "that the runtime executes this artifact end to end, not evidence that its arithmetic agrees.",
    "what_would_make_it_pass": "A bit-exact PC emulation plus device dumps of the same 5 parity inputs, byte-identical.",
    "blocking_items": [
        "no bit-exact PC integer emulator for ESP-DL S3 s8 conv semantics exists on this PC",
        "2 of 54 operators (nodes 4 and 22) require a left shift the S3 requantization primitive does not "
        "implement, and what the device writes there is unknown",
        "2 more (nodes 5 and 23) are provably constant-zero - executable, but carrying no signal, so a parity "
        "run through them cannot detect arithmetic drift",
        "no on-device SHA-256 of the production artifact has ever been captured, so file identity on the card is inferred",
        "ESP-DL in this component has no per-node debug dump helper, so divergence cannot be localised on device",
        "hardware flashing is outside this task's restrictions and was not performed",
    ],
}

report = {
    "task": "Task #75 Step 4: Gate A compatibility assessment",
    "artifact": {"name": PRODUCTION_NAME, "sha256": STEP2["sha256"], "size_bytes": STEP2["size_bytes"]},
    "runtime": {
        "espdl_version": runtime["espdl_version"],
        "upstream_commit_sha": runtime["upstream_commit_sha"],
        "files_modified_vs_upstream": runtime["files_modified_vs_upstream"],
        "patch_integrity": runtime["patch_integrity"],
        "sibling_copies_identical": {k: v.get("identical_to_production_runtime") for k, v in runtime["sibling_copies"].items()},
    },
    "requantization_dynamic_range_audit": {
        "method": "max_acc = taps * 127 * 127 vs need = 2 ** (mac_shift - 1); independent of accumulator width "
        "and of any hardware behaviour",
        "operators_audited": len(ops),
        "provably_zero_output": provably_zero,
        "collapses_to_rail": rail,
        "normal": len(ops) - len(provably_zero) - len(rail),
        "all_degenerate_operators_are_in_se_blocks": sorted({o["name"] for o in provably_zero + rail}),
    },
    "device_evidence": device,
    "source_evidence_verified": len(source_verified),
    "source_evidence_unverified": unverified,
    "compatibility_dimensions": dimensions,
    "gate_a": gate_a,
    "corrections_made_while_writing_this_step": [
        "model_sha256_printed was True for all 5 captures under a bare r'SHA-?256' grep; that grep matched the "
        "bootloader 'ELF file SHA256' banner. Re-measured against the artifact hash string itself: False 5/5.",
        "'device_output_bytes_seen' was the Phase 5 benchmark output [-24,127,-128,-128,-6], a different input "
        "from model->test()'s embedded reference tensor. Relabelled device_benchmark_output_bytes.",
        "'5/5 captures' counted serial runs; the ELF prefixes show only 2 distinct firmware builds "
        "(78d3bdc61, 27d6e0f44). Reported as distinct_firmware_builds_among_test_pass_captures.",
    ],
    "facts_vs_assumptions": {
        "measured_on_device_this_pc_files_contain_it": [
            "5 captures naming the production file, its 1788944-byte size, magic EDL2, and 'Test Pass!'",
            "no capture contains a SHA-256 of the production file (the only SHA-256 lines are ELF build hashes)",
            "the artifact's own embedded expected output is 5/5 int8 rails",
        ],
        "source_verified": [
            "mac_shift = out - filter - input; bias exponent never read",
            "bias preloaded into the accumulator then shifted once by mac_shift",
            "S3 rounding is EE.SRCMB.S8.QACC; no left-shift instruction in the macro",
            "the runtime's own matmul comment says the TIE rounding macros do not implement negative mac_shift",
            "exactly 1 of 482 ESP-DL files is modified, and patches/dl_tie728_s8.S.orig hashes equal to upstream",
        ],
        "derived_from_metadata_without_hardware": [
            "4 operators with degenerate requantization shifts; 2 provably zero, 2 collapsed onto the int8 rail",
            "the invariant bias_exp == data_exp + filter_exp holds for all 54 operators",
        ],
        "assumed_not_verified": [
            "that the SD-card bytes equal the preserved copy (name/size/magic match; hash never taken on device)",
            "that the device's 4 degenerate operators agree with PPQ's float values",
            "the numeric effect of EE.SRCMB.S8.QACC on shift operands outside its documented range",
        ],
    },
}
(HERE / "task75_step4_gate_a_compatibility.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

print(f"artifact        : {PRODUCTION_NAME} {STEP2['sha256'][:16]}...")
print(f"runtime         : esp-dl {runtime['espdl_version']}, modified {runtime['files_modified_vs_upstream']}")
print(f"device captures : {device['capture_count_with_test_pass']}/{len([c for c in device['captures'] if c.get('present')])} "
      f"with Test Pass for the production file"
      f" | builds={device['distinct_firmware_builds_among_test_pass_captures']}"
      f" | model_sha256_on_device={any(c.get('model_sha256_printed') for c in device['captures'])}"
      f" | expected-output-all-rails="
      f"{device['test_vector_expected_output_on_int8_rails']['all_values_at_minus128_or_plus127']}")
print(f"dynamic range   : audited {len(ops)} ops -> provably_zero={[o['name'] for o in provably_zero]} "
      f"rail={[o['name'] for o in rail]}")
print(f"gate A          : {gate_a['verdict']}")
print(f"dimensions      :")
for key, value in dimensions.items():
    print(f"  {key}: {value['status']}")
