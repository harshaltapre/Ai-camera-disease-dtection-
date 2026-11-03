"""
Phase 7B Task 3: Evaluate Existing Baseline Model on Validation Set
====================================================================

Evaluate the existing baseline_w8a8_optimized model on the validation set
to verify if it actually achieves 91.30% with proper dataset alignment.

This uses the corrected dataset loader from Task 2A to ensure no
data leakage or alphabetical ordering issues.
"""

import sys
import os
import csv
import json
import numpy as np
import torch
from pathlib import Path
from PIL import Image
from torch.utils.data import Dataset, DataLoader
from torchvision import transforms

# Set UTF-8 encoding for Windows console
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

print("=" * 70)
print("PHASE 7B TASK 3: EVALUATE BASELINE ON VALIDATION SET")
print("=" * 70)

# =============================================================================
# CONFIGURATION
# =============================================================================
PROJECT_ROOT = Path("D:/Student Projects/Plant_Disease_Identifier -loacal")
ONNX_PATH = PROJECT_ROOT / "mobilenet_v3_small.onnx"
SPLIT_MANIFEST = PROJECT_ROOT / "datasets/metadata/split_manifest.csv"
CLASS_MAPPING_FILE = PROJECT_ROOT / "class_mapping.json"
DATASET_ROOT = PROJECT_ROOT / "datasets/processed"
ESPDL_MODEL = PROJECT_ROOT / "model_deployment/baseline_w8a8_optimized/cotton_disease_espdl_w8a8_optimized.espdl"
OUTPUT_REPORT = PROJECT_ROOT / "model_deployment/phase7b_task3/baseline_validation_evaluation.json"

INPUT_SIZE = 224
MEAN = [0.485, 0.456, 0.406]
STD = [0.229, 0.224, 0.225]
NUM_CLASSES = 5

# =============================================================================
# STEP 1: Load Class Mapping
# =============================================================================
print("\n[1] Loading class mapping...")

with open(CLASS_MAPPING_FILE, 'r') as f:
    class_mapping = json.load(f)

class_names = [class_mapping[str(i)] for i in range(NUM_CLASSES)]
print(f"  Classes: {class_names}")
print(f"  Mapping: {class_mapping}")

# =============================================================================
# STEP 2: Load PyTorch Model
# =============================================================================
print("\n[2] Loading PyTorch model...")

import torchvision.models as models
model = models.mobilenet_v3_small(num_classes=NUM_CLASSES)

checkpoint_path = PROJECT_ROOT / "model_training/outputs/mobilenet_v3_small_best.pt"
checkpoint = torch.load(checkpoint_path, map_location='cpu')
model.load_state_dict(checkpoint['model_state_dict'], strict=True)
model.eval()

print(f"  [OK] PyTorch model loaded (epoch {checkpoint['epoch']}, val_acc {checkpoint['val_acc']:.4f})")

# =============================================================================
# STEP 3: Create Dataset Class (EXACT COPY FROM TASK 2A)
# =============================================================================
print("\n[3] Creating dataset class...")

# Read CSV manually
split_data = []
with open(SPLIT_MANIFEST, 'r') as f:
    reader = csv.DictReader(f)
    for row in reader:
        split_data.append(row)
print(f"  Loaded split manifest: {len(split_data)} entries")

class SplitDataset(Dataset):
    """EXACT COPY from Task 2A to ensure identical behavior"""
    def __init__(self, split_name, data_root, transform=None):
        self.data_root = Path(data_root)
        self.transform = transform
        self.samples = []

        # Filter manifest by split
        filtered_data = [row for row in split_data if row['split'] == split_name]
        print(f"  Loading {split_name} split: {len(filtered_data)} images")

        for row in filtered_data:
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

# PyTorch preprocessing
transform = transforms.Compose([
    transforms.Resize((INPUT_SIZE, INPUT_SIZE)),
    transforms.ToTensor(),
    transforms.Normalize(mean=MEAN, std=STD)
])

# =============================================================================
# STEP 4: Load Validation Dataset
# =============================================================================
print("\n[4] Loading validation dataset...")

val_dataset = SplitDataset('val', DATASET_ROOT, transform=transform)
val_loader = DataLoader(val_dataset, batch_size=1, shuffle=False)

print(f"  [OK] Loaded {len(val_dataset)} validation images")

# =============================================================================
# STEP 5: Evaluate PyTorch on Validation
# =============================================================================
print("\n[5] Evaluating PyTorch on validation set...")

all_predictions = []
all_labels = []

with torch.no_grad():
    for data, label in val_loader:
        output = model(data)
        pred = torch.argmax(output, dim=1).item()
        all_predictions.append(pred)
        all_labels.append(label.item())

all_predictions = np.array(all_predictions)
all_labels = np.array(all_labels)

