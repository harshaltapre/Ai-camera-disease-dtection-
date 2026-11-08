"""Task #75 Step 6: correction proposal, with the exponent arithmetic of each option computed
rather than asserted.

Nothing here modifies, re-exports or regenerates the model. What it does is apply the correction RULES
to the production artifact's exponent table in memory and re-run the same degeneracy audit, so the
proposal can say which operators each option repairs as a matter of arithmetic, and which ones it
leaves broken. Accuracy impact is only quoted where an experiment in this repository measured it.

The rule is taken verbatim from fix_negative_shifts.py, which is the correction that was already
applied and measured for E07_shift_fixed: required_exp = ceil(log2(in0_scale * max_in1_scale)), i.e.
in exponent terms out_exp >= data_exp + filter_exp, applied to the fused activation's dominator.
"""

import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent

STEP2 = json.loads((HERE / "task75_step2_quant_metadata.json").read_text(encoding="utf-8"))
STEP3 = json.loads((HERE / "task75_step3_bias_audit.json").read_text(encoding="utf-8"))
STEP4B = json.loads((HERE / "task75_step4b_independent_recheck.json").read_text(encoding="utf-8"))

INT8_MAX = 127
DEGENERATE = {e["name"] for e in STEP4B["measurements"]["degenerate_node_enumeration"]}
taps_by_node = {e["node"]: e["taps"] for e in STEP4B["measurements"]["closed_form_bias_inclusive_audit"]}
bias_abs = {b["node"]: b["stored_max_abs"] for b in STEP2["bias_numeric_check"]}

rows = [dict(r) for r in STEP2["matmul_rows"]]
by_name = {r["name"]: r for r in rows}

# The tensor a Conv/Gemm writes, and every operator that reads it, so an exponent change can be
# propagated the way the exporter would propagate it.
produces = {r["node"]: r["out"] for r in rows}
consumes = {}
for r in rows:
    consumes.setdefault(r["data"], []).append(r["node"])


def audit(exponent_override, bias_override=None, label=""):
    """Recompute mac_shift and the bias-inclusive degeneracy classes after overriding tensor exponents."""
    out = []
    for r in rows:
        data_exp = exponent_override.get(r["data"], r["data_exp"])
        filt_exp = exponent_override.get(r["filter"], r["filter_exp"])
        out_exp = exponent_override.get(r["out"], r["out_exp"])
        bias_exp = data_exp + filt_exp if r["bias"] not in exponent_override else exponent_override[r["bias"]]
        mac_shift = out_exp - filt_exp - data_exp
        b = bias_abs[r["node"]]
        max_acc = b + taps_by_node[r["node"]] * INT8_MAX * INT8_MAX
        if mac_shift >= 0 and max_acc / (1 << mac_shift) < 0.5:
            # ESP-DL executes this fine - it simply always yields 0. A model-quality defect, not an
            # incompatibility, and PPQ's float path reproduces it.
            cls = "computable_but_constant_zero"
        elif mac_shift < 0 and (1 << -mac_shift) > INT8_MAX:
            # the S3 requantization primitive has no left shift, so this one the runtime cannot do at all
            cls = "runtime_incompatible_left_shift"
        else:
            cls = "normal"
        out.append({"node": r["node"], "name": r["name"], "data_exp": data_exp, "filter_exp": filt_exp,
                    "out_exp": out_exp, "bias_exp": bias_exp, "bias_expected": data_exp + filt_exp,
                    "mac_shift": mac_shift, "classification": cls,
                    "bias_rule_ok": bias_exp == data_exp + filt_exp})
    bad = [o for o in out if o["classification"] != "normal"]
    counts = {}
    for o in out:
        counts[o["classification"]] = counts.get(o["classification"], 0) + 1
    return {"label": label, "degenerate": sorted(o["name"] for o in bad), "degenerate_count": len(bad),
            "by_class": counts,
            "runtime_incompatible": sorted(o["name"] for o in out
                                           if o["classification"] == "runtime_incompatible_left_shift"),
            "constant_zero_but_executable": sorted(o["name"] for o in out
                                                   if o["classification"] == "computable_but_constant_zero"),
            "bias_rule_violations": [o["name"] for o in out if not o["bias_rule_ok"]],
            "left_shift_nodes": sorted(o["name"] for o in out if o["mac_shift"] < 0),
            "rows": out}


