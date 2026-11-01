"""
Accuracy Comparison: INT8 TFLite vs Original PyTorch
Run this in Google Colab with the independent test dataset
"""

import torch
import torch.nn as nn
import torchvision.models as models
import torchvision.transforms as transforms
from torch.utils.data import DataLoader, Dataset
from PIL import Image
import tensorflow as tf
import numpy as np
import json
from sklearn.metrics import classification_report, confusion_matrix
import os

# =============================================================================
# Configuration
# =============================================================================
CHECKPOINT_PATH = "mobilenet_v3_small_best.pt"
TEST_DATA_PATH = "datasets/test"  # Update with actual path
INT8_MODEL_PATH = "cotton_disease_deployment_int8/cotton_disease_int8.tflite"
CLASS_MAPPING_PATH = "model_training/outputs/class_mapping.json"
OUTPUT_DIR = "accuracy_comparison_reports"

os.makedirs(OUTPUT_DIR, exist_ok=True)

MEAN = [0.485, 0.456, 0.406]
STD = [0.229, 0.224, 0.225]
INPUT_SIZE = 224
NUM_CLASSES = 5

print("=" * 70)
print("INT8 ACCURACY COMPARISON")
print("=" * 70)

# =============================================================================
# Load PyTorch Model
# =============================================================================
print("\n1. Loading PyTorch Model...")

checkpoint = torch.load(CHECKPOINT_PATH, map_location='cpu')

model = models.mobilenet_v3_small(weights=None)
model.classifier = nn.Sequential(
    nn.Linear(576, 1024),
    nn.Hardswish(),
    nn.Dropout(p=0.2),
    nn.Linear(1024, NUM_CLASSES)
)
model.load_state_dict(checkpoint['model_state_dict'], strict=True)
model.eval()

print(f"   PyTorch model loaded")

# =============================================================================
# Load INT8 TFLite Model
# =============================================================================
print("\n2. Loading INT8 TFLite Model...")

interpreter = tf.lite.Interpreter(model_path=INT8_MODEL_PATH)
interpreter.allocate_tensors()

input_details = interpreter.get_input_details()
output_details = interpreter.get_output_details()

print(f"   INT8 model loaded")
print(f"   Input: {input_details[0]['dtype']} {input_details[0]['shape']}")
print(f"   Output: {output_details[0]['dtype']} {output_details[0]['shape']}")

# =============================================================================
# Load Test Dataset
# =============================================================================
print("\n3. Loading Test Dataset...")

class TestDataset(Dataset):
    def __init__(self, data_path, transform=None):
        self.data_path = data_path
        self.transform = transform
        self.samples = []
        self.classes = sorted([d.name for d in os.listdir(data_path) if os.path.isdir(os.path.join(data_path, d))])
        
        for class_name in self.classes:
            class_path = os.path.join(data_path, class_name)
            for img_name in os.listdir(class_path):
                if img_name.endswith(('.jpg', '.jpeg', '.png')):
                    self.samples.append((os.path.join(class_path, img_name), class_name))
    
    def __len__(self):
        return len(self.samples)
    
    def __getitem__(self, idx):
        img_path, class_name = self.samples[idx]
        image = Image.open(img_path).convert('RGB')
        if self.transform:
            image = self.transform(image)
        return image, class_name

transform = transforms.Compose([
    transforms.Resize((INPUT_SIZE, INPUT_SIZE)),
    transforms.ToTensor(),
    transforms.Normalize(mean=MEAN, std=STD)
])

test_dataset = TestDataset(TEST_DATA_PATH, transform=transform)
test_loader = DataLoader(test_dataset, batch_size=1, shuffle=False)

print(f"   Test dataset loaded: {len(test_dataset)} images")

# =============================================================================
# Load Class Mapping
# =============================================================================
with open(CLASS_MAPPING_PATH, 'r') as f:
    class_mapping = json.load(f)

idx_to_class = {int(k): v for k, v in class_mapping.items()}
class_to_idx = {v: k for k, v in class_mapping.items()}

print(f"   Class mapping loaded")

# =============================================================================
# Run PyTorch Evaluation
# =============================================================================
print("\n4. Running PyTorch Evaluation...")

pytorch_preds = []
pytorch_labels = []
pytorch_probs_all = []

with torch.no_grad():
    for image, class_name in test_loader:
        output = model(image)
        probs = torch.softmax(output, dim=1)
        pred = torch.argmax(probs, dim=1)
        
        pytorch_preds.append(pred.item())
        pytorch_labels.append(class_to_idx[class_name])
        pytorch_probs_all.append(probs[0].numpy())

pytorch_labels = np.array(pytorch_labels)
pytorch_preds = np.array(pytorch_preds)
pytorch_probs_all = np.array(pytorch_probs_all)

# Calculate PyTorch metrics
pytorch_accuracy = (pytorch_preds == pytorch_labels).mean()
print(f"   PyTorch Accuracy: {pytorch_accuracy:.4f}")

