"""
Comprehensive TFLite Model Inspector for ESP32-S3 Compatibility
Run this in Google Colab to perform complete model inspection
"""

import tensorflow as tf
import json
import os
from collections import Counter

model_path = "cotton_disease_deployment/cotton_disease.tflite"
output_report = "esp32_compatibility_report.json"

print("=" * 70)
print("COMPREHENSIVE TFLITE MODEL INSPECTION")
print("=" * 70)

# Load model
interpreter = tf.lite.Interpreter(model_path=model_path)
interpreter.allocate_tensors()

# =============================================================================
# 1. Model Size
# =============================================================================
model_size_bytes = os.path.getsize(model_path)
model_size_mb = model_size_bytes / 1024 / 1024
print(f"\nModel Size: {model_size_mb:.2f} MB ({model_size_bytes:,} bytes)")

output_report = {
    "model_file": model_path,
    "model_size_bytes": model_size_bytes,
    "model_size_mb": round(model_size_mb, 2)
}

# =============================================================================
# 2. Input/Output Tensor Details
# =============================================================================
input_details = interpreter.get_input_details()
output_details = interpreter.get_output_details()

print("\n" + "=" * 70)
print("INPUT TENSOR DETAILS")
print("=" * 70)
input_info = []
for i, d in enumerate(input_details):
    print(f"\nInput {i}:")
    print(f"  Name: {d['name']}")
    print(f"  Shape: {d['shape']}")
    print(f"  Type: {d['dtype']}")
    print(f"  Quantization: {d['quantization']}")
    input_info.append({
        "name": d['name'],
        "shape": d['shape'].tolist(),
        "dtype": str(d['dtype']),
        "quantization": d['quantization']
    })

output_report["input_tensors"] = input_info

print("\n" + "=" * 70)
print("OUTPUT TENSOR DETAILS")
print("=" * 70)
output_info = []
for i, d in enumerate(output_details):
    print(f"\nOutput {i}:")
    print(f"  Name: {d['name']}")
    print(f"  Shape: {d['shape']}")
    print(f"  Type: {d['dtype']}")
    print(f"  Quantization: {d['quantization']}")
    output_info.append({
        "name": d['name'],
        "shape": d['shape'].tolist(),
        "dtype": str(d['dtype']),
        "quantization": d['quantization']
    })

output_report["output_tensors"] = output_info

# =============================================================================
# 3. Operator Analysis
# =============================================================================
print("\n" + "=" * 70)
print("OPERATOR ANALYSIS")
print("=" * 70)

with open(model_path, 'rb') as f:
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

print(f"\nTotal Operators: {len(opcodes)}")

# Count operators by type
op_counter = Counter()
op_details = []
for op in opcodes:
    op_counter[op["deprecated_code"]] += 1
    op_details.append({
        "index": op["index"],
        "deprecated_code": op["deprecated_code"],
        "builtin_code": op["builtin_code"],
        "version": op["version"]
    })

print("\nOperator Breakdown:")
for op_name, count in op_counter.most_common():
    print(f"  {op_name}: {count}")

print("\nAll Operators (with versions):")
for op in op_details:
    print(f"  [{op['index']}] {op['deprecated_code']} (builtin: {op['builtin_code']}, version: {op['version']})")

output_report["operators"] = {
    "total_count": len(opcodes),
    "breakdown": dict(op_counter),
    "details": op_details
}

# =============================================================================
# 4. Subgraph Information
# =============================================================================
print("\n" + "=" * 70)
print("SUBGRAPH INFORMATION")
print("=" * 70)

subgraphs = flatbuffer_model.Subgraphs()
print(f"Number of subgraphs: {subgraphs.SubgraphsLength()}")

subgraph_info = []
for i in range(subgraphs.SubgraphsLength()):
    subgraph = subgraphs.Subgraphs(i)
    print(f"\nSubgraph {i}:")
    print(f"  Name: {subgraph.Name()}")
    print(f"  Description: {subgraph.Description()}")
    print(f"  Inputs: {subgraph.Inputs()}")
    print(f"  Outputs: {subgraph.Outputs()}")
    subgraph_info.append({
        "index": i,
        "name": subgraph.Name(),
        "description": subgraph.Description(),
        "inputs": subgraph.Inputs(),
        "outputs": subgraph.Outputs()
    })

