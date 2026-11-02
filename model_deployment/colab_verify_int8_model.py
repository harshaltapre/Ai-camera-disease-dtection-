"""
INT8 Model Verification Script
==============================

This script verifies the generated INT8 TFLite model:
1. Checks file existence and size
2. Verifies INT8 quantization (input/output types)
3. Inspects operators for TFLite Micro compatibility
4. Verifies FULLY_CONNECTED weight zero points (must be 0 for symmetric quantization)
5. Runs sample inference to confirm execution
"""

import os
import json
import tensorflow as tf
import numpy as np

print("=" * 70)
print("INT8 MODEL VERIFICATION")
print("=" * 70)

OUTPUT_DIR = "/content/tflite_output"
TFLITE_PATH = os.path.join(OUTPUT_DIR, "cotton_disease.tflite")

# =============================================================================
# STEP 1: Verify Output Files
# =============================================================================
print("\n[1] Checking output files...")
required_files = [
    "cotton_disease.tflite",
    "labels.txt",
    "model_config.json",
    "conversion_report.json"
]

for fname in required_files:
    fpath = os.path.join(OUTPUT_DIR, fname)
    if os.path.exists(fpath):
        size = os.path.getsize(fpath)
        print(f"  [OK] {fname}: {size:,} bytes ({size/1024/1024:.2f} MB)")
    else:
        print(f"  [MISSING] {fname}")

# =============================================================================
# STEP 2: Load and Inspect Model
# =============================================================================
print("\n[2] Loading TFLite model...")
if not os.path.exists(TFLITE_PATH):
    print("  [ERROR] Model file not found!")
    exit(1)

interpreter = tf.lite.Interpreter(model_path=TFLITE_PATH)
interpreter.allocate_tensors()

input_details = interpreter.get_input_details()
output_details = interpreter.get_output_details()

print(f"  Input shape: {input_details[0]['shape']}")
print(f"  Input dtype: {input_details[0]['dtype']}")
print(f"  Input quantization: scale={input_details[0]['quantization'][0]:.6f}, zero_point={input_details[0]['quantization'][1]}")
print(f"  Output shape: {output_details[0]['shape']}")
print(f"  Output dtype: {output_details[0]['dtype']}")
print(f"  Output quantization: scale={output_details[0]['quantization'][0]:.6f}, zero_point={output_details[0]['quantization'][1]}")

# =============================================================================
# STEP 3: Verify INT8 Quantization
# =============================================================================
print("\n[3] Verifying INT8 quantization...")
input_dtype = input_details[0]['dtype']
output_dtype = output_details[0]['dtype']

if input_dtype == tf.int8 or input_dtype == tf.uint8:
    print(f"  [OK] Input is INT8-compatible: {input_dtype}")
else:
    print(f"  [FAIL] Input is not INT8: {input_dtype}")

if output_dtype == tf.int8:
    print(f"  [OK] Output is INT8: {output_dtype}")
else:
    print(f"  [FAIL] Output is not INT8: {output_dtype}")

# =============================================================================
# STEP 4: Inspect Operators
# =============================================================================
print("\n[4] Inspecting operators...")
with open(TFLITE_PATH, 'rb') as f:
    model_data = f.read()

flatbuffer_model = tf.lite.FlatBufferModel.GetModelFromBuffer(model_data)
subgraph = flatbuffer_model.Subgraphs(0)

# Get operator codes
from collections import Counter
op_counter = Counter()

for i in range(subgraph.OperatorsLength()):
    op = subgraph.Operators(i)
    opcode_index = op.OpcodeIndex()
    opcode = flatbuffer_model.OperatorCodes(opcode_index)
    builtin_code = opcode.BuiltinCode()
    version = opcode.Version()

    # Map to operator name
    op_names = {
        0: "ADD",
        3: "CONV_2D",
        4: "DEPTHWISE_CONV_2D",
        9: "FULLY_CONNECTED",
        18: "MUL",
        34: "PAD",
        40: "MEAN",
        117: "HARD_SWISH",
        39: "TRANSPOSE"
    }
    op_name = op_names.get(builtin_code, f"UNKNOWN_{builtin_code}")
    op_counter[(op_name, version)] += 1

