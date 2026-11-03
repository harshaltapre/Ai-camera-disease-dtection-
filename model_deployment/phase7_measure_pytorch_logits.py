"""
Phase 7: Measure PyTorch Model Output Logit Range
==================================================

Run the original PyTorch model on representative test images to measure:
- Minimum logit value
- Maximum logit value
- Mean and standard deviation
- Per-class output distributions

This will determine whether the current ESP-DL output scale (0.015625) is adequate.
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

# =============================================================================
# Configuration
# =============================================================================
CHECKPOINT_PATH = "mobilenet_v3_small_best.pt"
CLASS_MAPPING_PATH = "class_mapping.json"
TEST_DATASET_PATH = "datasets/processed/test"
OUTPUT_REPORT = "model_deployment/phase7_pytorch_logit_analysis.json"

NUM_CLASSES = 5
INPUT_SIZE = 224
MEAN = [0.485, 0.456, 0.406]
STD = [0.229, 0.224, 0.225]

print("=" * 70)
print("PHASE 7: PyTorch Model Output Logit Analysis")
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
# Step 2: Load Test Dataset
# =============================================================================
print("\n[2] Loading test dataset...")

class TestDataset(Dataset):
    def __init__(self, data_path, transform=None):
        self.data_path = Path(data_path)
        self.transform = transform
        self.samples = []
        self.classes = sorted([d.name for d in self.data_path.iterdir() if d.is_dir()])

        for class_name in self.classes:
            class_path = self.data_path / class_name
            for img_name in sorted([f for f in class_path.iterdir() if f.suffix.lower() in ['.jpg', '.jpeg', '.png']]):
                self.samples.append((img_name, class_name))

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

test_dataset = TestDataset(TEST_DATASET_PATH, transform=transform)
test_loader = DataLoader(test_dataset, batch_size=1, shuffle=False)

print(f"  [OK] Loaded {len(test_dataset)} test images")
print(f"  Classes: {test_dataset.classes}")

# =============================================================================
# Step 3: Measure Output Logits
# =============================================================================
print("\n[3] Running inference to measure logit range...")

all_logits = []
all_outputs_by_class = [[] for _ in range(NUM_CLASSES)]
correct_predictions = 0

with torch.no_grad():
    for images, true_class in test_loader:
        outputs = model(images)
        logits = outputs[0].cpu().numpy()
        all_logits.append(logits)

        class_idx = test_dataset.classes.index(true_class[0])
        all_outputs_by_class[class_idx].append(logits)

        pred_idx = int(np.argmax(logits))
        if pred_idx == class_idx:
            correct_predictions += 1

all_logits = np.array(all_logits)  # Shape: (N, 5)

# Global statistics
global_min = float(np.min(all_logits))
global_max = float(np.max(all_logits))
global_mean = float(np.mean(all_logits))
global_std = float(np.std(all_logits))

print(f"  Global min: {global_min:.6f}")
print(f"  Global max: {global_max:.6f}")
print(f"  Global mean: {global_mean:.6f}")
print(f"  Global std: {global_std:.6f}")
print(f"  Accuracy: {100 * correct_predictions / len(test_dataset):.2f}%")

# Per-class statistics
per_class_stats = []
for i in range(NUM_CLASSES):
    class_logits = np.array(all_outputs_by_class[i])
    stats = {
        'class': class_names[i],
        'count': len(class_logits),
        'min': float(np.min(class_logits)),
        'max': float(np.max(class_logits)),
        'mean': float(np.mean(class_logits)),
        'std': float(np.std(class_logits))
    }
    per_class_stats.append(stats)
    print(f"  {class_names[i]}: min={stats['min']:.3f}, max={stats['max']:.3f}, mean={stats['mean']:.3f}")

# =============================================================================
# Step 4: Calculate Required Output Scale
# =============================================================================
print("\n[4] Calculating required output scale...")

# Current ESP-DL scales
current_scale_kl = 0.015625  # KL calibration (current model)
current_scale_minmax = 0.03125  # MinMax/Percentile calibration

# Calculate scale needed to cover the actual logit range
# For symmetric quantization with zero_point=0: scale = max(abs(min), abs(max)) / 127
required_scale = max(abs(global_min), abs(global_max)) / 127.0

print(f"  Required scale for full range: {required_scale:.8f}")
print(f"  Current KL scale: {current_scale_kl:.8f} (range [{-128*current_scale_kl:.3f}, {127*current_scale_kl:.3f}])")
print(f"  Current MinMax scale: {current_scale_minmax:.8f} (range [{-128*current_scale_minmax:.3f}, {127*current_scale_minmax:.3f}])")

# Check if current scales cover the range
kl_covers = (global_min >= -128 * current_scale_kl) and (global_max <= 127 * current_scale_kl)
minmax_covers = (global_min >= -128 * current_scale_minmax) and (global_max <= 127 * current_scale_minmax)

print(f"  KL scale covers range: {kl_covers}")
print(f"  MinMax scale covers range: {minmax_covers}")

if not kl_covers:
    print(f"  [WARNING] KL scale ({current_scale_kl}) does NOT cover full logit range!")
    print(f"    Clipping would occur for values outside [{-128*current_scale_kl:.3f}, {127*current_scale_kl:.3f}]")
    clipped_count = np.sum((all_logits < -128 * current_scale_kl) | (all_logits > 127 * current_scale_kl))
    print(f"    Estimated clipped values: {clipped_count} / {all_logits.size} ({100 * clipped_count / all_logits.size:.2f}%)")

if not minmax_covers:
    print(f"  [WARNING] MinMax scale ({current_scale_minmax}) does NOT cover full logit range!")
else:
    print(f"  [OK] MinMax scale covers full logit range")

# =============================================================================
# Step 5: Generate Report
# =============================================================================
print("\n[5] Generating analysis report...")

report = {
    'checkpoint': CHECKPOINT_PATH,
    'checkpoint_epoch': int(checkpoint['epoch']),
    'checkpoint_val_acc': float(checkpoint['val_acc']),
    'test_images': len(test_dataset),
    'accuracy': 100 * correct_predictions / len(test_dataset),
    'global_statistics': {
        'min': global_min,
        'max': global_max,
        'mean': global_mean,
        'std': global_std,
        'range': global_max - global_min
    },
    'per_class_statistics': per_class_stats,
    'quantization_analysis': {
        'required_scale': required_scale,
        'current_kl_scale': current_scale_kl,
        'current_minmax_scale': current_scale_minmax,
        'kl_scale_covers_range': kl_covers,
        'minmax_scale_covers_range': minmax_covers,
        'kl_range': [-128 * current_scale_kl, 127 * current_scale_kl],
        'minmax_range': [-128 * current_scale_minmax, 127 * current_scale_minmax]
    },
    'recommendation': 'use_minmax' if minmax_covers and not kl_covers else 'use_kl'
}

with open(OUTPUT_REPORT, 'w') as f:
    json.dump(report, f, indent=2)

print(f"  [OK] Report saved: {OUTPUT_REPORT}")

# =============================================================================
# Summary
# =============================================================================
print("\n" + "=" * 70)
print("ANALYSIS COMPLETE")
print("=" * 70)
print(f"\nLogit range: [{global_min:.3f}, {global_max:.3f}]")
print(f"Required scale: {required_scale:.8f}")
print(f"\nCurrent model scale (KL): {current_scale_kl:.8f}")
print(f"  Covers range: {kl_covers}")
print(f"\nAlternative scale (MinMax): {current_scale_minmax:.8f}")
print(f"  Covers range: {minmax_covers}")

if not kl_covers:
    print(f"\n[CONCLUSION] Current ESP-DL output scale is TOO SMALL.")
    print(f"  Logits are being clipped, causing output saturation.")
    print(f"  Recommend re-exporting with MinMax or Percentile calibration.")
elif minmax_covers:
    print(f"\n[CONCLUSION] MinMax/Percentile calibration would provide better coverage.")
    print(f"  Recommend testing the 0.03125 scale model from investigation_tmp.")
else:
    print(f"\n[CONCLUSION] Both scales insufficient. Manual scale adjustment needed.")
