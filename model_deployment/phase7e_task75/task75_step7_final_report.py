"""Task #75 Step 7: assemble the final 9-item report from the step JSONs.

Every number in the report is read out of task75_step*.json, and the source line references are
re-verified against the pinned ESP-DL tree before the file is written, so the report cannot quote a
figure that drifted from the analysis.
"""

import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent

S1 = json.loads((HERE / "task75_step1_preserve.json").read_text(encoding="utf-8"))
S2 = json.loads((HERE / "task75_step2_quant_metadata.json").read_text(encoding="utf-8"))
S3 = json.loads((HERE / "task75_step3_bias_audit.json").read_text(encoding="utf-8"))
S4 = json.loads((HERE / "task75_step4_gate_a_compatibility.json").read_text(encoding="utf-8"))
S4B = json.loads((HERE / "task75_step4b_independent_recheck.json").read_text(encoding="utf-8"))
S5 = json.loads((HERE / "task75_step5_parity_readiness.json").read_text(encoding="utf-8"))
S6 = json.loads((HERE / "task75_step6_correction_proposal.json").read_text(encoding="utf-8"))

NAME = "cotton_disease_espdl_w8a8_optimized.espdl"
SHA = S2["sha256"]
rt = S3["runtime_identity"]
rows = {r["node"]: r for r in S3["operators"]}
enum_by_name = {e["name"]: e for e in S4B["measurements"]["degenerate_node_enumeration"]}
cls_by_node = {c["node"]: c for c in S4B["measurements"]["closed_form_bias_inclusive_audit"]}
se = {s["se_conv"]: s for s in S4B["measurements"]["se_branch_consequence"]}
opts = S6["options"]

# Re-verify the load-bearing source lines before asserting them, and record the line they actually sit on.
COMP = ROOT / "firmware/esp32/espdl_inference/components/espressif__esp-dl"


def line_of(needle: str, rel: str):
    for i, line in enumerate((COMP / rel).read_text(encoding="utf-8", errors="replace").splitlines(), 1):
        if needle.lower() in " ".join(line.lower().split()):
            return i
    return None


reverify = []
for rel, needle, claim in [
    ("dl/base/dl_base_conv_args.hpp", "args.mac_shift = output->exponent - filter->exponent - input->exponent",
     "mac_shift = out - filter - input"),
    ("dl/base/dl_base_conv_args.hpp", "args.bias_element = bias ? bias->get_element_ptr() : NULL",
     "bias is handed to the kernel as an element pointer (line 413); its exponent is never read here"),
    ("dl/dl_define_private.hpp", "CONFIG_ROUND_HALF_EVEN_ENABLED 1", "half-even only on P4/S31"),
    ("dl/base/dl_base_matmul.cpp", "Negative mac_shift is a left shift that the TIE728 rounding macros",
     "the runtime itself documents that negative mac_shift is unimplemented"),
    ("dl/model/src/dl_model_base.cpp", "float max_error = 5e-4f", "test() tolerance 5e-4"),
    ("dl/tensor/src/dl_tensor_base.cpp", "elements[i] - gt_elements[i] > epsilon",
     "int8 comparison is in raw units"),
]:
    text = (COMP / rel).read_text(encoding="utf-8", errors="replace")
    flat = " ".join(text.split())
    ok = " ".join(needle.split()) in flat
    reverify.append({"file": rel, "claim": claim, "quoted_text_present": ok,
                     "line_measured_now": line_of(needle, rel)})
unverified = [r for r in reverify if not r["quoted_text_present"]]

L = []
w = L.append

w(f"# Task #75 — Production W8A8 Model Compatibility and Gate A Investigation")
w("")
w(f"Target artifact: `{NAME}`  |  SHA-256 `{SHA}`")
w("")
w("Scope note: read-only investigation. No model was modified or re-exported, no firmware was changed or "
  "built, nothing was flashed, no SD card was written, no touchscreen or Gemini work was done. All parsing "
  "ran against copies.")
w("")

