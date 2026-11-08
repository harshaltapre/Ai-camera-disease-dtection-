"""Task 62 (6): emulate the ESP32-S3 kernel bias semantics on the PC and see
whether the device's wrong output is reproducible offline.

Evidence chain this tests:

  * dl_tie728_s8.S:325-329 (per-layer s8 conv) adds the int32 bias payload into
    the int32 accumulator with no scale correction, and ConvOpArgs carries only
    `bias_element` (dl_base_conv_args.hpp:413) - the bias tensor's exponent is
    never read on that path. So the device computes, for every Conv/Gemm,

        bias_effective = bias_int32_payload * 2 ** (data_exp + filter_exp)

  * ESP-PPQ's TorchExecutor instead uses the bias's OWN scale (2 ** bias_exp).
    Those two agree only while the artifact keeps the invariant
    bias_exp == data_exp + filter_exp.

  * audit_bias_scale_consistency.py found that invariant holds for all 54
    Conv/Gemm of the production model (which passes model->test() on hardware)
    and of pre-fix E01, but is broken by exactly the two nodes that
    fix_e01_shifts.py edited: node_conv2d_3 (delta +6) and node_conv2d_14
    (delta +17).

This script feeds the model's own embedded test input to the PC simulator, but
with the bias payload reinterpreted the way the kernels reinterpret it, and
ablates each of the two nodes separately. It writes only a report here.
"""

import hashlib
import json
import pickle
import struct
import sys
from pathlib import Path

import numpy as np
import torch

ROOT = Path(r"D:\Student Projects\Plant_Disease_Identifier -loacal")
sys.path.insert(0, str(ROOT / "model_deployment" / "phase7b_task3"))

from common import restore_graph_links, set_deterministic  # noqa: E402

from esp_ppq.executor import TorchExecutor  # noqa: E402
from esp_ppq.parser.espdl.FlatBuffers.Dl.Model import Model  # noqa: E402
from esp_ppq.quantization.qfunction.linear import PPQLinearQuant_toInt  # noqa: E402

MODEL = ROOT / "model_deployment/phase7b_task3b/E01_shift_fixed/candidate.espdl"
GRAPH = ROOT / "model_deployment/phase7b_task3b/E01_shift_fixed/graph.pkl"
OUT_DIR = Path(__file__).resolve().parent

CONV_LIKE = {"Conv", "Gemm", "MatMul"}
# firmware/esp32/espdl_diag_61/diag_61_run1.log:187-193
DEVICE_INFER = [-2, 127, -128, -128, -3]
DEVICE_GT = [127, -57, -128, -105, -56]


def flatbuffer(path):
    data = path.read_bytes()
    assert data[:4] == b"EDL2", data[:4]
    mode, size = struct.unpack_from("<II", data, 4)
    assert mode == 0, f"encrypted model ({mode}) is not handled"
    return Model.GetRootAs(data, 16).Graph()


def raw_of(tensor):
    buf = bytearray()
    for i in range(tensor.RawDataLength()):
        buf.extend(tensor.RawData(i).Bytes())
    return bytes(buf)


def exp_of(obj):
    e = [obj.Exponents(i) for i in range(obj.ExponentsLength())]
    return int(e[0]) if e else None


def conv_bias_facts(graph):
    """Per Conv/Gemm: the int32 bias payload and the exponent triple, as the
    artifact records them."""
    exponents = {}
    initializers = {}
    for i in range(graph.ValueInfoLength()):
        vi = graph.ValueInfo(i)
        exponents[vi.Name().decode()] = exp_of(vi)
    for i in range(graph.InitializerLength()):
        t = graph.Initializer(i)
        exponents[t.Name().decode()] = exp_of(t)
        initializers[t.Name().decode()] = t

    rows = []
    for i in range(graph.NodeLength()):
        node = graph.Node(i)
        op = node.OpType().decode() if node.OpType() else "?"
        if op not in CONV_LIKE:
            continue
        ins = [node.Input(j).decode() for j in range(node.InputLength())]
        if len(ins) < 3 or ins[2] not in initializers:
            continue
        t = initializers[ins[2]]
        if t.DataType() != 6:  # only an INT32 bias payload is added into the accumulator
            continue
        n = int(np.prod([t.Dims(j) for j in range(t.DimsLength())]) or 0)
        payload = np.frombuffer(raw_of(t)[: n * 4], dtype="<i4").astype(np.int64)
        rows.append({
            "index": i,
            "op": op,
            "name": node.Name().decode() if node.Name() else "",
            "data": ins[0], "filter": ins[1], "bias": ins[2],
            "data_exp": exponents.get(ins[0]), "filter_exp": exponents.get(ins[1]),
            "bias_exp": exponents.get(ins[2]),
            "payload": payload,
        })
    for r in rows:
        r["delta"] = (r["data_exp"] + r["filter_exp"] - r["bias_exp"])
    return rows


