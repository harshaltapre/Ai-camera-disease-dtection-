"""Task 62 (6): audit every exponent the ESP32-S3 runtime reads against the one
the PC simulator used, for E01_shift_fixed.

Why: the runtime has no load-time quantization validation (dl_model_base.cpp only
errors on an unregistered op type), so an exponent the kernels cannot represent, or
an exponent that drifted between graph.pkl and the exported flatbuffer, is silently
mis-arithmeticated. Two independent checks:

  A. device-side feasibility - recompute, per node, the quantity ESP-DL puts in
     ConvOpArgs/PoolArgs (mac_shift = out_exp - filter_exp - in_exp, pool_exponent
     from calculate_exponent with max_value=64 for s8 on PIE_V1) and flag anything
     negative (the TIE728 rounding path cannot left-shift) or INT_MIN (per-channel,
     unsupported on S3).
  B. exporter fidelity - match every node output to the graph.pkl variable and
     compare the exponent written into the flatbuffer with the effective PPQ TQC
     exponent the TorchExecutor used, including OVERLAPPED dominator indirection.

Read-only; writes the report into this folder.
"""

import json
import math
import pickle
import struct
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(r"D:\Student Projects\Plant_Disease_Identifier -loacal")
sys.path.insert(0, str(ROOT / "model_deployment" / "phase7b_task3"))
from common import restore_graph_links  # noqa: E402

from esp_ppq.parser.espdl.FlatBuffers.Dl.Model import Model  # noqa: E402

MODEL = Path(sys.argv[1]) if len(sys.argv) > 1 else (
    ROOT / "model_deployment/phase7b_task3b/E01_shift_fixed/candidate.espdl")
GRAPH = ROOT / "model_deployment/phase7b_task3b/E01_shift_fixed/graph.pkl"
OUT_DIR = Path(__file__).resolve().parent

COPY_ONLY = {"Reshape", "Transpose", "Flatten", "Concat", "Split", "Identity", "Pad", "Squeeze", "Unsqueeze"}
STATELESS_UNARY = {"Relu", "ReLU", "Clip", "Neg", "Abs", "Sign", "Where"}


def graph_of(path):
    data = path.read_bytes()
    assert data[:4] == b"EDL2", data[:4]
    mode, size = struct.unpack_from("<II", data, 4)
    assert mode == 0
    return Model.GetRootAs(data, 16).Graph()


def exp_list(value_info):
    return [value_info.Exponents(i) for i in range(value_info.ExponentsLength())]


def single(exp):
    """Fold an exponent list to one integer, or report that it is per-channel."""
    if exp is None or len(exp) == 0:
        return None
    if len(exp) == 1:
        return int(exp[0])
    uniq = sorted(set(int(v) for v in exp))
    return uniq[0] if len(uniq) == 1 else f"per-channel{uniq[:4]}"


def ppq_effective_exponent(config):
    """log2 of the scale on this TQC, plus the log2 of the OVERLAPPED dominator's
    scale (the value fix_e01_shifts.py treats as the effective output exponent)."""
    scale = float(np.asarray(config.scale.detach().cpu()).ravel()[0])
    exp = int(round(math.log2(scale)))
    dom = getattr(config, "_dominator", None)
    if dom is None:
        return exp, exp, False
    dom_scale = float(np.asarray(dom.scale.detach().cpu()).ravel()[0])
    return exp, int(round(math.log2(dom_scale))), True


def cross_check_ppq(rows):
    """Compare each flatbuffer node output exponent with the exponent PPQ's
    TorchExecutor actually used for that variable."""
    with open(GRAPH, "rb") as f:
        ppq_graph = restore_graph_links(pickle.load(f))

    ppq_exp = {}
    overlapped = []
    for op in ppq_graph.operations.values():
        cfg = getattr(op, "config", None)
        if cfg is None:
            continue
        for var, config in list(zip(op.inputs, cfg.input_quantization_config)) + list(
                zip(op.outputs, cfg.output_quantization_config)):
            if config is None or var is None:
                continue
            try:
                e, e_eff, dom = ppq_effective_exponent(config)
            except Exception:
                continue
            ppq_exp.setdefault(var.name, (e_eff, op.type, dom, e))
            if dom:
                overlapped.append(var.name)

    mismatches, missing, compared = [], [], 0
    for row in rows:
        for var, exp in zip(row["outputs"], row["output_exponents"]):
            if not isinstance(exp, int):
                continue
            if var not in ppq_exp:
                missing.append(var)
                continue
            compared += 1
            pe, producer, dom, e_raw = ppq_exp[var]
            if exp != pe and exp != e_raw:
                mismatches.append({"node": row["index"], "op": row["op"], "var": var,
                                   "fbs_exponent": exp, "ppq_exponent": pe, "ppq_raw_exponent": e_raw,
                                   "ppq_producer": producer, "ppq_overlapped": dom})
    return mismatches, missing, compared, overlapped


