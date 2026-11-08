"""
Phase 7C Task 2: TFLite INT8 Numerical Validation and Quantization Audit
======================================================================

Google Colab script to validate the TFLite INT8 model on the complete
validation dataset and perform quantization analysis.

INSTRUCTIONS:
1. Upload these files to Google Colab:
   - mobilenet_v3_small_best.pt
   - mobilenet_v3_small.onnx
   - cotton_disease_deployment/cotton_disease.tflite
   - cotton_disease_deployment_int8/cotton_disease_int8.tflite
   - class_mapping.json
   - datasets/metadata/split_manifest.csv
   - datasets/processed/ (full dataset or at least val split)

2. Run this script in Colab

3. Download the generated report
"""

import torch
import torch.nn as nn
import torchvision.models as models
import torchvision.transforms as transforms
from torch.utils.data import DataLoader, Dataset
from PIL import Image
import json
import csv
import numpy as np
import os
from pathlib import Path
import tensorflow as tf
import onnx
import onnxruntime as ort
from sklearn.metrics import classification_report, confusion_matrix, f1_score, precision_score, recall_score

print("=" * 70)
print("PHASE 7C TASK 2: TFLITE INT8 VALIDATION")
print("=" * 70)

# =============================================================================
# Configuration
# =============================================================================
PROJECT_ROOT = Path(".")
CHECKPOINT_PATH = PROJECT_ROOT / "mobilenet_v3_small_best.pt"
ONNX_PATH = PROJECT_ROOT / "mobilenet_v3_small.onnx"
TFLITE_FP32_PATH = PROJECT_ROOT / "cotton_disease_deployment/cotton_disease.tflite"
TFLITE_INT8_PATH = PROJECT_ROOT / "cotton_disease_deployment_int8/cotton_disease_int8.tflite"
CLASS_MAPPING_PATH = PROJECT_ROOT / "class_mapping.json"
SPLIT_MANIFEST = PROJECT_ROOT / "datasets/metadata/split_manifest.csv"
DATASET_ROOT = PROJECT_ROOT / "datasets/processed"

NUM_CLASSES = 5
INPUT_SIZE = 224
MEAN = [0.485, 0.456, 0.406]
STD = [0.229, 0.224, 0.225]

# =============================================================================
# Task 1: Audit Conversion Process
# =============================================================================
print("\n[Task 1] Conversion Process Audit")
print("-" * 70)

conversion_audit = {
    "original_architecture": "MobileNetV3-Small",
    "input_dimensions": [224, 224, 3],
    "image_resize_method": "Resize (bilinear or default)",
    "channel_ordering": "RGB",
    "normalization": {
        "mean": MEAN,
        "std": STD
    },
    "calibration_dataset": "100 images (from calibration_data.zip)",
    "preprocessing": "Normalized → Denormalized → Scaled to 0-255 uint8",
    "quantization_scheme": "Full INT8 (weights + activations)",
    "input_type": "uint8 (0-255)",
    "output_type": "int8 (quantized)",
    "weight_quantization": "Default (likely per-channel)",
    "activation_quantization": "Representative dataset-based"
}

print("Conversion pipeline (from conversion script):")
for key, value in conversion_audit.items():
    print(f"  {key}: {value}")

# =============================================================================
# Task 2: Environment Verification
# =============================================================================
print("\n[Task 2] Environment Verification")
print("-" * 70)

print(f"  PyTorch: {torch.__version__}")
print(f"  TensorFlow: {tf.__version__}")
print(f"  ONNX: {onnx.__version__}")
print(f"  ONNX Runtime: {ort.__version__}")

# =============================================================================
# Task 3: Load Validation Dataset
# =============================================================================
print("\n[Task 3] Load Validation Dataset")
print("-" * 70)

class ValidationDataset(Dataset):
    def __init__(self, split_name, data_root, manifest, transform=None):
        self.data_root = Path(data_root)
        self.transform = transform
        self.samples = []
        
        filtered_data = [row for row in manifest if row['split'] == split_name]
        for row in filtered_data:
            class_name = row['class_name']
            filename = row['filename']
            img_path = self.data_root / split_name / class_name / filename
            if img_path.exists():
                self.samples.append({
                    'path': img_path,
                    'label': int(row['label']),
                    'class_name': class_name
                })
    
    def __len__(self):
        return len(self.samples)
    
    def __getitem__(self, idx):
        sample = self.samples[idx]
        img = Image.open(sample['path']).convert('RGB')
        if self.transform:
            img = self.transform(img)
        return img, sample['label'], sample['class_name']

