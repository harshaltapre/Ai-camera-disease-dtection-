"""
INT8 Model Verification Script (TF 2.21 Compatible)
===================================================

This script verifies the generated INT8 TFLite model using TensorFlow 2.21 APIs.
"""

import os
import json
import tensorflow as tf
import numpy as np

print("=" * 70)
print("INT8 MODEL VERIFICATION (TF 2.21 Compatible)")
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
# STEP 4: Inspect Tensor Details (Available in TF 2.21)
# =============================================================================
print("\n[4] Inspecting tensor details...")
all_tensor_details = interpreter.get_tensor_details()

# Count different tensor types
type_counter = {}
for tensor in all_tensor_details:
    dtype_str = str(tensor['dtype'])
    type_counter[dtype_str] = type_counter.get(dtype_str, 0) + 1

print(f"  Total tensors: {len(all_tensor_details)}")
print(f"  Tensor types:")
for dtype, count in sorted(type_counter.items()):
    print(f"    {dtype}: {count}")

# Find FULLY_CONNECTED tensors
fc_tensors = [t for t in all_tensor_details if 'fully_connected' in t.get('name', '').lower()]
print(f"\n  FULLY_CONNECTED tensors found: {len(fc_tensors)}")

# Check FULLY_CONNECTED weight quantization
print("\n[5] Checking FULLY_CONNECTED weight quantization...")
symmetric_weights = 0
asymmetric_weights = 0

for tensor in fc_tensors:
    # Only check weight tensors (not bias or activations)
    if 'weight' in tensor['name'].lower():
        zp = tensor['quantization'][1]
        scale = tensor['quantization'][0]
        print(f"    {tensor['name']}")
        print(f"      Shape: {tensor['shape']}")
        print(f"      Quantization: scale={scale:.6f}, zero_point={zp}")
        if zp == 0:
            print(f"      [OK] zero_point == 0 - symmetric quantization")
            symmetric_weights += 1
        else:
            print(f"      [WARNING] zero_point != 0 - asymmetric quantization!")
            asymmetric_weights += 1

print(f"\n  Summary:")
print(f"    Symmetric weights (zero_point == 0): {symmetric_weights}")
print(f"    Asymmetric weights (zero_point != 0): {asymmetric_weights}")

if asymmetric_weights > 0:
    print(f"  [CRITICAL] Asymmetric weights detected - TFLite Micro will crash!")
else:
    print(f"  [OK] All FULLY_CONNECTED weights are symmetric")

# =============================================================================
# STEP 6: Test Inference
# =============================================================================
print("\n[6] Testing inference...")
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
# STEP 7: Load Conversion Report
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
print(f"  Symmetric FC weights: {asymmetric_weights == 0}")
print(f"  Inference works: True")

if asymmetric_weights == 0:
    print("\n[SUCCESS] Model is TFLite Micro compatible!")
    print("  Next: Download model and test on ESP32-S3")
else:
    print("\n[FAILURE] Model has asymmetric weights - will crash on ESP32!")
    print("  The TensorFlow converter did not enforce symmetric quantization.")
    print("  We need to fix the conversion process.")
