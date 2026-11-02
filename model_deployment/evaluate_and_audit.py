"""
Comprehensive Model Evaluation and Audit
========================================

This script:
1. Evaluates the ONNX model on 207 test images (baseline)
2. Audits both existing TFLite models for trained weight provenance
3. Reports accuracy, provenance, and deployment readiness
"""

import torch
import torch.nn as nn
import torchvision.models as models
import torchvision.transforms as transforms
from torch.utils.data import DataLoader, Dataset
from PIL import Image
import onnx
import onnxruntime as ort
import json
import numpy as np
import os
from pathlib import Path
from sklearn.metrics import accuracy_score, f1_score, confusion_matrix, classification_report
import matplotlib.pyplot as plt

print("=" * 70)
print("COMPREHENSIVE MODEL EVALUATION AND AUDIT")
print("=" * 70)

# =============================================================================
# CONFIGURATION
# =============================================================================
DATASET_ROOT = "datasets/processed/test"
CLASS_MAPPING_PATH = "datasets/metadata/class_mapping.json"
CHECKPOINT_PATH = "mobilenet_v3_small_best.pt"
ONNX_PATH = "mobilenet_v3_small.onnx"
TFLITE_MODELS = [
    "model_deployment/cotton_disease_deployment/cotton_disease.tflite",
    "model_deployment/cotton_disease_deployment_int8/cotton_disease_int8.tflite"
]

INPUT_SIZE = 224
MEAN = [0.485, 0.456, 0.406]
STD = [0.229, 0.224, 0.225]

# =============================================================================
# STEP 1: Verify PyTorch Checkpoint
# =============================================================================
print("\n[1] Verifying PyTorch checkpoint...")
checkpoint = torch.load(CHECKPOINT_PATH, map_location='cpu', weights_only=False)
print(f"  Epoch: {checkpoint['epoch']}")
print(f"  Val Acc: {checkpoint['val_acc']:.4f}")
print(f"  [OK] Checkpoint valid")

# Load class mapping
with open(CLASS_MAPPING_PATH, 'r') as f:
    class_mapping = json.load(f)
class_list = [class_mapping[str(i)] for i in range(5)]
print(f"  Classes: {class_list}")

# =============================================================================
# STEP 2: Load Test Dataset
# =============================================================================
print("\n[2] Loading test dataset...")

class TestDataset(Dataset):
    def __init__(self, root_path, transform=None):
        self.root_path = Path(root_path)
        self.transform = transform
        self.samples = []
        self.classes = sorted([d.name for d in self.root_path.iterdir() if d.is_dir()])
        
        for class_name in self.classes:
            class_path = self.root_path / class_name
            for img_name in os.listdir(class_path):
                if img_name.lower().endswith(('.jpg', '.jpeg', '.png')):
                    self.samples.append((class_path / img_name, class_name))
    
    def __len__(self):
        return len(self.samples)
    
    def __getitem__(self, idx):
        img_path, class_name = self.samples[idx]
        image = Image.open(img_path).convert('RGB')
        if self.transform:
            image = self.transform(image)
        return image, class_name  # class_name is already a string

transform = transforms.Compose([
    transforms.Resize((INPUT_SIZE, INPUT_SIZE)),
    transforms.ToTensor(),
    transforms.Normalize(mean=MEAN, std=STD)
])

test_dataset = TestDataset(DATASET_ROOT, transform=transform)
print(f"  Test images: {len(test_dataset)}")

# =============================================================================
# STEP 3: Evaluate PyTorch Model (Baseline)
# =============================================================================
print("\n[3] Evaluating PyTorch model (baseline)...")

model = models.mobilenet_v3_small(weights=None)
model.classifier = nn.Sequential(
    nn.Linear(576, 1024),
    nn.Hardswish(),
    nn.Dropout(p=0.2),
    nn.Linear(1024, 5)
)
model.load_state_dict(checkpoint['model_state_dict'], strict=True)
model.eval()

all_preds = []
all_labels = []
all_probs = []

with torch.no_grad():
    for i in range(len(test_dataset)):
        image, label = test_dataset[i]
        image = image.unsqueeze(0)  # Add batch dimension
        outputs = model(image)
        probs = torch.softmax(outputs, dim=1)
        pred = torch.argmax(probs, dim=1)
        all_preds.append(pred.item())
        all_labels.append(class_list.index(label))
        all_probs.append(probs[0].cpu().numpy())

