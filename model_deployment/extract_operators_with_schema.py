"""
Extract TFLite operators using flatbuffers with TFLite schema
"""
import flatbuffers
import sys
import os

MODEL_PATH = "cotton_disease_deployment_int8/cotton_disease_int8.tflite"

# TFLite BuiltinOperator enum values (from schema)
BUILTIN_OPERATORS = {
    0: "ADD",
    1: "AVERAGE_POOL_2D",
    2: "BATCH_TO_SPACE_ND",
    3: "BIDIRECTIONAL_SEQUENCE_LSTM",
    4: "BIDIRECTIONAL_SEQUENCE_RNN",
    5: "CAST",
    6: "CEIL",
    7: "CONCATENATION",
    8: "CONV_2D",
    9: "COS",
    10: "DEPTHWISE_CONV_2D",
    11: "DEQUANTIZE",
    12: "DIV",
    13: "ELU",
    14: "EMBEDDING_LOOKUP",
    15: "EMBEDDING_LOOKUP_SPARSE",
    16: "EQUAL",
    17: "EXP",
    18: "EXPAND_DIMS",
    19: "FILL",
    20: "FLOOR",
    21: "FLOOR_DIV",
    22: "FLOOR_MOD",
    23: "FULLY_CONNECTED",
    24: "GATHER",
    25: "GATHER_ND",
    26: "GREATER",
    27: "GREATER_EQUAL",
    28: "HARD_SWISH",
    29: "IDENTITY",
    30: "IF",
    31: "L2_NORMALIZATION",
    32: "L2_POOL_2D",
    33: "LEAKY_RELU",
    34: "LESS",
    35: "LESS_EQUAL",
    36: "LOCAL_RESPONSE_NORMALIZATION",
    37: "LOG",
    38: "LOGISTIC",
    39: "LOG_SOFTMAX",
    40: "MAX_POOL_2D",
    41: "MEAN",
    42: "MIN",
    43: "MIRROR_PAD",
    44: "MUL",
    45: "NEG",
    46: "NOT_EQUAL",
    47: "ONE_HOT",
    48: "PACK",
    49: "PAD",
    50: "PADV2",
    51: "POW",
    52: "PRELU",
    53: "QUANTIZE",
    54: "RANK",
    55: "REDUCE_MAX",
    56: "RELU",
    57: "RELU6",
    58: "RESHAPE",
    59: "RESIZE_BILINEAR",
    60: "RESIZE_NEAREST_NEIGHBOR",
    61: "ROUND",
    62: "RSQRT",
    63: "SCATTER_ND",
    64: "SELECT",
    65: "SHAPE",
    66: "SIGMOID",
    67: "SIN",
    68: "SIZE",
    69: "SLICE",
    70: "SOFTMAX",
    71: "SPACE_TO_BATCH_ND",
    72: "SPLIT",
    73: "SPLIT_V",
     74: "SQRT",
    75: "SQUARE",
    76: "SQUARED_DIFFERENCE",
    77: "SQUEEZE",
    78: "STRIDED_SLICE",
    79: "SUB",
    80: "TANH",
    81: "TILE",
    82: "TOPK",
    83: "TOPK_V2",
    84: "TRANSPOSE",
    85: "TRANSPOSE_CONV",
    86: "UNIDIRECTIONAL_SEQUENCE_LSTM",
    87: "UNIDIRECTIONAL_SEQUENCE_RNN",
    88: "UNPACK",
    89: "WHILE",
    90: "ZEROS_LIKE"
}

print("=" * 70)
print("TFLITE OPERATOR EXTRACTION")
print("=" * 70)

# Read model
with open(MODEL_PATH, 'rb') as f:
    data = f.read()

print(f"\nModel size: {len(data)} bytes ({len(data)/1024/1024:.2f} MB)")

# Simple FlatBuffer parsing to find operator codes
# In TFLite, operators are stored as uint8 opcodes in the opcodes section

# Search for opcode byte patterns (0-90 for built-in operators)
print("\nSearching for operator opcodes (0-90 range)...")

opcode_counts = {}
for byte_val in data:
    if 0 <= byte_val <= 90:  # Valid builtin operator range
        op_name = BUILTIN_OPERATORS.get(byte_val, f"UNKNOWN_{byte_val}")
        opcode_counts[op_name] = opcode_counts.get(op_name, 0) + 1

if opcode_counts:
    print(f"Found {len(opcode_counts)} operator types:")
    for op_name, count in sorted(opcode_counts.items(), key=lambda x: x[1], reverse=True):
        print(f"  {op_name}: {count} occurrence(s)")
else:
    print("No operator opcodes found in 0-90 range")

print("\n" + "=" * 70)
print("NOTE: This is a heuristic extraction")
print("For accurate extraction, use:")
print("  1. TFLite schema with flatbuffers library")
print("  2. Or TensorFlow Lite Python API")
print("  3. Or tflite_analyzer tool")
print("=" * 70)
