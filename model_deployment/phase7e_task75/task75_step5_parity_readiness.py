"""Task #75 Step 5: what a valid PC-vs-ESP32 parity comparison actually requires.

Every claim here is measured against a file on this PC. The point of the script is not to describe a
parity test in the abstract but to say, item by item, which prerequisites already exist, which are
missing, and which exist but are bound to a different artifact - because three of the five already
exist for the wrong model.

It also states, with the specific reasons, why the existing "parity_pc_reference.json" files are not a
bit-exact hardware reference and must not be reported as one.

Reads only. No model change, no re-export, no firmware change, no build, no flash, no SD writes.
"""

import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent

STEP2 = json.loads((HERE / "task75_step2_quant_metadata.json").read_text(encoding="utf-8"))
STEP3 = json.loads((HERE / "task75_step3_bias_audit.json").read_text(encoding="utf-8"))
STEP4 = json.loads((HERE / "task75_step4_gate_a_compatibility.json").read_text(encoding="utf-8"))
STEP4B = json.loads((HERE / "task75_step4b_independent_recheck.json").read_text(encoding="utf-8"))

PRODUCTION_SHA = "a9e8ea141e300f4aa79cdebe36f9d275b6ba030740cb5d2790d1e24d777c9840"
PRODUCTION_NAME = "cotton_disease_espdl_w8a8_optimized.espdl"
T3B = ROOT / "model_deployment/phase7b_task3b"
TEST_FW = ROOT / "firmware/esp32/espdl_test_3b/main/test_main.cpp"
PROD_FW = ROOT / "firmware/esp32/espdl_inference/main/espdl_inference_main.cpp"


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


report = {"task": "Task #75 Step 5: PC-side parity preparation requirements", "prerequisites": [],
          "existing_parity_references_are_not_hardware_parity": {}, "comparison_rule": {},
          "work_required_outside_this_tasks_restrictions": [], "checks": {}}


def prerequisite(name, status, measured, note):
    report["prerequisites"].append({"item": name, "status": status, "measured": measured, "note": note})


# ---------------------------------------------------------------------------
# 1. The model side: identity, dims, dtype, exponents, zero point.
# ---------------------------------------------------------------------------
io = STEP2["io"]
inp = next(t for t in io["input"]) if isinstance(io["input"], list) else io["input"]
outp = next(t for t in io["output"]) if isinstance(io["output"], list) else io["output"]
in_exp = STEP2["test_vectors"]["inputs"][0]["exponents"][0]
out_exp = STEP2["test_vectors"]["outputs"][0]["exponents"][0]

prerequisite(
    "model artifact identity (SHA-256 of the exact bytes the device loads)",
    "KNOWN ON PC / NEVER MEASURED ON DEVICE",
    {"pc_sha256": PRODUCTION_SHA, "size_bytes": STEP2["size_bytes"], "filename": PRODUCTION_NAME,
     "on_device_hash_seen_in_any_capture": any(
         c.get("model_sha256_printed") for c in STEP4["device_evidence"]["captures"])},
    "The test firmware already computes it (mbedtls_sha256 over the file) and compares against a "
    "hard-coded constant; that constant is E01's hash, so running it as-is would report a mismatch for "
    "this artifact rather than a parity failure.",
)
prerequisite(
    "graph input tensor contract",
    "PRESENT AND CONSISTENT",
    {"dims": STEP2["test_vectors"]["inputs"][0]["dims"], "dtype": STEP2["test_vectors"]["inputs"][0]["dtype"],
     "exponent": in_exp, "elements": STEP2["test_vectors"]["inputs"][0]["count"],
     "zero_point": "not representable in espdl.fbs - schema carries exponents only, so 0 is forced"},
    "Matches the 150528-byte int8 NHWC files the parity harness already uses, so the input side needs no "
    "new work.",
)
prerequisite(
    "graph output tensor contract",
    "PRESENT - AND IT IS THE BINDING CONSTRAINT",
    {"dims": STEP2["test_vectors"]["outputs"][0]["dims"], "dtype": STEP2["test_vectors"]["outputs"][0]["dtype"],
     "exponent": out_exp, "lsb": 2 ** out_exp, "max_abs_logit": 127 * 2 ** out_exp,
     "expected_test_output_bytes": STEP2["test_vectors"]["outputs"][0]["values"]},
    "At exponent -6 the five logits live in [-1.984, 1.984]. Two of the artifact's own five expected "
    "output bytes are +127 and three are -128, i.e. the exporter's own reference point is fully "
    "saturated, so a parity comparison at the output can pass on clamp rails while the interior "
    "arithmetic is wrong.",
)