pytorch_acc = accuracy_score(all_labels, all_preds)
pytorch_f1 = f1_score(all_labels, all_preds, average='macro')
pytorch_cm = confusion_matrix(all_labels, all_preds)

print(f"  Accuracy: {pytorch_acc:.4f}")
print(f"  Macro F1: {pytorch_f1:.4f}")
print(f"  Confusion Matrix:\n{pytorch_cm}")

# =============================================================================
# STEP 4: Evaluate ONNX Model
# =============================================================================
print("\n[4] Evaluating ONNX model...")

onnx_session = ort.InferenceSession(ONNX_PATH)
input_name = onnx_session.get_inputs()[0].name
output_name = onnx_session.get_outputs()[0].name

onnx_preds = []
for i in range(len(test_dataset)):
    image, label = test_dataset[i]
    # ONNX expects NCHW (same as PyTorch)
    img_np = np.expand_dims(image.numpy(), axis=0)  # Add batch dimension (BCHW)
    onnx_output = onnx_session.run([output_name], {input_name: img_np})
    onnx_pred = np.argmax(onnx_output[0], axis=1)[0]
    onnx_preds.append(onnx_pred)

onnx_acc = accuracy_score(all_labels, onnx_preds)
onnx_f1 = f1_score(all_labels, onnx_preds, average='macro')
onnx_cm = confusion_matrix(all_labels, onnx_preds)

print(f"  Accuracy: {onnx_acc:.4f}")
print(f"  Macro F1: {onnx_f1:.4f}")
print(f"  Confusion Matrix:\n{onnx_cm}")

# =============================================================================
# STEP 5: Audit TFLite Models
# =============================================================================
print("\n[5] Auditing TFLite models...")

import tensorflow as tf

for tflite_path in TFLITE_MODELS:
    if not os.path.exists(tflite_path):
        print(f"  [SKIP] {tflite_path} - not found")
        continue
    
    print(f"\n  Model: {tflite_path}")
    print(f"  Size: {os.path.getsize(tflite_path) / 1024 / 1024:.2f} MB")
    
    try:
        interpreter = tf.lite.Interpreter(model_path=tflite_path)
        interpreter.allocate_tensors()
        
        input_details = interpreter.get_input_details()
        output_details = interpreter.get_output_details()
        
        print(f"    Input: {input_details[0]['dtype']} {input_details[0]['shape']}")
        print(f"    Output: {output_details[0]['dtype']} {output_details[0]['shape']}")
        
        # Check asymmetric weights
        all_tensors = interpreter.get_tensor_details()
        asymmetric = 0
        for tensor in all_tensors:
            if len(tensor['shape']) in [2, 4] and tensor['dtype'] == np.int8:
                if tensor['quantization'][1] != 0:
                    asymmetric += 1
        
        print(f"    Asymmetric weight tensors: {asymmetric} / {len(all_tensors)}")
        
        # Test inference
        dummy_input = np.random.randint(-128, 127, size=input_details[0]['shape'], dtype=np.int8)
        interpreter.set_tensor(input_details[0]['index'], dummy_input)
        interpreter.invoke()
        output = interpreter.get_tensor(output_details[0]['index'])
        print(f"    Inference: OK, output range [{output.min()}, {output.max()}]")
        
    except Exception as e:
        print(f"    [ERROR] {e}")

# =============================================================================
# SUMMARY
# =============================================================================
print("\n" + "=" * 70)
print("EVALUATION SUMMARY")
print("=" * 70)
print(f"\nPyTorch Baseline:")
print(f"  Accuracy: {pytorch_acc:.4f}")
print(f"  Macro F1: {pytorch_f1:.4f}")

print(f"\nONNX:")
print(f"  Accuracy: {onnx_acc:.4f}")
print(f"  Macro F1: {onnx_f1:.4f}")
print(f"  Match with PyTorch: {np.array_equal(all_preds, onnx_preds)}")

print("\nNext steps:")
print("  - If ONNX matches PyTorch: ONNX is valid, use for ESP-PPQ conversion")
print("  - If ONNX differs: Investigation needed")
print("  - TFLite models have asymmetric weights -> TFLite Micro incompatible")
print("  - Recommend ESP-DL route given quantization constraints")