# Load manifest
with open(SPLIT_MANIFEST, 'r') as f:
    reader = csv.DictReader(f)
    split_data = [row for row in reader]

transform = transforms.Compose([
    transforms.Resize((INPUT_SIZE, INPUT_SIZE)),
    transforms.ToTensor(),
    transforms.Normalize(mean=MEAN, std=STD)
])

val_dataset = ValidationDataset('val', DATASET_ROOT, split_data, transform)
print(f"  Loaded {len(val_dataset)} validation images")

# Load class mapping
with open(CLASS_MAPPING_PATH, 'r') as f:
    class_mapping = json.load(f)
classes = [class_mapping[str(i)] for i in range(NUM_CLASSES)]
print(f"  Classes: {classes}")

# =============================================================================
# Task 4: Load Models
# =============================================================================
print("\n[Task 4] Load Models")
print("-" * 70)

# PyTorch
print("  Loading PyTorch model...")
checkpoint = torch.load(CHECKPOINT_PATH, map_location='cpu')
pytorch_model = models.mobilenet_v3_small(num_classes=NUM_CLASSES)
pytorch_model.classifier = nn.Sequential(
    nn.Linear(576, 1024),
    nn.Hardswish(),
    nn.Dropout(p=0.2),
    nn.Linear(1024, NUM_CLASSES)
)
pytorch_model.load_state_dict(checkpoint['model_state_dict'], strict=True)
pytorch_model.eval()
print(f"    [OK] PyTorch model loaded (epoch {checkpoint['epoch']}, val_acc {checkpoint['val_acc']:.4f})")

# ONNX
print("  Loading ONNX model...")
onnx_session = ort.InferenceSession(str(ONNX_PATH))
print(f"    [OK] ONNX model loaded")

# TFLite FP32
print("  Loading TFLite FP32 model...")
interpreter_fp32 = tf.lite.Interpreter(model_path=str(TFLITE_FP32_PATH))
interpreter_fp32.allocate_tensors()
input_details_fp32 = interpreter_fp32.get_input_details()
output_details_fp32 = interpreter_fp32.get_output_details()
print(f"    [OK] TFLite FP32 model loaded")
print(f"    Input: {input_details_fp32[0]['shape']}, dtype={input_details_fp32[0]['dtype']}")
print(f"    Output: {output_details_fp32[0]['shape']}, dtype={output_details_fp32[0]['dtype']}")

# TFLite INT8
print("  Loading TFLite INT8 model...")
interpreter_int8 = tf.lite.Interpreter(model_path=str(TFLITE_INT8_PATH))
interpreter_int8.allocate_tensors()
input_details_int8 = interpreter_int8.get_input_details()
output_details_int8 = interpreter_int8.get_output_details()
print(f"    [OK] TFLite INT8 model loaded")
print(f"    Input: {input_details_int8[0]['shape']}, dtype={input_details_int8[0]['dtype']}")
print(f"    Input quantization: {input_details_int8[0]['quantization']}")
print(f"    Output: {output_details_int8[0]['shape']}, dtype={output_details_int8[0]['dtype']}")
print(f"    Output quantization: {output_details_int8[0]['quantization']}")

# =============================================================================
# Task 5: Evaluate on Validation Set
# =============================================================================
print("\n[Task 5] Evaluate on Validation Set")
print("-" * 70)

pytorch_preds = []
pytorch_labels = []
onnx_preds = []
tflite_fp32_preds = []
tflite_int8_preds = []

print(f"  Processing {len(val_dataset)} images...")