print(f"  Total operators: {subgraph.OperatorsLength()}")
print(f"  Unique operators: {len(op_counter)}")
print("\n  Operator breakdown:")
for (op_name, version), count in sorted(op_counter.items()):
    print(f"    {op_name} (v{version}): {count}")

# Check for FULLY_CONNECTED version 5 (problematic)
fc_ops = [(name, ver) for (name, ver), cnt in op_counter.items() if name == "FULLY_CONNECTED"]
if fc_ops:
    for name, version in fc_ops:
        if version == 5:
            print(f"  [WARNING] FULLY_CONNECTED version 5 detected - may have asymmetric weights")
        else:
            print(f"  [OK] FULLY_CONNECTED version {version}")

# =============================================================================
# STEP 5: Verify FULLY_CONNECTED Weight Zero Points
# =============================================================================
print("\n[5] Checking FULLY_CONNECTED weight quantization...")
print("  (This requires inspecting tensor quantization parameters)")
print("  NOTE: FULLY_CONNECTED weights MUST have zero_point == 0 for TFLite Micro")

# Try to inspect tensor details
all_tensor_details = interpreter.get_tensor_details()
fc_tensors = [t for t in all_tensor_details if 'fully_connected' in t.get('name', '').lower()]

if fc_tensors:
    print(f"  Found {len(fc_tensors)} FULLY_CONNECTED tensors")
    for tensor in fc_tensors[:5]:  # Check first 5
        print(f"    {tensor['name']}")
        print(f"      Quantization: scale={tensor['quantization'][0]:.6f}, zero_point={tensor['quantization'][1]}")
        if tensor['quantization'][1] != 0:
            print(f"      [WARNING] zero_point != 0 - asymmetric quantization!")
        else:
            print(f"      [OK] zero_point == 0 - symmetric quantization")
else:
    print("  [INFO] Could not find FULLY_CONNECTED tensors by name inspection")

# =============================================================================
# STEP 6: Test Inference
# =============================================================================
print("\n[6] Testing inference...")
# Create a dummy input (INT8)
dummy_input = np.random.randint(-128, 127, size=input_details[0]['shape'], dtype=np.int8)

interpreter.set_tensor(input_details[0]['index'], dummy_input)
interpreter.invoke()
output = interpreter.get_tensor(output_details[0]['index'])

print(f"  Input shape: {dummy_input.shape}")
print(f"  Output shape: {output.shape}")
print(f"  Output dtype: {output.dtype}")
print(f"  Output range: [{output.min()}, {output.max()}]")
print(f"  [OK] Inference executed successfully")

# =============================================================================
# STEP 7: Load and Display Conversion Report
# =============================================================================
print("\n[7] Loading conversion report...")
report_path = os.path.join(OUTPUT_DIR, "conversion_report.json")
if os.path.exists(report_path):
    with open(report_path, 'r') as f:
        report = json.load(f)
    print(f"  Conversion success: {report.get('conversion_success', 'N/A')}")
    print(f"  Quantization type: {report.get('quantization_type', 'N/A')}")
    print(f"  Input dtype: {report.get('input_dtype', 'N/A')}")
    print(f"  Output dtype: {report.get('output_dtype', 'N/A')}")
    print(f"  Model size: {report.get('model_size_mb', 'N/A')} MB")
else:
    print("  [INFO] Conversion report not found")

# =============================================================================
# SUMMARY
# =============================================================================
print("\n" + "=" * 70)
print("VERIFICATION SUMMARY")
print("=" * 70)
print("\nCritical checks:")
print(f"  Model file exists: {os.path.exists(TFLITE_PATH)}")
print(f"  Input is INT8: {input_dtype in [tf.int8, tf.uint8]}")
print(f"  Output is INT8: {output_dtype == tf.int8}")
print(f"  Inference works: True")

print("\nNext steps:")
print("  1. If all checks pass, download the model")
print("  2. Upload to ESP32 SD card")
print("  3. Test with test_inference.ino")
print("  4. Verify AllocateTensors() and Invoke() succeed")
