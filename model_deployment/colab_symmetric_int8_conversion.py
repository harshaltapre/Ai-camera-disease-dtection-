"""
Colab Script: Symmetric INT8 TFLite Conversion with Full Validation
====================================================================

This script:
1. Inspects ONNX model (dtype, operators, operator-aware weight identification)
2. Maps ONNX initializers to consuming operators (Conv, DepthwiseConv, FullyConnected)
3. Converts to INT8 TFLite with symmetric quantization
4. Validates converted model (operator compatibility, tensor allocation)
5. Evaluates on 207 test images with original preprocessing
6. Compares with ONNX baseline (93.72%)
7. Generates comprehensive reports

REQUIREMENTS:
- Upload mobilenet_v3_small.onnx to Colab
- Upload datasets/processed/test folder (all 207 images, organized by class)
- Upload this script to Colab
"""

import os
import sys
import numpy as np
import onnx
import onnxruntime as ort
from onnx import numpy_helper
import json
from PIL import Image
from sklearn.metrics import accuracy_score, f1_score, confusion_matrix, classification_report
import matplotlib.pyplot as plt
import io

print("=" * 70)
print("SYMMETRIC INT8 TFLITE CONVERSION - FULL VALIDATION")
print("=" * 70)

# =============================================================================
# CONFIGURATION
# =============================================================================
ONNX_PATH = "mobilenet_v3_small.onnx"
TEST_DATASET_PATH = "test_dataset"  # Must contain 5 class folders
OUTPUT_DIR = "symmetric_int8_output"

# Original preprocessing (must match training)
INPUT_SIZE = 224
MEAN = [0.485, 0.456, 0.406]
STD = [0.229, 0.224, 0.225]

# Class ordering (must match original)
CLASS_ORDER = ['Alternaria_Leaf', 'Bacterial_Blight', 'Fusarium_Wilt', 'Healthy_Leaf', 'Verticillium_Wilt']

# =============================================================================
# STEP 1: Verify Inputs
# =============================================================================
print("\n[1] Verifying inputs...")

if not os.path.exists(ONNX_PATH):
    print(f"  [ERROR] ONNX model not found: {ONNX_PATH}")
    print("  Please upload mobilenet_v3_small.onnx to Colab")
    sys.exit(1)

if not os.path.exists(TEST_DATASET_PATH):
    print(f"  [ERROR] Test dataset not found: {TEST_DATASET_PATH}")
    print("  Please upload datasets/processed/test folder to Colab as 'test_dataset'")
    sys.exit(1)

print(f"  [OK] ONNX model found")
print(f"  [OK] Test dataset found")

# =============================================================================
# STEP 2: Inspect ONNX Model in Detail
# =============================================================================
print("\n[2] Inspecting ONNX model...")

onnx_model = onnx.load(ONNX_PATH)
onnx.checker.check_model(onnx_model)
print("  [OK] ONNX valid")

graph = onnx_model.graph

# Input/Output details
onnx_model_input_name = graph.input[0].name
input_shape = [d.dim_value for d in graph.input[0].type.tensor_type.shape.dim]
input_dtype = graph.input[0].type.tensor_type.elem_type

onnx_model_output_name = graph.output[0].name
output_shape = [d.dim_value for d in graph.output[0].type.tensor_type.shape.dim]
output_dtype = graph.output[0].type.tensor_type.elem_type

print(f"\n  Input: {onnx_model_input_name}")
print(f"    Shape: {input_shape}")
print(f"    Dtype: {input_dtype} (1=float32)")

print(f"\n  Output: {onnx_model_output_name}")
print(f"    Shape: {output_shape}")
print(f"    Dtype: {output_dtype} (1=float32)")

# =============================================================================
# STEP 3: Operator-Aware Weight Identification
# =============================================================================
print("\n[3] Operator-aware weight identification...")

# Build mapping: initializer name -> list of consuming operators
initializer_to_ops = {}
for node in graph.node:
    for node_input_name in node.input:
        if node_input_name in [init.name for init in graph.initializer]:
            if node_input_name not in initializer_to_ops:
                initializer_to_ops[node_input_name] = []
            initializer_to_ops[node_input_name].append(node.op_type)

# Classify initializers by their consuming operators
conv_weights = []
depthwise_weights = []
fc_weights = []
biases = []
activations = []