def run(ppq_graph, x_nchw):
    executor = TorchExecutor(graph=ppq_graph, device="cpu")
    out = executor.forward(inputs=x_nchw)[0]
    arr = out.detach().cpu().numpy().ravel()
    out_var = list(ppq_graph.outputs.values())[0]
    cfg = out_var.source_op.config.output_quantization_config[0]
    q = PPQLinearQuant_toInt(torch.from_numpy(arr.astype(np.float32)), cfg)
    return np.clip(q.detach().cpu().numpy().ravel(), -128, 127).astype(np.int8).tolist(), arr


def main():
    set_deterministic(0)
    fbs = flatbuffer(MODEL)
    rows = conv_bias_facts(fbs)
    bad = [r for r in rows if r["delta"] != 0]
    print("=" * 78)
    print("ARTIFACT BIAS FACTS (device reinterpretation)")
    print("=" * 78)
    print(f"  Conv/Gemm with an int32 bias operand: {len(rows)}   delta != 0: {len(bad)}")
    for r in rows:
        if r["delta"] != 0:
            dev = r["payload"] * (2.0 ** (r["data_exp"] + r["filter_exp"]))
            own = r["payload"] * (2.0 ** r["bias_exp"])
            print(f"  [{r['index']:03d}] {r['name']:<18} {r['bias']}")
            print(f"       data={r['data_exp']} filter={r['filter_exp']} bias_exp={r['bias_exp']} delta={r['delta']:+d}")
            print(f"       payload range [{r['payload'].min()}, {r['payload'].max()}]  "
                  f"on-rails={int(np.count_nonzero((np.abs(r['payload']) == 2 ** 19) | (r['payload'] == 2 ** 19 - 1)))}/{len(r['payload'])}")
            print(f"       PC reads bias as {own.min():.6f}..{own.max():.6f}; "
                  f"kernels get {dev.min():.6f}..{dev.max():.6f}")

    # embedded test input, exactly as the device feeds it
    t = fbs.TestInputsValue(0)
    dims = [t.Dims(i) for i in range(t.DimsLength())]
    n = int(np.prod(dims))
    emb_in = np.frombuffer(raw_of(t)[:n], dtype=np.int8)
    in_exp = exp_of(t) if exp_of(t) is not None else exp_of(fbs.Input(0))
    # The embedded tensor is [1, H, W, C]; the simulator wants [1, C, H, W].
    h, w, c = dims[-3:]
    nhwc = emb_in.reshape(h, w, c).astype(np.float32) * (2.0 ** in_exp)
    x_nchw = torch.from_numpy(np.transpose(nhwc, (2, 0, 1))[np.newaxis].copy())
    print(f"\n  embedded input exp={in_exp} dims={dims} -> simulator input {tuple(x_nchw.shape)}")

    results = {}

    print("\n" + "=" * 78)
    print("SIMULATION")
    print("=" * 78)
    for tag, targets in (("baseline (PC semantics)", []),
                         ("device semantics: both edited nodes", bad),
                         ("device semantics: conv2d_3 only", [r for r in bad if "conv2d_3" in r["name"]]),
                         ("device semantics: conv2d_14 only", [r for r in bad if "conv2d_14" in r["name"]])):
        with open(GRAPH, "rb") as f:
            g = restore_graph_links(pickle.load(f))
        for r in targets:
            var = g.variables[r["bias"]]
            dev = r["payload"] * (2.0 ** (r["data_exp"] + r["filter_exp"]))
            var.value = torch.from_numpy(dev.astype(np.float32))
        vec, raw = run(g, x_nchw)
        results[tag] = {"int8": vec, "float": [float(v) for v in raw[:6]]}
        print(f"  {tag:<40} -> int8 {vec}")
        print(f"      float logits {np.round(raw[:5], 4).tolist()}")

    print(f"\n  embedded ground truth (what test() expects) = {DEVICE_GT}")
    print(f"  hardware S5 infer (diag_61_run1.log:191)     = {DEVICE_INFER}")
    verdict = {}
    for tag, res in results.items():
        verdict[tag] = {
            "matches_pc_gt": res["int8"] == DEVICE_GT,
            "matches_device_infer": res["int8"] == DEVICE_INFER,
        }
        print(f"  {tag:<40} matches PC GT={verdict[tag]['matches_pc_gt']} "
              f"matches DEVICE infer={verdict[tag]['matches_device_infer']}")

    out = OUT_DIR / "task62_device_bias_emulation.json"
    out.write_text(json.dumps({
        "model": str(MODEL), "model_sha256": hashlib.sha256(MODEL.read_bytes()).hexdigest(),
        "device_infer_from_log": DEVICE_INFER, "embedded_gt": DEVICE_GT,
        "inconsistent_nodes": [{k: (v.tolist() if isinstance(v, np.ndarray) else v)
                                for k, v in r.items()} for r in bad],
        "results": results, "verdict": verdict,
    }, indent=2, default=str), encoding="utf-8")
    print(f"\n  report -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
