import sys
from pathlib import Path
import numpy as np
import torch
import json

ROOT = Path(r"d:\Student Projects\Plant_Disease_Identifier -loacal")
sys.path.insert(0, str(ROOT / "model_deployment" / "phase7b_task3"))
import common as c

sys.path.insert(0, str(ROOT / "model_deployment" / "phase7h_task82"))
import task82_lib as L
from esp_ppq.executor import TorchExecutor
from esp_ppq.IR import QuantableGraph, GraphReplacer

# 1. Load E01
import pickle
e01_pkl = ROOT / "model_deployment" / "phase7b_task3" / "experiments" / "E01_kl_eq_tqt_100" / "graph.pkl"
g_e01 = c.restore_graph_links(pickle.load(open(e01_pkl, "rb")))
ex_e01 = TorchExecutor(graph=g_e01, device="cpu")

# 2. Load T1 (TQT candidate)
import sweep
g_t1, _ = L.quantize(dict(sweep.CONFIGS["T1_tqt_eq508"]), ROOT / "model_deployment" / "phase7h_task82" / "eval_tmp")
ex_t1 = TorchExecutor(graph=g_t1, device="cpu")

# Choose representative validation samples
samples = c.manifest_samples("val")[::10] # 21 samples across classes
ops_to_trace = [
    "node_Conv_506", "n0", "node_Conv_508", "node_relu",
    "node_conv2d_2", "node_conv2d_3", "node_Conv_510",
    "node_Conv_512", "node_Conv_514", "node_Conv_516",
    "node_Conv_524", "node_Conv_526", "node_conv2d_13", "node_conv2d_14", "node_Conv_528",
    "node_Conv_568", "node_Conv_572", "node_linear", "node_linear_1"
]

out_names = [op_name for op_name in ops_to_trace if op_name in g_t1.operations]
var_names = [g_t1.operations[op_name].outputs[0].name for op_name in out_names]

# Get FP32 reference activations
qg_t1 = QuantableGraph(GraphReplacer(g_t1))
qg_t1.dequantize_graph()
fp32_acts = {v: [] for v in var_names}
for s in samples:
    outs = ex_t1.forward(c.load_image(s), output_names=var_names)
    for v, out in zip(var_names, outs):
        fp32_acts[v].append(out.detach().clone())
qg_t1.restore_quantize_state()

# Get T1 activations
t1_acts = {v: [] for v in var_names}
for s in samples:
    outs = ex_t1.forward(c.load_image(s), output_names=var_names)
    for v, out in zip(var_names, outs):
        t1_acts[v].append(out.detach().clone())

# Get E01 activations
e01_acts = {v: [] for v in var_names}
for s in samples:
    outs = ex_e01.forward(c.load_image(s), output_names=var_names)
    for v, out in zip(var_names, outs):
        e01_acts[v].append(out.detach().clone())

results = []
for op_name, v in zip(out_names, var_names):
    cos_e01_list, cos_t1_list = [], []
    for f, e, t in zip(fp32_acts[v], e01_acts[v], t1_acts[v]):
        f_vec = f.flatten().double()
        e_vec = e.flatten().double()
        t_vec = t.flatten().double()
        
        c_e = float(torch.nn.functional.cosine_similarity(e_vec, f_vec, dim=0)) if f_vec.norm() > 0 and e_vec.norm() > 0 else float("nan")
        c_t = float(torch.nn.functional.cosine_similarity(t_vec, f_vec, dim=0)) if f_vec.norm() > 0 and t_vec.norm() > 0 else float("nan")
        cos_e01_list.append(c_e)
        cos_t1_list.append(c_t)
    
    mean_cos_e01 = float(np.nanmean(cos_e01_list))
    mean_cos_t1 = float(np.nanmean(cos_t1_list))
    results.append({
        "op": op_name,
        "cos_e01": round(mean_cos_e01, 4),
        "cos_t1": round(mean_cos_t1, 4),
        "delta": round(mean_cos_t1 - mean_cos_e01, 4)
    })

print(f"{'Operator':18s} | {'E01 Cosine':12s} | {'T1 Cosine':12s} | {'Gain / Delta':12s}")
print("-" * 60)
for r in results:
    print(f"{r['op']:18s} | {r['cos_e01']:12.4f} | {r['cos_t1']:12.4f} | {r['delta']:+12.4f}")

out_file = ROOT / "model_deployment" / "phase7h_task82" / "artifacts" / "layerwise_cosine_comparison.json"
with open(out_file, "w") as f:
    json.dump(results, f, indent=2)
print("Saved to", out_file)
