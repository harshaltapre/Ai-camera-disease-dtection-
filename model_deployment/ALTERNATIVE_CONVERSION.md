# Alternative Conversion: TensorFlow Converter Backend

## Issue
The `FILL` operator is not supported for strict full integer quantization in onnx2tf's default `flatbuffer_direct` backend.

## Solution
Use the TensorFlow converter backend (`-tb tf_converter`) which may have better operator support for quantization.

## Corrected Command

```python
!onnx2tf -i mobilenet_v3_small.onnx -oiqt -qt per-channel -iqd int8 -oqd int8 -cind "input" "calib_data.npy" "[[[[0.485,0.456,0.406]]]]" "[[[[0.229,0.224,0.225]]]]" -tb tf_converter
```

**Added flag:** `-tb tf_converter` (use TensorFlow converter backend instead of flatbuffer_direct)

## Alternative: Use SavedModel + TensorFlow Converter

If the above still fails, we can:
1. Export to SavedModel first
2. Use TensorFlow's native TFLite converter with representative dataset

### Step 1: Export to SavedModel
```python
!onnx2tf -i mobilenet_v3_small.onnx -o saved_model -osd
```

### Step 2: Convert to INT8 TFLite using TensorFlow
```python
import tensorflow as tf

def representative_dataset():
    import numpy as np
    calib_data = np.load("calib_data.npy")
    for i in range(len(calib_data)):
        # Apply ImageNet normalization
        img = calib_data[i:i+1]
        img_normalized = (img - np.array([0.485, 0.456, 0.406])) / np.array([0.229, 0.224, 0.225])
        yield [img_normalized.astype(np.float32)]

converter = tf.lite.TFLiteConverter.from_saved_model("saved_model")
converter.optimizations = [tf.lite.Optimize.DEFAULT]
converter.representative_dataset = representative_dataset
converter.target_spec.supported_ops = [tf.lite.OpsSet.TFLITE_BUILTINS_INT8]
converter.inference_input_type = tf.int8
converter.inference_output_type = tf.int8

tflite_model = converter.convert()

with open("mobilenet_v3_small_int8.tflite", 'wb') as f:
    f.write(tflite_model)

print(f"Model saved: {len(tflite_model) / 1024 / 1024:.2f} MB")
```

## Try the TensorFlow Converter Backend First

Run this command:
```python
!onnx2tf -i mobilenet_v3_small.onnx -oiqt -qt per-channel -iqd int8 -oqd int8 -cind "input" "calib_data.npy" "[[[[0.485,0.456,0.406]]]]" "[[[[0.229,0.224,0.225]]]]" -tb tf_converter
```

If this fails, use the SavedModel + TensorFlow converter approach.
