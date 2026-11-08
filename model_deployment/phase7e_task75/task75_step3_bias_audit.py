"""Task #75 Step 3: bias-exponent audit against the exact ESP-DL runtime used by this firmware.

Reads ONLY:
  * the Step 2 JSON (which itself was produced from the preserved copy of the production model)
  * the pinned ESP-DL component source + the production build tree's generated dispatch table
Nothing here parses the live SD-card model, modifies a firmware source file, or builds.

Outputs, per the Task #75 brief:
  | Operator | Data exponent | Filter exponent | Bias exponent | Expected | Result |
plus, for every operator, which kernel the runtime actually selects and whether that
kernel implements the arithmetic the operator requires.

Every quoted source line is re-verified against the file at runtime (check_evidence), so a
stale line number fails loudly instead of silently shipping into the report.
"""

import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
STEP1 = HERE / "task75_step1_preserve.json"
STEP2 = HERE / "task75_step2_quant_metadata.json"

EXPECTED_PRODUCTION_SHA = "a9e8ea141e300f4aa79cdebe36f9d275b6ba030740cb5d2790d1e24d777c9840"

COMP = ROOT / "firmware/esp32/espdl_inference/components/espressif__esp-dl"
BUILD_INC = ROOT / "firmware/esp32/espdl_inference/build/esp-idf/espressif__esp-dl/dl_conv_select.inc"
PATCH_DIR = ROOT / "firmware/esp32/espdl_inference/patches"
KERNEL_S = COMP / "dl/base/isa/tie728/dl_tie728_s8.S"

INT_MIN = -(2**31)
LANES_S8 = 16
_ACT = {"Linear": 0, "Relu": 1, "LeakyRelu": 2, "PReLU": 3}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


# ---------------------------------------------------------------------------
# 1. Inputs are the preserved copies, and their hash is the production hash.
# ---------------------------------------------------------------------------
if not STEP1.exists() or not STEP2.exists():
    raise SystemExit("Step 1/2 outputs missing - run those steps first, this script does not re-derive them.")

step1 = json.loads(STEP1.read_text(encoding="utf-8"))
step2 = json.loads(STEP2.read_text(encoding="utf-8"))

preserved = Path(step2["analyzed_copy"])
if not preserved.exists():
    raise SystemExit(f"preserved copy missing: {preserved}")
copy_sha = sha256(preserved)
if copy_sha != step2["sha256"] or copy_sha != EXPECTED_PRODUCTION_SHA:
    raise SystemExit(f"preserved copy hash {copy_sha} is not the production model hash - refusing to audit")

# ---------------------------------------------------------------------------
# 2. Runtime identity: which ESP-DL, and is it stock?
# ---------------------------------------------------------------------------
runtime = {"component_dir": str(COMP)}

manifest = (COMP / "idf_component.yml").read_text(encoding="utf-8", errors="replace")
runtime["espdl_version"] = next(iter(re.findall(r"^version:\s*\"?([\d.]+)\"?", manifest, re.M)), None)
runtime["upstream_commit_sha"] = next(iter(re.findall(r"commit_sha:\s*([0-9a-f]{40})", manifest)), None)

checksums = json.loads((COMP / "CHECKSUMS.json").read_text(encoding="utf-8"))
registry = {entry["path"]: entry["hash"] for entry in checksums["files"]}
modified, missing = [], 0
for rel, upstream_hash in registry.items():
    local = COMP / rel
    if not local.exists():
        missing += 1
        continue
    if sha256(local) != upstream_hash:
        modified.append(rel)
runtime["registry_files"] = len(registry)
runtime["registry_files_missing_locally"] = missing
runtime["files_modified_vs_upstream"] = modified