for i in range(len(val_dataset)):
    img, label, class_name = val_dataset[i]
    input_tensor = img.unsqueeze(0)
    
    # PyTorch
    with torch.no_grad():
        pytorch_output = pytorch_model(input_tensor)
        pytorch_pred = int(np.argmax(pytorch_output.numpy()[0]))
    pytorch_preds.append(pytorch_pred)
    pytorch_labels.append(label)
    
    # ONNX
    onnx_output = onnx_session.run(None, {'input': input_tensor.numpy()})[0][0]
    onnx_pred = int(np.argmax(onnx_output))
    onnx_preds.append(onnx_pred)
    
    # TFLite FP32
    input_fp32 = input_tensor.numpy().astype(np.float32)
    interpreter_fp32.set_tensor(input_details_fp32[0]['index'], input_fp32)
    interpreter_fp32.invoke()
    output_fp32 = interpreter_fp32.get_tensor(output_details_fp32[0]['index'])
    tflite_fp32_pred = int(np.argmax(output_fp32[0]))
    tflite_fp32_preds.append(tflite_fp32_pred)
    
    # TFLite INT8 (requires uint8 input)
    input_np = input_tensor.numpy()
    input_np = input_np.transpose(0, 2, 3, 1)  # BCHW -> BHWC
    input_np = ((input_np * np.array(STD)) + np.array(MEAN)) * 255.0
    input_np = np.clip(input_np, 0, 255).astype(np.uint8)
    
    interpreter_int8.set_tensor(input_details_int8[0]['index'], input_np)
    interpreter_int8.invoke()
    output_int8 = interpreter_int8.get_tensor(output_details_int8[0]['index'])
    
    # Dequantize output
    output_scale = output_details_int8[0]['quantization']['scale']
    output_zero_point = output_details_int8[0]['quantization']['zero_point']
    output_int8_float = (output_int8.astype(np.int32) - output_zero_point) * output_scale
    tflite_int8_pred = int(np.argmax(output_int8_float[0]))
    tflite_int8_preds.append(tflite_int8_pred)
    
    if (i + 1) % 50 == 0:
        print(f"    Processed {i + 1}/{len(val_dataset)}")

# Calculate metrics
def calculate_metrics(labels, preds):
    accuracy = sum(1 for l, p in zip(labels, preds) if l == p) / len(labels)
    macro_precision = precision_score(labels, preds, average='macro', zero_division=0)
    macro_recall = recall_score(labels, preds, average='macro', zero_division=0)
    macro_f1 = f1_score(labels, preds, average='macro', zero_division=0)
    conf_matrix = confusion_matrix(labels, preds)
    return accuracy, macro_precision, macro_recall, macro_f1, conf_matrix

pytorch_acc, pytorch_prec, pytorch_rec, pytorch_f1, pytorch_cm = calculate_metrics(pytorch_labels, pytorch_preds)
onnx_acc, onnx_prec, onnx_rec, onnx_f1, onnx_cm = calculate_metrics(pytorch_labels, onnx_preds)
tflite_fp32_acc, tflite_fp32_prec, tflite_fp32_rec, tflite_fp32_f1, tflite_fp32_cm = calculate_metrics(pytorch_labels, tflite_fp32_preds)
tflite_int8_acc, tflite_int8_prec, tflite_int8_rec, tflite_int8_f1, tflite_int8_cm = calculate_metrics(pytorch_labels, tflite_int8_preds)

# Prediction agreement
pytorch_onnx_agreement = sum(1 for p, o in zip(pytorch_preds, onnx_preds) if p == o) / len(pytorch_preds)
pytorch_fp32_agreement = sum(1 for p, f in zip(pytorch_preds, tflite_fp32_preds) if p == f) / len(pytorch_preds)
pytorch_int8_agreement = sum(1 for p, i in zip(pytorch_preds, tflite_int8_preds) if p == i) / len(pytorch_preds)

print(f"\n  Results:")
print(f"    PyTorch:     Acc={pytorch_acc:.4f}, F1={pytorch_f1:.4f}")
print(f"    ONNX:        Acc={onnx_acc:.4f}, F1={onnx_f1:.4f}, Agreement={pytorch_onnx_agreement:.4f}")
print(f"    TFLite FP32: Acc={tflite_fp32_acc:.4f}, F1={tflite_fp32_f1:.4f}, Agreement={pytorch_fp32_agreement:.4f}")
print(f"    TFLite INT8: Acc={tflite_int8_acc:.4f}, F1={tflite_int8_f1:.4f}, Agreement={pytorch_int8_agreement:.4f}")

# =============================================================================
# Task 6: Quantization Analysis
# =============================================================================
print("\n[Task 6] Quantization Analysis")
print("-" * 70)

quant_analysis = {
    "input_quantization": input_details_int8[0]['quantization'],
    "output_quantization": output_details_int8[0]['quantization'],
    "input_range": [0, 255],
    "output_scale": output_details_int8[0]['quantization']['scale'],
    "output_zero_point": output_details_int8[0]['quantization']['zero_point'],
    "fp32_to_int8_accuracy_drop": pytorch_acc - tflite_int8_acc,
    "fp32_to_int8_f1_drop": pytorch_f1 - tflite_int8_f1
}

print("  Quantization parameters:")
for key, value in quant_analysis.items():
    print(f"    {key}: {value}")

# =============================================================================
# Task 7: Operator Compatibility
# =============================================================================
print("\n[Task 7] Operator Compatibility")
print("-" * 70)

with open(TFLITE_INT8_PATH, 'rb') as f:
    model_data = f.read()

