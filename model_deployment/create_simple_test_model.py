"""
Create a minimal TFLite model for ESP32-S3 compatibility testing
Simple fully connected network to verify TFLite Micro can allocate tensors and run inference
"""

import tensorflow as tf
import numpy as np
from pathlib import Path

# Create a simple model: Input [1, 10] -> Dense(16) -> Dense(8) -> Output [1, 3]
def create_simple_model():
    model = tf.keras.Sequential([
        tf.keras.layers.Input(shape=(10,), name='input'),
        tf.keras.layers.Dense(16, activation='relu', name='dense1'),
        tf.keras.layers.Dense(8, activation='relu', name='dense2'),
        tf.keras.layers.Dense(3, activation='softmax', name='output')
    ])
    return model

# Create and compile model
print("Creating simple test model...")
model = create_simple_model()
model.compile(optimizer='adam', loss='categorical_crossentropy', metrics=['accuracy'])

# Generate dummy training data for quantization
dummy_input = np.random.randn(100, 10).astype(np.float32)
dummy_output = np.random.randint(0, 3, size=(100, 3))
dummy_output = tf.keras.utils.to_categorical(dummy_output, 3).astype(np.float32)

print("Training model briefly for quantization...")
model.fit(dummy_input, dummy_output, epochs=5, verbose=0)

# Convert to TFLite with INT8 quantization
print("Converting to INT8 TFLite...")
converter = tf.lite.TFLiteConverter.from_keras_model(model)
converter.optimizations = [tf.lite.Optimize.DEFAULT]
converter.target_spec.supported_ops = [tf.lite.OpsSet.TFLITE_BUILTINS]
converter.inference_input_type = tf.int8
converter.inference_output_type = tf.int8

# Convert and save
tflite_model = converter.convert()
output_path = Path(r"D:\Student Projects\Plant_Disease_Identifier -loacal\model_deployment\simple_test_model_int8.tflite")
output_path.write_bytes(tflite_model)

print(f"Simple test model saved to: {output_path}")
print(f"Model size: {len(tflite_model)} bytes ({len(tflite_model) / 1024:.2f} KB)")

# Test the converted model
print("\nTesting converted model...")
interpreter = tf.lite.Interpreter(model_path=str(output_path))
interpreter.allocate_tensors()

input_details = interpreter.get_input_details()
output_details = interpreter.get_output_details()

print("\nInput details:")
print(f"  Shape: {input_details[0]['shape']}")
print(f"  Type: {input_details[0]['dtype']}")
print(f"  Scale: {input_details[0]['quantization'][0]}")
print(f"  Zero point: {input_details[0000]['quantization'][1]}")

print("\nOutput details:")
print(f"  Shape: {output_details[0]['shape']}")
print(f"  Type: {output_details[0]['dtype']}")
print(f"  Scale: {output_details[0]['quantization'][0]}")
print(f"  Zero point: {output_details[0]['quantization'][1]}")

# Test inference
test_input = np.random.randint(0, 100, size=(1, 10), dtype=np.int8)
interpreter.set_tensor(input_details[0]['index'], test_input)
interpreter.invoke()
output = interpreter.get_tensor(output_details[0]['index'])

print("\nTest inference successful!")
print(f"Output shape: {output.shape}")
print(f"Output values: {output}")

print("\n" + "="*70)
print("SIMPLE TEST MODEL READY FOR ESP32 TESTING")
print("="*70)
print(f"Model file: {output_path}")
print(f"Copy this file to SD card as: /plant_ai/model/simple_test.tflite")
print("This model uses only Dense (FullyConnected) and Softmax operators")
