"""
ONNX Model Audit for ESP-DL Feasibility
========================================

This script inspects the original trained ONNX model to determine:
1. Architecture and classifier head structure
2. All operators and versions
3. Tensor shapes and types
4. Unsupported operators for ESP-DL
5. Whether the model contains trained weights

Target: MobileNetV3-Small for ESP32-S3 with ESP-DL
"""

import onnx
from onnx import numpy_helper
import numpy as np
import json

print("=" * 70)
print("ONNX MODEL AUDIT FOR ESP-DL FEASIBILITY")
print("=" * 70)

ONNX_PATH = "mobilenet_v3_small.onnx"

# =============================================================================
# STEP 1: Load and Verify ONNX Model
# =============================================================================
print("\n[1] Loading ONNX model...")
onnx_model = onnx.load(ONNX_PATH)
onnx.checker.check_model(onnx_model)
print("  [OK] ONNX model is valid")

# =============================================================================
# STEP 2: Input/Output Information
# =============================================================================
print("\n[2] Input/Output Information...")
graph = onnx_model.graph

print(f"  Inputs: {len(graph.input)}")
for inp in graph.input:
    shape = [d.dim_value for d in inp.type.tensor_type.shape.dim]
    dtype = inp.type.tensor_type.elem_type
    print(f"    {inp.name}: shape={shape}, dtype={dtype}")

print(f"\n  Outputs: {len(graph.output)}")
for out in graph.output:
    shape = [d.dim_value for d in out.type.tensor_type.shape.dim]
    dtype = out.type.tensor_type.elem_type
    print(f"    {out.name}: shape={shape}, dtype={dtype}")

# =============================================================================
# STEP 3: Operator Analysis
# =============================================================================
print("\n[3] Operator Analysis...")
opcodes = {}
for i in range(graph.node):
    node = graph.node[i]
    op_type = node.op_type
    opcodes[op_type] = opcodes.get(op_type, 0) + 1

print(f"  Total operators: {len(graph.node)}")
print(f"  Unique operator types: {len(opcodes)}")
print("\n  Operator breakdown:")
for op_name, count in sorted(opcodes.items(), key=lambda x: -x[1]):
    print(f"    {op_name}: {count}")

# =============================================================================
# STEP 4: Initializer (Weight) Analysis
# =============================================================================
print("\n[4] Weight/Initializer Analysis...")
initializers = graph.initializer
print(f"  Total initializers: {len(initializers)}")

# Check weight statistics
weight_stats = []
for init in initializers:
    arr = numpy_helper.to_array(init)
    weight_stats.append({
        'name': init.name,
        'shape': arr.shape,
        'mean': float(arr.mean()),
        'std': float(arr.std()),
        'min': float(arr.min()),
        'max': float(arr.max())
    })

print(f"\n  Sample weight tensors (first 10):")
for i, stat in enumerate(weight_stats[:10]):
    print(f"    {stat['name']}")
    print(f"      Shape: {stat['shape']}")
    print(f"      Mean: {stat['mean']:.6f}, Std: {stat['std']:.6f}")
    print(f"      Range: [{stat['min']:.6f}, {stat['max']:.6f}]")

# Check for classifier weights specifically
print(f"\n  Classifier layer weights:")
classifier_weights = [w for w in weight_stats if 'classifier' in w['name'].lower()]
for w in classifier_weights:
    print(f"    {w['name']}")
    print(f"      Shape: {w['shape']}")
    print(f"      Mean: {w['mean']:.6f}, Std: {w['std']:.6f}")

# =============================================================================
# STEP 5: ESP-DL Operator Compatibility Check
# =============================================================================
print("\n[5] ESP-DL Operator Compatibility Check...")