# ---------------------------------------------------------------------------
# 2. The input side: are the existing parity inputs reusable for THIS model?
# ---------------------------------------------------------------------------
ref_paths = {"parity/E07_shift_fixed": T3B / "parity/parity_pc_reference.json",
             "parity_e01/E01_shift_fixed": T3B / "parity_e01/parity_pc_reference.json"}
refs = {}
for label, p in ref_paths.items():
    refs[label] = json.loads(p.read_text(encoding="utf-8")) if p.exists() else None

inputs_dir = T3B / "parity"
input_rows = []
for i in range(5):
    f = inputs_dir / f"parity_input_{i:02d}.bin"
    row = {"file": f.name, "exists": f.exists()}
    if f.exists():
        row["size_bytes"] = f.stat().st_size
        row["sha256"] = sha256(f)
        row["size_matches_this_model_input"] = f.stat().st_size == STEP2["test_vectors"]["inputs"][0]["count"]
    input_rows.append(row)

ref_in_exps = {k: (v["input_quantization"]["exponent"] if v else None) for k, v in refs.items()}
ref_model_hashes = {k: (v["model"]["espdl_sha256"] if v else None) for k, v in refs.items()}
inputs_reusable = all(r.get("size_matches_this_model_input") for r in input_rows) and all(
    e == in_exp for e in ref_in_exps.values()
)
prerequisite(
    "identical input tensors for both sides",
    "PRESENT AND REUSABLE" if inputs_reusable else "PRESENT BUT NOT REUSABLE",
    {"files": input_rows, "input_exponent_of_each_existing_reference": ref_in_exps,
     "production_input_exponent": in_exp,
     "quantization_recipe": "round-half-up floor(x*2^6+0.5) clamp [-128,127] NHWC"},
    "The bytes are model-independent: they are the ImageNet-normalized float tensor quantized at 2^-6, "
    "which is also this artifact's input exponent. No re-export of inputs is needed. What is missing is "
    "a PC reference computed for THIS model.",
)

# ---------------------------------------------------------------------------
# 3. The reference side: what the existing PC references actually are.
# ---------------------------------------------------------------------------
for label, ref in refs.items():
    if not ref:
        continue
    same = ref["model"]["espdl_sha256"] == PRODUCTION_SHA
    report["existing_parity_references_are_not_hardware_parity"][label] = {
        "model_it_was_computed_for": ref["model"]["name"],
        "model_sha256": ref["model"]["espdl_sha256"],
        "is_the_production_artifact": same,
        "output_exponent": ref["output_quantization"]["exponent"],
        "production_output_exponent": out_exp,
        "producer_note_verbatim": ref["note"],
    }

producer_src = (T3B / "export_parity_input.py").read_text(encoding="utf-8", errors="replace")
rounding_lines = re.findall(r".*np\.rint.*|.*floor\(.*\+ 0\.5\).*", producer_src)
report["why_ppq_fake_quant_is_not_bit_exact_hardware_parity"] = {
    "float_executor": "esp_ppq/executor/op/torch/espdl.py implements only GRU/LSTM; Conv/Gemm/Mul run as "
    "float with fake-quant, so no integer accumulate/requant sequence is ever executed.",
    "rounding_differs": "export_parity_input.py quantizes the logits with np.rint, which is round-half-to-even, "
    "while ESP-DL on esp32s3 rounds half-up (CONFIG_ROUND_HALF_EVEN_ENABLED is 0 outside P4/S31, "
    "dl_define_private.hpp:51-55). Exact ties land on different integers by construction.",
    "rounding_lines_in_producer": rounding_lines,
    "bias_layout_repacking_absent": "the device repacks int32 bias through TensorBase::reset_bias_layout "
    "(S3-only) before the kernel preloads it; a float reference has no analogue.",
    "left_shift_semantics_absent": "nodes 4 and 22 need mac_shift -10 and -17, which the TIE728 rounding "
    "macros do not implement; a float reference silently computes the ideal value instead.",
    "verdict": "calling this 'bit-exact hardware parity' would be false. It is a fake-quant estimate, useful "
    "for expected-value comparison with a tolerance, not for a tolerance-0 gate.",
}

