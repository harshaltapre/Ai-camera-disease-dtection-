"""
Inspect TFLite Model for ESP32-S3 Compatibility
"""

import tensorflow as tf
import json

model_path = "model_deployment/cotton_disease_deployment/cotton_disease.tflite"

print("=" * 70)
print("TFLITE MODEL INSPECTION")
print("=" * 70)

# Load model
interpreter = tf.lite.Interpreter(model_path=model_path)
interpreter.allocate_tensors()

# Get input/output details
input_details = interpreter.get_input_details()
output_details = interpreter.get_output_details()

print("\nInput Details:")
for detail in input_details:
    print(f"  Name: {detail['name']}")
    print(f"  Shape: {detail['shape']}")
    print(f"  Type: {detail['dtype']}")
    print(f"  Quantization: {detail['quantization']}")

print("\nOutput Details:")
for detail in output_details:
    print(f"  Name: {detail['name']}")
    print(f"  Shape: {detail['shape']}")
    print(f"  Type: {detail['dtype']}")
    print(f"  Quantization: {detail['quantization']}")

# Get operators
with open(model_path, 'rb') as f:
    model_data = f.read()

flatbuffer_model = tf.lite.FlatBufferModel.GetModelFromBuffer(model_data)
opcodes = [flatbuffer_model.OperatorCodes(i).DeprecatedOpcodeCode()
           for i in range(flatbuffer_model.OperatorCodesLength())]

print(f"\nOperators (Total: {len(opcodes)}):")
for i, opcode in enumerate(opcodes):
    print(f"  {i}: {opcode}")

# Model size
import os
size_mb = os.path.getsize(model_path) / 1024 / 1024
print(f"\nModel Size: {size_mb:.2f} MB")

# Check quantization
input_dtype = input_details[0]['dtype']
output_dtype = output_details[0]['dtype']

print(f"\nQuantization Type:")
if input_dtype == tf.uint8 and output_dtype == tf.int8:
    print("  INT8 quantization (uint8 input, int8 output)")
elif input_dtype == tf.float32 and output_dtype == tf.float32:
    print("  FP32 (no quantization)")
else:
    print(f"  Mixed: input {input_dtype}, output {output_dtype}")
