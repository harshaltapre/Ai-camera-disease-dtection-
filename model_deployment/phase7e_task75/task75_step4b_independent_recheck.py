"""Task #75 Step 4b: independent re-verification of the Step 3 / Step 4 conclusions.

Why this exists: Step 4's dynamic-range audit bounded the accumulator with taps * 127 * 127 only.
That is wrong in principle - ESP-DL preloads the int32 bias into the same accumulator, so the true
bound is |bias|_max + taps * 127 * 127. Had the bias been large enough, the "provably zero"
classification would have collapsed. This script re-derives every number from the raw metadata
instead of trusting the earlier chain, and replaces the closed-form bound for the degenerate nodes
with an exhaustive enumeration of the int8 outputs the kernel can physically reach.

It also records the measurement errors found and corrected in Step 4's device-evidence block, so the
correction is part of the evidence rather than something silently overwritten.

Reads only. No model change, no re-export, no firmware change, no build, no flash.
"""

import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent

STEP1 = json.loads((HERE / "task75_step1_preserve.json").read_text(encoding="utf-8"))
STEP2 = json.loads((HERE / "task75_step2_quant_metadata.json").read_text(encoding="utf-8"))
STEP3 = json.loads((HERE / "task75_step3_bias_audit.json").read_text(encoding="utf-8"))
STEP4 = json.loads((HERE / "task75_step4_gate_a_compatibility.json").read_text(encoding="utf-8"))
PRODUCER = json.loads(
    (ROOT / "model_deployment/baseline_w8a8_optimized/cotton_disease_espdl_w8a8_optimized.json").read_text(
        encoding="utf-8"
    )
)

PRODUCTION_SHA = "a9e8ea141e300f4aa79cdebe36f9d275b6ba030740cb5d2790d1e24d777c9840"
INT8_MIN, INT8_MAX = -128, 127
BIAS_CAP = 524288  # 2**19: quant_min of a 20-bit signed bias tensor in the producer config

results = {"checks": {}, "measurements": {}, "corrected_measurement_errors": [], "disagreements": []}


def check(name, ok, detail):
    results["checks"][name] = {"pass": bool(ok), "detail": detail}
    if not ok:
        results["disagreements"].append({"check": name, "detail": detail})


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


# ---------------------------------------------------------------------------
# A. Artifact integrity, re-measured from bytes rather than from any earlier JSON.
# ---------------------------------------------------------------------------
prod_entries = []
for group in STEP1["groups"].values():
    for e in group["files"]:
        if e["file"] == "cotton_disease_espdl_w8a8_optimized.espdl":
            prod_entries.append(e)
canonical = next(
    e for g in STEP1["groups"].values() if g["source_dir"].endswith("espdl_w8a8_optimized_output") for e in g["files"]
    if e["file"] == "cotton_disease_espdl_w8a8_optimized.espdl"
)
prod = Path(canonical["source_path"])
prod_sha = sha256(prod)
check(
    "production_artifact_still_hash_a9e8ea14",
    prod_sha == PRODUCTION_SHA,
    {"path": str(prod), "recomputed": prod_sha, "expected": PRODUCTION_SHA, "size_bytes": prod.stat().st_size},
)
all_hashes = {}
for e in prod_entries:
    for key in ("source_path", "copy_path"):
        p = e.get(key)
        if p and Path(p).exists():
            all_hashes[p] = sha256(Path(p))
check(
    "every_copy_and_source_of_the_model_hashes_a9e8ea14",
    len(all_hashes) >= 2 and all(h == PRODUCTION_SHA for h in all_hashes.values()),
    {Path(k).parent.name + "/" + Path(k).name: v[:16] for k, v in all_hashes.items()},
)