# ---------------------------------------------------------------------------
# 4. The device side: what the firmware would have to do.
# ---------------------------------------------------------------------------
test_fw_src = TEST_FW.read_text(encoding="utf-8", errors="replace")


def const(name):
    m = re.search(name + r"\s*=\s*(\"[^\"]*\"|-?\d+|[A-Za-z0-9_.]+);", test_fw_src)
    return m.group(1).strip('"') if m else None


fw_expect = {
    "kModelPath": const("kModelPath"),
    "kExpectedInputExponent": const("kExpectedInputExponent"),
    "kExpectedOutputExponent": const("kExpectedOutputExponent"),
    "kModelSha256Expected": const("kModelSha256Expected"),
    "kParityInputPattern": const("kParityInputPattern"),
    "kParityRawOutputPattern": const("kParityRawOutputPattern"),
    "kParitySampleCount": const("kParitySampleCount"),
}
needed = {
    "kModelPath": "/sdcard/plant_ai/model/" + PRODUCTION_NAME,
    "kExpectedInputExponent": str(in_exp),
    "kExpectedOutputExponent": str(out_exp),
    "kModelSha256Expected": PRODUCTION_SHA,
}
mismatched = {k: {"build_has": fw_expect.get(k), "needs": v} for k, v in needed.items() if fw_expect.get(k) != v}
prerequisite(
    "a firmware that loads THIS artifact and dumps per-input raw int8 output",
    "EXISTS FOR A DIFFERENT MODEL - NOT REUSABLE AS-IS",
    {"hard_wired_expectations": fw_expect, "values_required_for_production_model": needed,
     "mismatched": mismatched, "parity_input_count": fw_expect.get("kParitySampleCount"),
     "capability_present": bool(fw_expect.get("kParityRawOutputPattern")) and "mbedtls_sha256" in test_fw_src},
    "The mechanism is complete and already reviewed: on-device SHA-256, five indexed inputs, indexed raw "
    "output dumps, results JSON, repeated-inference determinism. Four constants point at the wrong "
    "artifact, and kExpectedOutputExponent differs, so it needs a rebuild - which this task forbids.",
)
prod_fw_src = PROD_FW.read_text(encoding="utf-8", errors="replace")
prerequisite(
    "production firmware parity capability",
    "ABSENT BY DESIGN",
    {"loads": re.findall(r'"/sdcard/plant_ai/model/[^"]+"', prod_fw_src)[:1],
     "has_parity_input_loop": "parity_input" in prod_fw_src,
     "has_model_sha256": "mbedtls_sha256" in prod_fw_src,
     "has_test_vectors": "model->test()" in prod_fw_src or "->test()" in prod_fw_src},
    "The shipping firmware runs the embedded reference input only. Parity has to come from the test build, "
    "not from the production app.",
)

