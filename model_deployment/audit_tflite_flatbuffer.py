"""
TFLite Model Audit using FlatBuffer
====================================

Inspect TFLite models without TensorFlow by parsing the FlatBuffer directly.
"""

import struct
import os

def read_flatbuffer(fpath):
    """Read and parse TFLite FlatBuffer."""
    with open(fpath, 'rb') as f:
        data = f.read()
    return data

def parse_tflite_header(data):
    """Parse TFLite file header."""
    # First 4 bytes: flatbuffer offset
    offset = struct.unpack('<I', data[:4])[0]
    return offset

def inspect_tflite(fpath):
    """Basic TFLite inspection."""
    size = os.path.getsize(fpath)
    print(f"  Size: {size:,} bytes ({size/1024/1024:.2f} MB)")

    data = read_flatbuffer(fpath)
    offset = parse_tflite_header(data)

    # Check if it's a valid TFLite file
    if offset < len(data):
        print(f"  FlatBuffer offset: {offset}")
        print(f"  [OK] Valid TFLite structure")
    else:
        print(f"  [ERROR] Invalid FlatBuffer offset")

print("=" * 70)
print("TFLITE MODEL AUDIT (FlatBuffer)")
print("=" * 70)

TFLITE_MODELS = [
    "model_deployment/cotton_disease_deployment/cotton_disease.tflite",
    "model_deployment/cotton_disease_deployment_int8/cotton_disease_int8.tflite"
]

for fpath in TFLITE_MODELS:
    if os.path.exists(fpath):
        print(f"\n{fpath}")
        inspect_tflite(fpath)
    else:
        print(f"\n{fpath}: NOT FOUND")

print("\n" + "=" * 70)
print("NOTE: Full tensor inspection requires TensorFlow or flatc compiler")
print("=" * 70)