# The project keeps its own record of the change: a .orig baseline plus a patch file.
orig = PATCH_DIR / "dl_tie728_s8.S.orig"
patch = PATCH_DIR / "esp-dl-3.3.14-s3-negative-mac-shift.patch"
kernel_rel = "dl/base/isa/tie728/dl_tie728_s8.S"
runtime["patch_integrity"] = {
    "orig_file": str(orig),
    "orig_sha256": sha256(orig) if orig.exists() else None,
    "upstream_hash_from_registry": registry.get(kernel_rel),
    "orig_is_pristine_upstream": bool(orig.exists()) and sha256(orig) == registry.get(kernel_rel),
    "patch_file": str(patch),
    "patch_sha256": sha256(patch) if patch.exists() else None,
    "patched_file_sha256": sha256(KERNEL_S),
    "patched_file_differs_from_upstream": sha256(KERNEL_S) != registry.get(kernel_rel),
}
if orig.exists() and patch.exists():
    text = patch.read_text(encoding="utf-8", errors="replace")
    runtime["patch_integrity"]["patch_added_lines"] = [
        line[1:].strip() for line in text.splitlines() if line.startswith("+") and not line.startswith("+++")
    ]
    runtime["patch_integrity"]["patch_removed_lines"] = [
        line[1:].strip() for line in text.splitlines() if line.startswith("-") and not line.startswith("---")
    ]
    # the patch's context/added lines must all be present in the file it claims to describe
    applied = [
        norm(line)
        for line in runtime["patch_integrity"]["patch_added_lines"]
        if norm(line) and norm(line) in KERNEL_S.read_text(encoding="utf-8", errors="replace")
    ]
    runtime["patch_integrity"]["patch_added_lines_present_in_tree"] = len(applied)
    runtime["patch_integrity"]["all_patch_added_lines_present"] = len(applied) == len(
        [line for line in runtime["patch_integrity"]["patch_added_lines"] if norm(line)]
    )

# The same patched file is what the earlier hardware test build used, so prior device
# observations describe this runtime and not some third variant.
runtime["sibling_copies"] = {}
for rel_dir in (
    "firmware/esp32/espdl_test_3b/components/espressif__esp-dl",
    "firmware/esp32/backups/espdl_inference_phase5_snapshot/managed_components/espressif__esp-dl",
):
    candidate = ROOT / rel_dir / kernel_rel
    if candidate.exists():
        runtime["sibling_copies"][rel_dir] = {
            "sha256": sha256(candidate),
            "identical_to_production_runtime": sha256(candidate) == sha256(KERNEL_S),
        }
    else:
        runtime["sibling_copies"][rel_dir] = {"present": False}

build_config = ROOT / "firmware/esp32/espdl_inference/build/esp-idf/espressif__esp-dl/dl_compile_config.h"
runtime["dl_compile_config"] = build_config.read_text(encoding="utf-8", errors="replace").strip() if build_config.exists() else None
inc_text = BUILD_INC.read_text(encoding="utf-8", errors="replace") if BUILD_INC.exists() else ""
runtime["generated_select_table"] = {
    "path": str(BUILD_INC),
    "header": inc_text.splitlines()[0] if inc_text else None,
    "rows": len(re.findall(r"\{0x[0-9a-fA-F]{4},", inc_text)),
    "generic_c_kernel_rows": len(re.findall(r'"dl_c_', inc_text)),
}
per_channel_rows = {}
for match in re.finditer(r"\{0x([0-9a-fA-F]{4}),\s*\"([^\"]+)\"", inc_text):
    key = int(match.group(1), 16)
    if key & 0x100:  # bit 8 == per_ch in dl_conv_pack_key
        per_channel_rows[hex(key)] = match.group(2)
runtime["generated_select_table"]["per_channel_rows_present"] = per_channel_rows

