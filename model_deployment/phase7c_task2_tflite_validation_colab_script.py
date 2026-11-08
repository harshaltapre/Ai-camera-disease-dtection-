"""
================================================================================
PHASE 7C TASK 2: TFLITE INT8 VALIDATION - GOOGLE COLAB SCRIPT
================================================================================

This script validates the TFLite INT8 MobileNetV3-Small model on the complete
validation dataset (207 images) and generates a comprehensive report.

USAGE IN GOOGLE COLAB:
1. Copy this entire script
2. Paste into a new Colab notebook cell
3. Run all cells
4. Download the generated results

REQUIRED FILES TO UPLOAD TO COLAB:
===================================
1. mobilenet_v3_small_best.pt (17.67 MB)
2. mobilenet_v3_small.onnx (5.81 MB)
3. cotton_disease_deployment/cotton_disease.tflite (5.91 MB)
4. cotton_disease_deployment_int8/cotton_disease_int8.tflite (1.63 MB)
5. class_mapping.json
6. datasets/metadata/split_manifest.csv
7. datasets/processed/val/ (207 validation images in 5 class folders)

CLASS FOLDERS IN val/:
- Alternaria_Leaf/
- Bacterial_Blight/
- Fusarium_Wilt/
- Healthy_Leaf/
- Verticillium_Wilt/

OUTPUT FILES GENERATED:
======================
1. phase7c_task2_validation_report.json (all metrics and results)
2. phase7c_task2_validation_results.csv (per-image predictions)
3. PHASE_7C_TASK_2_VALIDATION_REPORT.md (formatted report)

CRITICAL: Do NOT use the held-out test set for calibration or tuning.
================================================================================
"""

# =============================================================================
# CELL 1: Install Dependencies
# =============================================================================
print("Installing dependencies...")
!pip install torch torchvision onnx onnxruntime scikit-learn pandas -q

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
import pandas as pd

print(f"✅ PyTorch: {torch.__version__}")
print(f"✅ TensorFlow: {tf.__version__}")
print(f"✅ ONNX: {onnx.__version__}")
print(f"✅ ONNX Runtime: {ort.__version__}")

# =============================================================================
# CELL 2: Check Required Files
# =============================================================================
print("\n" + "=" * 70)
print("CHECKING REQUIRED FILES")
print("=" * 70)

PROJECT_ROOT = Path(".")
required_files = [
    "mobilenet_v3_small_best.pt",
    "mobilenet_v3_small.onnx",
    "cotton_disease_deployment/cotton_disease.tflite",
    "cotton_disease_deployment_int8/cotton_disease_int8.tflite",
    "class_mapping.json",
    "datasets/metadata/split_manifest.csv"
]

for f in required_files:
    if os.path.exists(f):
        size = os.path.getsize(f) / 1024 / 1024
        print(f"✅ {f}: {size:.2f} MB")
    else:
        print(f"❌ {f}: NOT FOUND - Please upload this file")

val_folder = Path("datasets/processed/val")
if val_folder.exists():
    class_folders = [f for f in val_folder.iterdir() if f.is_dir()]
    total_images = sum(len(list(f.glob("*.jpg"))) for f in val_folder.iterdir() if f.is_dir())
    print(f"\n✅ Validation folder: {len(class_folders)} classes, {total_images} images")
    print(f"   Classes: {[f.name for f in class_folders]}")
else:
    print(f"\n❌ Validation folder NOT found: {val_folder}")
    print("   Please upload datasets/processed/val/ with all 5 class subdirectories")

# =============================================================================
# CELL 3: Configuration
# =============================================================================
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
# CELL 4: Load Validation Dataset
# =============================================================================
print("\n" + "=" * 70)
print("LOADING VALIDATION DATASET")
print("=" * 70)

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
print(f"✅ Loaded {len(val_dataset)} validation images")

# Load class mapping
with open(CLASS_MAPPING_PATH, 'r') as f:
    class_mapping = json.load(f)
classes = [class_mapping[str(i)] for i in range(NUM_CLASSES)]
print(f"✅ Classes: {classes}")

# =============================================================================
# CELL 5: Load Models
# =============================================================================
print("\n" + "=" * 70)
print("LOADING MODELS")
print("=" * 70)