# Calculate metrics
def calculate_metrics(labels, preds, num_classes):
    accuracy = np.mean(labels == preds)
    
    confusion = np.zeros((num_classes, num_classes), dtype=int)
    for t, p in zip(labels, preds):
        confusion[t, p] += 1
    
    precision = []
    recall = []
    f1 = []
    for i in range(num_classes):
        tp = confusion[i, i]
        fp = confusion[:, i].sum() - tp
        fn = confusion[i, :].sum() - tp
        
        prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        rec = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1_score = 2 * prec * rec / (prec + rec) if (prec + rec) > 0 else 0.0
        
        precision.append(prec)
        recall.append(rec)
        f1.append(f1_score)
    
    macro_precision = np.mean(precision)
    macro_recall = np.mean(recall)
    macro_f1 = np.mean(f1)
    
    return accuracy, macro_precision, macro_recall, macro_f1, confusion

pytorch_accuracy, pytorch_precision, pytorch_recall, pytorch_f1, pytorch_conf_matrix = \
    calculate_metrics(all_labels, all_predictions, NUM_CLASSES)

print(f"  PyTorch Accuracy: {pytorch_accuracy:.4f} ({pytorch_accuracy*100:.2f}%)")
print(f"  PyTorch Macro F1: {pytorch_f1:.4f}")
print(f"  PyTorch Confusion Matrix:")
for row in pytorch_conf_matrix:
    print(f"    {row}")

# =============================================================================
# STEP 6: Load ESP-DL Model for Evaluation
# =============================================================================
print("\n[6] Loading ESP-DL model for evaluation...")

espdl_available = False
try:
    from esp_ppq.api import espdl_quantize_onnx
    from esp_ppq.executor import TorchExecutor
    from esp_ppq import QuantizationSettingFactory
    espdl_available = True
    print("  ESP-PPQ available - will use quantization evaluation")
except ImportError as e:
    print(f"  ESP-PPQ not available ({e}) - skipping ESP-DL evaluation")