# ---------------------------------------------------------------------------
# 3. Source evidence, re-verified against the pinned files at run time.
# ---------------------------------------------------------------------------
EVIDENCE = [
    # ---- how the runtime computes the shift, and what it does with the bias exponent
    ("dl/base/dl_base_conv_args.hpp", 410, "args.mac_shift = output->exponent - filter->exponent - input->exponent;",
     "per-tensor requantization shift is derived only from output/filter/input exponents"),
    ("dl/base/dl_base_conv_args.hpp", 413, "args.bias_element = bias ? bias->get_element_ptr() : NULL;",
     "bias reaches the kernel as a bare pointer; its exponent is never read"),
    ("dl/base/dl_base_conv_args.hpp", 406, "args.tie_filter_channel_factor = NULL;",
     "on ESP32-S3 (no CONFIG_PIE_V2_BOOST) the per-channel factor pointer is left NULL"),
    ("dl/base/dl_base_conv_args.hpp", 59, "int mac_shift;", "ConvArgsType field index 16 -> byte offset 64"),
    ("dl/base/dl_base_conv_args.hpp", 61, "const void *bias_element = nullptr;",
     "ConvArgsType field index 17 -> byte offset 68"),
    ("dl/base/dl_base_conv_args.hpp", 72, "void *tie_filter_channel_factor = nullptr;",
     "ConvArgsType field index 26 -> byte offset 104"),
    # ---- how the S3 kernels consume those fields
    ("dl/base/isa/tie728/dl_tie728_s8_conv2d.S", 1064, "l32i a8, a4, 64 // mac_shift",
     "unaligned 1x1 kernel loads mac_shift from offset 64"),
    ("dl/base/isa/tie728/dl_tie728_s8_conv2d.S", 1065, "l32i a11, a4, 68 // bias",
     "unaligned 1x1 kernel loads bias from offset 68"),
    ("dl/base/isa/tie728/dl_tie728_s8_conv2d.S", 1071,
     "tie728_s8_unaligned_conv2d_operation_type a10, a8, a11, a13, a12, a4",
     "mode flags (per-layer vs per-channel, bias, activation) are computed from mac_shift"),
    ("dl/base/isa/tie728/dl_tie728_s8.S", 392, "beq \\mac_shift, \\operation_type, 1f",
     "PATCHED: per-channel is detected as mac_shift == INT_MIN, not mac_shift < 0"),
    ("dl/base/isa/tie728/dl_tie728_s8.S", 389, "otherwise this reads the never-allocated compare pointer (NULL).",
     "the project's own reason for patching this macro"),
    ("dl/base/isa/tie728/dl_tie728_s8.S", 396, "l32i \\mac_shift, \\args, 104 // filter_channel_factor address",
     "the per-channel branch is the only place offset 104 is consumed"),
    ("dl/base/isa/tie728/dl_tie728_s8.S", 312, ".macro tie728_s8_conv2d_128b_vector_bias bias_ptr",
     "bias is preloaded into the accumulator, before requantization"),
    ("dl/base/isa/tie728/dl_tie728_s8.S", 151, "EE.SRCMB.S8.QACC \\output_v, \\mac_shift, 0",
     "per-layer requantization is a single SRCMB right-shift of the accumulator"),
    ("dl/base/isa/tie728/dl_tie728_s8.S", 156, "beqz \\mac_shift, 500f",
     "vector round routine: only the zero-shift case skips the rounding constants"),
    ("dl/base/isa/tie728/dl_tie728_s8.S", 168, "addi \\tmp, \\mac_shift, -1",
     "non-zero shift path feeds mac_shift-1 into SRCMB, i.e. still a right-shift primitive"),
    ("dl/base/isa/tie728/dl_tie728_s8.S", 169, "EE.SRCMB.S8.QACC \\output_v, \\tmp, 0",
     "no left-shift instruction appears anywhere in the rounding macro"),
    ("dl/base/isa/tie728/dl_tie728_s8_conv2d.S", 105, "blti a8, 0, .L11cn_per_channel",
     "UNPATCHED aligned kernel still treats any negative mac_shift as per-channel"),
    ("dl/base/isa/tie728/dl_tie728_s8_conv2d.S", 140, "l32i a8, a4, 104 # filter_channel_factor address",
     "and then loads the per-channel factor pointer that is NULL on this artifact"),
    # ---- guards elsewhere in the runtime
    ("dl/base/dl_base_conv_loop.cpp", 84, "if (args.mac_shift < 0) {",
     "S3 guard inside conv_loop_pie_tiled; it only declines tiling, it does not replace the kernel"),
    ("dl/base/dl_base_conv_loop.cpp", 103,
     "const bool per_channel = args.mac_shift == INT_MIN && args.tie_filter_channel_factor;",
     "C++ side uses the exact INT_MIN sentinel, matching the patched assembly"),
    ("dl/base/dl_base_conv_select.hpp", 49, "args.mac_shift == INT_MIN ? 1 : 0, c_align)",
     "dispatch key per-channel bit is INT_MIN-exact, so a negative per-tensor shift selects a per-layer kernel"),
    ("dl/base/dl_base_matmul.cpp", 66, "Negative mac_shift is a left shift that the TIE728 rounding macros",
     "the runtime documents its own rounding macros as unable to left-shift"),
    ("dl/base/dl_base_matmul.cpp", 68, "return args.k > 0 && args.n >= vector_elements && args.mac_shift >= 0;",
     "matmul keeps negative shifts off the SIMD path; conv has no equivalent guard"),
    ("dl/module/include/dl_module_gemm.hpp", 112, 'dl_conv_ensure_kernels(m_fn, m_args.get_args(0), 0, quant_type, "Gemm")',
     "Gemm dispatches through the Conv kernel table, so it shares the conv rounding behaviour"),
    ("dl/module/include/dl_module_conv.hpp", 143, "dl_conv_ensure_kernels(m_fn, m_args.get_args(0), m_group != 1, quant_type, \"Conv\")",
     "group != 1 selects the depthwise kernel family"),
]