# PyTorch
print("Loading PyTorch model...")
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
print(f"✅ PyTorch: epoch {checkpoint['epoch']}, val_acc {checkpoint['val_acc']:.4f}")

# ONNX
print("Loading ONNX model...")
onnx_session = ort.InferenceSession(str(ONNX_PATH))
print(f"✅ ONNX loaded")

# TFLite FP32
print("Loading TFLite FP32 model...")
interpreter_fp32 = tf.lite.Interpreter(model_path=str(TFLITE_FP32_PATH))
interpreter_fp32.allocate_tensors()
input_details_fp32 = interpreter_fp32.get_input_details()
output_details_fp32 = interpreter_fp32.get_output_details()
print(f"✅ TFLite FP32: input {input_details_fp32[0]['shape']}, output {output_details_fp32[0]['shape']}")

# TFLite INT8
print("Loading TFLite INT8 model...")
interpreter_int8 = tf.lite.Interpreter(model_path=str(TFLITE_INT8_PATH))
interpreter_int8.allocate_tensors()
input_details_int8 = interpreter_int8.get_input_details()
output_details_int8 = interpreter_int8.get_output_details()
print(f"✅ TFLite INT8: input {input_details_int8[0]['shape']}, dtype={input_details_int8[0]['dtype']}")
print(f"   Input quantization: {input_details_int8[0]['quantization']}")
print(f"   Output quantization: {output_details_int8[0]['quantization']}")

# =============================================================================
# CELL 6: Evaluate on Validation Set
# =============================================================================
print("\n" + "=" * 70)
print("EVALUATING ON VALIDATION SET")
print("=" * 70)

pytorch_preds = []
pytorch_labels = []
pytorch_logits_all = []
onnx_preds = []
tflite_fp32_preds = []
tflite_int8_preds = []
tflite_int8_logits_all = []

print(f"Processing {len(val_dataset)} images...")

for i in range(len(val_dataset)):
    img, label, class_name = val_dataset[i]
    input_tensor = img.unsqueeze(0)
    
    # PyTorch
    with torch.no_grad():
        pytorch_output = pytorch_model(input_tensor)
        pytorch_pred = int(np.argmax(pytorch_output.numpy()[0]))
        pytorch_logits_all.append(pytorch_output.numpy()[0])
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
    tflite_int8_logits_all.append(output_int8_float[0])
    
    if (i + 1) % 50 == 0:
        print(f"  Processed {i + 1}/{len(val_dataset)}")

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

print(f"\nResults:")
print(f"  PyTorch:     Acc={pytorch_acc:.4f}, F1={pytorch_f1:.4f}")
print(f"  ONNX:        Acc={onnx_acc:.4f}, F1={onnx_f1:.4f}, Agreement={pytorch_onnx_agreement:.4f}")
print(f"  TFLite FP32: Acc={tflite_fp32_acc:.4f}, F1={tflite_fp32_f1:.4f}, Agreement={pytorch_fp32_agreement:.4f}")
print(f"  TFLite INT8: Acc={tflite_int8_acc:.4f}, F1={tflite_int8_f1:.4f}, Agreement={pytorch_int8_agreement:.4f}")

# =============================================================================
# CELL 7: Quantization Analysis
# =============================================================================
print("\n" + "=" * 70)
print("QUANTIZATION ANALYSIS")
print("=" * 70)

quant_analysis = {
    "input_quantization": input_details_int8[0]['quantization'],
    "output_quantization": output_details_int8[0]['quantization'],
    "input_range": [0, 255],
    "output_scale": output_details_int8[0]['quantization']['scale'],
    "output_zero_point": output_details_int8[0]['quantization']['zero_point'],
    "fp32_to_int8_accuracy_drop": pytorch_acc - tflite_int8_acc,
    "fp32_to_int8_f1_drop": pytorch_f1 - tflite_int8_f1
}

print("Quantization parameters:")
for key, value in quant_analysis.items():
    print(f"  {key}: {value}")

# Calculate logit ranges
pytorch_logits_all = np.array(pytorch_logits_all)
tflite_int8_logits_all = np.array(tflite_int8_logits_all)