# ---------------------------------------------------------------------------
# B. Re-derive the 54-row operator table from the raw Step 2 metadata and compare it field by
#    field with what Step 3 recorded. Any drift here invalidates Step 3.
# ---------------------------------------------------------------------------
s3rows = {r["node"]: r for r in STEP3["operators"]}
recomputed = {}
bias_violations = []
for m in STEP2["matmul_rows"]:
    expected_bias = m["data_exp"] + m["filter_exp"]
    entry = {
        "data_exp": m["data_exp"],
        "filter_exp": m["filter_exp"],
        "bias_exp": m["bias_exp"],
        "out_exp": m["out_exp"],
        "expected_bias_exp": expected_bias,
        "bias_result": "PASS" if m["bias_exp"] == expected_bias else "FAIL",
        "mac_shift": m["out_exp"] - m["filter_exp"] - m["data_exp"],
    }
    recomputed[m["node"]] = entry
    if entry["bias_result"] == "FAIL":
        bias_violations.append(m["node"])
    s3 = s3rows.get(m["node"])
    if s3 is None:
        results["disagreements"].append({"check": f"step3_missing_node_{m['node']}", "detail": {}})
        continue
    for field, value in entry.items():
        if s3.get(field) != value:
            results["disagreements"].append(
                {"check": f"node_{m['node']}_{field}", "step3": s3.get(field), "recomputed": value}
            )

field_mismatches = [d for d in results["disagreements"] if d["check"].startswith("node_")]
check(
    "bias_rule_and_mac_shift_recomputed_match_step3",
    not field_mismatches,
    {"operators_recomputed": len(recomputed), "field_mismatches": field_mismatches},
)
check(
    "bias_violations_zero_on_recompute",
    not bias_violations and not STEP3["bias_rule_violations"],
    {"recomputed_violations": bias_violations, "step3_violations": STEP3["bias_rule_violations"]},
)

# ---------------------------------------------------------------------------
# C. Bias-inclusive dynamic-range audit + exhaustive enumeration.
#
# ESP-DL preloads the int32 bias into the accumulator, then requantizes once:
#     acc (units of 2^(data+filter))  ->  int8 = round_half_up(acc * 2^mac_shift), clamped
# The reachable accumulator for one output channel is bias_int + sum over taps of (a * w), so
#     |acc| <= |bias_int| + taps * 127 * 127
# taps comes from the filter tensor's own layout as Step 3 recorded it: [1, 1, C_in, C_out] with
# the kernel size in kernel_shape.
# ---------------------------------------------------------------------------
bias_abs = {b["node"]: b["stored_max_abs"] for b in STEP2["bias_numeric_check"]}