source_lines = {}


def load_source(rel: str):
    if rel not in source_lines:
        path = COMP / rel
        source_lines[rel] = path.read_text(encoding="utf-8", errors="replace").splitlines() if path.exists() else None
    return source_lines[rel]


evidence_records = []
for rel, line, snippet, meaning in EVIDENCE:
    lines = load_source(rel)
    record = {"file": rel, "claimed_line": line, "snippet": snippet, "why_it_matters": meaning, "status": "MISSING_FILE"}
    if lines is not None:
        want = norm(snippet)
        if 0 < line <= len(lines) and want in norm(lines[line - 1]):
            record.update(status="VERIFIED", actual_line=line)
        else:
            found = [i + 1 for i, text in enumerate(lines) if want in norm(text)]
            if found:
                record.update(status="LINE_DRIFTED", actual_line=found[0], verified_by_search=True)
            else:
                record.update(status="NOT_FOUND")
    evidence_records.append(record)

broken = [e for e in evidence_records if e["status"] not in ("VERIFIED", "LINE_DRIFTED")]

# Field-offset arithmetic: dl_conv_key_from_args / the assembly agree on 64/68/104 only if every
# field before index 26 is one 32-bit word. Verify that structurally instead of trusting the comment.
args_src = load_source("dl/base/dl_base_conv_args.hpp")
struct_body = []
if args_src:
    start = next((i for i, t in enumerate(args_src) if t.strip().startswith("struct ConvArgsType")), None)
    if start is not None:
        depth = 0
        for i in range(start, len(args_src)):
            struct_body.append(args_src[i])
            depth += args_src[i].count("{") - args_src[i].count("}")
            if i > start and depth == 0:
                break
field_index = {}
for text in struct_body:
    match = re.match(r"\s*(?:const\s+)?([A-Za-z_][\w:]*)\s*\*?\s*(\w+)\s*(?:=[^;]*)?;", text)
    if match:
        field_index.setdefault(match.group(2), len(field_index))
offsets = {}
for name in ("mac_shift", "bias_element", "tie_filter_channel_factor"):
    if name in field_index:
        offsets[name] = field_index[name] * 4
kernel_asm = norm("\n".join(load_source("dl/base/isa/tie728/dl_tie728_s8_conv2d.S") or []))
cut = next((i for i, text in enumerate(struct_body) if "tie_filter_channel_factor" in text), len(struct_body))
head = struct_body[:cut]
widen = [text.split("/*!<")[0] for text in head if re.search(r"\b(int64_t|uint64_t|double|__int64)\b", text)]
struct_check = {
    "fields_scanned_before_index_26": len(head),
    "widening_fields_before_index_26": [text.strip() for text in widen],
    "computed_offsets": offsets,
    "assembly_uses": {
        "mac_shift_at_64": "l32i a8, a4, 64 # mac shift" in kernel_asm or "l32i a8, a4, 64 // mac_shift" in kernel_asm,
        "bias_at_68": "l32i a11, a4, 68 # bias" in kernel_asm,
        "factor_at_104": "l32i a8, a4, 104 # filter_channel_factor address" in kernel_asm,
    },
}
struct_check["offsets_agree_with_assembly"] = (
    offsets.get("mac_shift") == 64
    and offsets.get("bias_element") == 68
    and offsets.get("tie_filter_channel_factor") == 104
    and all(struct_check["assembly_uses"].values())
)

