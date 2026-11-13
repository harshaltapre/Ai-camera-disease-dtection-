import sys
from pathlib import Path
import numpy as np
import torch
sys.path.insert(0, str(Path(__file__).resolve().parent))
import task82_lib as L
import sweep
from esp_ppq.executor import TorchExecutor
from esp_ppq.IR import QuantableGraph, GraphReplacer

graph, _ = L.quantize(dict(sweep.CONFIGS["P1_ptq_eq508"]), L.TASK_DIR / "sweep" / "diag_proj")
PROJ = ["node_Conv_510", "node_Conv_516", "node_Conv_522", "node_Conv_528", "node_Conv_534", "node_Conv_540",
        "node_Conv_546", "node_Conv_552", "node_Conv_558", "node_Conv_564", "node_Conv_570", "node_Conv_512", "node_Conv_524"]
ex = TorchExecutor(graph=graph, device="cpu")
qg = QuantableGraph(GraphReplacer(graph))
outs = [graph.operations[p].outputs[0].name for p in PROJ]
ins = [graph.operations[p].inputs[0].name for p in PROJ]
samples = L.c.manifest_samples("val")[::25]
WB = {p: (graph.operations[p].inputs[1].value.detach().clone(), graph.operations[p].inputs[2].value.detach().clone()) for p in PROJ}
qg.dequantize_graph()
names = list(dict.fromkeys(outs + ins))
fp = {n: [] for n in names}
for s in samples:
    r = ex.forward(L.c.load_image(s), output_names=names)
    for n, v in zip(names, r):
        fp[n].append(v)
qg.restore_quantize_state()
for p, o, i in zip(PROJ, outs, ins):
    op = graph.operations[p]
    w, b = WB[p]
    ws = float(op.config.input_quantization_config[1].scale)
    wq = torch.clamp(torch.round(w / ws), -128, 127) * ws
    wcos = float(torch.nn.functional.cosine_similarity(w.flatten(), wq.flatten(), dim=0))
    cmax = w.abs().reshape(w.shape[0], -1).amax(1)
    ch_dead = int((cmax < ws / 2).sum())
    os_ = float(L.output_cfg_dom(op).scale)
    y = torch.cat([t.flatten() for t in fp[o]])
    clip = float(((y > 127 * os_) | (y < -128 * os_)).float().mean() * 100)
    # FP input -> quantized weights only (no act quant) output cos
    xs = fp[i]
    yc = []
    for x, yy in zip(xs, fp[o]):
        yw = torch.nn.functional.conv2d(x, wq, b)
        yc.append(float(torch.nn.functional.cosine_similarity(yw.flatten(), yy.flatten(), dim=0)))
    print(f"{p:15s} w_cos={wcos:.4f} wq_only_out_cos={np.mean(yc):.4f} dead_out_ch={ch_dead}/{w.shape[0]} "
          f"w_max/med={float(cmax.max()/cmax.median()):.1f} w_exp={np.log2(ws):.0f} "
          f"out_exp={np.log2(os_):.0f} |y|max={float(y.abs().max()):.2f} y_std={float(y.std()):.3f} clip%={clip:.2f}")
