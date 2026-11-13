import os
import sys
import csv
import json
import time
import random
import hashlib
import numpy as np
from PIL import Image

import torch
import torch.nn as nn
import torch.optim as optim
from torch.optim.lr_scheduler import CosineAnnealingLR
from torch.utils.data import Dataset, DataLoader
from torchvision import models, transforms
from sklearn.metrics import classification_report, confusion_matrix, f1_score

# 1. Reproducibility
SEED = 42
random.seed(SEED)
np.random.seed(SEED)
torch.manual_seed(SEED)

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
print(f"Training on device: {device}")

# 2. Check and log starting checkpoint
starting_checkpoint_path = "model_training/outputs/mobilenet_v3_small_best.pt"
expected_sha256 = "af830de18e2e543e296652aab8448602b4c3abdb4bac7cc8d4343e874c899a4a"

with open(starting_checkpoint_path, "rb") as f:
    checkpoint_bytes = f.read()
actual_sha256 = hashlib.sha256(checkpoint_bytes).hexdigest()

print(f"Starting Checkpoint: {starting_checkpoint_path}")
print(f"  Expected SHA-256: {expected_sha256}")
print(f"  Actual SHA-256:   {actual_sha256}")
assert actual_sha256.lower() == expected_sha256.lower(), "Checkpoint SHA-256 mismatch!"
print("Starting checkpoint verified intact.")

# 3. Class definitions
CLASS_NAMES = [
    "Alternaria_Leaf",
    "Bacterial_Blight",
    "Fusarium_Wilt",
    "Healthy_Leaf",
    "Verticillium_Wilt"
]
NUM_CLASSES = 5

# 4. Custom Dataset based on Manifest
class ManifestDataset(Dataset):
    def __init__(self, manifest_rows, transform=None):
        self.rows = manifest_rows
        self.transform = transform

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, idx):
        row = self.rows[idx]
        img_path = row['rel_path']
        label = int(row['class_id'])
        
        # Open image
        with open(img_path, 'rb') as f:
            img = Image.open(f).convert('RGB')
            
        if self.transform:
            img = self.transform(img)
            
        return img, label

# 5. Data Transforms
# Augmentation pipeline adhering strictly to Task 98 specifications:
# - Scale jittering: 0.50 to 1.00
# - Aspect ratio: 0.85 to 1.15
# - Rotation: +/- 20 degrees
# - Color jitter: Brightness/Contrast +/- 15%, Saturation +/- 10%, Hue +/- 5%
# - Flips: Horizontal and Vertical (p=0.5)
# - Standard ImageNet normalization matching ESP32 firmware
train_transform = transforms.Compose([
    transforms.RandomResizedCrop(224, scale=(0.50, 1.00), ratio=(0.85, 1.15)),
    transforms.RandomHorizontalFlip(p=0.5),
    transforms.RandomVerticalFlip(p=0.5),
    transforms.RandomRotation(degrees=20),
    transforms.ColorJitter(brightness=0.15, contrast=0.15, saturation=0.10, hue=0.05),
    transforms.ToTensor(),
    transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
])

eval_transform = transforms.Compose([
    transforms.Resize((224, 224)),
    transforms.ToTensor(),
    transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
])

# 6. Load Manifests
expanded_manifest_path = "datasets/metadata/train_expanded_manifest.csv"
eval_manifest_path = "datasets/metadata/external_field_eval_manifest.csv"

with open(expanded_manifest_path, 'r', encoding='utf-8') as f:
    expanded_rows = list(csv.DictReader(f))

with open(eval_manifest_path, 'r', encoding='utf-8') as f:
    ext_eval_rows = list(csv.DictReader(f))

# Partitions:
# Training: original train (959) + external train_expanded (355) = 1,314
train_rows = [r for r in expanded_rows if r['split'] in ['train', 'train_expanded']]
val_rows = [r for r in expanded_rows if r['split'] == 'val']
test_rows = [r for r in expanded_rows if r['split'] == 'test']

print(f"Loaded partitions:")
print(f"  Training Corpus:            {len(train_rows)} images (959 orig + 355 external)")
print(f"  Frozen Validation Set:      {len(val_rows)} images (100% frozen)")
print(f"  Frozen Test Set:            {len(test_rows)} images (100% frozen)")
print(f"  External Field Eval Set:    {len(ext_eval_rows)} images (100% quarantined)")

train_dataset = ManifestDataset(train_rows, transform=train_transform)
val_dataset = ManifestDataset(val_rows, transform=eval_transform)
test_dataset = ManifestDataset(test_rows, transform=eval_transform)
ext_eval_dataset = ManifestDataset(ext_eval_rows, transform=eval_transform)