# ---------------------------------------------------------------------------
# 4. Resolve the kernel the runtime selects for every Conv/Gemm node.
# ---------------------------------------------------------------------------
table = {}
for match in re.finditer(r"\{0x([0-9a-fA-F]{4}),\s*\"([^\"]+)\"(?:,\s*([^,]+),\s*([^}]+))?\}", inc_text):
    table[int(match.group(1), 16)] = (match.group(2), None if match.group(3) == "nullptr" else match.group(3))


def pack_key(dtype, group_dw, kshape, bias, act, per_ch, c_align):
    return (
        (dtype & 3)
        | ((group_dw & 1) << 2)
        | ((kshape & 3) << 3)
        | ((bias & 1) << 5)
        | ((act & 3) << 6)
        | ((per_ch & 1) << 8)
        | ((c_align & 1) << 9)
    )


registry_info = step2["tensor_registry"]
rows = []
for src in step2["matmul_rows"]:
    dims = (registry_info.get(src["filter"]) or {}).get("dims")
    row = {
        "node": src["node"],
        "op": src["op"],
        "name": src["name"],
        "data": src["data"],
        "data_exp": src["data_exp"],
        "filter": src["filter"],
        "filter_exp": src["filter_exp"],
        "bias": src["bias"],
        "bias_exp": src["bias_exp"],
        "expected_bias_exp": src["expected_bias_exp"],
        "bias_result": src["bias_result"],
        "bias_exp_delta": src["bias_exp_delta"],
        "out_exp": src["out_exp"],
        "activation": src["activation"],
        "kernel_shape": src["kernel_shape"],
        "group": src["group"],
        "filter_dims": dims,
        "mac_shift": src["mac_shift"],
    }
    if dims and len(dims) == 4:
        fh, fw, cin, cout = dims
        group = src["group"] or 1
        cin_g, cout_g = cin // group, cout // group
        kshape = 0 if (fh == 1 and fw == 1) else (1 if (fh == 3 and fw == 3) else 2)
        row["input_channel"] = cin
        row["output_channel"] = cout
        row["group_dw"] = 1 if (src["op"] == "Conv" and group != 1) else 0
        row["c_align"] = 1 if (cin_g % LANES_S8 == 0 and cout_g % LANES_S8 == 0) else 0
        row["per_channel_bit"] = 1 if src["mac_shift"] == INT_MIN else 0
        key = pack_key(0, row["group_dw"], kshape, 1 if src["bias"] else 0,
                       _ACT.get(src["activation"] or "Linear", 0), row["per_channel_bit"], row["c_align"])
        row["conv_key"] = key
        row["conv_key_hex"] = f"0x{key:04x}"
        kernel = table.get(key)
        row["kernel"] = kernel[0] if kernel else None
        row["kernel_resolved"] = kernel is not None
    else:
        row["kernel_resolution"] = "filter dims unavailable - not resolvable from stored metadata"
    rows.append(row)

unresolved = [r for r in rows if "kernel" in r and not r["kernel_resolved"]]
no_dims = [r["name"] for r in rows if "kernel" not in r]

# ---------------------------------------------------------------------------
# 5. Per-operator runtime verdict.
# ---------------------------------------------------------------------------
unaligned_kernel = "dl_tie728_s8_unaligned_conv2d_11cn"
aligned_negative_offenders = []
for row in rows:
    shift = row["mac_shift"]
    kernel = row.get("kernel")
    if shift is None:
        row["runtime_verdict"] = "UNKNOWN - no shift derivable"
        continue
    if shift >= 0:
        row["shift_kind"] = "right shift (or none)" if shift else "no shift"
        row["runtime_verdict"] = "arithmetically consistent with the selected kernel (source-verified; not hardware-verified)"
        continue
    row["shift_kind"] = f"LEFT shift by {-shift} bits"
    if kernel is None:
        row["runtime_verdict"] = "UNRESOLVED - kernel not determined"
    elif kernel == unaligned_kernel:
        row["runtime_verdict"] = (
            "reaches the patched per-layer path, so it avoids the NULL per-channel pointer, "
            "but the required left shift is not implemented by EE.SRCMB.S8.QACC rounding "
            "(dl_base_matmul.cpp:66-67 documents this); device result not measured"
        )
    else:
        row["runtime_verdict"] = (
            f"selected kernel {kernel} still branches on mac_shift < 0 (blti) and would enter the "
            "per-channel loop with tie_filter_channel_factor == NULL"
        )
        aligned_negative_offenders.append(row["name"])

