"""
Inspect Existing TFLite Model for FullyConnected Filter Tensors
==============================================================

This script:
1. Loads the existing cotton_disease_int8.tflite
2. Maps tensors to operators
3. Identifies FullyConnected operators and their filter tensors
4. Reports exact quantization parameters (scale, zero_point, dimension)
5. Distinguishes filter weights from activations and biases
"""

import sys
import numpy as np
import json

print("=" * 70)
print("INSPECTING EXISTING TFLITE MODEL")
print("=" * 70)

TFLITE_PATH = "model_deployment/cotton_disease_deployment_int8/cotton_disease_int8.tflite"

print(f"\n[1] Loading TFLite model: {TFLITE_PATH}")

try:
    import tensorflow as tf
    print(f"  TensorFlow version: {tf.__version__}")
except ImportError:
    print("  [ERROR] TensorFlow not installed")
    print("  This script requires TensorFlow to inspect TFLite models")
    sys.exit(1)

interpreter = tf.lite.Interpreter(model_path=TFLITE_PATH)
print("  [OK] Model loaded")

print("\n[2] Getting all tensor details...")
all_tensors = interpreter.get_tensor_details()
print(f"  Total tensors: {len(all_tensors)}")

print("\n[3] Getting operator details...")
# Note: TFLite doesn't provide direct operator details, but we can infer from tensor names
# and the TFLite FlatBuffer schema

print("\n[4] Identifying FullyConnected-related tensors...")

# FullyConnected operators typically have:
# - Filter weights (2D tensor, name contains 'fc', 'fully_connected', 'classifier', etc.)
# - Bias (1D tensor)
# - Input activation (runtime tensor)
# - Output activation (runtime tensor)

fc_filters = []
fc_biases = []
other_tensors = []

for tensor in all_tensors:
    name = tensor['name'].lower()
    shape = tensor['shape']
    dtype = tensor['dtype']
    index = tensor['index']

    quant_params = tensor['quantization']
    scale = quant_params[0] if quant_params[0] else 0.0
    zero_point = quant_params[1] if len(quant_params) > 1 else 0
    quant_dim = quant_params[2] if len(quant_params) > 2 else None

    tensor_info = {
        'index': index,
        'name': tensor['name'],
        'shape': list(shape),
        'dtype': str(dtype),
        'scale': float(scale),
        'zero_point': int(zero_point),
        'quantization_dimension': quant_dim,
        'is_variable': tensor.get('is_variable', False)
    }

    # Identify filter weights (2D or 4D, int8, typically named with weight/conv/fc/classifier)
    if len(shape) in [2, 4] and dtype == np.int8:
        if any(k in name for k in ['fc', 'fully_connected', 'classifier', 'dense', 'weight']):
            fc_filters.append(tensor_info)
        else:
            other_tensors.append(tensor_info)
    # Identify biases (1D, int32)
    elif len(shape) == 1 and dtype == np.int32:
        fc_biases.append(tensor_info)
    else:
        other_tensors.append(tensor_info)

print(f"  FullyConnected filter tensors: {len(fc_filters)}")
print(f"  FullyConnected bias tensors: {len(fc_biases)}")
print(f"  Other tensors: {len(other_tensors)}")

print("\n[5] Detailed filter tensor analysis...")
asymmetric_filters = []
for fc in fc_filters:
    print(f"\n  Tensor: {fc['name']}")
    print(f"    Index: {fc['index']}")
    print(f"    Shape: {fc['shape']}")
    print(f"    Dtype: {fc['dtype']}")
    print(f"    Scale: {fc['scale']}")
    print(f"    Zero point: {fc['zero_point']}")
    print(f"    Quantization dimension: {fc['quantization_dimension']}")
    print(f"    Is variable: {fc['is_variable']}")

    if fc['zero_point'] != 0:
        asymmetric_filters.append(fc)
        print(f"    [ASYMMETRIC] Zero point != 0")
    else:
        print(f"    [SYMMETRIC] Zero point == 0")

print("\n[6] Summary...")
print(f"  Total FC filter tensors: {len(fc_filters)}")
print(f"  Symmetric filters: {len(fc_filters) - len(asymmetric_filters)}")
print(f"  Asymmetric filters: {len(asymmetric_filters)}")

if asymmetric_filters:
    print(f"\n  [WARNING] Asymmetric filter weights found:")
    for af in asymmetric_filters:
        print(f"    Index {af['index']}: {af['name']}")
        print(f"      Shape: {af['shape']}, Zero point: {af['zero_point']}, Scale: {af['scale']}")
else:
    print(f"  [OK] All FC filter weights are symmetric")

# Save detailed report
report = {
    'model_path': TFLITE_PATH,
    'total_tensors': len(all_tensors),
    'fc_filter_count': len(fc_filters),
    'fc_bias_count': len(fc_biases),
    'symmetric_filter_count': len(fc_filters) - len(asymmetric_filters),
    'asymmetric_filter_count': len(asymmetric_filters),
    'asymmetric_filters': asymmetric_filters,
    'all_fc_filters': fc_filters
}

output_path = "model_deployment/tflite_filter_inspection_report.json"
with open(output_path, 'w') as f:
    json.dump(report, f, indent=2)

print(f"\n[7] Report saved to: {output_path}")

print("\n" + "=" * 70)
print("INSPECTION COMPLETE")
print("=" * 70)