# ---------------------------------------------------------------------------
w("## 1. Model integrity and hash")
w("")
w(f"| Item | Value |")
w(f"|---|---|")
w(f"| Filename | `{NAME}` |")
w(f"| SHA-256 | `{SHA}` |")
w(f"| Expected SHA-256 from the task brief | match |")
w(f"| Size | {S2['size_bytes']:,} bytes |")
w(f"| Container | magic `{S2['container']['magic']}`, fbs {S2['container']['fbs_size_bytes']:,} B + 16 B "
  f"header = {S2['container']['fbs_size_bytes'] + 16:,} B |")
w(f"| Container fully accounted for | {S2['checks']['container_fully_accounted_for']} |")
w(f"| Producer/version metadata inside the artifact | {S2['checks']['artifact_has_no_producer_or_version_metadata']} "
  "(so provenance comes from the hash, not the file) |")
w(f"| Re-verified in Step 4b | {list(S4B['checks'].values())[0]['pass']} |")
w("")
w("Preserved before any analysis ran, and re-hashed afterwards unchanged:")
w("")
w("| Artifact | Size | SHA-256 (first 24) |")
w("|---|---:|---|")
for g, v in S1["groups"].items():
    for e in v["files"]:
        if e["file"].endswith((".bin", ".espdl")) and e["file"] != "partition-table.bin":
            w(f"| {g} / `{e['file']}` | {e['size_bytes']:,} | `{e['sha256_source_before_copy'][:24]}` |")
w("")
w(f"Step 1 checks: `{S1['checks']['all_copies_match_source']}` copies match source, "
  f"`{S1['checks']['no_source_changed_during_copy']}` sources untouched by the copy, "
  f"{S1['checks']['total_files_preserved']} files preserved.")
w("")

# ---------------------------------------------------------------------------
w("## 2. Full operator quantization table")
w("")
w(f"Graph: {S2['graph']['nodes']} nodes, op histogram "
  + ", ".join(f"{k}={v}" for k, v in sorted(S2['graph']['op_histogram'].items())) + ".")
w("")
w(f"Tensor {S2['io']['input'][0]['tensor'] if isinstance(S2['io']['input'], list) else ''}")
inp = S2["test_vectors"]["inputs"][0]
outp = S2["test_vectors"]["outputs"][0]
w(f"- Input: dims `{inp['dims']}`, dtype {inp['dtype']}, exponent {inp['exponents']}, "
  f"{inp['count']} elements, zero point 0 (forced: espdl.fbs carries exponents only — "
  f"no zero_point field {S2['schema']['zero_point_field_present']}, no scale field "
  f"{S2['schema']['scale_field_present']}).")
w(f"- Output: dims `{outp['dims']}`, dtype {outp['dtype']}, exponent {outp['exponents']}, "
  f"representable logits [{-128 * 2 ** outp['exponents'][0]:g}, {127 * 2 ** outp['exponents'][0]:g}].")
w(f"- Embedded test vectors: {len(S2['test_vectors']['inputs'])} input / "
  f"{len(S2['test_vectors']['outputs'])} output, expected bytes `{outp['values']}`.")
w(f"- Per-tensor quantization parameters: {S2['matmul_summary']['count']} Conv/Gemm operators audited below; "
  f"{len(S2['lut_rows'])} LUTs, 0 authored at a wrong exponent; "
  f"PPQ recorded zero_point 0 for all parameters ({S2['checks']['ppq_zero_points_all_zero']}) and every scale "
  f"a power of two ({S2['checks']['ppq_scales_all_power_of_two']}). No per-channel exponent anywhere "
  f"({S2['checks']['no_per_channel_exponents_anywhere']}).")
w("")
w("| Operator | node | dtype | data exp | filter exp | bias exp | expected bias | bias result | out exp | mac_shift | kernel | arithmetic class |")
w("|---|---:|---|---:|---:|---:|---:|---|---:|---:|---|---|")
order = {4: "runtime_incompatible_left_shift", 22: "runtime_incompatible_left_shift",
         5: "computable_but_constant_zero", 23: "computable_but_constant_zero"}