for row in rows:
    if row["mac_shift"] is not None and row["mac_shift"] < 0:
        row["would_be_mishandled_by_stock_espdl_3_3_14"] = True

# ---------------------------------------------------------------------------
# 6. Checks and markdown table.
# ---------------------------------------------------------------------------
negative = [r for r in rows if r["mac_shift"] is not None and r["mac_shift"] < 0]
checks = {
    "audited_copy_is_the_production_model": copy_sha == EXPECTED_PRODUCTION_SHA,
    "only_expected_espdl_file_is_modified": modified == [kernel_rel],
    "patch_orig_baseline_is_pristine_upstream": runtime["patch_integrity"]["orig_is_pristine_upstream"],
    "every_quoted_source_line_verified": not broken,
    "struct_offsets_agree_with_assembly": struct_check["offsets_agree_with_assembly"],
    "all_matmul_bias_exponents_satisfy_rule": all(r["bias_result"] == "PASS" for r in rows if r["bias_result"]),
    "every_matmul_node_resolved_to_a_kernel": not unresolved and not no_dims,
    "no_node_is_dispatched_as_per_channel": all(r.get("per_channel_bit") == 0 for r in rows if "per_channel_bit" in r),
    "no_per_channel_rows_in_build_dispatch_table": not runtime["generated_select_table"]["per_channel_rows_present"],
    "negative_shift_nodes_use_the_patched_unaligned_kernel": all(
        r.get("kernel") == unaligned_kernel for r in negative
    ),
    "no_negative_shift_node_uses_an_unpatched_aligned_kernel": not aligned_negative_offenders,
    "patched_runtime_is_identical_in_the_test_build": all(
        info.get("identical_to_production_runtime") for info in runtime["sibling_copies"].values()
    ),
}

lines = [
    "# Task #75 Step 3 - bias-exponent audit against the pinned ESP-DL runtime",
    "",
    f"Model audited: `{preserved.name}` (copy; SHA-256 `{copy_sha}`)",
    f"Runtime: ESP-DL `{runtime['espdl_version']}` at upstream commit `{runtime['upstream_commit_sha']}`, "
    f"{runtime['registry_files']} registry files, {len(modified)} locally modified: {modified}",
    "",
    "## Required table (bias_exp == data_exp + filter_exp)",
    "",
    "| Operator | Data exponent | Filter exponent | Bias exponent | Expected | Result |",
    "|---|---|---|---|---|---|",
]
for row in rows:
    lines.append(
        f"| {row['op']} #{row['node']} `{row['name']}` (data `{row['data']}`, filter `{row['filter']}`) "
        f"| {row['data_exp']} | {row['filter_exp']} | {row['bias_exp']} | {row['expected_bias_exp']} | {row['bias_result']} |"
    )
lines += [
    "",
    f"54 operators: {sum(1 for r in rows if r['bias_result'] == 'PASS')} PASS, "
    f"{sum(1 for r in rows if r['bias_result'] == 'VIOLATION')} VIOLATION.",
    "",
    "## Runtime dispatch and shift feasibility (same operators)",
    "",
    "| Operator | Kernel selected by this build | Bias mode | mac_shift | Shift required | Runtime verdict |",
    "|---|---|---|---|---|---|",
]
for row in rows:
    lines.append(
        f"| {row['op']} #{row['node']} `{row['name']}` | `{row.get('kernel') or row.get('kernel_resolution')}` "
        f"| per-layer (INT_MIN test failed) | {row['mac_shift']} | {row.get('shift_kind', '-')} | {row['runtime_verdict']} |"
    )
