"""
Convert ONNX to Symmetric INT8 TFLite
=====================================

Generate a TFLite model with symmetric quantization for TFLite Micro compatibility.
"""

import onnx
import numpy as np
from pathlib import Path

print("=" * 70)
print("CONVERT ONNX TO SYMMETRIC INT8 TFLITE")
print("=" * 70)

ONNX_PATH = "mobilenet_v3_small.onnx"
OUTPUT_DIR = "model_deployment/symmetric_int8"

print("\n[1] Verifying ONNX model...")
onnx_model = onnx.load(ONNX_PATH)
onnx.checker.check_model(onnx_model)
print("  [OK] ONNX valid")

print("\n[2] Checking TensorFlow availability...")
try:
    import tensorflow as tf
    print(f"  TensorFlow version: {tf.__version__}")
except ImportError:
    print("  [ERROR] TensorFlow not installed")
    print("  Please install: pip install tensorflow==2.15.0")
    print("  Note: TensorFlow 2.21+ has API changes")
    exit(1)

print("\n[3] Converting ONNX to TensorFlow...")

# Use onnx-tf converter
try:
    import onnx_tf
    print("  onnx-tf available")
except ImportError:
    print("  Installing onnx-tf...")
    import subprocess
    subprocess.run(["pip", "install", "onnx-tf"], check=True)
    import onnx_tf

# Convert ONNX to TensorFlow model
tf_model = onnx_tf.backend.prepare(onnx_model)
tf_model.export_graph("temp_tf_model")

print("\n[4] Converting TensorFlow to TFLite with symmetric quantization...")

converter = tf.lite.TFLiteConverter.from_saved_model("temp_tf_model")

# Enable quantization
converter.optimizations = [tf.lite.Optimize.DEFAULT]
converter.target_spec.supported_types = [tf.int8]

# Representative dataset for calibration
def representative_dataset():
    for _ in range(100):
        data = np.random.rand(1, 224, 224, 3).astype(np.float32)
        yield [data]

converter.representative_dataset = representative_dataset

# Ensure full integer quantization
converter.inference_input_type = tf.int8
converter.inference_output_type = tf.int8

tflite_model = converter.convert()

print("\n[5] Saving model...")
Path(OUTPUT_DIR).mkdir(exist_ok=True)
output_path = f"{OUTPUT_DIR}/cotton_disease_symmetric_int8.tflite"
with open(output_path, 'wb') as f:
    f.write(tflite_model)

print(f"  Saved: {output_path}")
print(f"  Size: {len(tflite_model):,} bytes ({len(tflite_model)/1024/1024:.2f} MB)")

print("\n[6] Verifying symmetric quantization...")
interpreter = tf.lite.Interpreter(model_path=output_path)
interpreter.allocate_tensors()

input_details = interpreter.get_input_details()
output_details = interpreter.get_output_details()

print(f"  Input: {input_details[0]['dtype']} {input_details[0]['shape']}")
print(f"  Output: {output_details[0]['dtype']} {output_details[0]['shape']}")

# Check for asymmetric weights
all_tensors = interpreter.get_tensor_details()
asymmetric_count = 0
for tensor in all_tensors:
    if len(tensor['shape']) in [2, 4] and tensor['dtype'] == np.int8:
        zero_point = tensor['quantization'][1]
        if zero_point != 0:
            asymmetric_count += 1
            print(f"  [WARNING] Asymmetric tensor: {tensor['name']} (zero_point={zero_point})")

if asymmetric_count == 0:
    print("  [OK] All weight tensors are symmetric")
else:
    print(f"  [WARNING] {asymmetric_count} asymmetric tensors found")

print("\n" + "=" * 70)
print("CONVERSION COMPLETE")
print("=" * 70)
print("\nNext steps:")
print("  1. Evaluate accuracy on 207 test images")
print("  2. If accuracy >= 90%, test on ESP32-S3")
print("  3. If asymmetric weights persist, investigate QAT or TensorFlow flags")