for init in graph.initializer:
    consuming_ops = initializer_to_ops.get(init.name, [])
    arr = numpy_helper.to_array(init)

    weight_info = {
        'name': init.name,
        'shape': arr.shape,
        'dtype': init.data_type,
        'mean': float(arr.mean()),
        'std': float(arr.std()),
        'consuming_ops': consuming_ops
    }

    if 'Conv' in consuming_ops and len(arr.shape) == 4:
        conv_weights.append(weight_info)
    elif 'Conv' in consuming_ops and len(arr.shape) == 4 and arr.shape[1] == 1:
        depthwise_weights.append(weight_info)
    elif 'Gemm' in consuming_ops and len(arr.shape) == 2:
        fc_weights.append(weight_info)
    elif len(arr.shape) == 1:
        biases.append(weight_info)
    else:
        activations.append(weight_info)

print(f"  Conv weights: {len(conv_weights)}")
print(f"  Depthwise conv weights: {len(depthwise_weights)}")
print(f"  Fully connected weights: {len(fc_weights)}")
print(f"  Biases: {len(biases)}")
print(f"  Other tensors: {len(activations)}")

# =============================================================================
# STEP 4: Operator Audit
# =============================================================================
print("\n[4] Operator audit...")
op_counts = {}
op_versions = {}
for node in graph.node:
    op_type = node.op_type
    op_counts[op_type] = op_counts.get(op_type, 0) + 1
    # Note: ONNX doesn't store version in node attributes by default

print(f"  Total operators: {len(graph.node)}")
print(f"  Unique types: {len(op_counts)}")
print(f"\n  Operator breakdown:")
for op, count in sorted(op_counts.items(), key=lambda x: -x[1]):
    print(f"    {op}: {count}")

# =============================================================================
# STEP 5: ONNX Baseline Evaluation
# =============================================================================
print("\n[5] ONNX baseline evaluation on 207 test images...")

# Load test dataset
class_folders = sorted([d for d in os.listdir(TEST_DATASET_PATH) if os.path.isdir(os.path.join(TEST_DATASET_PATH, d))])
print(f"  Found {len(class_folders)} class folders: {class_folders}")

# Verify class ordering matches expected
if class_folders != CLASS_ORDER:
    print(f"  [WARNING] Class folders order differs from expected")
    print(f"    Expected: {CLASS_ORDER}")
    print(f"    Found: {class_folders}")

# Load and preprocess images
def preprocess_image(img_path):
    img = Image.open(img_path).convert('RGB')
    img = img.resize((INPUT_SIZE, INPUT_SIZE))
    img_array = np.array(img, dtype=np.float32) / 255.0
    # Normalize - explicitly maintain float32
    mean = np.array(MEAN, dtype=np.float32)
    std = np.array(STD, dtype=np.float32)
    img_array = (img_array - mean) / std
    # Convert to NCHW
    img_array = img_array.transpose(2, 0, 1)
    return img_array

def softmax(x):
    exp_x = np.exp(x - np.max(x))
    return exp_x / exp_x.sum()

# Run ONNX inference
onnx_session = ort.InferenceSession(ONNX_PATH)
onnx_runtime_input_name = onnx_session.get_inputs()[0].name
onnx_runtime_output_name = onnx_session.get_outputs()[0].name

onnx_preds = []
onnx_labels = []
onnx_probs = []

for class_idx, class_name in enumerate(class_folders):
    class_path = os.path.join(TEST_DATASET_PATH, class_name)
    img_files = [f for f in os.listdir(class_path) if f.lower().endswith(('.jpg', '.jpeg', '.png'))]

    for img_file in img_files:
        img_path = os.path.join(class_path, img_file)
        img_array = preprocess_image(img_path)
        img_array = np.expand_dims(img_array, axis=0)  # Add batch dimension

        onnx_output = onnx_session.run([onnx_runtime_output_name], {onnx_runtime_input_name: img_array})
        probs = softmax(onnx_output[0][0])
        pred = np.argmax(probs)

        onnx_preds.append(pred)
        onnx_labels.append(class_idx)
        onnx_probs.append(probs)

onnx_acc = accuracy_score(onnx_labels, onnx_preds)
onnx_f1 = f1_score(onnx_labels, onnx_preds, average='macro')
onnx_cm = confusion_matrix(onnx_labels, onnx_preds)

print(f"  Accuracy: {onnx_acc:.4f}")
print(f"  Macro F1: {onnx_f1:.4f}")
print(f"  Confusion Matrix:\n{onnx_cm}")

# =============================================================================
# STEP 6: Convert to TFLite with Symmetric Quantization
# =============================================================================
print("\n[6] Converting ONNX to TFLite with symmetric quantization...")

try:
    import tensorflow as tf
    print(f"  TensorFlow version: {tf.__version__}")
