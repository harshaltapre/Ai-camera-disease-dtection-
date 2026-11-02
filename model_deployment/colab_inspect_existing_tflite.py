"""
Colab Script: Inspect Existing TFLite Model
===========================================

This script:
1. Loads the existing cotton_disease_int8.tflite
2. Identifies FullyConnected filter tensors
3. Reports exact quantization parameters
4. Distinguishes filter weights from activations/biases
5. Identifies which tensors would trigger the TFLite Micro DCHECK

REQUIREMENTS:
- Upload cotton_disease_int8.tflite to Colab
"""

import tensorflow as tf
import numpy as np
import json

print("=" * 70)
print("INSPECTING EXISTING TFLITE MODEL")
print("=" * 70)

TFLITE_PATH = "cotton_disease_int8.tflite"

print(f"\n[1] Loading TFLite model: {TFLITE_PATH}")

try:
    interpreter = tf.lite.Interpreter(model_path=TFLITE_PATH)
    print("  [OK] Model loaded")
except Exception as e:
    print(f"  [ERROR] Failed to load model: {e}")
    print("  Please upload cotton_disease_int8.tflite to Colab")
    exit(1)

print(f"\n[2] Getting all tensor details...")
all_tensors = interpreter.get_tensor_details()
print(f"  Total tensors: {len(all_tensors)}")

print(f"\n[3] Identifying FullyConnected filter tensors...")

# FullyConnected filter tensors characteristics:
# - 2D shape for FC layers (e.g., [1024, 576] or [5, 1024])
# - 4D shape for Conv layers (e.g., [16, 3, 3, 3])
# - dtype: int8
# - Typically have 'weight', 'fc', 'classifier', 'conv' in name
# - For TFLite Micro FullyConnected kernel: requires zero_point == 0

fc_filters = []
conv_filters = []
biases = []
activations = []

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

    # Classify tensor type
    if len(shape) == 2 and dtype == np.int8:
        # 2D int8 tensors are likely FC or Conv weights
        if any(k in name for k in ['fc', 'fully_connected', 'classifier', 'dense']):
            fc_filters.append(tensor_info)
        elif any(k in name for k in ['conv', 'kernel', 'weight']):
            conv_filters.append(tensor_info)
        else:
            activations.append(tensor_info)
    elif len(shape) == 4 and dtype == np.int8:
        # 4D int8 tensors are Conv weights
        conv_filters.append(tensor_info)
    elif len(shape) == 1 and dtype == np.int32:
        # 1D int32 tensors are biases
        biases.append(tensor_info)
    else:
        activations.append(tensor_info)

print(f"  FullyConnected filter tensors: {len(fc_filters)}")
print(f"  Conv filter tensors: {len(conv_filters)}")
print(f"  Bias tensors: {len(biases)}")
print(f"  Activation tensors: {len(activations)}")

print(f"\n[4] Analyzing FullyConnected filter quantization...")
asymmetric_fc_filters = []
for fc in fc_filters:
    print(f"\n  Tensor: {fc['name']}")
    print(f"    Index: {fc['index']}")
    print(f"    Shape: {fc['shape']}")
    print(f"    Scale: {fc['scale']}")
    print(f"    Zero point: {fc['zero_point']}")
    print(f"    Quantization dimension: {fc['quantization_dimension']}")

    if fc['zero_point'] != 0:
        asymmetric_fc_filters.append(fc)
        print(f"    [ASYMMETRIC] Zero point != 0 (Triggers TFLite Micro DCHECK)")
    else:
        print(f"    [SYMMETRIC] Zero point == 0 (Compatible)")

print(f"\n[5] Analyzing Conv filter quantization...")
asymmetric_conv_filters = []
for conv in conv_filters[:10]:  # Show first 10
    if conv['zero_point'] != 0:
        asymmetric_conv_filters.append(conv)
        print(f"  [ASYMMETRIC] {conv['name']}: zero_point={conv['zero_point']}")

print(f"\n[6] Summary...")
print(f"  Total FC filter tensors: {len(fc_filters)}")
print(f"  Symmetric FC filters: {len(fc_filters) - len(asymmetric_fc_filters)}")
print(f"  Asymmetric FC filters: {len(asymmetric_fc_filters)}")
print(f"  Total Conv filter tensors: {len(conv_filters)}")
print(f"  Asymmetric Conv filters: {len(asymmetric_conv_filters)}")

if asymmetric_fc_filters:
    print(f"\n  [CRITICAL] Asymmetric FC filter weights found:")
    print(f"  These will trigger TFLite Micro DCHECK in fully_connected_common.cc")
    print(f"  Expected assertion: TFLITE_DCHECK(filter->params.zero_point == 0)")
    for af in asymmetric_fc_filters:
        print(f"    Index {af['index']}: {af['name']}")
        print(f"      Shape: {af['shape']}, Zero point: {af['zero_point']}, Scale: {af['scale']}")
else:
    print(f"\n  [OK] All FC filter weights are symmetric")

# Save report
report = {
    'model_path': TFLITE_PATH,
    'total_tensors': len(all_tensors),
    'fc_filter_count': len(fc_filters),
    'conv_filter_count': len(conv_filters),
    'bias_count': len(biases),
    'activation_count': len(activations),
    'symmetric_fc_count': len(fc_filters) - len(asymmetric_fc_filters),
    'asymmetric_fc_count': len(asymmetric_fc_filters),
    'asymmetric_conv_count': len(asymmetric_conv_filters),
    'asymmetric_fc_filters': asymmetric_fc_filters,
    'all_fc_filters': fc_filters,
    'tflite_micro_compatible': len(asymmetric_fc_filters) == 0
}

output_path = "tflite_filter_inspection_report.json"
with open(output_path, 'w') as f:
    json.dump(report, f, indent=2)

print(f"\n[7] Report saved to: {output_path}")

print("\n" + "=" * 70)
print("INSPECTION COMPLETE")
print("=" * 70)

if report['tflite_micro_compatible']:
    print("\n  [RESULT] Model is compatible with TFLite Micro")
    print("  Next step: Test on ESP32-S3")
else:
    print("\n  [RESULT] Model is NOT compatible with TFLite Micro")
    print("  Issue: Asymmetric FC filter weights")
    print("  Next step: Regenerate model with symmetric quantization")