baseline = audit({}, label="as-exported production W8A8")

# ---------------------------------------------------------------------------
# Option A: export-time correction of the two SE activation exponents only.
# ---------------------------------------------------------------------------
option_a_overrides = {}
for offender in ("node_conv2d_2", "node_conv2d_13"):
    r = by_name[offender]
    required = r["data_exp"] + r["filter_exp"]  # ceil(log2(a*b)) in exponent terms
    option_a_overrides[r["out"]] = required
option_a = audit(option_a_overrides, label="A: export-time exponent fix on relu_1 + relu_6")
option_a["edits"] = [{"tensor": t, "from_exponent": next(r["out_exp"] for r in rows if r["out"] == t),
                      "to_exponent": v} for t, v in option_a_overrides.items()]
option_a["tensors_downstream_that_also_move"] = sorted({produces[n] for dep in
                                                        [c for t in option_a_overrides for c in consumes.get(t, [])]
                                                        for n in [dep]})
# every operator that consumes a changed tensor inherits a new data_exp; the audit already reflects it
option_a["operators_repaired"] = sorted(DEGENERATE - set(option_a["degenerate"]))
option_a["operators_still_degenerate"] = option_a["degenerate"]

# Does the fix also restore information in the two SE fc2 layers? Their output exponents are unchanged,
# so re-check what they can now represent given a non-zero input.
for r in rows:
    if r["name"] in ("node_conv2d_3", "node_conv2d_14"):
        new_data = option_a_overrides.get(r["data"], r["data_exp"])
        shift = r["out_exp"] - r["filter_exp"] - new_data
        max_acc = bias_abs[r["node"]] + taps_by_node[r["node"]] * INT8_MAX * INT8_MAX
        option_a.setdefault("post_fix_headroom", []).append({
            "name": r["name"], "new_data_exp": new_data, "new_mac_shift": shift,
            "max_abs_output_if_accumulator_at_bound": max_acc / (1 << shift),
            "can_be_nonzero": max_acc / (1 << shift) >= 0.5,
        })

# ---------------------------------------------------------------------------
# Option B: full re-calibration / graph rebuild (every too-fine exponent re-derived at once).
# ---------------------------------------------------------------------------
# Fixed point: raising one tensor's exponent changes the requirement of every operator that reads it,
# so the minimal-raise pass is iterated until no further exponent has to move.
orig_exp = {}
for r in rows:
    orig_exp.setdefault(r["filter"], r["filter_exp"])
    orig_exp.setdefault(r["out"], r["out_exp"])
exp = dict(orig_exp)
moved = True
passes = 0
while moved and passes < 20:
    moved = False
    passes += 1
    for r in rows:
        required = exp.get(r["data"], r["data_exp"]) + exp.get(r["filter"], r["filter_exp"])
        if exp.get(r["out"], r["out_exp"]) < required:
            exp[r["out"]] = required
            moved = True
option_b_overrides = {t: v for t, v in exp.items() if t in orig_exp and v != orig_exp[t]}
option_b = audit(option_b_overrides, label="B: rebuild - raise every too-fine output exponent to the minimum")
option_b["fixed_point_passes"] = passes
option_b["edit_count"] = len(option_b_overrides)
option_b["edits"] = sorted([{"tensor": t, "from_exponent": orig_exp[t], "to_exponent": v}
                            for t, v in option_b_overrides.items()], key=lambda e: e["tensor"])

# ---------------------------------------------------------------------------
# Option C: raise the classifier output exponent too (accuracy issue, NOT a parity issue).
# ---------------------------------------------------------------------------
final = rows[-1]
option_c_variants = []
for candidate in (-6, -5, -4, -3):
    ov = dict(option_a_overrides)
    ov[final["out"]] = candidate
    a = audit(ov, label=f"A + output exponent {candidate}")
    option_c_variants.append({"output_exponent": candidate, "max_abs_logit": 127 * 2 ** candidate,
                              "degenerate_count": a["degenerate_count"],
                              "bias_rule_violations": a["bias_rule_violations"]})