# ESP-DL supported operators (from official documentation)
ESP_DL_SUPPORTED = {
    'Conv',           # Convolution
    'Gemm',           # Fully Connected / Dense
    'HardSwish',      # HardSwish activation
    'Relu',           # ReLU activation
    'Relu6',          # ReLU6 activation
    'Add',            # Element-wise addition
    'Mul',            # Element-wise multiplication
    'Sub',            # Element-wise subtraction
    'Div',            # Element-wise division
    'Mean',           # Global average pooling
    'MaxPool',        # Max pooling
    'AvgPool',        # Average pooling
    'Pad',            # Padding
    'Reshape',        # Reshape
    'Flatten',        # Flatten
    'Concat',         # Concatenation
    'Transpose',      # Transpose
    'Softmax',        # Softmax
    'Sigmoid',        # Sigmoid
    'Tanh',           # Tanh
    'LeakyRelu',      # Leaky ReLU
    'BatchNormalization',  # Batch Normalization
}

unsupported_ops = []
potentially_supported = []
supported_ops = []

for op_name in opcodes.keys():
    # Check exact match
    if op_name in ESP_DL_SUPPORTED:
        supported_ops.append(op_name)
    # Check for ONNX naming variants
    elif 'Conv' in op_name:
        potentially_supported.append(op_name)
    elif 'Gemm' in op_name or 'MatMul' in op_name:
        potentially_supported.append(op_name)
    elif 'Relu' in op_name or 'HardSwish' in op_name or 'Sigmoid' in op_name:
        potentially_supported.append(op_name)
    elif 'Pool' in op_name:
        potentially_supported.append(op_name)
    elif 'Add' in op_name or 'Mul' in op_name or 'Sub' in op_name:
        potentially_supported.append(op_name)
    elif 'Pad' in op_name or 'Reshape' in op_name or 'Transpose' in op_name:
        potentially_supported.append(op_name)
    elif 'Mean' in op_name or 'ReduceMean' in op_name:
        potentially_supported.append(op_name)
    else:
        unsupported_ops.append(op_name)

print(f"  Definitely supported: {len(supported_ops)}")
for op in supported_ops:
    print(f"    {op}: {opcodes[op]}")

if potentially_supported:
    print(f"\n  Potentially supported (needs verification): {len(potentially_supported)}")
    for op in potentially_supported:
        print(f"    {op}: {opcodes[op]}")

if unsupported_ops:
    print(f"\n  [WARNING] Potentially unsupported: {len(unsupported_ops)}")
    for op in unsupported_ops:
        print(f"    {op}: {opcodes[op]}")
else:
    print(f"\n  [OK] All operators appear to be supported")

# =============================================================================
# STEP 6: Architecture Verification
# =============================================================================
print("\n[6] Architecture Verification...")
print("  Expected: MobileNetV3-Small with custom classifier")
print("  Expected classifier: 576 -> 1024 -> HardSwish -> Dropout -> 5")

# Check for classifier layers
has_classifier_576_1024 = any(w['shape'] == (1024, 576) for w in weight_stats)
has_classifier_1024_5 = any(w['shape'] == (5, 1024) for w in weight_stats)

print(f"  Has 576->1024 FC layer: {has_classifier_576_1024}")
print(f"  Has 1024->5 FC layer: {has_classifier_1024_5}")

if has_classifier_576_1024 and has_classifier_1024_5:
    print("  [OK] Classifier structure matches expected MobileNetV3-Small")
else:
    print("  [WARNING] Classifier structure may differ from expected")

# =============================================================================
# SUMMARY
# =============================================================================
print("\n" + "=" * 70)
print("AUDIT SUMMARY")
print("=" * 70)
print(f"\nModel: {ONNX_PATH}")
print(f"Total operators: {len(graph.node)}")
print(f"Unique operators: {len(opcodes)}")
print(f"Weight tensors: {len(initializers)}")
print(f"Unsupported operators: {len(unsupported_ops)}")

if len(unsupported_ops) == 0:
    print("\n[OK] Model appears compatible with ESP-DL operator set")
    print("  Next step: Try ESP-PPQ conversion")
else:
    print(f"\n[WARNING] Found {len(unsupported_ops)} potentially unsupported operators")
    print("  These need further investigation before ESP-PPQ conversion")

print("\n" + "=" * 70)