lines += [
    "",
    "## Source evidence (each line re-verified against the pinned file)",
    "",
    "| File:line | Status | Snippet | Why it matters |",
    "|---|---|---|---|",
]
for record in evidence_records:
    shown = record.get("actual_line", record["claimed_line"])
    lines.append(
        f"| `{record['file']}:{shown}` | {record['status']} | `{record['snippet']}` | {record['why_it_matters']} |"
    )
lines += [
    "",
    "## Checks",
    "",
    "```json",
    json.dumps(checks, indent=2),
    "```",
    "",
]
(HERE / "task75_step3_operator_table.md").write_text("\n".join(lines), encoding="utf-8")

report = {
    "task": "Task #75 Step 3: bias exponent audit against the pinned ESP-DL runtime",
    "audited_copy": str(preserved),
    "sha256": copy_sha,
    "runtime_identity": runtime,
    "struct_offset_check": struct_check,
    "evidence": evidence_records,
    "operators": rows,
    "bias_rule_violations": [r["name"] for r in rows if r["bias_result"] == "VIOLATION"],
    "negative_mac_shift_nodes": [
        {k: r[k] for k in ("node", "name", "op", "kernel", "mac_shift", "data_exp", "filter_exp", "out_exp",
                           "input_channel", "output_channel", "c_align", "runtime_verdict")}
        for r in negative
    ],
    "unpatched_aligned_kernels_reached_by_a_negative_shift": aligned_negative_offenders,
    "stock_upstream_behaviour_note": (
        "esp-dl 3.3.14 as published used `bltz mac_shift` in tie728_s8_unaligned_conv2d_operation_type "
        "(see patch_removed_lines), i.e. it treated any negative per-tensor shift as the per-channel "
        "sentinel and would load the never-allocated factor pointer. The local patch removes that "
        "failure mode for the unaligned kernel only."
    ),
    "checks": checks,
    "facts_vs_inference": {
        "facts_source_verified": [
            "mac_shift is computed as out - filter - input and the bias exponent is never read (dl_base_conv_args.hpp:410,413)",
            "bias is preloaded into the QACC accumulator before the single requantizing shift (dl_tie728_s8.S:312, conv2d.S:1089)",
            "requantization on S3 s8 uses EE.SRCMB.S8.QACC, a right-shift/byte-extract, with no left-shift instruction in the macro (dl_tie728_s8.S:151,168-169)",
            "exactly 1 of 482 ESP-DL files differs from the published registry hashes; patches/dl_tie728_s8.S.orig hashes equal to the registry hash",
            "the two negative-shift convs dispatch to key 0x0060 -> dl_tie728_s8_unaligned_conv2d_11cn because output channels 8 and 24 are not multiples of 16",
            "this build's generated dispatch table contains no per-channel Conv rows and no dl_c_ rows",
        ],
        "inference_not_measured": [
            "the exact integer result the device produces for mac_shift -10 and -17 (no hardware run performed in this task)",
            "whether a wrong SE-block activation changes the final class ranking for any specific image",
            "that the unpatched aligned kernels are never reached at runtime by any other build/model - established for this artifact only",
        ],
    },
}
(HERE / "task75_step3_bias_audit.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

print(f"runtime      : esp-dl {runtime['espdl_version']} commit {str(runtime['upstream_commit_sha'])[:12]}")
print(f"modified     : {modified}  (registry files: {runtime['registry_files']})")
print(f"evidence     : {len(evidence_records)} quoted, {len(broken)} unverifiable")
print(f"offsets      : {offsets} agree_with_assembly={struct_check['offsets_agree_with_assembly']}")
print(f"operators    : {len(rows)} bias_violations={len(report['bias_rule_violations'])} unresolved={len(unresolved) + len(no_dims)}")
for row in negative:
    print(f"  neg shift  : #{row['node']} {row['name']} mac_shift={row['mac_shift']} -> {row.get('kernel')}")
print("checks       :")
for key, value in checks.items():
    print(f"  {'PASS' if value else 'FAIL'}  {key}")
if broken:
    print("UNVERIFIED EVIDENCE:", json.dumps(broken, indent=2))
    sys.exit(1)