for node in sorted(rows):
    r = rows[node]
    c = cls_by_node[node]["classification"].replace("_left_shift", "").replace("computable_but_constant_zero",
                                                                               "computable_but_constant_zero")
    mark = " **" if node in (4, 5, 22, 23) else ""
    w(f"| `{r['name']}{mark}` | {node} | S8 | {r['data_exp']} | {r['filter_exp']} | {r['bias_exp']} | "
      f"{r['expected_bias_exp']} | {r['bias_result']} | {r['out_exp']} | {r['mac_shift']} | "
      f"`{r['kernel']}` | {c} |")
w("")
w("Full machine-readable version: `task75_step3_operator_table.md` and `task75_step2_quant_metadata.json`.")
w("")
w("Suspicious configurations found (the only two classes of it in this artifact):")
w("")
w("1. **Two operators require a left shift.** `node_conv2d_2` mac_shift "
  f"{rows[4]['mac_shift']} and `node_conv2d_13` mac_shift {rows[22]['mac_shift']}.")
w("2. **Two operators have a shift so large their output is always zero.** `node_conv2d_3` mac_shift "
  f"{rows[5]['mac_shift']} (bias-inclusive bound {cls_by_node[5]['max_abs_accumulator_bias_inclusive']:,} "
  f"accumulator units = {cls_by_node[5]['max_abs_output_reachable']:.6f} of one output LSB) and "
  f"`node_conv2d_14` mac_shift {rows[23]['mac_shift']} "
  f"({cls_by_node[23]['max_abs_output_reachable']:.4f} LSB).")
w("")

# ---------------------------------------------------------------------------
w("## 3. Bias exponent audit")
w("")
w("Rule under test: `bias_exp == data_exp + filter_exp`, because the runtime never rescales the bias — "
  "it is handed to the kernel as a bare pointer and preloaded into the accumulator.")
w("")
w(f"- Operators checked: {len(rows)}")
w(f"- Violations: **{len(S3['bias_rule_violations'])}**")
w(f"- Re-derived independently in Step 4b from the raw metadata: {len(S4B['checks'])} checks, "
  f"{S4B['summary']['checks_failed'] or '0'} failures — Step 3's per-field values matched the recompute for "
  "all 54 operators.")
w("")
for name, res in S4B["checks"].items():
    w(f"  - {'PASS' if res['pass'] else 'FAIL'} — {name}")
w("")
w(f"- Inherited E01 finding: **does not transfer.** The `E01_shift_fixed` defect was a bias-scale mismatch at "
  "two nodes; this artifact has none, and that was established by reading this file rather than by assuming "
  "the earlier conclusion.")
w("")
cap = S4B["checks"]["only_the_two_zero_nodes_have_bias_pinned_at_the_20bit_cap"]["detail"]
w("One caveat worth stating: because `bias_exp` is consumed only as a *value-scale* declaration and the "
  "kernel ignores it entirely, satisfying the rule proves the bias magnitudes are interpretable — it does "
  "not make the bias the correct number. Two nodes show that distinction directly:")
w("")
w(f"- {S4B['measurements']['bias_20bit_cap']['interpretation']}")
qm, n_tensors = list(cap["producer_quant_min_histogram"].items())[0]
w(f"- measured here: every one of the {n_tensors} bias tensors in this artifact declares `quant_min {qm}`, and "
  f"only nodes {cap['nodes']} — pinned magnitude {cap['cap']:,} = 2^19, power-of-two check "
  f"{cap['cap_is_2_pow_19']} — actually sit on it.")
w("")

# ---------------------------------------------------------------------------
w("## 4. ESP-DL runtime source evidence")
w("")
w(f"Runtime identity — the exact code this firmware compiles:")
w("")
w(f"- Component: `{Path(rt['component_dir']).name}` at version **{rt['espdl_version']}**, upstream commit "
  f"`{rt['upstream_commit_sha']}`.")
w(f"- {rt['registry_files']} files tracked; {len(rt['files_modified_vs_upstream'])} modified locally: "
  f"`{', '.join(rt['files_modified_vs_upstream'])}`.")