output_report["subgraphs"] = subgraph_info

# =============================================================================
# 5. Buffer Information
# =============================================================================
print("\n" + "=" * 70)
print("BUFFER INFORMATION")
print("=" * 70)

buffers = flatbuffer_model.Buffers()
print(f"Number of buffers: {buffers.BuffersLength()}")

buffer_info = []
for i in range(buffers.BuffersLength()):
    buffer = buffers.Buffers(i)
    print(f"\nBuffer {i}:")
    print(f"  Name: {buffer.Name()}")
    print(f"  Data: {buffer.Data()}")
    buffer_info.append({
        "index": i,
        "name": buffer.Name(),
        "data": buffer.Data()
    })

output_report["buffers"] = buffer_info

# =============================================================================
# 6. Quantization Analysis
# =============================================================================
print("\n" + "=" * 70)
print("QUANTIZATION ANALYSIS")
print("=" * 70)

input_dtype = input_details[0]['dtype']
output_dtype = output_details[0]['dtype']

print(f"\nInput dtype: {input_dtype}")
print(f"Output dtype: {output_dtype}")

if input_dtype == tf.uint8 and output_dtype == tf.int8:
    quant_type = "Full INT8"
    print("Quantization Type: Full INT8")
    print("  Input: uint8 (0-255 range)")
    print("  Output: int8 (quantized)")
elif input_dtype == tf.float32 and output_dtype == tf.float32:
    quant_type = "FP32"
    print("Quantization Type: FP32 (no quantization)")
else:
    quant_type = "Mixed"
    print(f"Quantization Type: Mixed ({input_dtype} input, {output_dtype} output)")

# Check quantization parameters
input_quant = input_details[0]['quantization']
output_quant = output_details[0]['quantization']

print(f"\nInput Quantization:")
print(f"  Scale: {input_quant.get('scale', 'N/A')}")
print(f"  Zero point: {input_quant.get('zero_point', 'N/A')}")

print(f"\nOutput Quantization:")
print(f"  Scale: {output_quant.get('scale', 'N/A')}")
print(f"  Zero point: {output_quant.get('zero_point', 'N/A')}")

output_report["quantization"] = {
    "type": quant_type,
    "input_dtype": str(input_dtype),
    "output_dtype": str(output_dtype),
    "input_quantization": input_quant,
    "output_quantization": output_quant
}

# =============================================================================
# 7. ESP32-S3 Hardware Constraints
# =============================================================================
print("\n" + "=" * 70)
print("ESP32-S3 HARDWARE CONSTRAINTS")
print("=" * 70)

hardware = {
    "chip": "ESP32-S3-WROOM-1-N16R8",
    "flash_mb": 16,
    "psram_mb": 8,
    "camera": "OV3660"
}

print(f"Chip: {hardware['chip']}")
print(f"Flash: {hardware['flash_mb']} MB")
print(f"PSRAM: {hardware['psram_mb']} MB")
print(f"Camera: {hardware['camera']}")

output_report["hardware"] = hardware

# =============================================================================
# 8. Compatibility Assessment
# =============================================================================
print("\n" + "=" * 70)
print("TFLM COMPATIBILITY NOTES")
print("=" * 70)

# Known TFLM operators (from TensorFlow Lite Micro documentation)
# This is a simplified list - actual support depends on TFLM version
tflm_common_ops = [
    "CONV_2D", "DEPTHWISE_CONV_2D", "FULLY_CONNECTED", "AVERAGE_POOL_2D",
    "MAX_POOL_2D", "RESHAPE", "SOFTMAX", "SIGMOID", "TANH", "RELU",
    "ADD", "MUL", "SUB", "DIV", "PAD", "STRIDED_SLICE", "SQUEEZE"
]

print("Common TFLM-supported operators:")
for op in tflm_common_ops:
    print(f"  - {op}")

unsupported_ops = []
potentially_unsupported = []

for op_name in op_counter.keys():
    if op_name not in tflm_common_ops:
        # Check if it's a variant of a common op
        if "CONV" in op_name or "POOL" in op_name or "FULLY_CONNECTED" in op_name:
            potentially_unsupported.append(op_name)
        else:
            unsupported_ops.append(op_name)

print(f"\nUnsupported operators: {len(unsupported_ops)}")
for op in unsupported_ops:
    print(f"  - {op}")

