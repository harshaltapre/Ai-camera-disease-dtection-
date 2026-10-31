"""
MobileNetV3-Small Evaluation on Test Set
Phase 4: Model Evaluation
"""

import json
import torch
import torch.nn as nn
from torchvision import transforms, models
from torchvision.datasets import ImageFolder
from torch.utils.data import DataLoader
from sklearn.metrics import classification_report, confusion_matrix
import matplotlib.pyplot as plt
import seaborn as sns
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.parent.parent
DATA_ROOT = PROJECT_ROOT / "datasets" / "processed"
OUTPUT_DIR = PROJECT_ROOT / "model_training" / "outputs"
RESULTS_DIR = OUTPUT_DIR / "results"

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

# Load class mapping
with open(OUTPUT_DIR / "class_mapping.json", 'r') as f:
    idx_to_class = json.load(f)

# Load best model
checkpoint = torch.load(OUTPUT_DIR / "mobilenet_v3_small_best.pt", map_location=device)

# Reconstruct model architecture
model = models.mobilenet_v3_small(pretrained=False)
in_features = model.classifier[0].in_features
model.classifier = nn.Sequential(
    nn.Linear(in_features, 1024),
    nn.Hardswish(inplace=True),
    nn.Dropout(p=0.2),
    nn.Linear(1024, 5)
)
model.load_state_dict(checkpoint['model_state_dict'])
model = model.to(device)
model.eval()

# Test transform
transform = transforms.Compose([
    transforms.Resize((224, 224)),
    transforms.ToTensor(),
    transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
])

# Load test set
test_dataset = ImageFolder(DATA_ROOT / "test", transform=transform)
test_loader = DataLoader(test_dataset, batch_size=32, shuffle=False)

# Evaluate
all_preds = []
all_labels = []

with torch.no_grad():
    for images, labels in test_loader:
        images, labels = images.to(device), labels.to(device)
        outputs = model(images)
        _, predicted = torch.max(outputs.data, 1)
        all_preds.extend(predicted.cpu().numpy())
        all_labels.extend(labels.numpy())

# Classification report
class_names = [idx_to_class[str(i)] for i in range(5)]
report = classification_report(all_labels, all_preds, target_names=class_names, output_dict=True)

print("Test Set Results:")
print(f"Accuracy: {report['accuracy']:.4f}")
print(f"Macro F1: {report['macro avg']['f1-score']:.4f}")
print("\nPer-class performance:")
for class_name in class_names:
    print(f"{class_name}: F1={report[class_name]['f1-score']:.4f}, Precision={report[class_name]['precision']:.4f}, Recall={report[class_name]['recall']:.4f}")

# Confusion matrix
cm = confusion_matrix(all_labels, all_preds)
plt.figure(figsize=(8, 6))
sns.heatmap(cm, annot=True, fmt='d', xticklabels=class_names, yticklabels=class_names)
plt.xlabel('Predicted')
plt.ylabel('True')
plt.title('Confusion Matrix')
plt.savefig(RESULTS_DIR / 'confusion_matrix.png')

# Save results
with open(RESULTS_DIR / 'test_report.json', 'w') as f:
    json.dump(report, f, indent=2)

print(f"\nResults saved to {RESULTS_DIR}")