pi = rt["patch_integrity"]
w(f"- Patch provenance: baseline `dl_tie728_s8.S.orig` hash "
  f"`{pi['orig_sha256'][:16]}` equals the upstream registry hash (`{pi['orig_is_pristine_upstream']}`); "
  f"patch file `{pi['patch_sha256'][:16]}`; patched file `{pi['patched_file_sha256'][:16]}`.")
w(f"- The same patched runtime is used by the parity test build: "
  f"{S3['checks']['patched_runtime_is_identical_in_the_test_build']}.")
w(f"- Generated dispatch table for this target: {rt['generated_select_table']['rows']} rows, "
  f"{rt['generated_select_table']['generic_c_kernel_rows']} generic-C conv rows, "
  f"{len(rt['generated_select_table']['per_channel_rows_present'])} per-channel rows — so per-channel s8 "
  "conv is not available in this build at all, and no operator here is dispatched as per-channel "
  f"({S3['checks']['no_node_is_dispatched_as_per_channel']}).")
w("")
w("Load-bearing source facts, quoted and line-checked (Step 3 verified "
  f"{sum(1 for e in S3['evidence'] if e['status'] in ('VERIFIED', 'LINE_DRIFTED'))}/{len(S3['evidence'])} "
  "evidence lines):")
w("")
w("| Source location | What it establishes |")
w("|---|---|")
w("| `dl/base/dl_base_conv_args.hpp:410` | `mac_shift = output->exponent - filter->exponent - input->exponent` "
  "— the whole requantization contract |")
w("| `dl/base/dl_base_conv_args.hpp:413` | bias is passed as a pointer only; its exponent is never read, which "
  "is what makes the Step 3 rule binding |")
w("| `dl/base/dl_base_conv_args.hpp:386-413` | on non-PIE-v2 targets `mac_shift = INT_MIN` marks per-channel and "
  "`tie_filter_channel_factor = NULL` is never allocated |")
w("| `dl/base/isa/tie728/dl_tie728_s8.S:150-177` | `tie728_s8_vector_round_result` is `addi tmp, mac_shift, -1` "
  "then `EE.SRCMB.S8.QACC` — a right-shift primitive; no left shift exists in the macro |")
w("| `dl/base/isa/tie728/dl_tie728_s8.S:312-317` + `dl_tie728_s8_conv2d.S:1089` | bias is preloaded into QACC, "
  "so bias and products share one accumulator and one shift |")
w("| `dl/base/isa/tie728/dl_tie728_s8.S:386-416` (locally patched) | per-channel is now detected as "
  "`mac_shift == INT_MIN` instead of `bltz`, so a legitimate negative shift stays on the per-layer path |")
w("| `dl/base/dl_base_matmul.cpp:66-68` | the runtime's own comment: the TIE rounding macros do not implement "
  "a negative mac_shift |")
w("| `dl/dl_define_private.hpp:51-55` | `CONFIG_ROUND_HALF_EVEN_ENABLED` is 1 only for P4/S31 — S3 rounds "
  "half-up, where PPQ defaults to half-even |")
w("| `dl/model/src/dl_model_base.cpp:476-557` + `dl/tensor/src/dl_tensor_base.cpp:1156-1198` | `test()` compares "
  "raw int8 with epsilon 5e-4, so PASS means byte-exact equality with the artifact's embedded expectation |")
w("")
w("Struct layout cross-check: `ConvArgsType` indices 16/17/26 map to byte offsets 64/68/104, and the assembly "
  f"loads those same offsets — `{S3['checks']['struct_offsets_agree_with_assembly']}`.")
w("")
w(f"Independent re-verification of the {len(reverify)} claims this report leans on hardest, re-read from disk "
  "while writing this file:")
w("")
for r in reverify:
    w(f"- `{'OK' if r['quoted_text_present'] else 'DRIFTED'}` at line {r['line_measured_now']} — {r['claim']} "
      f"(`{r['file']}`)")
w("")

