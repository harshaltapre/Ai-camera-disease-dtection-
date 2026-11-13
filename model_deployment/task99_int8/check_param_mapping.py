import onnx
from onnx import numpy_helper
import torch
import torchvision.models as models
import numpy as np

# 1. Load ONNX initializers
onnx_model = onnx.load("mobilenet_v3_small.onnx")
onnx_inits = {i.name: numpy_helper.to_array(i) for i in onnx_model.graph.initializer}
print(f"ONNX Initializers count: {len(onnx_inits)}")

# 2. Load Task 98 checkpoint
ckpt = torch.load("model_training/outputs/task98_finetune/mobilenet_v3_small_task98_best.pt", map_location="cpu", weights_only=False)
state_dict = ckpt['model_state_dict'] if 'model_state_dict' in ckpt else ckpt
print(f"PyTorch State Dict keys count: {len(state_dict)}")

# Compare keys
pt_keys = set(state_dict.keys())
onnx_keys = set(onnx_inits.keys())

# Print mapping
print("\nSample state dict keys:")
for k in list(state_dict.keys())[:10]:
    print(f"  {k} -> shape {state_dict[k].shape}")

print("\nSample ONNX inits:")
for k in list(onnx_inits.keys())[:10]:
    print(f"  {k} -> shape {onnx_inits[k].shape}")

# Let's check which state_dict keys are in onnx_keys
matched = []
unmatched_pt = []
for k in state_dict.keys():
    if k in onnx_keys:
        matched.append(k)
    elif k + "_bias" in onnx_keys: # some convs might have merged bn or bias
        matched.append(k)
    else:
        unmatched_pt.append(k)

print(f"\nDirectly matched: {len(matched)} / {len(state_dict)}")
if unmatched_pt:
    print(f"Unmatched PyTorch keys ({len(unmatched_pt)}):", unmatched_pt[:10])

# Check ONNX keys not in state dict
unmatched_onnx = [k for k in onnx_keys if k not in state_dict]
print(f"ONNX keys not directly in PyTorch ({len(unmatched_onnx)}):", unmatched_onnx[:10])