BATCH_SIZE = 32
train_loader = DataLoader(train_dataset, batch_size=BATCH_SIZE, shuffle=True, num_workers=0)
val_loader = DataLoader(val_dataset, batch_size=BATCH_SIZE, shuffle=False, num_workers=0)
test_loader = DataLoader(test_dataset, batch_size=BATCH_SIZE, shuffle=False, num_workers=0)
ext_eval_loader = DataLoader(ext_eval_dataset, batch_size=BATCH_SIZE, shuffle=False, num_workers=0)

# 7. Model Architecture (Matching Baseline Topology)
print("Instantiating MobileNetV3-Small architecture...")
model = models.mobilenet_v3_small(weights=None)
in_features = model.classifier[0].in_features
model.classifier = nn.Sequential(
    nn.Linear(in_features, 1024),
    nn.Hardswish(inplace=True),
    nn.Dropout(p=0.2),
    nn.Linear(1024, NUM_CLASSES)
)

# Load existing FP32 checkpoint weights
checkpoint = torch.load(starting_checkpoint_path, map_location=device)
if isinstance(checkpoint, dict) and 'model_state_dict' in checkpoint:
    model.load_state_dict(checkpoint['model_state_dict'])
elif isinstance(checkpoint, dict) and 'state_dict' in checkpoint:
    model.load_state_dict(checkpoint['state_dict'])
else:
    model.load_state_dict(checkpoint)

model = model.to(device)
print("Successfully loaded starting weights into MobileNetV3-Small.")

# 8. Training Setup
EPOCHS = 25
LEARNING_RATE = 1e-4
WEIGHT_DECAY = 1e-4

# Balanced class weighting for cross-entropy
from collections import Counter
counts = Counter([int(r['class_id']) for r in train_rows])
total_samples = len(train_rows)
class_weights = [total_samples / (NUM_CLASSES * counts[i]) for i in range(NUM_CLASSES)]
class_weights_t = torch.FloatTensor(class_weights).to(device)
print(f"Class counts in training: {dict(sorted(counts.items()))}")
print(f"Computed class weights:   {[round(w, 3) for w in class_weights]}")

criterion = nn.CrossEntropyLoss(weight=class_weights_t, label_smoothing=0.05)
optimizer = optim.AdamW(model.parameters(), lr=LEARNING_RATE, weight_decay=WEIGHT_DECAY)
scheduler = CosineAnnealingLR(optimizer, T_max=EPOCHS, eta_min=1e-6)

# 9. Training and Evaluation Loop
output_dir = "model_training/outputs/task98_finetune"
best_checkpoint_path = os.path.join(output_dir, "mobilenet_v3_small_task98_best.pt")
log_json_path = os.path.join(output_dir, "training_history.json")

def evaluate(loader, dataset_name):
    model.eval()
    all_preds = []
    all_labels = []
    total_loss = 0.0
    with torch.no_grad():
        for imgs, labels in loader:
            imgs, labels = imgs.to(device), labels.to(device)
            outputs = model(imgs)
            loss = criterion(outputs, labels)
            total_loss += loss.item() * imgs.size(0)
            preds = torch.argmax(outputs, dim=1)
            all_preds.extend(preds.cpu().numpy())
            all_labels.extend(labels.cpu().numpy())
            
    avg_loss = total_loss / len(loader.dataset)
    acc = np.mean(np.array(all_preds) == np.array(all_labels))
    macro_f1 = f1_score(all_labels, all_preds, average='macro', zero_division=0)
    return avg_loss, acc, macro_f1, all_labels, all_preds

print("\n--- BEGINNING TASK 98 FP32 FINE-TUNING (25 EPOCHS) ---")
history = []
best_val_f1 = 0.0

start_train_time = time.time()

for epoch in range(1, EPOCHS + 1):
    model.train()
    running_loss = 0.0
    correct = 0
    total = 0
    t0 = time.time()
    
    for imgs, labels in train_loader:
        imgs, labels = imgs.to(device), labels.to(device)
        optimizer.zero_grad()
        outputs = model(imgs)
        loss = criterion(outputs, labels)
        loss.backward()
        optimizer.step()
        
        running_loss += loss.item() * imgs.size(0)
        preds = torch.argmax(outputs, dim=1)
        correct += (preds == labels).sum().item()
        total += labels.size(0)
        
    scheduler.step()
    
    train_loss = running_loss / total
    train_acc = correct / total
    epoch_time = time.time() - t0
    
    # Evaluate on Frozen Validation Split (207 images)
    val_loss, val_acc, val_f1, _, _ = evaluate(val_loader, "val")
    
    # Save best checkpoint based on Frozen Validation Macro F1
    is_best = val_f1 > best_val_f1
    if is_best:
        best_val_f1 = val_f1
        torch.save({
            'epoch': epoch,
            'model_state_dict': model.state_dict(),
            'optimizer_state_dict': optimizer.state_dict(),
            'val_loss': val_loss,
            'val_acc': val_acc,
            'val_macro_f1': val_f1,
            'config': {
                'lr': LEARNING_RATE,
                'epochs': EPOCHS,
                'batch_size': BATCH_SIZE,
                'weight_decay': WEIGHT_DECAY
            }
        }, best_checkpoint_path)
        
    current_lr = optimizer.param_groups[0]['lr']
    print(f"Epoch [{epoch:2d}/{EPOCHS}] ({epoch_time:.1f}s) | LR: {current_lr:.6f} | Train Loss: {train_loss:.4f} Acc: {train_acc*100:.2f}% | Val Loss: {val_loss:.4f} Acc: {val_acc*100:.2f}% F1: {val_f1*100:.2f}% {'[BEST]' if is_best else ''}")
    
    history.append({
        'epoch': epoch,
        'train_loss': train_loss,
        'train_acc': train_acc,
        'val_loss': val_loss,
        'val_acc': val_acc,
        'val_macro_f1': val_f1,
        'lr': current_lr,
        'epoch_duration_s': epoch_time
    })