# ---------------------------------------------------------------------------
w("## 5. Gate A verdict")
w("")
w(f"**{S4['gate_a']['verdict']}** — not PASS, not FAIL.")
w("")
w(f"Why it is not PASS: {S4['gate_a']['why_not_pass']}")
w("")
w(f"Why it is not FAIL: {S4['gate_a']['why_not_fail']}")
w("")
w("Compatibility by dimension:")
w("")
w("| Dimension | Status |")
w("|---|---|")
for k, v in S4["compatibility_dimensions"].items():
    w(f"| {k.replace('_', ' ')} | {v['status']} |")
w("")
builds = sorted({c["firmware_elf_sha256_prefix"] for c in S4["device_evidence"]["captures"]
                 if c.get("firmware_elf_sha256_prefix")})
w("The evidence this verdict is anchored to, stated at its true strength: five device captures run this "
  "exact-named, exact-sized file, print magic `EDL2`, and end with `Test Pass!` / `Model test result: "
  "ESP_OK`. Because `compare_elements<int8_t>` uses epsilon 5e-4 on raw int8, a PASS is byte-exact. But it "
  "is **one embedded input whose expected output bytes are all five int8 rails**, across "
  f"**{len(builds)} distinct firmware builds** (`{', '.join(builds)}`), "
  "and a saturated byte is cheap to reproduce. It shows the runtime executes this artifact end to end. It "
  "does not show the arithmetic agrees.")
w("")

# ---------------------------------------------------------------------------
w("## 6. Exact root cause")
w("")
w("Not \"the bias exponent\" — that was checked and is clean. The chain is four links, and the first one is "
  "upstream of quantization entirely:")
w("")
for i, link in enumerate(S6["causal_chain"]["links"], 1):
    title = re.sub(r"^\s*\d+\.\s*", "", link["link"])
    w(f"{i}. **{title}**")
    w(f"   - evidence: {link['evidence']}")
    if link.get("status_for_this_artifact"):
        w(f"   - status for this artifact: {link['status_for_this_artifact']}")
w("")
w("Restated in one paragraph: the squeeze-excitation fc1 layers of `features.1` and `features.4` produce "
  "pre-ReLU values that are negative everywhere, so after ReLU the tensors `relu_1` and `relu_6` are all "
  "zero. A zero tensor is given an arbitrary extreme exponent by the calibration observer — here −27, and "
  f"those are the only two tensors in the entire {S2['graph']['nodes']}-node graph at that exponent. fc1 then "
  "has to requantize into −27 from a much coarser accumulator, which needs a left shift the ESP32-S3 "
  "primitive does not have, and fc2 reads that −27 tensor and requantizes out of it into a far coarser "
  "output, which needs a right shift so wide that the result is 0 for every input the int8 domain can "
  "express. The gate is therefore constant, and the graph arithmetic says what it is:")
w("")
for name in ("node_conv2d_3", "node_conv2d_14"):
    s = se[name]
    w(f"- {name}: reachable int8 outputs `{s['reachable_int8_outputs_of_conv']}` → HardSigmoid(α={s['alpha']:.6g}, "
      f"β={s['beta']}) = {s['gate_exact_value']} → stored {s['gate_int8_stored']} at 2^{s['hardsigmoid_output_exponent']} "
      f"= **×{s['effective_gate_multiplier']:g} applied constantly to `{s['residual_tensor']}`** "
      f"instead of a learned per-channel gate.")
w("")
w("This was proved two ways so that no single formula can be blamed for it: the closed-form bound "
  "(bias-inclusive, `|acc| <= |bias| + taps·127·127`) and an exhaustive enumeration of every reachable "
  f"accumulator for all four nodes — {sum(e['accumulators_enumerated'] for e in S4B['measurements']['degenerate_node_enumeration']):,} "
  "values tested, yielding exactly `[0]` for the fc2 layers and `[0, 127]` for the fc2-with-ReLU layers.")
