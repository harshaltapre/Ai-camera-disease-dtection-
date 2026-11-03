"""
Phase 7B Task 1: Baseline Verification
=======================================

Reproduce the original PyTorch baseline using the held-out test set.
Verify accuracy, macro F1, per-class metrics, and logit ranges.

STRICT: Use correct train/val/test splits. Do not use test set for calibration.
"""

import torch
import torch.nn as nn
import torchvision.models as models
import torchvision.transforms as transforms
from torch.utils.data import DataLoader, Dataset
from PIL import Image
import numpy as np
import json
from pathlib import Path
import sys
from sklearn.metrics import accuracy_score, precision_recall_fscore_support, confusion_matrix
import pandas as pd

# =============================================================================
# Configuration
# =============================================================================
CHECKPOINT_PATH = "mobilenet_v3_small_best.pt"
CLASS_MAPPING_PATH = "class_mapping.json"
DATASET_ROOT = "datasets/processed"
SPLIT_MANIFEST = "datasets/metadata/split_manifest.csv"
OUTPUT_REPORT = "model_deployment/phase7b_baseline_verification.json"

NUM_CLASSES = 5
INPUT_SIZE = 224
MEAN = [0.485, 0.456, 0.406]
STD = [0.229, 0.224, 0.225]

print("=" * 70)
print("PHASE 7B TASK 1: BASELINE VERIFICATION")
print("=" * 70)

# =============================================================================
# Step 1: Load Model
# =============================================================================
print("\n[1] Loading PyTorch model...")

if not Path(CHECKPOINT_PATH).exists():
    print(f"  [ERROR] Checkpoint not found: {CHECKPOINT_PATH}")
    sys.exit(1)

checkpoint = torch.load(CHECKPOINT_PATH, map_location='cpu')

# Reconstruct MobileNetV3-Small
model = models.mobilenet_v3_small(weights=None)
model.classifier = nn.Sequential(
    nn.Linear(576, 1024),
    nn.Hardswish(),
    nn.Dropout(p=0.2),
    nn.Linear(1024, NUM_CLASSES)
)
model.load_state_dict(checkpoint['model_state_dict'], strict=True)
model.eval()

print(f"  [OK] Model loaded (epoch {checkpoint['epoch']}, val_acc {checkpoint['val_acc']:.4f})")

# Load class mapping
with open(CLASS_MAPPING_PATH, 'r') as f:
    class_mapping = json.load(f)
class_names = [class_mapping[str(i)] for i in range(NUM_CLASSES)]
print(f"  Classes: {class_names}")

# =============================================================================
# Step 2: Load Split Manifest
# =============================================================================
print("\n[2] Loading dataset split manifest...")

split_df = pd.read_csv(SPLIT_MANIFEST)
print(f"  Total images in manifest: {len(split_df)}")
print(f"  Train: {len(split_df[split_df['split'] == 'train'])}")
print(f"  Val: {len(split_df[split_df['split'] == 'val'])}")
print(f"  Test: {len(split_df[split_df['split'] == 'test'])}")

# =============================================================================
# Step 3: Create Dataset Class
# =============================================================================
class SplitDataset(Dataset):
    def __init__(self, split_name, data_root, transform=None):
        self.data_root = Path(data_root)
        self.transform = transform
        self.samples = []

        # Filter manifest by split
        split_data = split_df[split_df['split'] == split_name]
        print(f"  Loading {split_name} split: {len(split_data)} images")

        for _, row in split_data.iterrows():
            class_name = row['class_name']
            label = int(row['label'])
            filename = row['filename']
            img_path = self.data_root / split_name / class_name / filename
            if img_path.exists():
                self.samples.append((img_path, label))
            else:
                print(f"  [WARNING] Image not found: {img_path}")

        print(f"  Successfully loaded {len(self.samples)} images for {split_name}")

    def __len__(self):
        return len(self.samples)

    def __getitem__(self, idx):
        img_path, label = self.samples[idx]
        image = Image.open(img_path).convert('RGB')
        if self.transform:
            image = self.transform(image)
        return image, label

transform = transforms.Compose([
    transforms.Resize((INPUT_SIZE, INPUT_SIZE)),
    transforms.ToTensor(),
    transforms.Normalize(mean=MEAN, std=STD)
])

# =============================================================================
# Step 4: Load Test Dataset (held-out)
# =============================================================================
print("\n[3] Loading held-out test dataset...")

test_dataset = SplitDataset('test', DATASET_ROOT, transform=transform)
test_loader = DataLoader(test_dataset, batch_size=1, shuffle=False)

print(f"  [OK] Loaded {len(test_dataset)} test images")

# =============================================================================
# Step 5: Run Baseline Evaluation
# =============================================================================
print("\n[4] Running baseline evaluation on test set...")

