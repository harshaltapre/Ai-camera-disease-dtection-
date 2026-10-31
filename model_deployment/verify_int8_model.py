"""
TFLite Model Verification Script for INT8 Deployment Package
Inspects cotton_disease_int8.tflite and generates verification reports
"""

import tensorflow as tf
import json
import os
from collections import Counter

MODEL_PATH = "model_deployment/cotton_disease_deployment_int8/cotton_disease_int8.tflite"
OUTPUT_DIR = "model_deployment/inspection_reports"

os.makedirs(OUTPUT_DIR, exist_ok=True)

print("=" * 70)
print("INT8 MODEL VERIFICATION")
print("=" * 70)

# =============================================================================
# 1. Load Model
# =============================================================================
print("\n1. Loading Model...")
interpreter = tf.lite.Interpreter(model_path=MODEL_PATH)
interpreter.allocate_tensors()

input_details = interpreter.get_input_details()
output_details = interpreter.get_output_details()

print(f"   Model loaded successfully")

# =============================================================================
# 2. Input/Output Tensor Details
# =============================================================================
print("\n2. Input/Output Tensor Details")

input_info = {
    "name": input_details[0]['name'],
    "shape": input_details[0]['shape'].tolist(),
    "dtype": str(input_details[0]['dtype']),
    "quantization": input_details[0]['quantization']
}

output_info = {
    "name": output_details[0]['name'],
    "shape": output_details[0]['shape'].tolist(),
    "dtype": str(output_details[0]['dtype']),
    "quantization": output_details[0]['quantization']
}

print(f"   Input: {input_info['dtype']} {input_info['shape']}")
print(f"   Output: {output_info['dtype']} {output_info['shape']}")

# =============================================================================
# 3. Quantization Analysis
# =============================================================================
print("\n3. Quantization Analysis")

quantization_info = {
    "input_dtype": str(input_details[0]['dtype']),
    "output_dtype": str(output_details[0]['dtype']),
    "input_quantization": input_details[0]['quantization'],
    "output_quantization": output_details[0]['quantization']
}

if input_details[0]['dtype'] == tf.int8 and output_details[0]['dtype'] == tf.int8:
    print("   ✓ Full INT8 quantization confirmed")
    quantization_info["quantization_type"] = "Full INT8"
elif input_details[0]['dtype'] == tf.uint8 and output_details[0]['dtype'] == tf.int8:
    print("   ✓ INT8 quantization (uint8 input, int8 output)")
    quantization_info["quantization_type"] = "INT8 (uint8 input)"
else:
    print(f"   ⚠ Quantization type: {input_details[0]['dtype']} input, {output_details[0]['dtype']} output")
    quantization_info["quantization_type"] = "Mixed"

# =============================================================================
# 4. Operator Extraction
# =============================================================================
print("\n4. Operator Extraction")

with open(MODEL_PATH, 'rb') as f:
    model_data = f.read()

flatbuffer_model = tf.lite.FlatBufferModel.GetModelFromBuffer(model_data)

# Get operator codes
opcodes = []
for i in range(flatbuffer_model.OperatorCodesLength()):
    opcode = flatbuffer_model.OperatorCodes(i)
    deprecated_code = opcode.DeprecatedOpcodeCode()
    builtin_code = opcode.BuiltinCode()
    opcodes.append({
        "index": i,
        "deprecated_code": deprecated_code,
        "builtin_code": builtin_code,
        "version": opcode.version()
    })

print(f"   Total operators: {len(opcodes)}")

# Count operators by type
op_counter = Counter()
for op in opcodes:
    op_counter[op["deprecated_code"]] += 1

print(f"   Unique operators: {len(op_counter)}")

operator_breakdown = dict(op_counter)
for op_name, count in op_counter.most_common():
    print(f"     {op_name}: {count}")

operator_details = {
    "total_operators": len(opcodes),
    "unique_operators": len(op_counter),
    "operator_breakdown": operator_breakdown,
    "operator_details": opcodes
}

# =============================================================================
# 5. Model Size
# =============================================================================
print("\n5. Model Size")

model_size_bytes = os.path.getsize(MODEL_PATH)
model_size_mb = model_size_bytes / 1024 / 1024

print(f"   Model size: {model_size_mb:.2f} MB ({model_size_bytes:,} bytes)")

# =============================================================================
# 6. Save Reports
# =============================================================================
print("\n6. Saving Reports")

# Save decoded operator report
decoded_report = {
    "conversion_method": "onnx2tf 2.6.9 with TensorFlow converter backend",
    "model_file": MODEL_PATH,
    "quantization": quantization_info,
    "operators": operator_details,
    "model_size_bytes": model_size_bytes,
    "model_size_mb": round(model_size_mb, 2)
}

with open(os.path.join(OUTPUT_DIR, "decoded_operator_report.json"), 'w') as f:
    json.dump(decoded_report, f, indent=2)

print(f"   Saved: decoded_operator_report.json")

