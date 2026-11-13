import sys
from pathlib import Path
import numpy as np
import torch
sys.path.insert(0, str(Path(__file__).resolve().parent))
import task82_lib as L
from esp_ppq.executor import TorchExecutor
from esp_ppq.IR import QuantableGraph, GraphReplacer

name = sys.argv[1] if len(sys.argv) > 1 else "P1_ptq_eq508"
import sweep
graph, _ = L.quantize(dict(sweep.CONFIGS[name]), L.TASK_DIR / "sweep" / (name + "_trace"))
ex = TorchExecutor(graph=graph, device="cpu")
ops = [op for op in graph.operations.values()]
outs = [op.outputs[0].name for op in ops]
samples = L.c.manifest_samples("val")[::20]
qg = QuantableGraph(GraphReplacer(graph))
acc = {n: [] for n in outs}
for s in samples:
    x = L.c.load_image(s)
    q = ex.forward(x, output_names=outs)
    qg.dequantize_graph()
    f = ex.forward(x, output_names=outs)
    qg.restore_quantize_state()
    for n, a, b in zip(outs, q, f):
        a = a.flatten().double(); b = b.flatten().double()
        cos = float(torch.nn.functional.cosine_similarity(a, b, dim=0)) if b.norm() > 0 else float("nan")
        acc[n].append(cos)
for op, n in zip(ops, outs):
    cfg = op.config.output_quantization_config[0] if hasattr(op, "config") else None
    sc = float(cfg.scale) if cfg is not None and cfg.scale is not None else float("nan")
    print(f"{op.name:26s} {op.type:18s} cos={np.nanmean(acc[n]):.4f} out_scale=2^{np.log2(sc):.0f}")