# ---------------------------------------------------------------------------
# 5. The comparison rule itself.
# ---------------------------------------------------------------------------
comparator = (T3B / "compare_parity_all.py").read_text(encoding="utf-8", errors="replace")
report["comparison_rule"] = {
    "already_implemented_by": str(T3B / "compare_parity_all.py"),
    "tolerance": "0 - raw int8 vectors must be byte-identical for every index",
    "rejects_averaging": bool(re.search(r"never averaged away", comparator)),
    "per_index_requirement": "5 raw output bytes x 5 inputs = 25 integers",
    "determinism_requirement": "repeated inference on the same input must be identical",
    "additional_checks_it_makes": ["input FNV-1a before/after", "model sha256 vs expected", "repeated runs"],
    "what_it_cannot_check": "intermediate tensors. ESP-DL in this component has no per-node debug dump, so a "
    "failure tells you the network disagreed, not which operator diverged.",
    "recommended_additions": [
        "run the parity inputs through the SAME int8 recipe the device uses and record the input sha256 "
        "alongside the output, so an input-side bug cannot masquerade as arithmetic drift",
        "report exact ties and saturated outputs separately (this artifact's expected output is 5/5 rails)",
        "keep fake-quant PPQ numbers in a separate, tolerance-based report, never in the Gate A column",
    ],
}

# ---------------------------------------------------------------------------
# 6. Ordered work list, with the restriction that blocks each item today.
# ---------------------------------------------------------------------------
report["work_required_outside_this_tasks_restrictions"] = [
    {"step": 1, "action": "Rebuild the parity test firmware with kModelPath, kExpectedInputExponent, "
     "kExpectedOutputExponent and kModelSha256Expected set to the production artifact's values.",
     "blocked_by": "no firmware changes, no build"},
    {"step": 2, "action": "Stage cotton_disease_espdl_w8a8_optimized.espdl plus the five existing "
     "parity_input_0N.bin onto the card, then flash and capture task3c_results.json and the "
     "parity_raw_output_0N.bin files.", "blocked_by": "no flashing, no SD writes"},
    {"step": 3, "action": "Confirm the on-device model SHA-256 equals a9e8ea14... before reading anything "
     "from the run.", "blocked_by": "step 2"},
    {"step": 4, "action": "Produce the PC integer-side numbers. There is no bit-exact ESP-DL integer "
     "emulator here, so this means either writing one for the S3 s8 conv semantics (accumulate in int32, "
     "bias preload, EE.SRCMB rounding, half-up, clamp) or accepting a first parity attempt with a "
     "documented fake-quant reference and a non-zero tolerance - which is not Gate A.",
     "blocked_by": "engineering work, not this task's restrictions"},
    {"step": 5, "action": "Only after 1-4: re-run the four degenerate operators and compare per-node, "
     "because nodes 4/5/22/23 are where any divergence must first appear.", "blocked_by": "steps 1-4"},
]

report["checks"] = {
    "parity_inputs_all_150528_bytes": all(r.get("size_matches_this_model_input") for r in input_rows),
    "parity_inputs_count": sum(1 for r in input_rows if r.get("exists")),
    "production_input_exponent_matches_parity_recipe": in_exp == 6 * -1,
    "no_existing_pc_reference_for_the_production_artifact": all(
        v["model_sha256"] != PRODUCTION_SHA for v in
        report["existing_parity_references_are_not_hardware_parity"].values()),
    "test_firmware_parity_capability_present": bool(fw_expect.get("kParityRawOutputPattern")),
    "test_firmware_points_at_production_artifact": fw_expect.get("kModelPath") == needed["kModelPath"],
    "reusable_input_side_confirmed": inputs_reusable,
}
report["degenerate_nodes_that_must_anchor_the_first_comparison"] = [
    e["name"] for e in STEP4B["measurements"]["degenerate_node_enumeration"]
]

out = HERE / "task75_step5_parity_readiness.json"
out.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")

print("parity readiness for", PRODUCTION_NAME)
for p in report["prerequisites"]:
    print(f"  [{p['status']:<44}] {p['item']}")
print()
print("existing PC references:")
for k, v in report["existing_parity_references_are_not_hardware_parity"].items():
    print(f"  {k:<26} model={v['model_sha256'][:12]}... out_exp={v['output_exponent']} "
          f"is_production={v['is_the_production_artifact']}")
print()
print("test firmware constants that must change:")
for k, v in mismatched.items():
    print(f"  {k:<26} build has {v['build_has']}  needs {v['needs']}")
print()
print("checks:", json.dumps(report["checks"], indent=2))