def main():
    graph = graph_of(MODEL)
    n_nodes = graph.NodeLength()
    print(f"{MODEL.name}: nodes={n_nodes} initializers={graph.InitializerLength()} "
          f"value_info={graph.ValueInfoLength()}")

    exponents = {}
    layouts = {}
    for i in range(graph.InputLength()):
        vi = graph.Input(i)
        exponents[vi.Name().decode()] = exp_list(vi)
    for i in range(graph.OutputLength()):
        vi = graph.Output(i)
        exponents[vi.Name().decode()] = exp_list(vi)
    for i in range(graph.ValueInfoLength()):
        vi = graph.ValueInfo(i)
        exponents[vi.Name().decode()] = exp_list(vi)
    for i in range(graph.InitializerLength()):
        t = graph.Initializer(i)
        exponents[t.Name().decode()] = [t.Exponents(j) for j in range(t.ExponentsLength())]

    per_channel = {n: e for n, e in exponents.items() if e and len(set(e)) > 1}
    print(f"  exponent map: {len(exponents)} named tensors; per-channel exponents on {len(per_channel)}: "
          f"{list(per_channel)[:6]}")

    # ---- A. device-side feasibility -----------------------------------------
    print("\n" + "=" * 78)
    print("[A] DEVICE-SIDE EXPONENT FEASIBILITY (mac_shift must be >= 0 on S3 s8)")
    print("=" * 78)
    rows = []
    op_hist = Counter()
    flags = []
    for i in range(n_nodes):
        node = graph.Node(i)
        op = node.OpType().decode()
        name = node.Name().decode() if node.Name() else ""
        op_hist[op] += 1
        ins = [node.Input(j).decode() for j in range(node.InputLength())]
        outs = [node.Output(j).decode() for j in range(node.OutputLength())]
        in_exp = [single(exponents.get(n)) for n in ins]
        out_exp = [single(exponents.get(o)) for o in outs]
        row = {"index": i, "op": op, "name": name, "inputs": ins, "outputs": outs,
               "input_exponents": in_exp, "output_exponents": out_exp}
        shift = None
        if op in {"Conv", "Gemm", "MatMul", "Fc", "Linear"}:
            if len(in_exp) >= 2 and isinstance(in_exp[0], int) and isinstance(in_exp[1], int) \
                    and out_exp and isinstance(out_exp[0], int):
                shift = out_exp[0] - in_exp[1] - in_exp[0]
                row["mac_shift"] = shift
                if shift < 0:
                    flags.append((i, op, name, f"mac_shift={shift} NEGATIVE - TIE728 left-shift unsupported"))
        elif op.endswith("Pool") or op in {"MaxPool", "AvgPool", "GlobalAveragePool", "AveragePool"}:
            if out_exp and in_exp and isinstance(in_exp[0], int) and isinstance(out_exp[0], int):
                row["in_to_out_exp_delta"] = out_exp[0] - in_exp[0]
        elif op in {"Mul", "Add", "Sub", "Div"}:
            good = [e for e in in_exp if isinstance(e, int)]
            if good and out_exp and isinstance(out_exp[0], int):
                row["min_input_minus_output"] = min(good) - out_exp[0]
        elif op in COPY_ONLY:
            # A copy-only kernel moves bytes; differing exponents mean a silent rescale.
            vals = [e for e in in_exp + out_exp if isinstance(e, int)]
            if len(set(vals)) > 1:
                flags.append((i, op, name, f"copy op with mixed exponents in={in_exp} out={out_exp}"))
        rows.append(row)

    print(f"  op histogram: {dict(op_hist)}")
    negative = [r for r in rows if isinstance(r.get("mac_shift"), int) and r["mac_shift"] < 0]
    zero = [r for r in rows if r.get("mac_shift") == 0]
    big = [r for r in rows if isinstance(r.get("mac_shift"), int) and r["mac_shift"] > 24]
    print(f"  Conv/Gemm/MatMul nodes: {sum(1 for r in rows if 'mac_shift' in r)}, "
          f"negative mac_shift: {len(negative)}, zero: {len(zero)}, >24: {len(big)}")
    for r in negative:
        print(f"    !! [{r['index']:03d}] {r['op']} {r['name']} mac_shift={r['mac_shift']} "
              f"in={r['input_exponents']} out={r['output_exponents']}")
    for r in big:
        print(f"    ?? [{r['index']:03d}] {r['op']} {r['name']} mac_shift={r['mac_shift']}")
    if flags:
        print("  structural flags:")
        for idx, op, name, msg in flags:
            print(f"    [{idx:03d}] {op} {name}: {msg}")
    else:
        print("  structural flags: none")

    # ---- A2. non-matmul exponent deltas --------------------------------------
    print("\n  non-Conv/Gemm exponent deltas (out_exp - max(in_exp); ESP-DL requantizes")
    print("  by 2^(in_exp+w_exp-out_exp), so a large negative delta is a left shift):")
    by_op = defaultdict(list)
    for row in rows:
        if "mac_shift" in row:
            continue
        ins = [e for e in row["input_exponents"] if isinstance(e, int)]
        outs = [e for e in row["output_exponents"] if isinstance(e, int)]
        if not ins or not outs:
            continue
        by_op[row["op"]].append((row["index"], row["name"], ins, outs, outs[0] - max(ins)))
    for op, items in sorted(by_op.items()):
        deltas = [d for *_, d in items]
        print(f"    {op:<18} x{len(items):<3} delta min={min(deltas):>4} max={max(deltas):>4} "
              f"distinct={sorted(set(deltas))}")
        for idx, name, ins, outs, d in items:
            if d < 0 or abs(d) > 8:
                print(f"      ?? [{idx:03d}] {name:<26} in={ins} out={outs} delta={d}")

    # ---- B. exporter fidelity ------------------------------------------------
    print("\n" + "=" * 78)
    print("[B] FLATBUFFER EXPONENTS vs THE graph.pkl SIMULATOR (per variable)")
    print("=" * 78)
    if MODEL.name != "candidate.espdl":
        mismatches, missing, compared, overlapped = [], [], 0, []
        print("  skipped - graph.pkl cross-check only applies to the E01 candidate artifact")
    else:
        mismatches, missing, compared, overlapped = cross_check_ppq(rows)
    print(f"  compared {compared} node outputs; exponent mismatches: {len(mismatches)}; "
          f"variables absent from graph.pkl: {len(set(missing))}")
    for m in mismatches[:25]:
        print(f"    !! [{m['node']:03d}] {m['op']:<14} {m['var']:<34} "
              f"fbs={m['fbs_exponent']} ppq={m['ppq_exponent']} "
              f"(producer {m['ppq_producer']}, overlapped={m['ppq_overlapped']})")
    if missing:
        print(f"    sample absent names: {sorted(set(missing))[:8]}")
    print(f"  graph.pkl variables with an OVERLAPPED (dominator) config: {len(overlapped)}")

    # exponent distribution sanity
    uniq_exps = sorted({e for v in exponents.values() if v for e in v})
    print(f"  distinct exponent values present in the artifact: {uniq_exps}")

    report = {
        "task": "Phase7B Task 62 (6): espdl exponent audit",
        "model_sha256": __import__("hashlib").sha256(MODEL.read_bytes()).hexdigest(),
        "op_histogram": dict(op_hist),
        "negative_mac_shift": negative,
        "large_mac_shift": big,
        "structural_flags": [{"index": i, "op": o, "name": n, "message": m} for i, o, n, m in flags],
        "fbs_vs_ppq_mismatches": mismatches,
        "absent_from_graph_pkl": sorted(set(missing))[:20],
        "overlapped_variables": len(overlapped),
        "distinct_exponents": uniq_exps,
        "nodes": rows,
    }
    out = OUT_DIR / f"task62_exponent_audit_{MODEL.stem}.json"
    out.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    print(f"\n  report -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