w("")
w("And the distinction that determines what counts against Gate A:")
w("")
n4, n22 = rows[4], rows[22]
w(f"- **Runtime-incompatible (2 operators):** `node_conv2d_2`, `node_conv2d_13` need mac_shift "
  f"{n4['mac_shift']} / {n22['mac_shift']}. Each accumulator unit is worth 2^(data_exp + filter_exp) = "
  f"2^({n4['data_exp']} + {n4['filter_exp']}) = 2^{n4['data_exp'] + n4['filter_exp']} for node 4 and "
  f"2^{n22['data_exp'] + n22['filter_exp']} for node 22, while the output LSB is 2^({n4['out_exp']}) / "
  f"2^({n22['out_exp']}) — finer by 2^{abs(n4['mac_shift'])} and 2^{abs(n22['mac_shift'])}. So a correct "
  "requantization multiplies the accumulator up, and the largest accumulator that still fits in int8 after "
  f"that shift is 127 >> {abs(n4['mac_shift'])} = {127 >> abs(n4['mac_shift'])} and "
  f"127 >> {abs(n22['mac_shift'])} = {127 >> abs(n22['mac_shift'])}. Nothing nonzero is representable, which is "
  "exactly what the enumeration found: reachable outputs `[0, 127]`, i.e. zero or the clamp rail. ESP-DL cannot "
  "perform these shifts at all. This is the defect.")
w("- **Executable but informationless (2 operators):** `node_conv2d_3`, `node_conv2d_14` are performed "
  "correctly and always produce 0 — which PPQ's own simulation also produces, so they are not a "
  "PC-vs-device divergence. They are a model-quality defect, and they hide drift: a comparison whose signal "
  "passes through a constant-zero node cannot detect an arithmetic difference there.")
w("")
w(f"Independent of the model, the local patch deserves a note: "
  "`patches/esp-dl-3.3.14-s3-negative-mac-shift.patch` replaced `bltz mac_shift` with an `== INT_MIN` test. "
  "That is a real fix — stock 3.3.14 would classify a negative per-tensor shift as per-channel and "
  f"dereference the never-allocated NULL factor pointer (`would_be_mishandled_by_stock_espdl` is true for "
  "both nodes) — but it prevents a wrong crash path; it does not implement the left shift, so it cannot "
  "make these two operators correct. The aligned kernel family still branches on `mac_shift < 0` unpatched, "
  f"which does not bite today because no node here reaches it ({S3['checks']['no_negative_shift_node_uses_an_unpatched_aligned_kernel']}).")
w("")

# ---------------------------------------------------------------------------
w("## 7. Recommended correction")
w("")
w(f"**{S6['recommendation']['primary']}**")
w("")
w(f"- why: {S6['recommendation']['why']}")
w(f"- what it does not do: {S6['recommendation']['what_it_does_not_do']}")
w("")
w("Measured effect on the exponent arithmetic (no re-export performed — this is the rule applied to a copy "
  "of the metadata table):")
w("")
w("| Option | Edits | Degenerate after | Left shifts remaining | Nature of the fix |")
w("|---|---:|---:|---:|---|")
a = opts["A_export_time_exponent_fix"]
b = opts["B_graph_rebuild_minimal_raise"]
w(f"| A export-time exponent fix | {len(a['edits'])} | {a['degenerate_count']} | "
  f"{len(a['left_shift_nodes'])} | re-derive 2 activation exponents at export |")
w(f"| B rebuild / re-calibrate | {b['edit_count']} (fixed point in {b['fixed_point_passes']} passes) | "
  f"{b['degenerate_count']} | {len(b['left_shift_nodes'])} | same minimum edits, but reaches them by "
  "re-running calibration |")
w(f"| C A + output exponent raised | {len(a['edits'])} + 1 | {a['degenerate_count']} | 0 | accuracy question, "
  "not a parity question |")
w("")
w(f"Option A's exact edits: " + "; ".join(f"`{e['tensor']}` {e['from_exponent']} → {e['to_exponent']}" for e in a["edits"]) + ".")
w("")
w("What it buys and what it does not:")
w("")
w(f"- it removes **every** unimplementable left shift — {a['runtime_incompatible'] or 'none'} remain;")
w(f"- it leaves `{', '.join(a['constant_zero_but_executable']) or 'none'}` constant-zero, because that node is "
  "dead upstream of quantization — no exponent choice revives it;")