total_time = time.time() - start_train_time
print(f"\nTraining completed in {total_time/60:.2f} minutes. Best Val Macro F1: {best_val_f1*100:.2f}%")

# Save history
with open(log_json_path, 'w') as f:
    json.dump(history, f, indent=2)

# 10. Load Best Checkpoint for Rigorous Dual Evaluation
print(f"\nLoading best checkpoint for final evaluation: {best_checkpoint_path}")
best_ckpt = torch.load(best_checkpoint_path, map_location=device)
model.load_state_dict(best_ckpt['model_state_dict'])
model.eval()

# Compute SHA-256 of new checkpoint
with open(best_checkpoint_path, 'rb') as f:
    best_sha256 = hashlib.sha256(f.read()).hexdigest()
print(f"Best Checkpoint SHA-256: {best_sha256}")

# Benchmark 1: Frozen Original Test Set (207 images)
test_loss, test_acc, test_f1, test_labels, test_preds = evaluate(test_loader, "test")
print("\n" + "="*60)
print(f"BENCHMARK 1: ORIGINAL FROZEN TEST SPLIT (207 IMAGES)")
print("="*60)
print(f"Accuracy: {test_acc*100:.2f}% | Macro F1: {test_f1*100:.2f}% | Loss: {test_loss:.4f}")
print("\nClassification Report (Frozen Test):")
print(classification_report(test_labels, test_preds, target_names=CLASS_NAMES, digits=4))
cm_test = confusion_matrix(test_labels, test_preds)
print("Confusion Matrix (Frozen Test):")
print(cm_test)

# Benchmark 2: External Field Evaluation Set (152 images)
ext_loss, ext_acc, ext_f1, ext_labels, ext_preds = evaluate(ext_eval_loader, "external_field_eval")
print("\n" + "="*60)
print(f"BENCHMARK 2: QUARANTINED EXTERNAL FIELD TEST (152 IMAGES)")
print("="*60)
print(f"Accuracy: {ext_acc*100:.2f}% | Macro F1: {ext_f1*100:.2f}% | Loss: {ext_loss:.4f}")

# Detailed breakdown on the two external classes: Bacterial Blight (1) and Healthy Leaf (3)
ext_labels_arr = np.array(ext_labels)
ext_preds_arr = np.array(ext_preds)

hl_indices = np.where(ext_labels_arr == 3)[0] # Healthy Leaf
bb_indices = np.where(ext_labels_arr == 1)[0] # Bacterial Blight

hl_correct = np.sum(ext_preds_arr[hl_indices] == 3)
hl_recall = hl_correct / len(hl_indices)
hl_false_disease = np.sum(ext_preds_arr[hl_indices] != 3)
hl_fpr = hl_false_disease / len(hl_indices)

bb_correct = np.sum(ext_preds_arr[bb_indices] == 1)
bb_recall = bb_correct / len(bb_indices)

print(f"\nExternal Healthy Leaf (Ground Truth = 77 images):")
print(f"  Correctly Classified as Healthy: {hl_correct}/77 ({hl_recall*100:.2f}% Recall)")
print(f"  Healthy-to-Disease False Positive Rate (FPR_H->D): {hl_false_disease}/77 ({hl_fpr*100:.2f}%)")
print(f"  Distribution of misclassifications for Healthy:")
for c in range(NUM_CLASSES):
    if c != 3:
        cnt = np.sum(ext_preds_arr[hl_indices] == c)
        if cnt > 0:
            print(f"    -> Predicted as {CLASS_NAMES[c]}: {cnt}")

print(f"\nExternal Bacterial Blight (Ground Truth = 75 images):")
print(f"  Correctly Classified as Bacterial Blight: {bb_correct}/75 ({bb_recall*100:.2f}% Recall)")