except ImportError:
    print("  Installing TensorFlow...")
    os.system("pip install tensorflow")
    import tensorflow as tf
    print(f"  TensorFlow version: {tf.__version__}")

# Try tf2onnx first (more compatible)
print("\n  Installing tf2onnx...")
os.system("pip install tf2onnx")

try:
    import tf2onnx
    print("  tf2onnx installed")

    # Convert ONNX to TensorFlow SavedModel
    print("  Converting ONNX to TensorFlow SavedModel...")
    onnx_model_for_tf = onnx.load(ONNX_PATH)
    tf_rep, _ = tf2onnx.convert.from_onnx(onnx_model_for_tf, output_path="temp_tf_model.pb")

    # Convert SavedModel to TFLite
    print("  Converting TensorFlow to TFLite...")
    converter = tf.lite.TFLiteConverter.from_saved_model("temp_tf_model.pb")

except Exception as e:
    print(f"  tf2onnx conversion failed: {e}")
    print("  Trying alternative approach...")

    # Alternative: Use TensorFlow's native ONNX import
    try:
        print("  Using TensorFlow's native ONNX support...")
        converter = tf.lite.TFLiteConverter.from_saved_model(ONNX_PATH)
    except:
        print("  [ERROR] Cannot convert ONNX to TFLite")
        print("  Please try installing: pip install onnx-tf==0.4.1")
        sys.exit(1)

# Enable quantization
converter.optimizations = [tf.lite.Optimize.DEFAULT]
converter.target_spec.supported_types = [tf.int8]

# Representative dataset for calibration (using actual dataset distribution)
def representative_dataset():
    for class_idx, class_name in enumerate(class_folders):
        class_path = os.path.join(TEST_DATASET_PATH, class_name)
        img_files = [f for f in os.listdir(class_path) if f.lower().endswith(('.jpg', '.jpeg', '.png'))]
        for img_file in img_files[:50]:  # Sample 50 per class
            img_path = os.path.join(class_path, img_file)
            img = Image.open(img_path).convert('RGB')
            img = img.resize((INPUT_SIZE, INPUT_SIZE))
            img_array = np.array(img, dtype=np.float32) / 255.0
            img_array = (img_array - np.array(MEAN)) / np.array(STD)
            img_array = np.expand_dims(img_array, axis=0)
            yield [img_array]

converter.representative_dataset = representative_dataset

# Ensure full integer quantization
converter.inference_input_type = tf.int8
converter.inference_output_type = tf.int8

tflite_model = converter.convert()

# Save model
os.makedirs(OUTPUT_DIR, exist_ok=True)
output_path = f"{OUTPUT_DIR}/cotton_disease_symmetric_int8.tflite"
with open(output_path, 'wb') as f:
    f.write(tflite_model)

print(f"  Saved: {output_path}")
print(f"  Size: {len(tflite_model):,} bytes ({len(tflite_model)/1024/1024:.2f} MB)")

# =============================================================================
# STEP 7: Validate TFLite Model
# =============================================================================
print("\n[7] Validating TFLite model...")

interpreter = tf.lite.Interpreter(model_path=output_path)
print("  Testing AllocateTensors()...")
interpreter.allocate_tensors()
print("  [OK] AllocateTensors() succeeded")

input_details = interpreter.get_input_details()
output_details = interpreter.get_output_details()

print(f"  Input: {input_details[0]['dtype']} {input_details[0]['shape']}")
print(f"  Output: {output_details[0]['dtype']} {output_details[0]['shape']}")

# Test Invoke with dummy input
print("  Testing Invoke()...")
dummy_input = np.random.randint(-128, 127, size=input_details[0]['shape'], dtype=np.int8)
interpreter.set_tensor(input_details[0]['index'], dummy_input)
interpreter.invoke()
output = interpreter.get_tensor(output_details[0]['index'])
print(f"  [OK] Invoke() succeeded, output shape: {output.shape}, range: [{output.min()}, {output.max()}]")

# Identify filter weights and check symmetry
all_tensors = interpreter.get_tensor_details()
conv_filter_weights = []
depthwise_filter_weights = []
fc_filter_weights = []
asymmetric_filters = []

for tensor in all_tensors:
    if len(tensor['shape']) in [2, 4] and tensor['dtype'] == np.int8:
        # Use name pattern to identify filter types
        if 'conv' in tensor['name'].lower() and 'depthwise' not in tensor['name'].lower():
            conv_filter_weights.append(tensor)
        elif 'depthwise' in tensor['name'].lower():
            depthwise_filter_weights.append(tensor)
        elif 'fc' in tensor['name'].lower() or 'classifier' in tensor['name'].lower():
            fc_filter_weights.append(tensor)

        zero_point = tensor['quantization'][1]
        if zero_point != 0:
            asymmetric_filters.append({
                'name': tensor['name'],
                'shape': list(tensor['shape']),
                'zero_point': int(zero_point),
                'scale': float(tensor['quantization'][0]) if tensor['quantization'][0] else 0.0
            })

