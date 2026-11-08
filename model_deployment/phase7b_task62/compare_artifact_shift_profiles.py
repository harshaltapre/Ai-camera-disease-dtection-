"""Task 62 (6): compare the per-op integer shift requirements of two artifacts.

Both the production model (which passed model->test() on the ESP32-S3) and
E01_shift_fixed (which failed) are per-tensor s8, share the same 112-node op
sequence, the same ESP-DL kernel-selection table (the local Conv.yml patch only
adds per-channel rows, and the lookup is an exact-key binary search), and the
same patched dl_tie728_s8.S. So the divergence must live in the numbers the
kernels are handed. This aligns the two artifacts node by node and reports, for
every op, the shift ESP-DL is told to apply - and the nodes where E01 needs a
shift the passing model never needed.

Reads only the two audit JSONs produced by audit_espdl_exponents.py.
"""

import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(r"D:\Student Projects\Plant_Disease_Identifier -loacal")
TASK = ROOT / "model_deployment/phase7b_task62"
FIXED = TASK / "task62_exponent_audit_candidate.json"
PROD = TASK / "task62_exponent_audit_cotton_disease_espdl_w8a8_optimized.json"

CONV_LIKE = {"Conv", "Gemm", "MatMul"}


def load(path):
    doc = json.loads(path.read_text(encoding="utf-8"))
    return {n["index"]: n for n in doc["nodes"]}, doc


def shift(node):
    """The integer shift ESP-DL derives for this node.

    Conv/Gemm: mac_shift = out_exp - filter_exp - data_exp (reported by the audit).
    Everything else requantizes by 2^(in_exp - out_exp), so a positive value is a
    right shift and a negative value is a LEFT shift (growth).
    """
    if node["op"] in CONV_LIKE:
        return node.get("mac_shift")
    ins = [e for e in node["input_exponents"] if e is not None]
    outs = [e for e in node["output_exponents"] if e is not None]
    if len(ins) != 1 or len(outs) != 1:
        return None
    return ins[0] - outs[0]


def main():
    fixed, df = load(FIXED)
    prod, dp = load(PROD)
    print(f"E01_shift_fixed : {df['model_sha256'][:16]}  distinct exps {df['distinct_exponents']}")
    print(f"production      : {dp['model_sha256'][:16]}  distinct exps {dp['distinct_exponents']}")

    if not set(fixed) <= set(prod) or not set(prod) <= set(fixed):
        print("node index sets differ - cannot align")
        return 1
    ops_match = all(fixed[i]["op"] == prod[i]["op"] for i in fixed)
    print(f"node count={len(fixed)}  op sequence identical={ops_match}")
    if not ops_match:
        for i in sorted(fixed):
            if fixed[i]["op"] != prod[i]["op"]:
                print(f"  [{i:03d}] E01={fixed[i]['op']} production={prod[i]['op']}")

    print("\n=== per-op shift profile (right shift positive, LEFT shift negative) ===")
    profiles = {}
    for tag, art in (("production", prod), ("E01_fixed", fixed)):
        by_op = defaultdict(list)
        for i, n in art.items():
            s = shift(n)
            if s is not None:
                by_op[n["op"]].append(s)
        profiles[tag] = by_op
        print(f"\n  {tag}:")
        for op in sorted(by_op, key=lambda o: -len(by_op[o])):
            v = by_op[op]
            print(f"    {op:<17} n={len(v):<3} min={min(v):>4} max={max(v):>4} "
                  f"left_shifts(<0)={sum(1 for x in v if x < 0)}")

    print("\n=== nodes where E01 needs a shift the passing model never needed ===")
    new_severe = []
    for i in sorted(fixed):
        nf, np_ = fixed[i], prod[i]
        sf, sp = shift(nf), shift(np_)
        if sf is None or sp is None:
            continue
        if nf["op"] in CONV_LIKE:
            # mac_shift: larger right shift discards more accumulator bits
            if sf > max(sp, 0) and sf > 24:
                new_severe.append((i, nf["op"], nf["name"], sp, sf))
        else:
            if sf > max(sp, 0):
                new_severe.append((i, nf["op"], nf["name"], sp, sf))
    if not new_severe:
        print("  none")
    for i, op, name, before, after in new_severe:
        print(f"    [{i:03d}] {op:<17} {name:<26} production shift={before:>4} -> E01 shift={after:>4}")

    print("\n=== E01-only LEFT shifts (growth) that production does not require ===")
    left_only = []
    for i in sorted(fixed):
        sf, sp = shift(fixed[i]), shift(prod[i])
        if sf is not None and sf < 0 and not (sp is not None and sp < 0):
            left_only.append((i, fixed[i]["op"], fixed[i]["name"], sf, sp))
    if not left_only:
        print("  none")
    for row in left_only:
        print(f"    [{row[0]:03d}] {row[1]:<17} {row[2]:<26} E01 left shift={row[3]:>3} "
              f"(production={row[4]})")

    print("\n=== every node whose exponents differ between the two artifacts ===")
    diff_nodes = []
    for i in sorted(fixed):
        nf, np_ = fixed[i], prod[i]
        if (nf["input_exponents"], nf["output_exponents"]) != (np_["input_exponents"], np_["output_exponents"]):
            diff_nodes.append((i, nf, np_))
    print(f"  count={len(diff_nodes)} / {len(fixed)}")
    for i, nf, np_ in diff_nodes:
        print(f"    [{i:03d}] {nf['op']:<17} {nf['name']:<26} "
              f"prod in={np_['input_exponents']} out={np_['output_exponents']} mac={np_.get('mac_shift')} | "
              f"E01  in={nf['input_exponents']} out={nf['output_exponents']} mac={nf.get('mac_shift')}")

    out = TASK / "task62_shift_profile_comparison.json"
    out.write_text(json.dumps({
        "e01_sha256": df["model_sha256"],
        "production_sha256": dp["model_sha256"],
        "op_sequence_identical": ops_match,
        "shift_profiles": {k: {op: v for op, v in bv.items()} for k, bv in profiles.items()},
        "nodes_needing_larger_shift": [
            {"index": i, "op": op, "name": n, "production_shift": a, "e01_shift": b}
            for i, op, n, a, b in new_severe],
        "e01_only_left_shifts": [
            {"index": i, "op": op, "name": n, "e01_shift": f, "production_shift": p}
            for i, op, n, f, p in left_only],
        "differing_nodes": [
            {"index": i, "op": nf["op"], "name": nf["name"],
             "production_in": np_["input_exponents"], "production_out": np_["output_exponents"],
             "production_mac": np_.get("mac_shift"),
             "e01_in": nf["input_exponents"], "e01_out": nf["output_exponents"],
             "e01_mac": nf.get("mac_shift")}
            for i, nf, np_ in diff_nodes],
    }, indent=2, default=str), encoding="utf-8")
    print(f"\n  report -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