all_logits = []
all_labels = []
all_predictions = []

with torch.no_grad():
    for images, labels in test_loader:
        outputs = model(images)
        logits = outputs[0].cpu().numpy()
        predictions = int(np.argmax(logits))

        all_logits.append(logits)
        all_labels.append(labels.item())
        all_predictions.append(predictions)

all_logits = np.array(all_logits)  # Shape: (N, 5)
all_labels = np.array(all_labels)
all_predictions = np.array(all_predictions)

# Calculate metrics
accuracy = accuracy_score(all_labels, all_predictions)
precision, recall, f1, _ = precision_recall_fscore_support(
    all_labels, all_predictions, average='macro', zero_division=0
)
conf_matrix = confusion_matrix(all_labels, all_predictions)

print(f"  Accuracy: {accuracy:.4f}")
print(f"  Macro Precision: {precision:.4f}")
print(f"  Macro Recall: {recall:.4f}")
print(f"  Macro F1: {f1:.4f}")
print(f"\n  Confusion Matrix:")
print(conf_matrix)

# =============================================================================
# Step 6: Logit Statistics
# =============================================================================
print("\n[5] Analyzing logit statistics...")

global_min = float(np.min(all_logits))
global_max = float(np.max(all_logits))
global_mean = float(np.mean(all_logits))
global_std = float(np.std(all_logits))

print(f"  Global min: {global_min:.6f}")
print(f"  Global max: {global_max:.6f}")
print(f"  Global mean: {global_mean:.6f}")
print(f"  Global std: {global_std:.6f}")

# Per-class statistics
per_class_stats = []
for i in range(NUM_CLASSES):
    class_mask = all_labels == i
    class_logits = all_logits[class_mask]
    stats = {
        'class': class_names[i],
        'count': int(np.sum(class_mask)),
        'min': float(np.min(class_logits)),
        'max': float(np.max(class_logits)),
        'mean': float(np.mean(class_logits)),
        'std': float(np.std(class_logits))
    }
    per_class_stats.append(stats)
    print(f"  {class_names[i]}: min={stats['min']:.3f}, max={stats['max']:.3f}, mean={stats['mean']:.3f}")

# =============================================================================
# Step 7: Per-Class Metrics
# =============================================================================
print("\n[6] Per-class precision/recall/F1...")

precision_per_class, recall_per_class, f1_per_class, _ = precision_recall_fscore_support(
    all_labels, all_predictions, average=None, zero_division=0
)

for i in range(NUM_CLASSES):
    print(f"  {class_names[i]}: P={precision_per_class[i]:.3f}, R={recall_per_class[i]:.3f}, F1={f1_per_class[i]:.3f}")

# =============================================================================
# Step 8: Generate Report
# =============================================================================
print("\n[7] Generating baseline verification report...")

report = {
    'checkpoint': CHECKPOINT_PATH,
    'checkpoint_epoch': int(checkpoint['epoch']),
    'checkpoint_val_acc': float(checkpoint['val_acc']),
    'test_dataset': {
        'size': len(test_dataset),
        'split': 'test (held-out)'
    },
    'metrics': {
        'accuracy': float(accuracy),
        'macro_precision': float(precision),
        'macro_recall': float(recall),
        'macro_f1': float(f1)
    },
    'per_class_metrics': [
        {
            'class': class_names[i],
            'precision': float(precision_per_class[i]),
            'recall': float(recall_per_class[i]),
            'f1': float(f1_per_class[i])
        }
        for i in range(NUM_CLASSES)
    ],
    'confusion_matrix': conf_matrix.tolist(),
    'logit_statistics': {
        'global': {
            'min': global_min,
            'max': global_max,
            'mean': global_mean,
            'std': global_std,
            'range': global_max - global_min
        },
        'per_class': per_class_stats
    },
    'preprocessing': {
        'input_size': [INPUT_SIZE, INPUT_SIZE, 3],
        'mean': MEAN,
        'std': STD,
        'normalization': 'ImageNet'
    }
}

with open(OUTPUT_REPORT, 'w') as f:
    json.dump(report, f, indent=2)

print(f"  [OK] Report saved: {OUTPUT_REPORT}")

# =============================================================================
# Summary
# =============================================================================
print("\n" + "=" * 70)
print("BASELINE VERIFICATION COMPLETE")
print("=" * 70)
print(f"\nTest Accuracy: {accuracy:.4f}")
print(f"Macro F1: {f1:.4f}")
print(f"Logit Range: [{global_min:.3f}, {global_max:.3f}]")
print(f"\nRequired output scale for full range: {max(abs(global_min), abs(global_max)) / 127:.8f}")
