import torch
import torch.nn as nn
from torchvision import models
import onnx
import hashlib

# 1. Load Task 98 Checkpoint
ckpt_path = "model_training/outputs/task98_finetune/mobilenet_v3_small_task98_best.pt"
ckpt = torch.load(ckpt_path, map_location="cpu", weights_only=False)
state_dict = ckpt['model_state_dict'] if 'model_state_dict' in ckpt else ckpt

model = models.mobilenet_v3_small(weights=None)
in_features = model.classifier[0].in_features
model.classifier = nn.Sequential(
    nn.Linear(in_features, 1024),
    nn.Hardswish(inplace=True),
    nn.Dropout(p=0.2),
    nn.Linear(1024, 5)
)
model.load_state_dict(state_dict, strict=True)
model.eval()

# 2. Export to ONNX
out_onnx = "model_deployment/task99_int8/mobilenet_v3_task98_raw.onnx"
dummy_input = torch.randn(1, 3, 224, 224)

# Test with opset 18 matching baseline
torch.onnx.export(
    model, dummy_input, out_onnx,
    export_params=True, opset_version=18,
    do_constant_folding=True,
    input_names=['input'], output_names=['output'],
    dynamic_axes={'input': {0: 'batch_size'}, 'output': {0: 'batch_size'}},
    verbose=False
)

print(f"Exported raw ONNX to {out_onnx}")
m = onnx.load(out_onnx)
onnx.checker.check_model(m)
print("ONNX checker passed!")
print(f"Total nodes in exported ONNX: {len(m.graph.node)}")
print("First 10 nodes:")
for n in m.graph.node[:10]:
    print(f"  {n.name} ({n.op_type}) -> in: {n.input}, out: {n.output}")
print("Last 5 nodes:")
for n in m.graph.node[-5:]:
    print(f"  {n.name} ({n.op_type}) -> in: {n.input}, out: {n.output}")