flatbuffer_model = tf.lite.FlatBufferModel.GetModelFromBuffer(model_data)
opcodes = []
for i in range(flatbuffer_model.OperatorCodesLength()):
    opcode = flatbuffer_model.OperatorCodes(i)
    builtin_code = opcode.BuiltinCode()
    opcodes.append(builtin_code)

from collections import Counter
op_counter = Counter(opcodes)

print(f"  Total operators: {len(opcodes)}")
print(f"  Unique operators: {len(op_counter)}")
print(f"\n  Operator breakdown:")
for op_code, count in op_counter.most_common():
    op_name = tf.lite.SchemaBuiltinCode.BuiltinCodeName(op_code)
    print(f"    {op_name}: {count}")

# =============================================================================
# Task 8: Generate Report
# =============================================================================
print("\n[Task 8] Generate Report")
print("-" * 70)

report = {
    "task": "PHASE_7C_TASK_2_TFLITE_INT8_VALIDATION",
    "date": "2026-11-04",
    "environment": {
        "pytorch": torch.__version__,
        "tensorflow": tf.__version__,
        "onnx": onnx.__version__,
        "onnxruntime": ort.__version__
    },
    "conversion_audit": conversion_audit,
    "validation_results": {
        "pytorch": {
            "accuracy": float(pytorch_acc),
            "macro_precision": float(pytorch_prec),
            "macro_recall": float(pytorch_rec),
            "macro_f1": float(pytorch_f1),
            "confusion_matrix": pytorch_cm.tolist()
        },
        "onnx": {
            "accuracy": float(onnx_acc),
            "macro_precision": float(onnx_prec),
            "macro_recall": float(onnx_rec),
            "macro_f1": float(onnx_f1),
            "prediction_agreement": float(pytorch_onnx_agreement),
            "confusion_matrix": onnx_cm.tolist()
        },
        "tflite_fp32": {
            "accuracy": float(tflite_fp32_acc),
            "macro_precision": float(tflite_fp32_prec),
            "macro_recall": float(tflite_fp32_rec),
            "macro_f1": float(tflite_fp32_f1),
            "prediction_agreement": float(pytorch_fp32_agreement),
            "confusion_matrix": tflite_fp32_cm.tolist()
        },
        "tflite_int8": {
            "accuracy": float(tflite_int8_acc),
            "macro_precision": float(tflite_int8_prec),
            "macro_recall": float(tflite_int8_rec),
            "macro_f1": float(tflite_int8_f1),
            "prediction_agreement": float(pytorch_int8_agreement),
            "confusion_matrix": tflite_int8_cm.tolist()
        }
    },
    "quantization_analysis": quant_analysis,
    "operator_compatibility": {
        "total_operators": len(opcodes),
        "unique_operators": len(op_counter),
        "operator_breakdown": {tf.lite.SchemaBuiltinCode.BuiltinCodeName(k): v for k, v in op_counter.items()}
    },
    "decision_criteria": {
        "accuracy_target": 0.90,
        "macro_f1_target": 0.88,
        "int8_accuracy": float(tflite_int8_acc),
        "int8_macro_f1": float(tflite_int8_f1),
        "meets_accuracy_target": tflite_int8_acc >= 0.90,
        "meets_f1_target": tflite_int8_f1 >= 0.88,
        "recommendation": "GO" if tflite_int8_acc >= 0.90 and tflite_int8_f1 >= 0.88 else "NO-GO"
    }
}

report_path = "phase7c_task2_validation_report.json"
with open(report_path, 'w') as f:
    json.dump(report, f, indent=2)

print(f"  Report saved: {report_path}")

# =============================================================================
# Summary
# =============================================================================
print("\n" + "=" * 70)
print("VALIDATION COMPLETE")
print("=" * 70)

print(f"\nSummary:")
print(f"  PyTorch baseline: {pytorch_acc:.4f} accuracy, {pytorch_f1:.4f} F1")
print(f"  TFLite INT8: {tflite_int8_acc:.4f} accuracy, {tflite_int8_f1:.4f} F1")
print(f"  Accuracy drop: {(pytorch_acc - tflite_int8_acc):.4f}")
print(f"  Prediction agreement: {pytorch_int8_agreement:.4f}")

print(f"\nDecision:")
if tflite_int8_acc >= 0.90 and tflite_int8_f1 >= 0.88:
    print(f"  ✅ GO - Meets accuracy and F1 targets")
else:
    print(f"  ❌ NO-GO - Does not meet targets")

print(f"\nDownload the report: {report_path}")