# =============================================================================
# Run INT8 TFLite Evaluation
# =============================================================================
print("\n5. Running INT8 TFLite Evaluation...")

tflite_preds = []
tflite_probs_all = []

input_scale = input_details[0]['quantization']['scale']
input_zero_point = input_details[0]['quantization']['zero_point']
output_scale = output_details[0]['quantization']['scale']
output_zero_point = output_details[0]['quantization']['zero_point']

for image, class_name in test_loader:
    # Preprocess for TFLite (denormalize to 0-255, then quantize)
    img_np = image.numpy()
    img_np = img_np.transpose(1, 2, 3, 0)  # CHW -> HWC
    img_np = ((img_np * np.array(STD)) + np.array(MEAN)) * 255.0
    img_np = np.clip(img_np, 0, 255).astype(np.uint8)
    
    # Quantize input
    img_int8 = (img_np / 255.0) / input_scale + input_zero_point
    img_int8 = np.clip(img_int8, -128, 127).astype(np.int8)
    
    # Run inference
    interpreter.set_tensor(input_details[0]['index'], img_int8)
    interpreter.invoke()
    tflite_output = interpreter.get_tensor(output_details[0]['index'])
    
    # Dequantize output
    tflite_output_float = (tflite_output.astype(np.int32) - output_zero_point) * output_scale
    tflite_probs = tf.nn.softmax(tflite_output_float).numpy()
    tflite_pred = np.argmax(tflite_probs, axis=1)
    
    tflite_preds.append(tflite_pred[0])
    tflite_probs_all.append(tflite_probs[0])

tflite_preds = np.array(tflite_preds)
tflite_probs_all = np.array(tflite_probs_all)

# Calculate TFLite metrics
tflite_accuracy = (tflite_preds == pytorch_labels).mean()
print(f"   INT8 TFLite Accuracy: {tflite_accuracy:.4f}")

# =============================================================================
# Generate Classification Report
# =============================================================================
print("\n6. Generating Classification Report...")

target_names = [idx_to_class[i] for i in range(NUM_CLASSES)]

print("\nPyTorch Classification Report:")
pytorch_report = classification_report(
    pytorch_labels, pytorch_preds, target_names=target_names, digits=4
)
print(pytorch_report)

print("\nINT8 TFLite Classification Report:")
tflite_report = classification_report(
    pytorch_labels, tflite_preds, target_names=target_names, digits=4
)
print(tflite_report)

# Calculate confusion matrix
pytorch_cm = confusion_matrix(pytorch_labels, pytorch_preds)
tflite_cm = confusion_matrix(pytorch_labels, tflite_preds)

print("\nPyTorch Confusion Matrix:")
print(pytorch_cm)

print("\nINT8 TFLite Confusion Matrix:")
print(tflite_cm)

# Calculate macro F1
from sklearn.metrics import f1_score

pytorch_f1 = f1_score(pytorch_labels, pytorch_preds, average='macro')
tflite_f1 = f1_score(pytorch_labels, tflite_preds, average='macro')

print(f"\nPyTorch Macro F1: {pytorch_f1:.4f}")
print(f"INT8 TFLite Macro F1: {tflite_f1:.4f}")

# =============================================================================
# Prediction Agreement
# =============================================================================
print("\n7. Prediction Agreement...")

prediction_agreement = (pytorch_preds == tflite_preds).mean()
print(f"Class agreement: {prediction_agreement:.4f}")

# Calculate probability differences
prob_diffs = []
for i in range(len(pytorch_probs_all)):
    diff = np.abs(pytorch_probs_all[i] - tflite_probs_all[i])
    prob_diffs.append(diff)

max_prob_diff = np.max(prob_diffs)
mean_prob_diff = np.mean(prob_diffs)

print(f"Max probability difference: {max_prob_diff:.6f}")
print(f"Mean probability difference: {mean_prob_diff:.6f}")

# =============================================================================
# Save Report
# =============================================================================
print("\n8. Saving Report...")

comparison_report = {
    "pytorch_accuracy": float(pytorch_accuracy),
    "int8_tflite_accuracy": float(tflite_accuracy),
    "accuracy_drop": float(pytorch_accuracy - tflite_accuracy),
    "pytorch_macro_f1": float(pytorch_f1),
    "int8_tflite_macro_f1": float(tflite_f1),
    "prediction_agreement": float(prediction_agreement),
    "max_prob_diff": float(max_prob_diff),
    "mean_prob_diff": float(mean_prob_diff),
    "pytorch_confusion_matrix": pytorch_cm.tolist(),
    "int8_tflite_confusion_matrix": tflite_cm.tolist(),
    "pytorch_classification_report": pytorch_report,
    "int8_tflite_classification_report": tflite_report
}

with open(os.path.join(OUTPUT_DIR, "accuracy_comparison_report.json"), 'w') as f:
    json.dump(comparison_report, f, indent=2)

print(f"Report saved: {OUTPUT_DIR}/accuracy_comparison_report.json")

print("\n" + "=" * 70)
print("ACCURACY COMPARISON COMPLETE")
print("=" * 70)