cm_ext = confusion_matrix(ext_labels, ext_preds, labels=list(range(NUM_CLASSES)))
print("\nConfusion Matrix (External Field Test across all 5 classes):")
print(cm_ext)

# 11. Baseline Model Comparison on External Field Set
print("\n" + "="*60)
print("EVALUATING ORIGINAL FP32 BASELINE CHECKPOINT ON EXTERNAL FIELD SET...")
print("="*60)
base_model = models.mobilenet_v3_small(weights=None)
base_model.classifier = nn.Sequential(
    nn.Linear(in_features, 1024),
    nn.Hardswish(inplace=True),
    nn.Dropout(p=0.2),
    nn.Linear(1024, NUM_CLASSES)
)
base_model.load_state_dict(checkpoint if not isinstance(checkpoint, dict) or 'model_state_dict' not in checkpoint else checkpoint['model_state_dict'])
base_model = base_model.to(device)
base_model.eval()

base_ext_preds = []
with torch.no_grad():
    for imgs, _ in ext_eval_loader:
        imgs = imgs.to(device)
        outs = base_model(imgs)
        base_ext_preds.extend(torch.argmax(outs, dim=1).cpu().numpy())

base_ext_preds_arr = np.array(base_ext_preds)
base_hl_correct = np.sum(base_ext_preds_arr[hl_indices] == 3)
base_hl_recall = base_hl_correct / len(hl_indices)
base_hl_fpr = np.sum(base_ext_preds_arr[hl_indices] != 3) / len(hl_indices)
base_bb_correct = np.sum(base_ext_preds_arr[bb_indices] == 1)
base_bb_recall = base_bb_correct / len(bb_indices)

print(f"Baseline Original Model on External Field Set:")
print(f"  Healthy Leaf Recall:        {base_hl_correct}/77 ({base_hl_recall*100:.2f}%)")
print(f"  Healthy-to-Disease FPR:     {base_hl_fpr*100:.2f}%")
print(f"  Bacterial Blight Recall:    {base_bb_correct}/75 ({base_bb_recall*100:.2f}%)")
print(f"  Baseline Healthy Misclassifications:")
for c in range(NUM_CLASSES):
    if c != 3:
        cnt = np.sum(base_ext_preds_arr[hl_indices] == c)
        if cnt > 0:
            print(f"    -> Predicted as {CLASS_NAMES[c]}: {cnt}")

print("\n" + "="*60)
print("COMPARATIVE SUMMARY: BASELINE vs TASK 98 CANDIDATE")
print("="*60)
print(f"Metric                                  Original FP32   Task 98 FP32    Delta")
print(f"Frozen Test Macro F1 (207 images):      94.60%          {test_f1*100:6.2f}%         {test_f1*100 - 94.60:+5.2f}%")
print(f"Frozen Test Accuracy (207 images):      94.69%          {test_acc*100:6.2f}%         {test_acc*100 - 94.69:+5.2f}%")
print(f"External Field Healthy Recall:          {base_hl_recall*100:6.2f}%          {hl_recall*100:6.2f}%         {hl_recall*100 - base_hl_recall*100:+5.2f}%")
print(f"External Field Healthy FPR:             {base_hl_fpr*100:6.2f}%          {hl_fpr*100:6.2f}%         {hl_fpr*100 - base_hl_fpr*100:+5.2f}%")
print(f"External Field Bacterial Recall:        {base_bb_recall*100:6.2f}%          {bb_recall*100:6.2f}%         {bb_recall*100 - base_bb_recall*100:+5.2f}%")
print("="*60)

# Save final evaluation results dictionary
eval_summary = {
    'best_checkpoint_sha256': best_sha256,
    'total_training_time_min': total_time / 60,
    'best_epoch': best_ckpt['epoch'],
    'frozen_test': {
        'loss': float(test_loss),
        'accuracy': float(test_acc),
        'macro_f1': float(test_f1),
        'confusion_matrix': cm_test.tolist()
    },
    'external_field_eval': {
        'loss': float(ext_loss),
        'accuracy': float(ext_acc),
        'macro_f1': float(ext_f1),
        'healthy_recall': float(hl_recall),
        'healthy_fpr': float(hl_fpr),
        'bacterial_recall': float(bb_recall),
        'confusion_matrix': cm_ext.tolist()
    },
    'baseline_on_external': {
        'healthy_recall': float(base_hl_recall),
        'healthy_fpr': float(base_hl_fpr),
        'bacterial_recall': float(base_bb_recall)
    }
}

with open(os.path.join(output_dir, "eval_summary.json"), 'w') as f:
    json.dump(eval_summary, f, indent=2)

print("Evaluation summary saved to eval_summary.json.")
