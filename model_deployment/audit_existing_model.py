"""
ESP-DL Model Audit
=================

Audit the existing MobileNetV3-Small ONNX model and previous quantization attempts.
"""

import sys
import os
import onnx
import numpy as np
import json

# Set UTF-8 encoding
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

print("=" * 70)
print("ESP-DL MODEL AUDIT")
print("=" * 70)

# =============================================================================
# CONFIGURATION
# =============================================================================
ONNX_PATH = "mobilenet_v3_small.onnx"
ESPDL_W8A8_PATH = "model_deployment/espdl_output/cotton_disease_espdl.espdl"
ESPDL_W8A16_PATH = "model_deployment/espdl_w8a16_output/cotton_disease_espdl_w8a16.espdl"

# =============================================================================
# STEP 1: Verify ESP-PPQ and ESP-DL Versions
# =============================================================================
print("\n[1] Checking ESP-PPQ and ESP-DL versions...")

try:
    import esp_ppq
    print(f"  ESP-PPQ version: {esp_ppq.__version__}")
except:
    print(f"  ESP-PPQ version: Unknown")

try:
    from esp_ppq import TargetPlatform
    print(f"  TargetPlatform available: Yes")
    print(f"  Available platforms:")
    for attr in dir(TargetPlatform):
        if not attr.startswith('_'):
            print(f"    - {attr}: {getattr(TargetPlatform, attr)}")
except:
    print(f"  TargetPlatform: Not available")

# =============================================================================
# STEP 2: Audit ONNX Model
# =============================================================================
print("\n[2] Auditing ONNX model...")

onnx_model = onnx.load(ONNX_PATH)
print(f"  ONNX opset: {onnx_model.opset_import[0].version}")
print(f"  Producer: {onnx_model.producer_name}")
print(f"  Producer version: {onnx_model.producer_version}")

# Count operators
op_types = {}
for node in onnx_model.graph.node:
    op_type = node.op_type
    op_types[op_type] = op_types.get(op_type, 0) + 1

print(f"\n  Operator types ({len(op_types)} unique):")
for op_type, count in sorted(op_types.items(), key=lambda x: -x[1]):
    print(f"    {op_type}: {count}")

# Check input/output
print(f"\n  Inputs:")
for inp in onnx_model.graph.input:
    print(f"    {inp.name}: {[d.dim_value for d in inp.type.tensor_type.shape.dim]}")

print(f"\n  Outputs:")
for out in onnx_model.graph.output:
    print(f"    {out.name}: {[d.dim_value for d in out.type.tensor_type.shape.dim]}")

# Check initializers
print(f"\n  Initializers: {len(onnx_model.graph.initializer)}")

# Check initializer dtypes
init_dtypes = {}
for init in onnx_model.graph.initializer:
    dtype = init.data_type
    dtype_name = onnx.TensorProto.DataType.Name(dtype)
    init_dtypes[dtype_name] = init_dtypes.get(dtype_name, 0) + 1

print(f"  Initializer dtypes:")
for dtype, count in init_dtypes.items():
    print(f"    {dtype}: {count}")

# =============================================================================
# STEP 3: Inspect Grouped/Depthwise Convolutions
# =============================================================================
print("\n[3] Inspecting convolution attributes...")

for node in onnx_model.graph.node:
    if node.op_type == 'Conv':
        group = None
        pads = None
        strides = None
        dilations = None
        
        for attr in node.attribute:
            if attr.name == 'group':
                group = attr.i
            elif attr.name == 'pads':
                pads = attr.ints
            elif attr.name == 'strides':
                strides = attr.ints
            elif attr.name == 'dilations':
                dilations = attr.ints
        
        if group is not None:
            conv_type = "Depthwise" if group > 1 else "Standard"
            print(f"  {node.name}: {conv_type}, group={group}")

# =============================================================================
# STEP 4: Check Existing ESP-DL Files
# =============================================================================
print("\n[4] Checking existing ESP-DL files...")

if os.path.exists(ESPDL_W8A8_PATH):
    size = os.path.getsize(ESPDL_W8A8_PATH)
    print(f"  W8A8 model: {size:,} bytes ({size/1024/1024:.2f} MB)")
    
    # Check for .info file
    info_path = ESPDL_W8A8_PATH.replace('.espdl', '.info')
    if os.path.exists(info_path):
        print(f"  W8A8 .info file: Exists")
    else:
        print(f"  W8A8 .info file: Not found")
    
    # Check for .json file
    json_path = ESPDL_W8A8_PATH.replace('.espdl', '.json')
    if os.path.exists(json_path):
        print(f"  W8A8 .json file: Exists")
        with open(json_path, 'r') as f:
            info = json.load(f)
            print(f"    Keys: {list(info.keys())}")
    else:
        print(f"  W8A8 .json file: Not found")
else:
    print(f"  W8A8 model: Not found")

if os.path.exists(ESPDL_W8A16_PATH):
    size = os.path.getsize(ESPDL_W8A16_PATH)
    print(f"  W8A16 model: {size:,} bytes ({size/1024/1024:.2f} MB)")
    
    # Check for .info file
    info_path = ESPDL_W8A16_PATH.replace('.espdl', '.info')
    if os.path.exists(info_path):
        print(f"  W8A16 .info file: Exists")
    else:
        print(f"  W8A16 .info file: Not found")
    
    # Check for .json file
    json_path = ESPDL_W8A16_PATH.replace('.espdl', '.json')
    if os.path.exists(json_path):
        print(f"  W8A16 .json file: Exists")
        with open(json_path, 'r') as f:
            info = json.load(f)
            print(f"    Keys: {list(info.keys())}")
    else:
        print(f"  W8A16 .json file: Not found")
else:
    print(f"  W8A16 model: Not found")

# =============================================================================
# STEP 5: Load and Inspect W8A16 .info File
# =============================================================================
print("\n[5] Inspecting W8A16 .info file...")

info_path = ESPDL_W8A16_PATH.replace('.espdl', '.info')
if os.path.exists(info_path):
    with open(info_path, 'r') as f:
        content = f.read()
        lines = content.split('\n')
        print(f"  Total lines: {len(lines)}")
        print(f"  First 20 lines:")
        for line in lines[:20]:
            print(f"    {line}")
else:
    print(f"  .info file not found")

# =============================================================================
# STEP 6: Summary
# =============================================================================
print("\n[6] Summary")
print(f"  ONNX model: {ONNX_PATH}")
print(f"  ONNX opset: {onnx_model.opset_import[0].version}")
print(f"  Operator types: {len(op_types)}")
print(f"  Total operators: {sum(op_types.values())}")
print(f"  Initializers: {len(onnx_model.graph.initializer)}")
print(f"  W8A8 model: {'Exists' if os.path.exists(ESPDL_W8A8_PATH) else 'Not found'}")
print(f"  W8A16 model: {'Exists' if os.path.exists(ESPDL_W8A16_PATH) else 'Not found'}")

print("\n" + "=" * 70)
print("AUDIT COMPLETE")
print("=" * 70)
