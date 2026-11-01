"""
Extract TFLite operators using flatbuffers and minimal parsing
"""
import struct
import sys
import os

MODEL_PATH = "cotton_disease_deployment_int8/cotton_disease_int8.tflite"

print("=" * 70)
print("TFLITE MODEL INSPECTION")
print("=" * 70)

# Read model
with open(MODEL_PATH, 'rb') as f:
    data = f.read()

print(f"\nModel size: {len(data)} bytes ({len(data)/1024/1024:.2f} MB)")

# TFLite FlatBuffer starts with a 4-byte offset to the root table
offset = struct.unpack('<I', data[:4])[0]
print(f"Root table offset: {offset} (0x{offset:x})")

# Parse FlatBuffer offset-based structure
# This is a simplified parser - we'll look for known patterns

# Try to find strings that might be operator names
# TFLite uses opcode IDs, but some debugging models might have string tables

# Search for common TFLite opcode names in the binary
tflite_opcodes = [
    "ADD", "AVERAGE_POOL_2D", "BATCH_TO_SPACE_ND", "BIDIRECTIONAL_SEQUENCE_LSTM",
    "BIDIRECTIONAL_SEQUENCE_RNN", "CAST", "CEIL", "CONCATENATION", "CONV_2D",
    "COS", "DEPTHWISE_CONV_2D", "DEQUANTIZE", "DIV", "ELU", "EMBEDDING_LOOKUP",
    "EMBEDDING_LOOKUP_SPARSE", "EQUAL", "EXP", "EXPAND_DIMS", "FILL", "FLOOR",
    "FLOOR_DIV", "FLOOR_MOD", "FULLY_CONNECTED", "GATHER", "GATHER_ND", "GREATER",
    "GREATER_EQUAL", "HARD_SWISH", "IDENTITY", "IF", "L2_NORMALIZATION",
    "L2_POOL_2D", "LEAKY_RELU", "LESS", "LESS_EQUAL", "LOCAL_RESPONSE_NORMALIZATION",
    "LOG", "LOGISTIC", "LOG_SOFTMAX", "MAX_POOL_2D", "MEAN", "MIN", "MIRROR_PAD",
    "MUL", "NEG", "NOT_EQUAL", "ONE_HOT", "PACK", "PAD", "PADV2", "POW",
    "PRELU", "QUANTIZE", "RANK", "REDUCE_MAX", "RELU", "RELU6", "RESHAPE",
    "RESIZE_BILINEAR", "RESIZE_NEAREST_NEIGHBOR", "ROUND", "RSQRT", "SCATTER_ND",
    "SELECT", "SHAPE", "SIGMOID", "SIN", "SIZE", "SLICE", "SOFTMAX",
    "SPACE_TO_BATCH_ND", "SPLIT", "SPLIT_V", "SQRT", "SQUARE", "SQUARED_DIFFERENCE",
    "SQUEEZE", "STRIDED_SLICE", "SUB", "TANH", "TILE", "TOPK", "TOPK_V2",
    "TRANSPOSE", "TRANSPOSE_CONV", "UNIDIRECTIONAL_SEQUENCE_LSTM",
    "UNIDIRECTIONAL_SEQUENCE_RNN", "UNPACK", "WHILE", "ZEROS_LIKE"
]

print("\nSearching for operator opcodes in model file...")
found_ops = []
for op in tflite_opcodes:
    if op.encode('utf-8') in data:
        count = data.count(op.encode('utf-8'))
        if count > 0:
            found_ops.append((op, count))

if found_ops:
    print(f"Found {len(found_ops)} opcode references:")
    for op, count in found_ops:
        print(f"  {op}: {count} occurrence(s)")
else:
    print("No opcode strings found (expected - TFLite uses numeric opcodes)")

# Try to parse as FlatBuffer more intelligently
# TFLite schema is complex, but we can try to extract some metadata

print("\n" + "=" * 70)
print("Binary structure analysis")
print("=" * 70)

# Check for known TFLite FlatBuffer markers
if b'TFL3' in data:
    print("Format: TFLite v3")
elif b'TFL2' in data:
    print("Format: TFLite v2")
else:
    print("Format: Unknown (likely TFLite v3 with offset)")

# Look for quantization parameters
print("\nSearching for quantization patterns...")
# INT8 models often have specific patterns for scale and zero_point

# Count occurrence of common byte patterns that might indicate opcodes
# TFLite opcodes are typically stored as uint8 values
print("\nOpcode byte frequency analysis (first 256 unique bytes):")
byte_counts = {}
for b in data[:10000]:  # Sample first 10KB
    byte_counts[b] = byte_counts.get(b, 0) + 1

# Get top 20 most frequent bytes
sorted_bytes = sorted(byte_counts.items(), key=lambda x: x[1], reverse=True)[:20]
print("Top 20 byte values in first 10KB:")
for byte_val, count in sorted_bytes:
    print(f"  0x{byte_val:02x} ({byte_val:3d}): {count:4d} occurrences")

print("\n" + "=" * 70)
print("Analysis complete")
print("=" * 70)
print("\nNote: Full operator extraction requires:")
print("  1. TFLite FlatBuffer schema (schema_generated.h)")
print("  2. flatbuffers Python library with schema")
print("  3. Or TensorFlow Lite Python API")
print("\nWithout these, we can only do basic binary inspection.")
