import os
import sys
import csv
import json
import hashlib
import numpy as np
from PIL import Image

import torch
import torch.nn as nn
from torch.utils.data import Dataset, DataLoader
from torchvision import models, transforms
from sklearn.metrics import classification_report, confusion_matrix, f1_score

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
print(f"Evaluation running on device: {device}")

# 1. Class definitions
CLASS_NAMES = [
    "Alternaria_Leaf",
    "Bacterial_Blight",
    "Fusarium_Wilt",
    "Healthy_Leaf",
    "Verticillium_Wilt"
]
NUM_CLASSES = 5

# 2. Custom Dataset based on Manifest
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
        
        with open(img_path, 'rb') as f:
            img = Image.open(f).convert('RGB')
            
        if self.transform:
            img = self.transform(img)
            
        return img, label

# 3. Standard Evaluation Transform
eval_transform = transforms.Compose([
    transforms.Resize((224, 224)),
    transforms.ToTensor(),
    transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
])

# 4. Load Manifests
expanded_manifest_path = "datasets/metadata/train_expanded_manifest.csv"
eval_manifest_path = "datasets/metadata/external_field_eval_manifest.csv"

with open(expanded_manifest_path, 'r', encoding='utf-8') as f:
    expanded_rows = list(csv.DictReader(f))

with open(eval_manifest_path, 'r', encoding='utf-8') as f:
    ext_eval_rows = list(csv.DictReader(f))

test_rows = [r for r in expanded_rows if r['split'] == 'test']
val_rows = [r for r in expanded_rows if r['split'] == 'val']

print(f"Evaluation Datasets:")
print(f"  Frozen Validation Set:   {len(val_rows)} images")
print(f"  Frozen Test Set:         {len(test_rows)} images")
print(f"  External Field Eval Set: {len(ext_eval_rows)} images")

BATCH_SIZE = 32
val_dataset = ManifestDataset(val_rows, transform=eval_transform)
test_dataset = ManifestDataset(test_rows, transform=eval_transform)
ext_eval_dataset = ManifestDataset(ext_eval_rows, transform=eval_transform)

val_loader = DataLoader(val_dataset, batch_size=BATCH_SIZE, shuffle=False, num_workers=0)
test_loader = DataLoader(test_dataset, batch_size=BATCH_SIZE, shuffle=False, num_workers=0)
ext_eval_loader = DataLoader(ext_eval_dataset, batch_size=BATCH_SIZE, shuffle=False, num_workers=0)

criterion = nn.CrossEntropyLoss()

def build_mobilenet_v3():
    m = models.mobilenet_v3_small(weights=None)
    in_feat = m.classifier[0].in_features
    m.classifier = nn.Sequential(
        nn.Linear(in_feat, 1024),
        nn.Hardswish(inplace=True),
        nn.Dropout(p=0.2),
        nn.Linear(1024, NUM_CLASSES)
    )
    return m

def evaluate_model(model_instance, loader):
    model_instance.eval()
    all_preds = []
    all_labels = []
    total_loss = 0.0
    with torch.no_grad():
        for imgs, labels in loader:
            imgs, labels = imgs.to(device), labels.to(device)
            outputs = model_instance(imgs)
            loss = criterion(outputs, labels)
            total_loss += loss.item() * imgs.size(0)
            preds = torch.argmax(outputs, dim=1)
            all_preds.extend(preds.cpu().numpy())
            all_labels.extend(labels.cpu().numpy())
            
    avg_loss = total_loss / len(loader.dataset)
    acc = np.mean(np.array(all_preds) == np.array(all_labels))
    macro_f1 = f1_score(all_labels, all_preds, average='macro', zero_division=0)
    return avg_loss, acc, macro_f1, all_labels, all_preds

output_dir = "model_training/outputs/task98_finetune"
best_checkpoint_path = os.path.join(output_dir, "mobilenet_v3_small_task98_best.pt")

print(f"\nLoading Task 98 Best Checkpoint: {best_checkpoint_path}")
best_ckpt = torch.load(best_checkpoint_path, map_location=device, weights_only=False)

task98_model = build_mobilenet_v3()
task98_model.load_state_dict(best_ckpt['model_state_dict'])
task98_model = task98_model.to(device)
task98_model.eval()

with open(best_checkpoint_path, 'rb') as f:
    best_sha256 = hashlib.sha256(f.read()).hexdigest()

print(f"Task 98 Checkpoint SHA-256: {best_sha256}")
print(f"Best Checkpoint was saved at Epoch: {best_ckpt.get('epoch')}")
print(f"  Checkpoint Val Loss:     {best_ckpt.get('val_loss'):.4f}")
print(f"  Checkpoint Val Accuracy: {best_ckpt.get('val_acc')*100:.2f}%")
print(f"  Checkpoint Val Macro F1: {best_ckpt.get('val_macro_f1')*100:.2f}%")