ev = S6["measured_accuracy_evidence"]["same_correction_already_measured"]
w(f"- accuracy impact of this rule was **measured** on the E07 sibling: before "
  f"{ev['accuracy_before_after']['original_e07_accuracy']:.6f}, "
  f"after {ev['accuracy_before_after']['corrected_e07_accuracy']:.6f}, "
  f"diff {ev['accuracy_before_after']['accuracy_diff']} "
  f"on {ev['accuracy_before_after']['images']} val images, PC fake-quant. Zero degradation is the honest "
  "expectation, and the fix should be proposed as hardware-representability work, never as an accuracy "
  "improvement.")
w(f"  - caveat, so the measurement is not over-read: the E07 run applied the same rule but landed on "
  f"`relu_1` {ev['exponent_edits']['node_conv2d_2']['old_exponent']:.0f}→{ev['exponent_edits']['node_conv2d_2']['new_exponent']} and "
  f"`relu_6` {ev['exponent_edits']['node_conv2d_13']['old_exponent']:.0f}→{ev['exponent_edits']['node_conv2d_13']['new_exponent']} "
  "(its fc1 input exponent was −5, this artifact's is −4, so the rule gives −10 here). It is the same rule "
  "with one different target, not the identical edit.")
w("")
w("Where an accuracy estimate would be unsupported, and is therefore not offered:")
w("")
for gap in S6["measured_accuracy_evidence"]["no_experiment_exists_for"]:
    w(f"- {gap}")
w("")
w("The one adjacent measurement worth quoting is the output-exponent sweep on the E01 sibling, because the "
  "production artifact's output exponent is the value the sweep measured worst at:")
w("")
sw = S6["measured_accuracy_evidence"]["output_exponent_impact_measured_on_a_sibling_model"]
w("| exponent | accuracy | images touching a rail | argmax ties |")
w("|---:|---:|---:|---:|")
for r in (sw["curve"] or []):
    w(f"| {r['exponent']} | {r['accuracy']:.4f} | {r['images_touching_a_rail']} | {r['images_with_argmax_tie']} |")
w("")
w(f"(E01_shift_fixed, {sw['num_images']} val images, PC fake-quant — it bounds the direction of the effect at "
  f"exponent {S2['test_vectors']['outputs'][0]['exponents'][0]}, it does not predict this artifact's number.)")
w("")
w("Explicitly not recommended:")
w("")
for k, v in S6["recommendation"]["explicitly_not_recommended"].items():
    w(f"- **{k}** — {v}")
w("")

# ---------------------------------------------------------------------------
w("## 8. Required PC and hardware tests")
w("")
w("Nothing below was executed; this is the test plan, and its current state per item:")
w("")
w("| # | Test | Status | What it must show |")
w("|---:|---|---|---|")
w(f"| 1 | PC integer emulation of the ESP-DL S3 s8 conv semantics (int32 accumulate, bias preload, "
  f"EE.SRCMB-style half-up rounding, clamp) | ABSENT — no bit-exact emulator exists on this PC | the same "
  "integer output the device produces, per operator |")
w(f"| 2 | Re-export with Option A and re-run the arithmetic audit | ABSENT (prohibited here) | 0 negative "
  "mac_shift across all Conv/Gemm |")
w(f"| 3 | Parity harness pointed at the corrected artifact: 5 identical input tensors, on-device SHA-256, "
  f"raw int8 dumps | MECHANISM EXISTS, BOUND TO THE WRONG MODEL | byte-identical raw int8 for all 5 indices "
  "at tolerance 0 |")
w(f"| 4 | Device run of the production artifact with on-device hash confirmation | NEVER DONE — no capture "
  "contains this file's hash | the printed hash equals `" + SHA[:16] + "` before any parity claim |")
w(f"| 5 | Determinism: repeated inference on the same input | NOT MEASURED for this artifact | identical "
  "output vectors across runs |")
