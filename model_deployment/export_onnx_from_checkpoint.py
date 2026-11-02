"""
Export ONNX from PyTorch Checkpoint
====================================

This script:
1. Loads the valid PyTorch checkpoint
2. Exports to ONNX format
3. Verifies ONNX validity
"""

import torch
import torch.nn as nn
import torchvision.models as models
import onnx
import json

print("=" * 70)
print("EXPORTING ONNX FROM PYTORCH CHECKPOINT")
print("=" * 70)

# Load checkpoint
CHECKPOINT_PATH = "mobilenet_v3_small_best.pt"
CLASS_MAPPING_PATH = "datasets/metadata/class_mapping.json"

print(f"\n[1] Loading checkpoint: {CHECKPOINT_PATH}")
checkpoint = torch.load(CHECKPOINT_PATH, map_location='cpu', weights_only=False)
print(f"  Epoch: {checkpoint['epoch']}")
print(f"  Val Acc: {checkpoint['val_acc']:.4f}")
print(f"  Keys: {list(checkpoint.keys())}")

# Load class mapping
with open(CLASS_MAPPING_PATH, 'r') as f:
    class_mapping = json.load(f)
print(f"  Classes: {class_mapping}")

# Reconstruct model
print("\n[2] Reconstructing MobileNetV3-Small...")
model = models.mobilenet_v3_small(weights=None)
model.classifier = nn.Sequential(
    nn.Linear(576, 1024),
    nn.Hardswish(),
    nn.Dropout(p=0.2),
    nn.Linear(1024, 5)
)
model.load_state_dict(checkpoint['model_state_dict'], strict=True)
model.eval()
print(f"  Parameters: {sum(p.numel() for p in model.parameters()):,}")

# Export to ONNX
print("\n[3] Exporting to ONNX...")
dummy_input = torch.randn(1, 3, 224, 224)
torch.onnx.export(
    model, dummy_input, "mobilenet_v3_small.onnx",
    export_params=True, opset_version=17,
    do_constant_folding=True,
    input_names=['input'], output_names=['output'],
    dynamic_axes={'input': {0: 'batch_size'}, 'output': {0: 'batch_size'}},
    verbose=False
)

# Verify ONNX
print("\n[4] Verifying ONNX...")
onnx_model = onnx.load("mobilenet_v3_small.onnx")
onnx.checker.check_model(onnx_model)
print("  [OK] ONNX model is valid")

print("\n" + "=" * 70)
print("ONNX EXPORT COMPLETE")
print("=" * 70)
print("Output: mobilenet_v3_small.onnx")
print("\nNext: Run ONNX evaluation on 207 test images")
