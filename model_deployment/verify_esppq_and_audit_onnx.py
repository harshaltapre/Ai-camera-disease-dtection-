"""
ESP-PPQ Installation Verification and ONNX Compatibility Audit
============================================================

Phase 1: Verify ESP-PPQ installation
Phase 2: Audit ONNX model for ESP-DL compatibility
"""

import sys
import os

print("=" * 70)
print("ESP-PPQ INSTALLATION VERIFICATION")
print("=" * 70)

# =============================================================================
# STEP 1: Verify ESP-PPQ Installation
# =============================================================================
print("\n[1] Verifying ESP-PPQ installation...")

try:
    import esp_ppq
    print(f"  [OK] esp_ppq imported successfully")
    print(f"  Version: {esp_ppq.__version__ if hasattr(esp_ppq, '__version__') else 'unknown'}")
except ImportError as e:
    print(f"  [ERROR] Failed to import esp_ppq: {e}")
    sys.exit(1)

try:
    from esp_ppq.api import espdl_quantize_onnx
    print(f"  [OK] espdl_quantize_onnx API available")
except ImportError as e:
    print(f"  [ERROR] Failed to import espdl_quantize_onnx: {e}")
    sys.exit(1)

# =============================================================================
# STEP 2: Verify ONNX Model
# =============================================================================
print("\n[2] Verifying ONNX model...")

ONNX_PATH = "mobilenet_v3_small.onnx"

if not os.path.exists(ONNX_PATH):
    print(f"  [ERROR] ONNX model not found: {ONNX_PATH}")
    sys.exit(1)

print(f"  [OK] ONNX model found: {ONNX_PATH}")

try:
    import onnx
    onnx_model = onnx.load(ONNX_PATH)
    onnx.checker.check_model(onnx_model)
    print(f"  [OK] ONNX model is valid")
except Exception as e:
    print(f"  [ERROR] Failed to load ONNX model: {e}")
    sys.exit(1)

# =============================================================================
# STEP 3: ONNX Operator Audit
# =============================================================================
print("\n[3] ONNX operator audit...")

graph = onnx_model.graph

# Count operators
op_counts = {}
for node in graph.node:
    op_type = node.op_type
    op_counts[op_type] = op_counts.get(op_type, 0) + 1

print(f"  Total operators: {len(graph.node)}")
print(f"  Unique operator types: {len(op_counts)}")
print(f"\n  Operator breakdown:")
for op, count in sorted(op_counts.items(), key=lambda x: -x[1]):
    print(f"    {op}: {count}")

# =============================================================================
# STEP 4: Check ESP-DL Operator Support
# =============================================================================
print("\n[4] Checking ESP-DL operator support...")

# Based on ESP-DL documentation
ESP_DL_SUPPORTED = {
    'Conv', 'Gemm', 'HardSwish', 'Relu', 'Relu6', 'Add', 'Mul', 'Sub', 'Div',
    'Mean', 'MaxPool', 'AvgPool', 'Pad', 'Reshape', 'Flatten', 'Concat',
    'Transpose', 'Softmax', 'Sigmoid', 'Tanh', 'LeakyRelu', 'BatchNormalization',
    'ReduceMean', 'HardSigmoid'
}

unsupported_ops = []
supported_ops = []

for op_type in op_counts.keys():
    if op_type in ESP_DL_SUPPORTED:
        supported_ops.append(op_type)
    else:
        unsupported_ops.append(op_type)

print(f"  Supported operators: {len(supported_ops)}")
for op in supported_ops:
    print(f"    {op}: {op_counts[op]}")

if unsupported_ops:
    print(f"\n  [WARNING] Potentially unsupported operators: {len(unsupported_ops)}")
    for op in unsupported_ops:
        print(f"    {op}: {op_counts[op]}")
else:
    print(f"\n  [OK] All operators appear to be supported by ESP-DL")

# =============================================================================
# STEP 5: Input/Output Details
# =============================================================================
print("\n[5] Input/Output details...")

print(f"  Input: {graph.input[0].name}")
input_shape = [d.dim_value for d in graph.input[0].type.tensor_type.shape.dim]
input_dtype = graph.input[0].type.tensor_type.elem_type
print(f"    Shape: {input_shape}")
print(f"    Dtype: {input_dtype} (1=float32)")

print(f"\n  Output: {graph.output[0].name}")
output_shape = [d.dim_value for d in graph.output[0].type.tensor_type.shape.dim]
output_dtype = graph.output[0].type.tensor_type.elem_type
print(f"    Shape: {output_shape}")
print(f"    Dtype: {output_dtype} (1=float32)")

# =============================================================================
# STEP 6: Weight Initializer Audit
# =============================================================================
print("\n[6] Weight initializer audit...")

print(f"  Total initializers: {len(graph.initializer)}")

# Count by dtype
dtype_counts = {}
for init in graph.initializer:
    dtype = init.data_type
    dtype_counts[dtype] = dtype_counts.get(dtype, 0) + 1

print(f"  Initializer dtypes: {dtype_counts}")
print(f"    1=float32, 9=int8, 11=int32")

# =============================================================================
# SUMMARY
# =============================================================================
print("\n" + "=" * 70)
print("INSTALLATION VERIFICATION COMPLETE")
print("=" * 70)

print(f"\nESP-PPQ: Installed and API available")
print(f"ONNX Model: Valid")
print(f"Operators: {len(op_counts)} total, {len(supported_ops)} supported, {len(unsupported_ops)} unsupported")

if unsupported_ops:
    print(f"\n[WARNING] Some operators may not be supported by ESP-DL")
    print(f"Next step: Investigate unsupported operators or test conversion")
else:
    print(f"\n[OK] All operators appear supported")
    print(f"Next step: Proceed to ESP-PPQ conversion")