# Save actual operator report (simplified)
actual_report = {
    "total_operators": len(opcodes),
    "unique_operators": len(op_counter),
    "operator_list": [
        {"code": op["deprecated_code"], "version": op["version"], "count": operator_breakdown[op["deprecated_code"]]}
        for op in opcodes
    ]
}

with open(os.path.join(OUTPUT_DIR, "actual_operator_report.json"), 'w') as f:
    json.dump(actual_report, f, indent=2)

print(f"   Saved: actual_operator_report.json")

# =============================================================================
# 7. TFLM Compatibility Check
# =============================================================================
print("\n7. TFLM Compatibility Check")

# Known TFLM supported operators (from research)
tflm_common_ops = [
    "CONV_2D", "DEPTHWISE_CONV_2D", "FULLY_CONNECTED", "AVERAGE_POOL_2D",
    "MAX_POOL_2D", "RESHAPE", "SOFTMAX", "SIGMOID", "TANH", "RELU",
    "ADD", "MUL", "SUB", "DIV", "PAD", "STRIDED_SLICE", "SQUEEZE",
    "MEAN", "HARD_SWISH", "TRANSPOSE"
]

unsupported_ops = []
for op_name in op_counter.keys():
    if op_name not in tflm_common_ops:
        unsupported_ops.append(op_name)

print(f"   Unsupported operators: {len(unsupported_ops)}")
for op in unsupported_ops:
    print(f"     - {op}")

if len(unsupported_ops) == 0:
    print("   ✓ All operators are TFLM-compatible")
else:
    print("   ⚠ Some operators may not be supported by TFLM")

# Check for HARD_SWISH and TRANSPOSE specifically
hardswish_present = "HARD_SWISH" in [op_counter.keys()]
transpose_present = "TRANSPOSE" in [op_counter.keys()]
fully_connected_present = "FULLY_CONNECTED" in [op_counter.keys()]

print(f"\n   HARD_SWISH present: {hardswish_present}")
print(f"   TRANSPOSE present: {transpose_present}")
print(f"   FULLY_CONNECTED present: {fully_connected_present}")

# =============================================================================
# 8. Memory Estimation
# =============================================================================
print("\n8. Memory Estimation")

# Flash usage
flash_usage_mb = model_size_mb
flash_available_mb = 16 - flash_usage_mb

print(f"   Flash usage: {flash_usage_mb:.2f} MB")
print(f"   Flash available: {flash_available_mb:.2f} MB")

# Tensor arena estimation (heuristic for INT8)
if quantization_info["quantization_type"] == "Full INT8":
    tensor_arena_estimated_mb = model_size_mb * 0.7  # Conservative estimate
elif quantization_info["quantization_type"] == "INT8 (uint8 input)":
    tensor_arena_estimated_mb = model_size_mb * 0.7
else:
    tensor_arena_estimated_mb = model_size_mb * 2.5  # FP32

print(f"   Estimated tensor arena: {tensor_arena_estimated_mb:.2f} MB")
print(f"   PSRAM available: 8 MB")

if tensor_arena_estimated_mb > 8:
    print("   ⚠ WARNING: Estimated tensor arena may exceed PSRAM capacity")
else:
    print("   ✓ Estimated tensor arena may fit in PSRAM")

memory_info = {
    "flash_usage_mb": round(flash_usage_mb, 2),
    "flash_available_mb": round(flash_available_mb, 2),
    "tensor_arena_estimated_mb": round(tensor_arena_estimated_mb, 2),
    "psram_available_mb": 8
}

# =============================================================================
# 9. Labels Verification
# =============================================================================
print("\n9. Labels Verification")

with open("model_deployment/cotton_disease_deployment_int8/labels.txt", 'r') as f:
    labels = [line.strip() for line in f.readlines()]

expected_labels = [
    "Alternaria_Leaf",
    "Bacterial_Blight",
    "Fusarium_Wilt",
    "Healthy_Leaf",
    "Verticillium_Wilt"
]

print(f"   Labels: {labels}")
print(f"   Match expected: {labels == expected_labels}")

# =============================================================================
# 10. Final Summary
# =============================================================================
print("\n" + "=" * 70)
print("VERIFICATION COMPLETE")
print("=" * 70)

print(f"\nGenerated reports in {OUTPUT_DIR}/:")
print(f"  - decoded_operator_report.json")
print(f"  - actual_operator_report.json")

print(f"\nKey findings:")
print(f"  Quantization: {quantization_info['quantization_type']}")
print(f"  Model size: {model_size_mb:.2f} MB")
print(f"  Total operators: {len(opcodes)}")
print(f"  Unique operators: {len(op_counter)}")
print(f"  TFLM-compatible: {len(unsupported_ops) == 0}")
print(f"  Fits in PSRAM (estimated): {tensor_arena_estimated_mb <= 8}")
print(f"  Labels match: {labels == expected_labels}")

print("\n" + "=" * 70)