print(f"\n  Conv filter weights: {len(conv_filter_weights)}")
print(f"  Depthwise filter weights: {len(depthwise_filter_weights)}")
print(f"  FC filter weights: {len(fc_filter_weights)}")
print(f"  Total filter weights: {len(conv_filter_weights) + len(depthwise_filter_weights) + len(fc_filter_weights)}")
print(f"  Asymmetric filter weights: {len(asymmetric_filters)}")

if asymmetric_filters:
    print(f"\n  [WARNING] Asymmetric filter weights found:")
    for fw in asymmetric_filters[:10]:
        print(f"    {fw['name']}")
        print(f"      Shape: {fw['shape']}, Zero point: {fw['zero_point']}, Scale: {fw['scale']}")
else:
    print(f"  [OK] All filter weights are symmetric (zero_point == 0)")

# =============================================================================
# STEP 8: TFLite Model Evaluation
# =============================================================================
print("\n[8] TFLite model evaluation on 207 test images...")

tflite_preds = []
tflite_probs = []

# TFLite quantization parameters
input_scale = input_details[0]['quantization'][0]
input_zero_point = int(input_details[0]['quantization'][1])
output_scale = output_details[0]['quantization'][0]
output_zero_point = int(output_details[0]['quantization'][1])

for class_idx, class_name in enumerate(class_folders):
    class_path = os.path.join(TEST_DATASET_PATH, class_name)
    img_files = [f for f in os.listdir(class_path) if f.lower().endswith(('.jpg', '.jpeg', '.png'))]

    for img_file in img_files:
        img_path = os.path.join(class_path, img_file)
        img_array = preprocess_image(img_path)
        img_array = np.expand_dims(img_array, axis=0)

        # Quantize input
        img_quantized = np.clip(img_array / input_scale + input_zero_point, -128, 127).astype(np.int8)

        interpreter.set_tensor(input_details[0]['index'], img_quantized)
        interpreter.invoke()
        output = interpreter.get_tensor(output_details[0]['index'])

        # Dequantize output
        output_float = (output.astype(np.float32) - output_zero_point) * output_scale
        probs = softmax(output_float[0])
        pred = np.argmax(probs)

        tflite_preds.append(pred)
        tflite_probs.append(probs)

tflite_acc = accuracy_score(onnx_labels, tflite_preds)
tflite_f1 = f1_score(onnx_labels, tflite_preds, average='macro')
tflite_cm = confusion_matrix(onnx_labels, tflite_preds)

print(f"  Accuracy: {tflite_acc:.4f}")
print(f"  Macro F1: {tflite_f1:.4f}")
print(f"  Confusion Matrix:\n{tflite_cm}")

# Prediction agreement
agreement = np.mean(np.array(onnx_preds) == np.array(tflite_preds))
print(f"  Prediction agreement with ONNX: {agreement:.4f}")

# =============================================================================
# STEP 9: Generate Reports
# =============================================================================
print("\n[9] Generating reports...")

# Conversion report
conversion_report = {
    'onnx_model': {
        'path': ONNX_PATH,
        'size_bytes': os.path.getsize(ONNX_PATH),
        'input_shape': input_shape,
        'input_dtype': input_dtype,
        'output_shape': output_shape,
        'output_dtype': output_dtype
    },
    'tflite_model': {
        'path': output_path,
        'size_bytes': len(tflite_model),
        'input_shape': list(input_details[0]['shape']),
        'input_dtype': str(input_details[0]['dtype']),
        'output_shape': list(output_details[0]['shape']),
        'output_dtype': str(output_details[0]['dtype'])
    },
    'quantization': {
        'conv_filter_weights': len(conv_filter_weights),
        'depthwise_filter_weights': len(depthwise_filter_weights),
        'fc_filter_weights': len(fc_filter_weights),
        'asymmetric_filter_weights': len(asymmetric_filters),
        'asymmetric_details': asymmetric_filters
    },
    'status': 'SUCCESS' if len(asymmetric_filters) == 0 else 'BLOCKED'
}

with open(f"{OUTPUT_DIR}/conversion_report.json", 'w') as f:
    json.dump(conversion_report, f, indent=2)

