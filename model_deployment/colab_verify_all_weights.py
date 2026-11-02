"""
Comprehensive Weight Quantization Check
=======================================

This script checks ALL tensors in the model for asymmetric quantization,
not just those with "fully_connected" in the name.
"""

import os
import json
import tensorflow as tf
import numpy as np

print("=" * 70)
print("COMPREHENSIVE WEIGHT QUANTIZATION CHECK")
print("=" * 70)

OUTPUT_DIR = "/content/tflite_output"
TFLITE_PATH = os.path.join(OUTPUT_DIR, "cotton_disease.tflite")

interpreter = tf.lite.Interpreter(model_path=TFLITE_PATH)
interpreter.allocate_tensors()

all_tensor_details = interpreter.get_tensor_details()

print(f"\nTotal tensors: {len(all_tensor_details)}")

# Check all tensors for quantization
print("\n[Checking all tensors for asymmetric quantization]")
print("(Tensors with non-zero zero_point will cause TFLite Micro crash)")

asymmetric_count = 0
symmetric_count = 0
total_weight_tensors = 0

# Identify weight-like tensors (4D for conv, 2D for FC)
for i, tensor in enumerate(all_tensor_details):
    shape = tensor['shape']
    dtype = tensor['dtype']
    zp = tensor['quantization'][1]
    scale = tensor['quantization'][0]
    
    # Check if this looks like a weight tensor
    is_weight = False
    if len(shape) == 4 and dtype == np.int8:  # Conv weight
        is_weight = True
    elif len(shape) == 2 and dtype == np.int8:  # FC weight
        is_weight = True
    
    if is_weight:
        total_weight_tensors += 1
        if zp != 0:
            asymmetric_count += 1
            print(f"  [ASYMMETRIC] {tensor['name']}")
            print(f"    Shape: {shape}")
            print(f"    Quantization: scale={scale:.6f}, zero_point={zp}")
        else:
            symmetric_count += 1

print(f"\nSummary:")
print(f"  Total weight tensors found: {total_weight_tensors}")
print(f"  Symmetric (zero_point == 0): {symmetric_count}")
print(f"  Asymmetric (zero_point != 0): {asymmetric_count}")

if asymmetric_count > 0:
    print("\n[CRITICAL FAILURE] Asymmetric weights detected!")
    print("  This model WILL crash on TFLite Micro during AllocateTensors()")
    print("  The TFLite converter did not enforce symmetric quantization.")
else:
    print("\n[SUCCESS] All weight tensors are symmetric!")
    print("  Model should be compatible with TFLite Micro")

# Also check for any tensor with extremely unusual zero_point
print("\n[Checking for unusual zero_point values across ALL tensors]")
unusual_tensors = []
for tensor in all_tensor_details:
    zp = tensor['quantization'][1]
    if abs(zp) > 100:  # Unusually large zero_point
        unusual_tensors.append({
            'name': tensor['name'],
            'shape': tensor['shape'],
            'dtype': tensor['dtype'],
            'zp': zp,
            'scale': tensor['quantization'][0]
        })

if unusual_tensors:
    print(f"  Found {len(unusual_tensors)} tensors with |zero_point| > 100:")
    for t in unusual_tensors[:10]:
        print(f"    {t['name']}: zp={t['zp']}, scale={t['scale']:.6f}")
else:
    print("  No unusual zero_point values found")

print("\n" + "=" * 70)