taps_by_node = {}
for node, r in s3rows.items():
    # Gemm/MatMul carry no kernel_shape; they are routed through the same conv kernel with an
    # implicit 1x1 filter (dl_module_gemm.hpp get_output_shape asserts filter_shape[0]==[1]==1).
    ks = r["kernel_shape"] or [1, 1]
    kh, kw = ks[0], ks[1]
    taps_by_node[node] = (r["input_channel"] // (r["group"] or 1)) * kh * kw
check(
    "taps_recomputed_match_step4_for_the_four_flagged_nodes",
    all(taps_by_node[n] == e["taps"] for n, e in
        [(x["node"], x) for x in STEP4["requantization_dynamic_range_audit"]["provably_zero_output"]
         + STEP4["requantization_dynamic_range_audit"]["collapses_to_rail"]]),
    {n: taps_by_node[n] for n in (4, 5, 22, 23)},
)


def espdl_requant(acc, shift):
    """Requantize one int32 accumulator the way the S3 path does, then clamp to int8.

    shift >= 0 : arithmetic right shift, half-up on magnitude (CONFIG_ROUND_HALF_EVEN_ENABLED is 0
                 for esp32s3 - dl_define_private.hpp:51-55).
    shift < 0  : a left shift. EE.SRCMB.S8.QACC does not implement it (dl_base_matmul.cpp:66-68);
                 this returns the IDEAL exact value and the caller labels it not-implementable,
                 so no device behaviour is being asserted here.
    """
    if shift >= 0:
        div = 1 << shift
        mag = abs(acc)
        q = mag // div
        if (mag % div) * 2 >= div:
            q += 1
    else:
        q = abs(acc) << (-shift)
    value = -q if acc < 0 else q
    return max(INT8_MIN, min(INT8_MAX, value))


def relu_of(value):
    return max(0, value)


closed_form = []
for node, r in sorted(recomputed.items()):
    shift = r["mac_shift"]
    taps = taps_by_node[node]
    b = bias_abs[node]
    weight_term = taps * INT8_MAX * INT8_MAX
    max_abs_acc = b + weight_term
    entry = {
        "node": node,
        "name": s3rows[node]["name"],
        "activation": s3rows[node]["activation"],
        "kernel": s3rows[node]["kernel"],
        "mac_shift": shift,
        "taps": taps,
        "bias_stored_max_abs": b,
        "weight_term_max_abs": weight_term,
        "max_abs_accumulator_bias_inclusive": max_abs_acc,
        "bias_share_of_bound": b / max_abs_acc if max_abs_acc else 0.0,
        "max_abs_output_reachable": max_abs_acc / (1 << shift) if shift >= 0 else max_abs_acc << -shift,
    }
    if shift >= 0 and entry["max_abs_output_reachable"] < 0.5:
        entry["classification"] = "provably_zero_bias_inclusive"
    elif shift < 0 and (1 << -shift) > INT8_MAX:
        entry["classification"] = "left_shift_needed_and_rails_on_any_nonzero"
    else:
        entry["classification"] = "normal"
    closed_form.append(entry)

degenerate = [e for e in closed_form if e["classification"] != "normal"]
enumeration = []
for e in degenerate:
    node = e["node"]
    shift = e["mac_shift"]
    lo, hi = -e["max_abs_accumulator_bias_inclusive"], e["max_abs_accumulator_bias_inclusive"]
    outs = set()
    for acc in range(lo, hi + 1):
        v = espdl_requant(acc, shift)
        outs.add(relu_of(v) if e["activation"] == "Relu" else v)
    enumeration.append({
        "node": node,
        "name": e["name"],
        "activation": e["activation"],
        "mac_shift": shift,
        "accumulators_enumerated": hi - lo + 1,
        "exhaustive": True,
        "reachable_int8_outputs": sorted(outs),
        "n_distinct": len(outs),
        "is_constant_zero": outs == {0},
        "is_binary_rail": set(outs) <= {0, INT8_MAX, INT8_MIN},
    })

zero_nodes = sorted(x["name"] for x in enumeration if x["is_constant_zero"])
rail_nodes = sorted(x["name"] for x in enumeration if x["is_binary_rail"] and not x["is_constant_zero"])
step4_zero = {o["name"] for o in STEP4["requantization_dynamic_range_audit"]["provably_zero_output"]}
step4_rail = {o["name"] for o in STEP4["requantization_dynamic_range_audit"]["collapses_to_rail"]}
check(
    "provably_zero_survives_the_bias_inclusive_bound",
    set(zero_nodes) == step4_zero,
    {"recomputed_zero": zero_nodes, "step4_zero": sorted(step4_zero),
     "enumeration": [x for x in enumeration if x["is_constant_zero"]]},
)
check(
    "rail_nodes_reach_only_0_and_plus127_after_relu",
    set(rail_nodes) == step4_rail,
    {"recomputed_rail": rail_nodes, "step4_rail": sorted(step4_rail),
     "enumeration": [x for x in enumeration if x["is_binary_rail"] and not x["is_constant_zero"]]},
)
check(
    "no_extra_degenerate_node_appeared_once_bias_was_included",
    {e["name"] for e in degenerate} == step4_zero | step4_rail,
    {"degenerate_after_recheck": sorted(e["name"] for e in degenerate)},
)
check(
    "bias_never_dominates_the_accumulator_bound_except_at_the_two_cap_nodes",
    all(e["bias_share_of_bound"] <= 0.99 for e in closed_form),
    {"max_bias_share": max(e["bias_share_of_bound"] for e in closed_form),
     "nodes_above_half": [e["name"] for e in closed_form if e["bias_share_of_bound"] > 0.5]},
)
results["measurements"]["closed_form_bias_inclusive_audit"] = closed_form
results["measurements"]["degenerate_node_enumeration"] = enumeration

# ---------------------------------------------------------------------------
# D. Bias precision: the producer declares every bias 20-bit signed. Two nodes are pinned at the
#    rail of that range, i.e. their int bias is the clamp value, not the exporter's intent.
# ---------------------------------------------------------------------------
bias_cfgs = {}
for node_cfg in PRODUCER["configs"].values():
    for tensor, tv in node_cfg.items():
        if isinstance(tv, dict) and tensor.endswith(".bias") or (
            isinstance(tv, dict) and tensor.endswith("weight_bias")
        ):
            bias_cfgs[tv.get("quant_min")] = bias_cfgs.get(tv.get("quant_min"), 0) + 1
capped = sorted(n for n, b in bias_abs.items() if b == BIAS_CAP)
check(
    "only_the_two_zero_nodes_have_bias_pinned_at_the_20bit_cap",
    capped == [5, 23],
    {"nodes": capped, "cap": BIAS_CAP, "cap_is_2_pow_19": BIAS_CAP == 2 ** 19,
     "producer_quant_min_histogram": bias_cfgs},
)
results["measurements"]["bias_20bit_cap"] = {
    "nodes_pinned_at_cap": capped,
    "interpretation": "PPQ quantizes every bias of this graph to a 20-bit signed range "
    "(quant_min -524288 / quant_max 524287). No other bias in the artifact comes near that limit; only "
    "node 5 and node 23 - the same two SE fc2 layers proven to output zero above - sit on the rail, so "
    "their stored int bias is the clamp value rather than the value the exporter computed. Two "
    "independent faults, identical two nodes.",
}

# ---------------------------------------------------------------------------
# E. What the two provably-zero SE gates do to the rest of the graph - pure graph arithmetic.
# ---------------------------------------------------------------------------
reg = STEP2["tensor_registry"]
if isinstance(reg, list):
    reg = {t["name"]: t for t in reg}


def exp_of(tensor):
    entry = reg[tensor]
    return entry["exponents"][0] if isinstance(entry, dict) else entry.exponents[0]


se_consequences = []
for gate_conv in ("node_conv2d_3", "node_conv2d_14"):
    producer = next(n for n in STEP2["nodes"] if n["name"] == gate_conv)
    conv_out = producer["outputs"][0]
    hs = next(n for n in STEP2["nodes"] if n["inputs"] == [conv_out])
    hs_out = hs["outputs"][0]
    alpha, beta = hs["attributes"]["alpha"], hs["attributes"]["beta"]
    mul = next(n for n in STEP2["nodes"] if n["op"] == "Mul" and hs_out in n["inputs"])
    other = next(i for i in mul["inputs"] if i != hs_out)
    gate_exact = min(1.0, max(0.0, alpha * 0.0 + beta))
    raw = gate_exact / 2 ** exp_of(hs_out)
    stored = min(INT8_MAX, max(INT8_MIN, round(raw)))
    se_consequences.append({
        "se_conv": gate_conv,
        "conv_output_tensor": conv_out,
        "conv_output_exponent": exp_of(conv_out),
        "reachable_int8_outputs_of_conv": next(
            e["reachable_int8_outputs"] for e in enumeration if e["name"] == gate_conv
        ),
        "hardsigmoid_node": hs["name"],
        "alpha": alpha,
        "beta": beta,
        "hardsigmoid_output_tensor": hs_out,
        "hardsigmoid_output_exponent": exp_of(hs_out),
        "gate_exact_value": gate_exact,
        "gate_int8_before_clamp": raw,
        "gate_int8_stored": stored,
        "effective_gate_multiplier": stored * 2 ** exp_of(hs_out),
        "mul_node": mul["name"],
        "residual_tensor": other,
        "residual_exponent": exp_of(other),
        "mul_output_exponent": exp_of(mul["outputs"][0]),
        "net_effect": f"learned per-channel gate replaced by a constant x{stored * 2 ** exp_of(hs_out):g} "
        f"on '{other}'",
    })
results["measurements"]["se_branch_consequence"] = se_consequences

# ---------------------------------------------------------------------------
# F. Re-verify, from the capture files themselves, the two Step 4 fields that were wrong.
# ---------------------------------------------------------------------------
stats = {"captures_checked": 0, "captures_with_any_64_hex_token": 0, "captures_with_production_hash": 0,
         "elf_prefixes": set()}
for cap in STEP4["device_evidence"]["captures"]:
    p = Path(cap["path"])
    if not p.exists():
        continue
    text = p.read_text(encoding="utf-8", errors="replace")
    stats["captures_checked"] += 1
    if re.findall(r"\b[0-9a-f]{64}\b", text):
        stats["captures_with_any_64_hex_token"] += 1
    if PRODUCTION_SHA in text.lower():
        stats["captures_with_production_hash"] += 1
    stats["elf_prefixes"].update(re.findall(r"ELF file SHA256:\s*([0-9a-f]+)", text)[:1])
stats["elf_prefixes"] = sorted(stats["elf_prefixes"])
check(
    "no_capture_contains_the_model_sha256",
    stats["captures_with_production_hash"] == 0,
    stats,
)
check(
    "step4_json_now_reports_model_sha256_printed_false",
    all(c.get("model_sha256_printed") is False for c in STEP4["device_evidence"]["captures"]),
    {"values": [c.get("model_sha256_printed") for c in STEP4["device_evidence"]["captures"]]},
)
check(
    "expected_test_output_is_five_of_five_int8_rails",
    all(v in (-128, 127) for v in STEP2["test_vectors"]["outputs"][0]["values"]),
    {"values": STEP2["test_vectors"]["outputs"][0]["values"]},
)
results["corrected_measurement_errors"] = [
    "model_sha256_printed was a bare SHA-256 grep that matched the bootloader ELF banner; re-measured as "
    "'contains the 64-hex artifact hash' = False for all 5 captures.",
    "device_output_bytes_seen reported the Phase 5 benchmark tensor, not model->test()'s embedded reference "
    "input; relabelled device_benchmark_output_bytes.",
    "why_not_fail over-read Test Pass: the artifact's own expected output is 5/5 int8 rails and a saturated "
    "byte is easy to reproduce, so the pass does not demonstrate arithmetic parity.",
    "the 5 Test Pass captures span only 2 firmware builds (ELF prefixes " + ", ".join(stats["elf_prefixes"]) + ").",
    "the Step 4 accumulator bound ignored the preloaded bias; corrected here and re-proved by enumeration.",
]

fails = [k for k, v in results["checks"].items() if not v["pass"]]
results["summary"] = {"checks_total": len(results["checks"]), "checks_failed": fails}
(HERE / "task75_step4b_independent_recheck.json").write_text(
    json.dumps(results, indent=2, default=str), encoding="utf-8"
)

print(f"artifact        : {prod_sha[:16]}... ({prod.stat().st_size} B) {'intact' if prod_sha == PRODUCTION_SHA else 'CHANGED'}")
print(f"operators       : {len(recomputed)} recomputed | Step 3 field mismatches = {len(field_mismatches)} | bias violations = {len(bias_violations)}")
print(f"zero nodes      : {zero_nodes}")
print(f"rail nodes      : {rail_nodes}")
print(f"bias cap nodes  : {capped}  (cap = {BIAS_CAP} = 2^19)")
print(f"model sha on dev: {stats['captures_with_production_hash']}/{stats['captures_checked']} captures | builds {stats['elf_prefixes']}")
for s in se_consequences:
    print(f"SE {s['se_conv']:<14}: conv outputs {s['reachable_int8_outputs_of_conv']} -> gate int8 "
          f"{s['gate_int8_stored']} @2^{s['hardsigmoid_output_exponent']} = x{s['effective_gate_multiplier']:g} "
          f"on '{s['residual_tensor']}'")
print(f"checks          : {len(results['checks']) - len(fails)}/{len(results['checks'])} pass"
      f"{'  ALL PASS' if not fails else '  FAILURES: ' + str(fails)}")