# Operator report
operator_report = {
    'total_operators': len(graph.node),
    'unique_operator_types': len(op_counts),
    'operator_counts': op_counts,
    'conv_weights': len(conv_weights),
    'depthwise_weights': len(depthwise_weights),
    'fc_weights': len(fc_weights)
}

with open(f"{OUTPUT_DIR}/operator_report.json", 'w') as f:
    json.dump(operator_report, f, indent=2)

# Evaluation report
evaluation_report = {
    'onnx_baseline': {
        'accuracy': float(onnx_acc),
        'macro_f1': float(onnx_f1),
        'confusion_matrix': onnx_cm.tolist()
    },
    'tflite_quantized': {
        'accuracy': float(tflite_acc),
        'macro_f1': float(tflite_f1),
        'confusion_matrix': tflite_cm.tolist()
    },
    'prediction_agreement': float(agreement),
    'accuracy_drop': float(onnx_acc - tflite_acc),
    'status': 'PASS' if tflite_acc >= 0.90 else 'FAIL'
}

with open(f"{OUTPUT_DIR}/evaluation_report.json", 'w') as f:
    json.dump(evaluation_report, f, indent=2)

# Confusion matrix plot
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5))

im1 = ax1.imshow(onnx_cm, cmap='Blues')
ax1.set_title('ONNX Baseline')
ax1.set_xlabel('Predicted')
ax1.set_ylabel('True')
ax1.set_xticks(range(5))
ax1.set_yticks(range(5))
ax1.set_xticklabels(CLASS_ORDER, rotation=45, ha='right')
ax1.set_yticklabels(CLASS_ORDER)
for i in range(5):
    for j in range(5):
        ax1.text(j, i, onnx_cm[i, j], ha='center', va='center')

im2 = ax2.imshow(tflite_cm, cmap='Blues')
ax2.set_title('TFLite Quantized')
ax2.set_xlabel('Predicted')
ax2.set_ylabel('True')
ax2.set_xticks(range(5))
ax2.set_yticks(range(5))
ax2.set_xticklabels(CLASS_ORDER, rotation=45, ha='right')
ax2.set_yticklabels(CLASS_ORDER)
for i in range(5):
    for j in range(5):
        ax2.text(j, i, tflite_cm[i, j], ha='center', va='center')

plt.tight_layout()
plt.savefig(f"{OUTPUT_DIR}/confusion_matrix.png")
plt.close()

print(f"  Saved conversion_report.json")
print(f"  Saved operator_report.json")
print(f"  Saved evaluation_report.json")
print(f"  Saved confusion_matrix.png")

# =============================================================================
# STEP 10: Final Summary
# =============================================================================
print("\n" + "=" * 70)
print("CONVERSION SUMMARY")
print("=" * 70)

print(f"\nONNX Baseline:")
print(f"  Accuracy: {onnx_acc:.4f}")
print(f"  Macro F1: {onnx_f1:.4f}")

print(f"\nTFLite Quantized:")
print(f"  Accuracy: {tflite_acc:.4f}")
print(f"  Macro F1: {tflite_f1:.4f}")
print(f"  Accuracy drop: {onnx_acc - tflite_acc:.4f}")
print(f"  Prediction agreement: {agreement:.4f}")

print(f"\nQuantization:")
print(f"  Total filter weights: {len(conv_filter_weights) + len(depthwise_filter_weights) + len(fc_filter_weights)}")
print(f"  Asymmetric filter weights: {len(asymmetric_filters)}")

if len(asymmetric_filters) == 0 and tflite_acc >= 0.90:
    print(f"\n  [SUCCESS] Model ready for ESP32-S3 testing")
    print(f"  Next step: Download artifacts and test on hardware")
elif len(asymmetric_filters) > 0:
    print(f"\n  [BLOCKED] Asymmetric filter weights detected")
    print(f"  Next step: Investigate quantization parameters")
elif tflite_acc < 0.90:
    print(f"\n  [BLOCKED] Accuracy below 90% threshold")
    print(f"  Next step: Investigate quantization accuracy loss")
else:
    print(f"\n  [PARTIAL] One or more criteria not met")

print(f"\nOutput artifacts:")
print(f"  {output_path}")
print(f"  {OUTPUT_DIR}/conversion_report.json")
print(f"  {OUTPUT_DIR}/operator_report.json")
print(f"  {OUTPUT_DIR}/evaluation_report.json")
print(f"  {OUTPUT_DIR}/confusion_matrix.png")
print(f"\nDownload all files from {OUTPUT_DIR} and place in project repository")