print(f"\nPotentially unsupported (check TFLM version): {len(potentially_unsupported)}")
for op in potentially_unsupported:
    print(f"  - {op}")

# HardSwish/HardSigmoid specific check
hardsigmoid_present = "HARDSIGMOID" in [op.upper() for op in op_counter.keys()]
hardswish_present = "HARDSWISH" in [op.upper() for op in op_counter.keys()]

print(f"\nHardSigmoid present: {hardsigmoid_present}")
print(f"HardSwish present: {hardswish_present}")

if hardsigmoid_present or hardswish_present:
    print("  WARNING: HardSwish/HardSigmoid may require custom TFLM kernels")
    print("  ESP32-S3 with PSRAM may support this, but verify with TFLM version")

output_report["compatibility"] = {
    "tflm_common_ops": tflm_common_ops,
    "unsupported_ops": unsupported_ops,
    "potentially_unsupported": potentially_unsupported,
    "hardsigmoid_present": hardsigmoid_present,
    "hardswish_present": hardswish_present
}

# =============================================================================
# 9. Memory Estimation
# =============================================================================
print("\n" + "=" * 70)
print("MEMORY ESTIMATION")
print("=" * 70)

# Model storage in flash
flash_usage = model_size_mb
flash_available = hardware['flash_mb'] - flash_usage
print(f"Model storage (flash): {model_size_mb:.2f} MB")
print(f"Flash available: {flash_available:.2f} MB")

# Tensor arena estimation (heuristic)
# FP32: typically 2-3x model size
# INT8: typically 0.5-1x model size
if quant_type == "FP32":
    tensor_estimated_mb = model_size_mb * 2.5
elif quant_type == "Full INT8":
    tensor_estimated_mb = model_size_mb * 0.7
else:
    tensor_estimated_mb = model_size_mb * 1.5

print(f"\nEstimated tensor arena: {tensor_estimated_mb:.2f} MB")
print(f"PSRAM available: {hardware['psram_mb']} MB")

if tensor_estimated_mb > hardware['psram_mb']:
    print("  WARNING: Estimated tensor arena may exceed PSRAM capacity")
else:
    print("  Estimated tensor arena may fit in PSRAM")

output_report["memory_estimation"] = {
    "flash_usage_mb": round(flash_usage, 2),
    "flash_available_mb": round(flash_available, 2),
    "tensor_arena_estimated_mb": round(tensor_estimated_mb, 2),
    "psram_available_mb": hardware['psram_mb']
}

# =============================================================================
# 10. Final Assessment
# =============================================================================
print("\n" + "=" * 70)
print("FINAL ASSESSMENT")
print("=" * 70)

assessment = {
    "model_fits_flash": flash_usage <= hardware['flash_mb'],
    "tensor_arena_fits_psdram": tensor_estimated_mb <= hardware['psram_mb'],
    "has_unsupported_ops": len(unsupported_ops) > 0,
    "has_potentially_unsupported_ops": len(potentially_unsupported) > 0,
    "requires_custom_kernels": hardsigmoid_present or hardswish_present
}

print(f"Model fits in flash: {assessment['model_fits_flash']}")
print(f"Tensor arena fits in PSRAM (estimated): {assessment['tensor_arena_fits_psdram']}")
print(f"Has unsupported operators: {assessment['has_unsupported_ops']}")
print(f"Has potentially unsupported operators: {assessment['has_potentially_unsupported_ops']}")
print(f"Requires custom TFLM kernels: {assessment['requires_custom_kernels']}")

output_report["assessment"] = assessment

# =============================================================================
# 11. Save Report
# =============================================================================
print("\n" + "=" * 70)
print("SAVING REPORT")
print("=" * 70)

with open(output_report, 'w') as f:
    json.dump(output_report, f, indent=2)

print(f"\nReport saved: {output_report}")

print("\n" + "=" * 70)
print("INSPECTION COMPLETE")
print("=" * 70)
print(f"\nNext steps:")
print(f"1. Review esp32_compatibility_report.json")
print(f"2. Verify TFLM operator support for your specific Arduino library version")
print(f"3. Measure actual tensor arena on ESP32-S3 (not estimated)")
print(f"4. Test model loading and inference on hardware")
print(f"\nIMPORTANT: These are ESTIMATES. Actual hardware testing is required.")