if espdl_available:
    # Note: We cannot directly load the .espdl file with PPQ.
    # We need to re-quantize the ONNX model with the same settings
    # that produced the baseline_w8a8_optimized model.
    
    print("  Re-quantizing ONNX with baseline settings...")
    
    # Load calibration dataset (use TRAIN split, NOT validation)
    class CalibDataset(Dataset):
        def __init__(self, split_name, data_root, transform=None):
            self.data_root = Path(data_root)
            self.transform = transform
            self.samples = []
            
            filtered_data = [row for row in split_data if row['split'] == split_name]
            for row in filtered_data:
                class_name = row['class_name']
                filename = row['filename']
                img_path = self.data_root / split_name / class_name / filename
                if img_path.exists():
                    self.samples.append(img_path)
        
        def __len__(self):
            return len(self.samples)
        
        def __getitem__(self, idx):
            img = Image.open(self.samples[idx]).convert('RGB')
            if self.transform:
                img = self.transform(img)
            return img
    
    # Use 100 calibration samples (same as original baseline)
    calib_dataset = CalibDataset('train', DATASET_ROOT, transform=transform)
    calib_dataset = torch.utils.data.Subset(calib_dataset, list(range(min(100, len(calib_dataset)))))
    calib_loader = DataLoader(calib_dataset, batch_size=1, shuffle=False)
    
    print(f"  Calibration samples: {len(calib_dataset)}")
    
    # Configure quantization settings (baseline: KL + weight equalization + TQT)
    quant_setting = QuantizationSettingFactory.espdl_setting()
    quant_setting.quantize_activation_setting.calib_algorithm = 'kl'
    quant_setting.equalization = True
    quant_setting.equalization_setting.iterations = 4
    quant_setting.equalization_setting.value_threshold = 0.1
    quant_setting.equalization_setting.opt_level = 2
    quant_setting.tqt_optimization = True
    tqt_setting = quant_setting.tqt_optimization_setting
    tqt_setting.lr = 5e-5
    tqt_setting.steps = 800
    tqt_setting.block_size = 4
    tqt_setting.is_scale_trainable = True
    tqt_setting.gamma = 0.0
    tqt_setting.int_lambda = 0.0
    tqt_setting.collecting_device = 'cpu'
    
    print("  Quantizing...")
    
    temp_espdl = OUTPUT_REPORT.parent / "temp_baseline.espdl"
    ppq_graph = espdl_quantize_onnx(
        onnx_import_file=str(ONNX_PATH),
        espdl_export_file=str(temp_espdl),
        calib_dataloader=calib_loader,
        calib_steps=100,
        input_shape=[1, 3, 224, 224],
        target="esp32s3",
        quant_type="w8a8",
        setting=quant_setting,
        device='cpu',
        error_report=False,
        export_test_values=False,
        verbose=0,
    )
    
    print("  [OK] Quantization completed")
    
    # =============================================================================
    # STEP 7: Evaluate ESP-DL on Validation
    # =============================================================================
    print("\n[7] Evaluating ESP-DL on validation set...")
    
    executor = TorchExecutor(graph=ppq_graph, device='cpu')
    
    espdl_preds = []
    
    def softmax(x):
        exp_x = np.exp(x - np.max(x))
        return exp_x / exp_x.sum()
    
    for data, label in val_loader:
        with torch.no_grad():
            output = executor.forward(data, output_names=['output'])
            probs = softmax(output[0].numpy())
            pred = np.argmax(probs)
        espdl_preds.append(pred)
        
        if len(espdl_preds) % 50 == 0:
            print(f"  Processed {len(espdl_preds)}/{len(val_dataset)}")
    
    espdl_preds = np.array(espdl_preds)
    
    espdl_accuracy, espdl_precision, espdl_recall, espdl_f1, espdl_conf_matrix = \
        calculate_metrics(all_labels, espdl_preds, NUM_CLASSES)
    
    print(f"  ESP-DL Accuracy: {espdl_accuracy:.4f} ({espdl_accuracy*100:.2f}%)")
    print(f"  ESP-DL Macro F1: {espdl_f1:.4f}")
    print(f"  ESP-DL Confusion Matrix:")
    for row in espdl_conf_matrix:
        print(f"    {row}")
    
    # Prediction agreement
    agreement = np.mean(all_predictions == espdl_preds)
    print(f"  Prediction agreement: {agreement:.4f} ({agreement*100:.2f}%)")
    
    # =============================================================================
    # STEP 8: Generate Report
    # =============================================================================
    print("\n[8] Generating report...")
    
    report = {
        'evaluation_type': 'baseline_validation',
        'dataset': 'validation (207 images)',
        'quantization_config': {
            'calibration_algorithm': 'kl',
            'weight_equalization': True,
            'weight_equalization_iterations': 4,
            'weight_equalization_threshold': 0.1,
            'weight_equalization_opt_level': 2,
            'tqt_optimization': True,
            'tqt_lr': 5e-5,
            'tqt_steps': 800,
            'tqt_block_size': 4,
            'calibration_samples': len(calib_dataset)
        },
        'pytorch_metrics': {
            'accuracy': float(pytorch_accuracy),
            'macro_precision': float(pytorch_precision),
            'macro_recall': float(pytorch_recall),
            'macro_f1': float(pytorch_f1),
            'confusion_matrix': pytorch_conf_matrix.tolist()
        },
        'espdl_metrics': {
            'accuracy': float(espdl_accuracy),
            'macro_precision': float(espdl_precision),
            'macro_recall': float(espdl_recall),
            'macro_f1': float(espdl_f1),
            'confusion_matrix': espdl_conf_matrix.tolist()
        },
        'comparison': {
            'accuracy_difference': float(pytorch_accuracy - espdl_accuracy),
            'prediction_agreement': float(agreement)
        },
        'status': 'SUCCESS' if espdl_accuracy >= 0.90 else 'FAILURE'
    }
    
else:
    # ESP-PPQ not available
    report = {
        'evaluation_type': 'baseline_validation',
        'dataset': 'validation (207 images)',
        'pytorch_metrics': {
            'accuracy': float(pytorch_accuracy),
            'macro_precision': float(pytorch_precision),
            'macro_recall': float(pytorch_recall),
            'macro_f1': float(pytorch_f1),
            'confusion_matrix': pytorch_conf_matrix.tolist()
        },
        'espdl_metrics': None,
        'status': 'PARTIAL - ESP-PPQ not available'
    }

os.makedirs(OUTPUT_REPORT.parent, exist_ok=True)
with open(OUTPUT_REPORT, 'w') as f:
    json.dump(report, f, indent=2)

print(f"  [OK] Report saved: {OUTPUT_REPORT}")

# =============================================================================
# SUMMARY
# =============================================================================
print("\n" + "=" * 70)
print("EVALUATION COMPLETE")
print("=" * 70)

print(f"\nPyTorch Validation Accuracy: {pytorch_accuracy:.4f} ({pytorch_accuracy*100:.2f}%)")

if espdl_available:
    print(f"ESP-DL Validation Accuracy: {espdl_accuracy:.4f} ({espdl_accuracy*100:.2f}%)")
    print(f"Prediction Agreement: {agreement:.4f} ({agreement*100:.2f}%)")
    
    if espdl_accuracy >= 0.90:
        print("\n[OK] ESP-DL baseline achieves >= 90% on validation set")
    else:
        print(f"\n[WARNING] ESP-DL baseline ({espdl_accuracy*100:.2f}%) below 90% target")
        print("  The reported 91.30% may have been due to data leakage (test set used)")
else:
    print("\nESP-DL evaluation skipped (ESP-PPQ not available)")