print(f"  PyTorch logit range: [{pytorch_logits_all.min():.4f}, {pytorch_logits_all.max():.4f}]")
print(f"  TFLite INT8 logit range: [{tflite_int8_logits_all.min():.4f}, {tflite_int8_logits_all.max():.4f}]")

# =============================================================================
# CELL 8: Operator Compatibility
# =============================================================================
print("\n" + "=" * 70)
print("OPERATOR COMPATIBILITY")
print("=" * 70)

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
# CELL 9: Generate Report
# =============================================================================
print("\n" + "=" * 70)
print("GENERATING REPORT")
print("=" * 70)

report = {
    "task": "PHASE_7C_TASK_2_TFLITE_INT8_VALIDATION",
    "date": "2026-11-04",
    "environment": {
        "pytorch": torch.__version__,
        "tensorflow": tf.__version__,
        "onnx": onnx.__version__,
        "onnxruntime": ort.__version__
    },
    "validation_dataset": {
        "split": "val",
        "total_images": len(val_dataset),
        "classes": classes
    },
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
            "confusion_matrix": tflite_fp32_cm.tolist(),
        },
        "tflite_int8": {
            "accuracy": float(tflite_int8_acc),
            "macro_precision": float(tflite_int8_prec),
            "macro_recall": float(tflite_int8_rec),
            "macro_f1": float(tflite_int8_f1),
            "prediction_agreement": float(pytorch_int8_agreement),
            "confusion_matrix": tflite_int8_cm.tolist()
        },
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

print(f"✅ Report saved: {report_path}")

# =============================================================================
# CELL 10: Generate CSV Results
# =============================================================================
print("\n" + "=" * 70)
print("GENERATING CSV RESULTS")
print("=" * 70)

results_df = pd.DataFrame({
    'index': range(len(val_dataset)),
    'true_label': pytorch_labels,
    'true_class': [classes[l] for l in pytorch_labels],
    'pytorch_pred': pytorch_preds,
    'pytorch_class': [classes[p] for p in pytorch_preds],
    'onnx_pred': onnx_preds,
    'onnx_class': [classes[o] for o in onnx_preds],
    'tflite_fp32_pred': tflite_fp32_preds,
    'tflite_fp32_class': [classes[f] for f in tflite_fp32_preds],
    'tflite_int8_pred': tflite_int8_preds,
    'tflite_int8_class': [classes[i] for i in tflite_int8_preds],
    'pytorch_agree': [1 if p == o else 0 for p, o in zip(pytorch_preds, onnx_preds)],
    'pytorch_int8_agree': [1 if p == i else 0 for p, i in zip(pytorch_preds, tflite_int8_preds)],
})

csv_path = "phase7c_task2_validation_results.csv"
results_df.to_csv(csv_path, index=False)
print(f"✅ CSV saved: {csv_path}")

# =============================================================================
# CELL 11: Generate Markdown Report
# =============================================================================
print("\n" + "=" * 70)
print("GENERATING MARKDOWN REPORT")
print("=" * 70)