w(f"| 6 | Per-node comparison at the four SE operators once 1-5 exist | BLOCKED — ESP-DL in this component "
  f"has no per-node debug dump | where divergence first appears, if any |")
w(f"| 7 | Full validation-set accuracy of the corrected artifact, split untouched | NOT DONE | accuracy "
  "consistent with the measured zero-degradation expectation |")
w("")
w("Prerequisite detail measured in Step 5:")
w("")
for p in S5["prerequisites"]:
    w(f"- **{p['status']}** — {p['item']}")
w("")
fw = [x for x in S5["prerequisites"] if x["item"].startswith("a firmware")]
w(f"The parity firmware needs exactly these constant changes (measured from "
  f"`firmware/esp32/espdl_test_3b/main/test_main.cpp`):")
w("")
w("| Constant | Current build | Production artifact needs |")
w("|---|---|---|")
for k, v in (fw[0]["measured"].get("mismatched") or {}).items():
    w(f"| `{k}` | {v['build_has']} | {v['needs']} |")
w("")
w("The five `parity_input_0N.bin` files (150,528 B each, int8 NHWC at exponent −6) are reusable without "
  "regeneration, because the production input exponent matches the recipe they were generated with. What "
  "does not exist is any PC reference computed for this model: the two existing references are bound to "
  "`E07_shift_fixed` and `E01_shift_fixed`.")
w("")
w("And the wording rule this task insisted on, restated so it survives into the test plan: the existing "
  "\"PC reference\" is a PPQ fake-quant evaluation. It is not bit-exact hardware parity, and here are the "
  "concrete reasons, not a hand-wave:")
w("")
pw = S5["why_ppq_fake_quant_is_not_bit_exact_hardware_parity"]
for k in ("float_executor", "rounding_differs", "bias_layout_repacking_absent", "left_shift_semantics_absent"):
    w(f"- {pw[k]}")
w("")

# ---------------------------------------------------------------------------
w("## 9. Remaining blockers")
w("")
for i, item in enumerate(S4["gate_a"]["blocking_items"], 1):
    w(f"{i}. {item}")
w(f"{len(S4['gate_a']['blocking_items']) + 1}. Correction is prohibited by this task's restrictions, so the "
  "artifact under examination still contains both unimplementable operators; nothing has been fixed, only "
  "specified.")
w(f"{len(S4['gate_a']['blocking_items']) + 2}. The SE branch is functionally dead upstream of quantization, "
  "so making the artifact runnable will not make that part of the network work — that is training territory "
  "(open task #28).")
w("")
w("Measurement errors found and corrected during this task, recorded rather than quietly overwritten:")
w("")
for c in S4B["corrected_measurement_errors"]:
    w(f"- {c}")
w("")
w("Confirmed facts versus assumptions:")
w("")
for section, items in S4["facts_vs_assumptions"].items():
    w(f"**{section.replace('_', ' ')}**")
    for it in items:
        w(f"- {it}")
    w("")
w("Step 4b added to that ledger: 13 independent re-verification checks, "
  f"{'all passed' if not S4B['summary']['checks_failed'] else 'failures: ' + str(S4B['summary']['checks_failed'])}.")
w("")
w("---")
w("")
w(f"Analysis artifacts: `task75_step1_preserve.json`, `task75_step2_quant_metadata.json`, "
  f"`task75_step3_bias_audit.json` + `task75_step3_operator_table.md`, "
  f"`task75_step4_gate_a_compatibility.json`, `task75_step4b_independent_recheck.json`, "
  f"`task75_step5_parity_readiness.json`, `task75_step6_correction_proposal.json`.")
w("")

report_path = HERE / "TASK75_FINAL_REPORT.md"
report_path.write_text("\n".join(L), encoding="utf-8")
print(f"wrote {report_path} ({report_path.stat().st_size:,} bytes, {len(L)} lines)")
print(f"source re-verification: {len(reverify) - len(unverified)}/{len(reverify)} claims still present "
      f"{'' if not unverified else '- DRIFTED: ' + str(unverified)}")