# 5. Benchmark 1: Frozen Original Test Set (207 images)
test_loss, test_acc, test_f1, test_labels, test_preds = evaluate_model(task98_model, test_loader)
print("\n" + "="*60)
print("BENCHMARK 1: ORIGINAL FROZEN TEST SPLIT (207 IMAGES) - TASK 98 MODEL")
print("="*60)
print(f"Accuracy: {test_acc*100:.2f}% | Macro F1: {test_f1*100:.2f}% | Loss: {test_loss:.4f}")
print("\nClassification Report (Frozen Test):")
test_report = classification_report(test_labels, test_preds, target_names=CLASS_NAMES, digits=4, output_dict=True)
print(classification_report(test_labels, test_preds, target_names=CLASS_NAMES, digits=4))
cm_test = confusion_matrix(test_labels, test_preds)
print("Confusion Matrix (Frozen Test):")
print(cm_test)

# 6. Benchmark 2: Quarantined External Field Test Set (152 images)
ext_loss, ext_acc, ext_f1, ext_labels, ext_preds = evaluate_model(task98_model, ext_eval_loader)
print("\n" + "="*60)
print("BENCHMARK 2: QUARANTINED EXTERNAL FIELD TEST (152 IMAGES) - TASK 98 MODEL")
print("="*60)
print(f"Accuracy: {ext_acc*100:.2f}% | Macro F1: {ext_f1*100:.2f}% | Loss: {ext_loss:.4f}")

ext_labels_arr = np.array(ext_labels)
ext_preds_arr = np.array(ext_preds)

hl_indices = np.where(ext_labels_arr == 3)[0] # Healthy Leaf
bb_indices = np.where(ext_labels_arr == 1)[0] # Bacterial Blight

hl_correct = int(np.sum(ext_preds_arr[hl_indices] == 3))
hl_recall = hl_correct / len(hl_indices)
hl_false_disease = int(np.sum(ext_preds_arr[hl_indices] != 3))
hl_fpr = hl_false_disease / len(hl_indices)

bb_correct = int(np.sum(ext_preds_arr[bb_indices] == 1))
bb_recall = bb_correct / len(bb_indices)

print(f"\nExternal Healthy Leaf (Ground Truth = 77 images):")
print(f"  Correctly Classified as Healthy: {hl_correct}/77 ({hl_recall*100:.2f}% Recall)")
print(f"  Healthy-to-Disease False Positive Rate (FPR_H->D): {hl_false_disease}/77 ({hl_fpr*100:.2f}%)")
print(f"  Distribution of Healthy Leaf predictions:")
for c in range(NUM_CLASSES):
    cnt = int(np.sum(ext_preds_arr[hl_indices] == c))
    print(f"    -> Predicted as {CLASS_NAMES[c]}: {cnt}")

print(f"\nExternal Bacterial Blight (Ground Truth = 75 images):")
print(f"  Correctly Classified as Bacterial Blight: {bb_correct}/75 ({bb_recall*100:.2f}% Recall)")
print(f"  Distribution of Bacterial Blight predictions:")
for c in range(NUM_CLASSES):
    cnt = int(np.sum(ext_preds_arr[bb_indices] == c))
    print(f"    -> Predicted as {CLASS_NAMES[c]}: {cnt}")

cm_ext = confusion_matrix(ext_labels, ext_preds, labels=list(range(NUM_CLASSES)))
print("\nConfusion Matrix (External Field Test across all 5 classes):")
print(cm_ext)

# 7. Baseline Original Model Evaluation on BOTH Benchmarks for True apples-to-apples
print("\n" + "="*60)
print("EVALUATING ORIGINAL FP32 BASELINE CHECKPOINT...")
print("="*60)
baseline_checkpoint_path = "model_training/outputs/mobilenet_v3_small_best.pt"
base_ckpt = torch.load(baseline_checkpoint_path, map_location=device, weights_only=False)

base_model = build_mobilenet_v3()
if isinstance(base_ckpt, dict) and 'model_state_dict' in base_ckpt:
    base_model.load_state_dict(base_ckpt['model_state_dict'])
elif isinstance(base_ckpt, dict) and 'state_dict' in base_ckpt:
    base_model.load_state_dict(base_ckpt['state_dict'])
else:
    base_model.load_state_dict(base_ckpt)
base_model = base_model.to(device)
base_model.eval()

# Baseline on Frozen Test Set
base_test_loss, base_test_acc, base_test_f1, base_test_labels, base_test_preds = evaluate_model(base_model, test_loader)
print(f"\nBaseline Original Model on Frozen Test Split:")
print(f"  Accuracy: {base_test_acc*100:.2f}% | Macro F1: {base_test_f1*100:.2f}% | Loss: {base_test_loss:.4f}")
base_test_report = classification_report(base_test_labels, base_test_preds, target_names=CLASS_NAMES, digits=4, output_dict=True)
cm_base_test = confusion_matrix(base_test_labels, base_test_preds)

# Baseline on External Field Set
base_ext_loss, base_ext_acc, base_ext_f1, base_ext_labels, base_ext_preds = evaluate_model(base_model, ext_eval_loader)
base_ext_preds_arr = np.array(base_ext_preds)