markdown = f"""# Phase 7C Task 2: TFLite INT8 Validation Report

**Date:** {report['date']}
**Environment:** PyTorch {report['environment']['pytorch']}, TensorFlow {report['environment']['tensorflow']}

---

## Validation Dataset

- **Split:** {report['validation_dataset']['split']}
- **Total images:** {report['validation_dataset']['total_images']}
- **Classes:** {', '.join(report['validation_dataset']['classes'])}

---

## Validation Results

### PyTorch Baseline

- **Accuracy:** {report['validation_results']['pytorch']['accuracy']:.4f}
- **Macro Precision:** {report['validation_results']['pytorch']['macro_precision']:.4f}
- **Macro Recall:** {report['validation_results']['pytorch']['macro_recall']:.4f}
- **Macro F1:** {report['validation_results']['pytorch']['macro_f1']:.4f}

### ONNX FP32

- **Accuracy:** {report['validation_results']['onnx']['accuracy']:.4f}
- **Macro Precision:** {report['validation_results']['onnx']['macro_precision']:.4f}
- **Macro Recall:** {report['validation_results']['onnx']['macro_recall']:.4f}
- **Macro F1:** {report['validation_results']['onnx']['macro_f1']:.4f}
- **Prediction Agreement with PyTorch:** {report['validation_results']['onnx']['prediction_agreement']:.4f}

### TFLite FP32

- **Accuracy:** {report['validation_results']['tflite_fp32']['accuracy']:.4f}
- **Macro Precision:** {report['validation_results']['tflite_fp32']['macro_precision']:.4f}
- **Macro Recall:** {report['validation_results']['tflite_fp32']['macro_recall']:.4f}
- **Macro F1:** {report['validation_results']['tflite_fp32']['macro_f1']:.4f}
- **Prediction Agreement with PyTorch:** {report['validation_results']['tflite_fp32']['prediction_agreement']:.4f}

### TFLite INT8

- **Accuracy:** {report['validation_results']['tflite_int8']['accuracy']:.4f}
- **Macro Precision:** {report['validation_results']['tflite_int8']['macro_precision']:.4f}
- **Macro Recall:** {report['validation_results']['tflite_int8']['macro_recall']:.4f}
- **Macro F1:** {report['validation_results']['tflite_int8']['macro_f1']:.4f}
- **Prediction Agreement with PyTorch:** {report['validation_results']['tflite_int8']['prediction_agreement']:.4f}

---

## Quantization Analysis

- **Input quantization:** {report['quantization_analysis']['input_quantization']}
- **Output quantization:** {report['quantization_analysis']['output_quantization']}
- **Input range:** {report['quantization_analysis']['input_range']}
- **Output scale:** {report['quantization_analysis']['output_scale']}
- **Output zero point:** {report['quantization_analysis']['output_zero_point']}
- **Accuracy drop (FP32 → INT8):** {report['quantization_analysis']['fp32_to_int8_accuracy_drop']:.4f}
- **F1 drop (FP32 → INT8):** {report['quantization_analysis']['fp32_to_int8_f1_drop']:.4f}

---

## Operator Compatibility

- **Total operators:** {report['operator_compatibility']['total_operators']}
- **Unique operators:** {report['operator_compatibility']['unique_operators']}

### Operator Breakdown:
"""

for op_name, count in report['operator_compatibility']['operator_breakdown'].items():
    markdown += f"- **{op_name}:** {count}\n"

markdown += "---\n\n"

markdown += "## Decision Criteria\n\n"
markdown += f"- **Accuracy target:** {report['decision_criteria']['accuracy_target']}\n"
markdown += f"- **Macro F1 target:** {report['decision_criteria']['macro_f1_target']}\n"
markdown += f"- **INT8 accuracy:** {report['decision_criteria']['int8_accuracy']:.4f}\n"
markdown += f"- **INT8 macro F1:** {report['decision_criteria']['int8_macro_f1']:.4f}\n"
markdown += f"- **Meets accuracy target:** {report['decision_criteria']['meets_accuracy_target']}\n"
markdown += f"- **Meets F1 target:** {report['decision_criteria']['meets_f1_target']}\n"
markdown += f"- **Recommendation:** {report['decision_criteria']['recommendation']}\n"

markdown += "\n---\n\n"
markdown += "## Confusion Matrices\n\n"

markdown += "### PyTorch Confusion Matrix\n\n"
markdown += "```\n"
markdown += str(report['validation_results']['pytorch']['confusion_matrix'])
markdown += "\n```\n\n"

markdown += "### TFLite INT8 Confusion Matrix\n\n"
markdown += "```\n"
markdown += str(report['validation_results']['tflite_int8']['confusion_matrix'])
markdown += "\n```\n\n"

markdown += "---\n\n"
markdown += "**Generated:** {report['date']}\n"
markdown += "**Script:** phase7c_task2_tflite_validation_colab_script.py\n"

with open('PHASE_7C_TASK_2_VALIDATION_REPORT.md', 'w') as f:
    f.write(markdown)

print(f"✅ Markdown report saved: PHASE_7C_TASK_2_VALIDATION_REPORT.md")

# =============================================================================
# CELL 12: Summary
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

print(f"\n📥 Download these files:")
print(f"  1. {report_path} (JSON report)")
print(f"  2. {csv_path} (CSV results)")
print(f"  3. PHASE_7C_TASK_2_VALIDATION_REPORT.md (formatted report)")
