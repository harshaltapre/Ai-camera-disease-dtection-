"""
Copy this entire script to a Google Colab notebook and run it to generate a simple TFLite test model.
"""

import tensorflow as tf
import numpy as np
from google.colab import files

print(f"TensorFlow version: {tf.__version__}")

# Create a simple model: Input [1, 10] -> Dense(16) -> Dense(8) -> Output [1, 3]
def create_simple_model():
    model = tf.keras.Sequential([
        tf.keras.layers.Input(shape=(10,), name='input'),
        tf.keras.layers.Dense(16, activation='relu', name='dense1'),
        tf.keras.layers.Dense(8, activation='relu', name='dense2'),
        tf.keras.layers.Dense(3, activation='softmax', name='output')
    ])
    return model

print("Creating simple test model...")
model = create_simple_model()
model.compile(optimizer='adam', loss='categorical_crossentropy', metrics=['accuracy'])
model.summary()

# Generate dummy training data for quantization
dummy_input = np.random.randn(100, 10).astype(np.float32)
dummy_output = np.random.randint(0, 3, size=(100,))
dummy_output = tf.keras.utils.to_categorical(dummy_output, 3).astype(np.float32)

print("Training model briefly for quantization...")
model.fit(dummy_input, dummy_output, epochs=5, verbose=0)
print("Training complete.")

# Convert to TFLite with INT8 quantization
print("Converting to INT8 TFLite...")
converter = tf.lite.TFLiteConverter.from_keras_model(model)
converter.optimizations = [tf.lite.Optimize.DEFAULT]
converter.target_spec.supported_ops = [tf.lite.OpsSet.TFLITE_BUILTINS_INT8]
converter.inference_input_type = tf.int8
converter.inference_output_type = tf.int8

# Add representative dataset for INT8 quantization
def representative_dataset():
    for i in range(100):
        yield [dummy_input[i:i+1].astype(np.float32)]

converter.representative_dataset = representative_dataset

tflite_model = converter.convert()
print(f"Model size: {len(tflite_model)} bytes ({len(tflite_model) / 1024:.2f} KB)")

# Test the converted model
print("\nTesting converted model...")
interpreter = tf.lite.Interpreter(model_content=tflite_model)
interpreter.allocate_tensors()

input_details = interpreter.get_input_details()
output_details = interpreter.get_output_details()

print("\nInput details:")
print(f"  Shape: {input_details[0]['shape']}")
print(f"  Type: {input_details[0]['dtype']}")
print(f"  Scale: {input_details[0]['quantization'][0]}")
print(f"  Zero point: {input_details[0]['quantization'][1]}")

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

# Save and download
model_filename = 'simple_test_model_int8.tflite'
with open(model_filename, 'wb') as f:
    f.write(tflite_model)

print(f"\n{'='*70}")
print("SIMPLE TEST MODEL READY FOR ESP32 TESTING")
print("="*70)
print(f"Model file: {model_filename}")
print(f"Model size: {len(tflite_model)} bytes")
print("\nInstructions:")
print("1. Download this file using the button below")
print("2. Copy to SD card as: /plant_ai/model/simple_test.tflite")
print("3. Update test_inference.ino to use simple_test.tflite")
print("4. Upload and test on ESP32-S3")

files.download(model_filename)