report = {
    "task": "Task #75 Step 6: correction proposal options",
    "constraint": "no correction applied, no re-export, no artifact regenerated - these are exponent "
                  "arithmetic on copies of the metadata table only",
    "violations_found": sorted(DEGENERATE),
    "distinction_that_matters_for_gate_a": {
        "runtime_incompatible": "mac_shift < 0 needs a left shift the S3 requantization primitive does not "
        "have. ESP-DL cannot execute it, so these are genuine Gate A blockers: node_conv2d_2, node_conv2d_13.",
        "executable_but_informationless": "a large positive mac_shift is something the kernel does correctly "
        "and cheaply - it just always yields 0. node_conv2d_3 and node_conv2d_14 fall here. That is a "
        "model-quality defect which PPQ's own simulation reproduces (measured: conv2d_3/conv2d_14 nonzero = 0 "
        "on 207 images for the E07 sibling), so it is NOT a PC-vs-device divergence and must not be counted "
        "as one.",
        "correction_to_earlier_wording": "Step 4 dimension 5 called all four 'NOT COMPATIBLE'. Only the two "
        "left-shift operators are incompatible with the runtime; the other two are compatible and constant.",
    },
    "options": {},
    "measured_accuracy_evidence": {},
    "recommendation": {},
}
report["method_limits"] = {
    "what_this_simulation_can_and_cannot_show": [
        "it re-derives mac_shift and the bias-inclusive reachable-int8 set from the artifact's own exponent "
        "table, so the operator-level conclusions are arithmetic, not guesses",
        "the bias exponent is MODELLED as the exporter's derived value (data + filter), which is what Step 3 "
        "measured to hold for all 54 operators; a re-export could in principle bake a different bias "
        "exponent and this simulation would not detect that",
        "it does not predict accuracy. Accuracy after a fix depends on how the calibration redistributes "
        "scales, which only a re-export plus a real evaluation can answer",
        "the stored int32 bias magnitudes are reused from the current artifact; after a genuine re-export "
        "they would be recomputed and could differ",
    ]
}
report["options"] = {
    "A_export_time_exponent_fix": option_a,
    "B_graph_rebuild_minimal_raise": option_b,
    "C_plus_output_exponent_sweep": option_c_variants,
}

# ---------------------------------------------------------------------------
# Accuracy impact - only what has actually been measured somewhere in this repository.
# ---------------------------------------------------------------------------
fix_report_e07 = ROOT / "model_deployment/phase7b_task3b/E07_shift_fixed/fix_report.json"
full_verif = ROOT / "model_deployment/phase7b_task3b/full_verification.json"
sweep = ROOT / "model_deployment/phase7b_task3b/sweep_e01_output_exponent.json"


def load(p):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


