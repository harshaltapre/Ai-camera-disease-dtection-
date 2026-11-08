"""Task 62 (6): compare the embedded test vectors of pre-fix E01 and E01_shift_fixed.

Both artifacts carry one test input plus its ground truth, produced by the same
exporter on the same validation image. If the input bytes are identical, the pair of
ground truths is a pure PC-side A/B of the exponent repair, and running either model
against its own vector on the device isolates the shift fix as the divergence source.
"""

import hashlib
import struct
import sys
from pathlib import Path

import numpy as np
from esp_ppq.parser.espdl.FlatBuffers.Dl.Model import Model

ROOT = Path(r"D:\Student Projects\Plant_Disease_Identifier -loacal")
A = ROOT / "model_deployment/phase7b_task3/experiments/E01_kl_eq_tqt_100/candidate.espdl"
B = ROOT / "model_deployment/phase7b_task3b/E01_shift_fixed/candidate.espdl"


def graph(path):
    data = path.read_bytes()
    assert data[:4] == b"EDL2"
    mode, _size = struct.unpack_from("<II", data, 4)
    assert mode == 0
    return data, Model.GetRootAs(data, 16).Graph()


def raw_of(tensor):
    out = bytearray()
    for i in range(tensor.RawDataLength()):
        out.extend(tensor.RawData(i).Bytes())
    return bytes(out)


def summarize(label, path):
    data, g = graph(path)
    ti, to = g.TestInputsValue(0), g.TestOutputsValue(0)
    in_bytes = raw_of(ti)
    out_bytes = raw_of(to)
    n = int(np.prod([ti.Dims(i) for i in range(ti.DimsLength())]))
    int8 = [v - 256 if v > 127 else v for v in out_bytes[:5]]
    print(f"{label}: file_sha={hashlib.sha256(data).hexdigest()[:16]} "
          f"input_dims={[ti.Dims(i) for i in range(ti.DimsLength())]} "
          f"input_sha={hashlib.sha256(in_bytes[:n]).hexdigest()[:16]} gt_int8={int8} "
          f"in_exp={[ti.Exponents(i) for i in range(ti.ExponentsLength())]} "
          f"out_exp={[to.Exponents(i) for i in range(to.ExponentsLength())]}")
    return in_bytes[:n], int8


a_in, a_gt = summarize("pre-fix E01 ", A)
b_in, b_gt = summarize("E01_shift_fixed", B)
same = a_in == b_in
print(f"\nsame embedded input bytes: {same}")
if not same:
    xa = np.frombuffer(a_in, dtype=np.uint8).astype(int)
    xb = np.frombuffer(b_in, dtype=np.uint8).astype(int)
    print(f"  identical bytes: {int((xa == xb).sum())}/{xa.size}, mean|diff|={np.abs(xa - xb).mean():.3f}")
print(f"ground truth: pre-fix={a_gt}  fixed={b_gt}  delta={[x - y for x, y in zip(a_gt, b_gt)]}")

# PC-side emulation of the pre-fix graph on the same tensor, to check that artifact is
# self-consistent too (so a device result against either vector is a fair test).
sys.path.insert(0, str(ROOT / "model_deployment" / "phase7b_task3"))
import pickle  # noqa: E402

import torch  # noqa: E402
from common import restore_graph_links  # noqa: E402
from esp_ppq.executor import TorchExecutor  # noqa: E402
from esp_ppq.quantization.qfunction.linear import PPQLinearQuant_toInt  # noqa: E402

for label, espdl, pkl in (("pre-fix E01", A, A.parent / "graph.pkl"),
                          ("E01_shift_fixed", B, B.parent / "graph.pkl")):
    with open(pkl, "rb") as f:
        pg = restore_graph_links(pickle.load(f))
    in_var = list(pg.inputs.values())[0]
    out_var = list(pg.outputs.values())[0]
    in_cfg = in_var.dest_ops[0].config.input_quantization_config[0]
    out_cfg = out_var.source_op.config.output_quantization_config[0]
    in_scale = float(np.asarray(in_cfg.scale.detach().cpu()).ravel()[0])
    _, gt = summarize("  vector for " + label, espdl)
    x = torch.from_numpy(np.frombuffer(a_in, dtype=np.int8).reshape(224, 224, 3)
                         .astype(np.float32).transpose(2, 0, 1)[np.newaxis] * in_scale)
    ex = TorchExecutor(graph=pg, device="cpu")
    with torch.no_grad():
        logits = ex.forward(x, output_names=["output"])[0].detach().cpu().numpy().ravel()
    pc = [int(v) for v in PPQLinearQuant_toInt(torch.from_numpy(logits.astype(np.float32)), out_cfg).ravel()]
    print(f"  {label}: PC on the embedded INT8 = {pc}  argmax={int(np.argmax(pc))}  "
          f"agrees with its own vector: {pc == gt}")

