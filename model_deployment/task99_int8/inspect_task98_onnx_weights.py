import onnx
from onnx import numpy_helper
import numpy as np

model = onnx.load("model_deployment/task99_int8/mobilenet_v3_task98_raw.onnx")
inits = {i.name: numpy_helper.to_array(i) for i in model.graph.initializer}
nodes = {n.name: n for n in model.graph.node}

print(f"Total initializers: {len(inits)}")

# Inspect Conv 508 and related nodes
for n in ["node_Conv_506", "node_Conv_508", "node_conv2d_2", "node_conv2d_3", "node_Conv_510", "node_linear", "node_linear_1"]:
    if n in nodes:
        node = nodes[n]
        w_name = node.input[1]
        w = inits[w_name]
        b_name = node.input[2] if len(node.input) > 2 else None
        b = inits[b_name] if b_name and b_name in inits else None
        print(f"\nNode {n} ({node.op_type}):")
        print(f"  Weight {w_name}: shape {w.shape}, min {w.min():.4f}, max {w.max():.4f}, abs_max {np.abs(w).max():.4f}, std {w.std():.4f}")
        if b is not None:
            print(f"  Bias {b_name}: shape {b.shape}, min {b.min():.4f}, max {b.max():.4f}, abs_max {np.abs(b).max():.4f}")

# Check all Conv layers for outlier ratios (max / median across channels)
print("\n--- Conv Weight Channel Dynamic Range Check ---")
conv_stats = []
for n, node in nodes.items():
    if node.op_type in ("Conv", "Gemm"):
        w = inits[node.input[1]]
        C = w.shape[0]
        per_ch_max = np.abs(w.reshape(C, -1)).max(1)
        med = np.median(per_ch_max)
        ratio = per_ch_max.max() / max(med, 1e-6)
        conv_stats.append((n, node.op_type, w.shape, float(per_ch_max.max()), float(ratio)))

conv_stats.sort(key=lambda x: x[4], reverse=True)
print("Top 10 Conv/Gemm by per-channel max/median ratio:")
for name, op_type, shp, w_max, ratio in conv_stats[:10]:
    print(f"  {name:<20} {op_type:<6} {str(shp):<18} abs_max: {w_max:.4f}, ratio: {ratio:.2f}")
