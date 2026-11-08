"""Task 62 (6): bias-scale consistency audit of an ESP-DL per-tensor s8 artifact.

ESP-DL's ESP32-S3 (PIE_V1 / TIE728) s8 conv kernels add the int32 bias straight
into the int32 accumulator:

    dl/base/isa/tie728/dl_tie728_s8.S:325-329  tie728_s8_conv2d_bias
        EE.VLD.128.IP  bias_v, bias_ptr, 16
        EE.VADDS.S8    output_v, output_v, bias_v

No bias exponent is read anywhere on that path - ConvOpArgs only carries
`bias_element` (dl_base_conv_args.hpp:413) - so the kernel implicitly assumes

    bias_scale == input_scale * filter_scale      (i.e. bias_exp == in_exp + filter_exp)

ESP-PPQ's TorchExecutor does not make that assumption: it dequantizes the bias
with the bias's own scale, so a stale bias exponent is numerically correct on the
PC and wrong on the device. This script measures, per Conv/Gemm,

    delta = (in_exp + filter_exp) - bias_exp
    device bias = intended bias * 2**delta

Reads only.
"""

import struct
import sys
from pathlib import Path

from esp_ppq.parser.espdl.FlatBuffers.Dl.Model import Model

ROOT = Path(r"D:\Student Projects\Plant_Disease_Identifier -loacal")
OUT_DIR = Path(__file__).resolve().parent
CONV_LIKE = {"Conv", "Gemm", "MatMul"}


def graph_of(path):
    data = path.read_bytes()
    assert data[:4] == b"EDL2", data[:4]
    mode, size = struct.unpack_from("<II", data, 4)
    assert mode == 0, mode
    return Model.GetRootAs(data, 16).Graph()


def exp_list(obj):
    return [obj.Exponents(i) for i in range(obj.ExponentsLength())]


def single(exp):
    if not exp:
        return None
    uniq = sorted(set(int(v) for v in exp))
    return uniq[0] if len(uniq) == 1 else None  # per-channel: not this project's case


def audit(path):
    graph = graph_of(path)
    exps = {}
    for i in range(graph.ValueInfoLength()):
        vi = graph.ValueInfo(i)
        exps[vi.Name().decode()] = single(exp_list(vi))
    for i in range(graph.InitializerLength()):
        t = graph.Initializer(i)
        exps[t.Name().decode()] = single(exp_list(t))

    rows, bad = [], []
    for i in range(graph.NodeLength()):
        node = graph.Node(i)
        op = node.OpType().decode() if node.OpType() else "?"
        if op not in CONV_LIKE:
            continue
        name = node.Name().decode() if node.Name() else ""
        ins = [node.Input(j).decode() for j in range(node.InputLength())]
        outs = [node.Output(j).decode() for j in range(node.OutputLength())]
        e = [exps.get(n) for n in ins]
        row = {"index": i, "op": op, "name": name, "inputs": ins,
               "exponents": e, "output": outs[0] if outs else None,
               "output_exponent": exps.get(outs[0]) if outs else None}
        if len(ins) >= 3 and all(isinstance(x, int) for x in e[:3]):
            delta = e[0] + e[1] - e[2]
            row["bias_delta"] = delta
            if delta != 0:
                row["bias_error_factor"] = f"2**{delta} = {2 ** abs(delta)}x {'too large' if delta > 0 else 'too small'}"
                bad.append(row)
        else:
            row["bias_delta"] = None
        rows.append(row)

    print(f"\n{'=' * 78}\n{path.name}   sha256={__import__('hashlib').sha256(path.read_bytes()).hexdigest()[:16]}")
    print(f"{'=' * 78}")
    print(f"  Conv/Gemm/MatMul nodes: {len(rows)}   with a bias operand: "
          f"{sum(1 for r in rows if r['bias_delta'] is not None)}")
    deltas = sorted({r["bias_delta"] for r in rows if r["bias_delta"] is not None})
    print(f"  bias delta values present: {deltas}")
    print(f"  INCONSISTENT bias scales: {len(bad)}")
    for r in bad:
        print(f"    !! [{r['index']:03d}] {r['op']:<6} {r['name']:<20} "
              f"data={r['exponents'][0]} filter={r['exponents'][1]} -> acc_exp={r['exponents'][0] + r['exponents'][1]} "
              f"but bias_exp={r['exponents'][2]}  delta={r['bias_delta']:+d}  "
              f"bias is {r['bias_error_factor']}")
        print(f"           bias tensor: {r['inputs'][2]}   out: {r['output']} (exp {r['output_exponent']})")
    return {"artifact": str(path), "nodes": rows, "inconsistent": bad, "delta_values": deltas}


def main():
    args = sys.argv[1:] or [
        "model_deployment/phase7b_task3b/E01_shift_fixed/candidate.espdl",
        "model_deployment/phase7b_task3/experiments/E01_kl_eq_tqt_100/candidate.espdl",
        "model_deployment/baseline_w8a8_optimized/cotton_disease_espdl_w8a8_optimized.espdl",
    ]
    reports = []
    for a in args:
        reports.append(audit(ROOT / a))
    out = OUT_DIR / "task62_bias_scale_consistency.json"
    out.write_text(__import__("json").dumps(reports, indent=2, default=str), encoding="utf-8")
    print(f"\n  report -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
