"""Task 62 (6): differential exponent analysis.

cotton_disease_espdl_w8a8_optimized.espdl passes model->test() bit-exactly on this
same ESP32-S3 toolchain (espdl_inference/capture_stdout.txt, 2026-11-03 20:03, built
12:54 that day - i.e. compiled AFTER the local TIE728 negative-mac-shift patch), even
though two of its convs have mac_shift = -10 and -17. E01_shift_fixed, which differs
from it only through the exponent repair, fails. So the device-visible delta between
those two artifacts is the suspect list.

Aligns nodes by name and reports every exponent difference, plus the resulting
mac_shift change per Conv/Gemm.
"""

import struct
import sys
from pathlib import Path

from esp_ppq.parser.espdl.FlatBuffers.Dl.Model import Model

ROOT = Path(r"D:\Student Projects\Plant_Disease_Identifier -loacal")
PASSING = ROOT / "model_deployment/espdl_w8a8_optimized_output/cotton_disease_espdl_w8a8_optimized.espdl"
FAILING = ROOT / "model_deployment/phase7b_task3b/E01_shift_fixed/candidate.espdl"


def load(path):
    data = path.read_bytes()
    assert data[:4] == b"EDL2", data[:4]
    mode, _size = struct.unpack_from("<II", data, 4)
    assert mode == 0
    return Model.GetRootAs(data, 16).Graph()


def exps_of(value_info):
    return [value_info.Exponents(i) for i in range(value_info.ExponentsLength())]


def collect(graph):
    exp = {}
    for getter, length in ((graph.Input, graph.InputLength()), (graph.Output, graph.OutputLength()),
                           (graph.ValueInfo, graph.ValueInfoLength()),
                           (graph.Initializer, graph.InitializerLength())):
        for i in range(length):
            vi = getter(i)
            exp[vi.Name().decode()] = exps_of(vi)
    nodes = []
    for i in range(graph.NodeLength()):
        n = graph.Node(i)
        nodes.append({
            "index": i,
            "op": n.OpType().decode(),
            "name": n.Name().decode() if n.Name() else "",
            "inputs": [n.Input(j).decode() for j in range(n.InputLength())],
            "outputs": [n.Output(j).decode() for j in range(n.OutputLength())],
        })
    return exp, nodes


def one(values):
    if not values:
        return None
    return values[0] if len(set(values)) == 1 else f"pc{sorted(set(values))[:3]}"


def main():
    args = [Path(a) if Path(a).is_absolute() else ROOT / a for a in sys.argv[1:3]]
    path_a, path_b = (args if len(args) == 2 else (PASSING, FAILING))
    print(f"A (reference) : {path_a.name}\nB (subject)   : {path_b.name}")
    exp_a, nodes_a = collect(load(path_a))
    exp_b, nodes_b = collect(load(path_b))
    print(f"passing : {path_a.name} nodes={len(nodes_a)} named tensors={len(exp_a)}")
    print(f"failing : {path_b.name} nodes={len(nodes_b)} named tensors={len(exp_b)}")

    ops_a = [(n["op"], n["name"]) for n in nodes_a]
    ops_b = [(n["op"], n["name"]) for n in nodes_b]
    print(f"node sequence identical: {ops_a == ops_b}")
    if ops_a != ops_b:
        op_seq_a = [n["op"] for n in nodes_a]
        op_seq_b = [n["op"] for n in nodes_b]
        print(f"  op-type sequence identical: {op_seq_a == op_seq_b}")
        for i, (a, b) in enumerate(zip(op_seq_a, op_seq_b)):
            if a != b:
                print(f"    first op-type divergence at [{i:03d}]: passing={a} failing={b}")
                break
        for i, ((oa, na), (ob, nb)) in enumerate(zip(ops_a, ops_b)):
            if na != nb:
                print(f"    first name divergence at [{i:03d}]: passing={oa}/{na} failing={ob}/{nb}")
                break

    print("\ngraph io exponents:")
    for label, graph in (("passing", load(path_a)), ("failing", load(path_b))):
        for i in range(graph.InputLength()):
            vi = graph.Input(i)
            print(f"  {label} input  {vi.Name().decode()} {exps_of(vi)}")
        for i in range(graph.OutputLength()):
            vi = graph.Output(i)
            print(f"  {label} output {vi.Name().decode()} {exps_of(vi)}")

    print("\nmac_shift per Conv/Gemm (out - weight - data), passing vs failing:")
    def mac(graph_exp, node):
        ins = [one(graph_exp.get(v, [])) for v in node["inputs"]]
        outs = [one(graph_exp.get(v, [])) for v in node["outputs"]]
        if node["op"] not in {"Conv", "Gemm", "MatMul"}:
            return None, ins, outs
        if len(ins) < 2 or not outs:
            return None, ins, outs
        vals = [v for v in ins + outs if isinstance(v, int)]
        if len(vals) < 3 or not all(isinstance(v, int) for v in (ins[0], ins[1], outs[0])):
            return None, ins, outs
        # inputs are [data, weight, bias?]
        return outs[0] - ins[1] - ins[0], ins, outs

    changed = []
    for na, nb in zip(nodes_a, nodes_b):
        if na["op"] != nb["op"]:
            continue
        ma, ins_a, outs_a = mac(exp_a, na)
        mb, ins_b, outs_b = mac(exp_b, nb)
        if ma is None and mb is None:
            continue
        if ma != mb:
            changed.append((na["index"], na["op"], na["name"], ma, mb, ins_a, outs_a, ins_b, outs_b))
    print(f"  nodes whose mac_shift differs: {len(changed)}")
    for idx, op, name, ma, mb, ia, oa, ib, ob in changed:
        print(f"    [{idx:03d}] {op:<6} {name:<20} mac {str(ma):>5} -> {str(mb):>5}   "
              f"in {ia} out {oa}  ->  in {ib} out {ob}")

    print("\nall variable exponent differences (device-visible surface):")
    common = sorted(set(exp_a) & set(exp_b))
    diffs = [(k, one(exp_a[k]), one(exp_b[k])) for k in common if exp_a[k] != exp_b[k]]
    print(f"  common tensors: {len(common)}, differing: {len(diffs)}")
    activations = [d for d in diffs if not d[0].startswith(("node_", "weight"))]
    for k, a, b in diffs[:60]:
        print(f"    {k:<40} {str(a):>6} -> {str(b):>6}")
    if len(diffs) > 60:
        print(f"    ... {len(diffs) - 60} more")
    print(f"  only in passing: {len(set(exp_a) - set(exp_b))}, only in failing: {len(set(exp_b) - set(exp_a))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
