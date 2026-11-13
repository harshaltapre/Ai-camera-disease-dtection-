import sys
from pathlib import Path
import numpy as np
import torch
sys.path.insert(0, str(Path(__file__).resolve().parent))
import task82_lib as L
import sweep
from esp_ppq.executor import TorchExecutor
from esp_ppq.IR import QuantableGraph, GraphReplacer

graph, _ = L.quantize(dict(sweep.CONFIGS["P1_ptq_eq508"]), L.TASK_DIR / "sweep" / "diag_act")
PROJ = ["node_Conv_510", "node_Conv_516", "node_Conv_528", "node_Conv_534", "node_Conv_546", "node_Conv_558", "node_Conv_570"]
ex = TorchExecutor(graph=graph, device="cpu")
qg = QuantableGraph(GraphReplacer(graph))
WB = {p: (graph.operations[p].inputs[1].value.detach().clone(), graph.operations[p].inputs[2].value.detach().clone()) for p in PROJ}
ins = list(dict.fromkeys(graph.operations[p].inputs[0].name for p in PROJ))
outs = [graph.operations[p].outputs[0].name for p in PROJ]
names = list(dict.fromkeys(ins + outs))
samples = L.c.manifest_samples("val")[::25]
qg.dequantize_graph()
fp = {n: [ex.forward(L.c.load_image(s), output_names=[n])[0] for s in samples] for n in names}
qg.restore_quantize_state()
qt = {n: [ex.forward(L.c.load_image(s), output_names=[n])[0] for s in samples] for n in names}
for p in PROJ:
    op = graph.operations[p]
    i, o = op.inputs[0].name, op.outputs[0].name
    s_in = float(op.config.input_quantization_config[0].scale)
    w, b = WB[p]
    X = torch.cat(fp[i])  # N,C,H,W
    ch_absmax = X.abs().amax(dim=(0, 2, 3))
    ch_std = X.std(dim=(0, 2, 3))
    frac_sub_step = float((ch_std < s_in).float().mean())
    # input-quant only (its own scale), FP weights
    cs_inq, cs_qtin = [], []
    for xf, xq, yf in zip(fp[i], qt[i], fp[o]):
        xr = torch.clamp(torch.round(xf / s_in), -128, 127) * s_in
        y1 = torch.nn.functional.conv2d(xr, w, b)
        y2 = torch.nn.functional.conv2d(xq, w, b)
        cs_inq.append(float(torch.nn.functional.cosine_similarity(y1.flatten(), yf.flatten(), dim=0)))
        cs_qtin.append(float(torch.nn.functional.cosine_similarity(y2.flatten(), yf.flatten(), dim=0)))
    in_cos = np.mean([float(torch.nn.functional.cosine_similarity(a.flatten(), b_.flatten(), dim=0)) for a, b_ in zip(qt[i], fp[i])])
    print(f"{p:14s} in_exp={np.log2(s_in):.0f} ch_absmax[min/med/max]={ch_absmax.min():.3f}/{ch_absmax.median():.3f}/{ch_absmax.max():.3f} "
          f"ch_std<step={frac_sub_step*100:.0f}% | FPin->quant(in) out_cos={np.mean(cs_inq):.4f} | "
          f"quantized-upstream in cos={in_cos:.4f} -> out_cos={np.mean(cs_qtin):.4f}")
