"""
Simple TFLite model inspection using flatbuffers
"""

import sys
from pathlib import Path

MODEL_PATH = r"D:\Student Projects\Plant_Disease_Identifier -loacal\model_deployment\cotton_disease_deployment_int8\cotton_disease_int8.tflite"

def simple_inspect():
    """Basic binary inspection of TFLite model"""
    with open(MODEL_PATH, 'rb') as f:
        data = f.read()

    print("=" * 70)
    print("TFLITE MODEL BASIC INSPECTION")
    print("=" * 70)
    print(f"Model path: {MODEL_PATH}")
    print(f"Model size: {len(data)} bytes ({len(data) / 1024 / 1024:.2f} MB)")
    print()

    # Check first few bytes for TFLite identifier
    print("First 20 bytes (hex):")
    print(" ".join(f"{b:02x}" for b in data[:20]))
    print()

    # Look for common operator codes in the binary
    # This is a heuristic - we're searching for patterns

    print("=" * 70)
    print("RECOMMENDATION")
    print("=" * 70)
    print()
    print("For detailed operator inspection, use:")
    print("1. flatc (FlatBuffers compiler) with TFLite schema")
    print("2. Netron (web-based visualizer): https://netron.app")
    print("3. TensorFlow Lite Model Analyzer")
    print()
    print("Upload the model to Netron to see:")
    print("- All operators in the graph")
    print("- Tensor shapes and types")
    print("- Quantization parameters")
    print("- Graph structure")
    print()

if __name__ == "__main__":
    simple_inspect()