base_hl_correct = int(np.sum(base_ext_preds_arr[hl_indices] == 3))
base_hl_recall = base_hl_correct / len(hl_indices)
base_hl_false_disease = int(np.sum(base_ext_preds_arr[hl_indices] != 3))
base_hl_fpr = base_hl_false_disease / len(hl_indices)

base_bb_correct = int(np.sum(base_ext_preds_arr[bb_indices] == 1))
base_bb_recall = base_bb_correct / len(bb_indices)

print(f"\nBaseline Original Model on External Field Set:")
print(f"  Healthy Leaf Recall:        {base_hl_correct}/77 ({base_hl_recall*100:.2f}%)")
print(f"  Healthy-to-Disease FPR:     {base_hl_false_disease}/77 ({base_hl_fpr*100:.2f}%)")
print(f"  Bacterial Blight Recall:    {base_bb_correct}/75 ({base_bb_recall*100:.2f}%)")
print(f"  Distribution of Healthy Leaf predictions:")
for c in range(NUM_CLASSES):
    cnt = int(np.sum(base_ext_preds_arr[hl_indices] == c))
    print(f"    -> Predicted as {CLASS_NAMES[c]}: {cnt}")

cm_base_ext = confusion_matrix(base_ext_labels, base_ext_preds, labels=list(range(NUM_CLASSES)))
print("\nConfusion Matrix (Baseline on External Field Test):")
print(cm_base_ext)

# 8. Comparison Table
print("\n" + "="*70)
print("HEAD-TO-HEAD COMPARISON: ORIGINAL FP32 vs TASK 98 FINE-TUNED FP32")
print("="*70)
print(f"{'Metric':<38} | {'Original FP32':<13} | {'Task 98 FP32':<13} | {'Delta':<8}")
print("-" * 75)
print(f"{'Frozen Test Accuracy (207 images)':<38} | {base_test_acc*100:12.2f}% | {test_acc*100:12.2f}% | {(test_acc - base_test_acc)*100:+7.2f}%")
print(f"{'Frozen Test Macro F1 (207 images)':<38} | {base_test_f1*100:12.2f}% | {test_f1*100:12.2f}% | {(test_f1 - base_test_f1)*100:+7.2f}%")
print(f"{'External Healthy Recall (77 images)':<38} | {base_hl_recall*100:12.2f}% | {hl_recall*100:12.2f}% | {(hl_recall - base_hl_recall)*100:+7.2f}%")
print(f"{'External Healthy FPR (H -> Disease)':<38} | {base_hl_fpr*100:12.2f}% | {hl_fpr*100:12.2f}% | {(hl_fpr - base_hl_fpr)*100:+7.2f}%")
print(f"{'External Bacterial Recall (75 img)':<38} | {base_bb_recall*100:12.2f}% | {bb_recall*100:12.2f}% | {(bb_recall - base_bb_recall)*100:+7.2f}%")
print("="*70)

# 9. Save Summary JSON
eval_summary = {
    'best_checkpoint_sha256': best_sha256,
    'best_epoch': int(best_ckpt['epoch']),
    'frozen_val': {
        'loss': float(best_ckpt['val_loss']),
        'accuracy': float(best_ckpt['val_acc']),
        'macro_f1': float(best_ckpt['val_macro_f1'])
    },
    'frozen_test_task98': {
        'loss': float(test_loss),
        'accuracy': float(test_acc),
        'macro_f1': float(test_f1),
        'classification_report': test_report,
        'confusion_matrix': cm_test.tolist()
    },
    'frozen_test_baseline': {
        'loss': float(base_test_loss),
        'accuracy': float(base_test_acc),
        'macro_f1': float(base_test_f1),
        'classification_report': base_test_report,
        'confusion_matrix': cm_base_test.tolist()
    },
    'external_field_task98': {
        'loss': float(ext_loss),
        'accuracy': float(ext_acc),
        'macro_f1': float(ext_f1),
        'healthy_recall': float(hl_recall),
        'healthy_fpr': float(hl_fpr),
        'healthy_correct': hl_correct,
        'healthy_total': len(hl_indices),
        'bacterial_recall': float(bb_recall),
        'bacterial_correct': bb_correct,
        'bacterial_total': len(bb_indices),
        'confusion_matrix': cm_ext.tolist()
    },
    'external_field_baseline': {
        'loss': float(base_ext_loss),
        'accuracy': float(base_ext_acc),
        'macro_f1': float(base_ext_f1),
        'healthy_recall': float(base_hl_recall),
        'healthy_fpr': float(base_hl_fpr),
        'healthy_correct': base_hl_correct,
        'healthy_total': len(hl_indices),
        'bacterial_recall': float(base_bb_recall),
        'bacterial_correct': base_bb_correct,
        'bacterial_total': len(bb_indices),
        'confusion_matrix': cm_base_ext.tolist()
    }
}

with open(os.path.join(output_dir, "eval_summary.json"), 'w') as f:
    json.dump(eval_summary, f, indent=2)

print(f"\nComplete evaluation summary successfully saved to: {os.path.join(output_dir, 'eval_summary.json')}")