e07_fix, fv, sw = load(fix_report_e07), load(full_verif), load(sweep)
report["measured_accuracy_evidence"] = {
    "same_correction_already_measured": {
        "what": "E07_shift_fixed applied exactly this rule to the same two SE activations",
        "exponent_edits": e07_fix.get("fixes_applied") if isinstance(e07_fix, dict) else None,
        "required_exponents": e07_fix.get("required_exponents") if isinstance(e07_fix, dict) else None,
        "initial_violations": e07_fix.get("initial_violations") if isinstance(e07_fix, dict) else None,
        "fixed_violations": e07_fix.get("fixed_violations") if isinstance(e07_fix, dict) else None,
        "root_cause_as_recorded_by_the_fixer": e07_fix.get("root_cause") if isinstance(e07_fix, dict) else None,
        "accuracy_before_after": {
            "original_e07_accuracy": fv["original_e07"]["metrics"]["accuracy"] if fv else None,
            "corrected_e07_accuracy": fv["corrected_e07"]["metrics"]["accuracy"] if fv else None,
            "original_e07_macro_f1": fv["original_e07"]["metrics"]["macro_f1"] if fv else None,
            "corrected_e07_macro_f1": fv["corrected_e07"]["metrics"]["macro_f1"] if fv else None,
            "accuracy_diff": fv["comparison"]["accuracy_diff"] if fv else None,
            "macro_f1_diff": fv["comparison"]["macro_f1_diff"] if fv else None,
            "agreement_diff": fv["comparison"]["agreement_diff"] if fv else None,
            "zero_degradation_flag": fv["comparison"]["zero_degradation"] if fv else None,
            "images": fv["corrected_e07"]["metrics"]["num_images"] if fv else None,
            "split": "val",
            "original_sha256": fv["original_e07"]["sha256"] if fv else None,
            "corrected_sha256": fv["corrected_e07"]["sha256"] if fv else None,
        },
        "se_branch_measured_dead_in_pc_simulation_too": fv.get("se_block_verdict") if fv else None,
        "domain": "PC, esp_ppq TorchExecutor fake-quant. NOT device.",
        "reading": "For this architecture the SE exponent fix measured as exactly zero accuracy change, "
        "because the SE branch was already producing zeros in the PC simulation (relu_1 and relu_6 all-zero "
        "on 207/207 images, conv2d_3 and conv2d_14 never nonzero). The fix buys hardware representability, "
        "not accuracy - so proposing it should not be sold as an accuracy improvement.",
    },
    "output_exponent_impact_measured_on_a_sibling_model": {
        "what": "E01_shift_fixed output-exponent sweep, PC fake-quant, in-memory scale override",
        "model": sw.get("model") if sw else None,
        "num_images": sw.get("num_images") if sw else None,
        "curve": [
            {"exponent": r["exponent"], "accuracy": r["accuracy"], "macro_f1": r["macro_f1"],
             "images_touching_a_rail": r["images_touching_a_rail"], "images_with_argmax_tie": r["images_with_argmax_tie"]}
            for r in (sw.get("results") or [])
        ] if sw else None,
        "production_output_exponent": STEP2["test_vectors"]["outputs"][0]["exponents"][0],
        "reading_at_that_exponent": next(
            (r for r in (sw.get("results") or []) if r["exponent"] == -6), None) if sw else None,
        "caveat": "E01 is a different artifact with a different output scale range, so this bounds the "
        "direction of the effect at exponent -6 (universal rail contact and many argmax ties); it does not "
        "predict the production model's accuracy number.",
    },
    "no_experiment_exists_for": [
        "removing the SE branch or pinning its gate at 0.5 and measuring accuracy",
        "the production W8A8 artifact scored for accuracy on device",
        "an int8-domain accuracy figure for the production artifact on the untouched test split",
    ],
}

report["causal_chain"] = {
    "summary": "the illegal exponents are downstream of a dead ReLU, not an arbitrary exporter mistake",
    "links": [
        {"link": "1. SE fc1's pre-ReLU output is always negative, so ReLU zeroes the branch",
         "evidence": "measured on the E07 sibling: 'all_negative (20/20 validation images)', post_relu_output "
                     "'all_zeros' (E07_shift_fixed/fix_report.json root_cause)",
         "status_for_this_artifact": "same -27 signature present; not re-measured in float for this artifact"},
        {"link": "2. an all-zero tensor gets an extreme exponent from the calibration observer (-27 here)",
         "evidence": "E07 fix report: 'KL observer assigns exponent -27, violating shift constraint'",
         "status_for_this_artifact": "confirmed - relu_1 and relu_6 are the only two tensors in the whole "
                                     "artifact at exponent -27"},
        {"link": "3. that exponent makes fc1 need a left shift (mac_shift -10 / -17) and makes fc2's output "
                 "provably zero (mac_shift +32 / +27)",
         "evidence": "Step 4b closed form plus exhaustive enumeration over 6.7M accumulator values"},
        {"link": "4. the SE gate therefore evaluates to a constant, so the residual path is scaled by a "
                 "fixed number on PC and device alike",
         "evidence": "Step 4b: HardSigmoid(alpha=1/6, beta=0.5) of a zero gate = 0.5 -> x0.5 on 'relu', "
                     "x0.496094 on 'hardswish_2'"},
    ],
    "consequence_for_the_proposal": "fixing the exponents makes the artifact hardware-representable, which "
    "is what Gate A needs, but it cannot resurrect a branch whose ReLU is already dead. The measured "
    "before/after on E07 confirms exactly that: zero accuracy change. Restoring the SE function is a "
    "training problem (task #28 territory), not an export problem.",
}

report["recommendation"] = {
    "primary": "Option A - export-time exponent fix on the two SE activation tensors (relu_1, relu_6).",
    "why": f"{len(option_a['edits'])} exponent changes take the degenerate operator count from "
    f"{baseline['degenerate_count']} to {option_a['degenerate_count']} and remove every negative mac_shift, "
    "it is the same rule already applied and measured on E07_shift_fixed, and it does not touch weights, "
    "biases, calibration data or the frozen test split.",
    "what_it_does_not_do": "it does not improve accuracy (measured zero change) and it does not prove "
    "parity - it only removes the arithmetic that ESP-DL cannot execute, which is a prerequisite for "
    "Gate A, not Gate A itself.",
    "secondary": "Option C's output-exponent question is a separate accuracy problem, not a Gate A problem, "
    "and must not be bundled into a parity fix - retuning the output exponent to make a parity number look "
    "better is exactly what the project rules forbid. It is worth noting that the measured E01 sweep at "
    "exponent -6, the production artifact's own output exponent, showed every one of 207 images touching a "
    "rail and 41 argmax ties.",
    "delivery": "Options A and C are the same class of edit applied at different points; either way the "
    "artifact must be regenerated and then re-gated from scratch (integrity, then parity, then the five "
    "inputs, then camera). The production binary and hash stay as they are.",
    "explicitly_not_recommended": {
        "per_channel_quantization": "upstream will not support per-channel s8 on ESP32-S3 (issue #298), and "
        "this build's dispatch table contains zero per-channel rows",
        "rely_on_the_local_asm_patch": "patches/esp-dl-3.3.14-s3-negative-mac-shift.patch only stops the "
        "NULL-pointer per-channel misbranch; it does not implement a left shift, so it cannot make nodes 4 "
        "and 22 correct",
        "leave_it_and_claim_parity_from_test_pass": "model->test() passed 5/5 captures, but on an input whose "
        "expected output is 5/5 int8 rails - that is not evidence of arithmetic agreement",
    },
}

out = HERE / "task75_step6_correction_proposal.json"
out.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")

print("as-exported      : degenerate =", baseline["degenerate_count"], sorted(baseline["degenerate"]))
print(f"                   by class   = {baseline['by_class']}")
print(f"                   runtime-incompatible = {baseline['runtime_incompatible']}")
print(f"                   constant-but-executable = {baseline['constant_zero_but_executable']}")
print()
print("OPTION A (export-time exponent fix)")
for e in option_a["edits"]:
    print(f"   {e['tensor']:<10} exponent {e['from_exponent']} -> {e['to_exponent']}")
print(f"   degenerate after: {option_a['degenerate_count']} {option_a['degenerate']}")
print(f"   left-shift nodes after: {option_a['left_shift_nodes'] or 'none'}")
print(f"   repaired: {option_a['operators_repaired']}")
for h in option_a.get("post_fix_headroom", []):
    print(f"   {h['name']:<14} new shift {h['new_mac_shift']:>3}  max out {h['max_abs_output_if_accumulator_at_bound']:9.3f} "
          f"can_be_nonzero={h['can_be_nonzero']}")
print()
print("OPTION B (raise every too-fine output exponent)")
print(f"   edits needed: {option_b['edit_count']}")
for e in option_b["edits"]:
    print(f"     {e['tensor']:<24} {e['from_exponent']} -> {e['to_exponent']}")
print(f"   degenerate after: {option_b['degenerate_count']}")
print()
print("OPTION C (output exponent sweep, arithmetic only)")
for v in option_c_variants:
    print(f"   out_exp {v['output_exponent']:>3}: max |logit| {v['max_abs_logit']:.3f}  degenerate {v['degenerate_count']}")
print()
ev = report["measured_accuracy_evidence"]["same_correction_already_measured"]["accuracy_before_after"]
print("measured impact of this exact correction (E07, PC fake-quant, 207 val):")
print(f"   before {ev['original_e07_accuracy']} after {ev['corrected_e07_accuracy']} diff {ev['accuracy_diff']}")
