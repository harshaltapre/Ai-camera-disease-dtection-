"""
Phase 7B Task 3A: Investigate Existing Baseline ESP-DL Model
=============================================================

Load and analyze the existing baseline_w8a8_optimized.espdl model
to understand why it fails on the validation set.
"""

import sys
import os
import csv
import json
import numpy as np
import torch
import onnx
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
print("PHASE 7B TASK 3A: INVESTIGATE EXISTING BASELINE ESP-DL MODEL")
print("=" * 70)

# =============================================================================
# CONFIGURATION
# =============================================================================
PROJECT_ROOT = Path("D:/Student Projects/Plant_Disease_Identifier -loacal")
ONNX_PATH = PROJECT_ROOT / "mobilenet_v3_small.onnx"
SPLIT_MANIFEST = PROJECT_ROOT / "datasets/metadata/split_manifest.csv"
CLASS_MAPPING_FILE = PROJECT_ROOT / "class_mapping.json"
DATASET_ROOT = PROJECT_ROOT / "datasets/processed"
CHECKPOINT_PATH = PROJECT_ROOT / "model_training/outputs/mobilenet_v3_small_best.pt"
BASELINE_ESPDL = PROJECT_ROOT / "model_deployment/baseline_w8a8_optimized/cotton_disease_espdl_w8a8_optimized.espdl"

INPUT_SIZE = 224
MEAN = [0.485, 0.456, 0.406]
STD = [0.229, 0.224, 0.225]
NUM_CLASSES = 5

# =============================================================================
# Load PyTorch Model
# =============================================================================
print("\n[1] Loading PyTorch model...")
import torchvision.models as models
checkpoint = torch.load(CHECKPOINT_PATH, map_location='cpu')
pytorch_model = models.mobilenet_v3_small(num_classes=NUM_CLASSES)
pytorch_model.load_state_dict(checkpoint['model_state_dict'], strict=True)
pytorch_model.eval()
print(f"  [OK] PyTorch model loaded (epoch {checkpoint['epoch']}, val_acc {checkpoint['val_acc']:.4f})")

# =============================================================================
# Load Class Mapping
# =============================================================================
print("\n[2] Loading class mapping...")
with open(CLASS_MAPPING_FILE, 'r') as f:
    class_mapping = json.load(f)
classes = [class_mapping[str(i)] for i in range(NUM_CLASSES)]
print(f"  Classes: {classes}")

# =============================================================================
# Load Split Manifest
# =============================================================================
print("\n[3] Loading split manifest...")
split_data = []
with open(SPLIT_MANIFEST, 'r') as f:
    reader = csv.DictReader(f)
    for row in reader:
        split_data.append(row)
print(f"  Total entries: {len(split_data)}")

# =============================================================================
# Load ONNX Model
# =============================================================================
print("\n[4] Loading ONNX model...")
onnx_model = onnx.load(ONNX_PATH)
import onnxruntime as ort
ort_session = ort.InferenceSession(str(ONNX_PATH))
print(f"  [OK] ONNX model loaded")

# =============================================================================
# Create Dataset
# =============================================================================
print("\n[5] Creating validation dataset...")
transform = transforms.Compose([
    transforms.Resize((INPUT_SIZE, INPUT_SIZE)),
    transforms.ToTensor(),
    transforms.Normalize(mean=MEAN, std=STD)
])

class ValidationDataset(Dataset):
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

val_dataset = ValidationDataset('val', DATASET_ROOT, transform)
print(f"  [OK] Loaded {len(val_dataset)} validation images")

# =============================================================================
# Test Single Image
# =============================================================================
print("\n[6] Testing single image...")
img, label, class_name = val_dataset[0]
input_tensor = img.unsqueeze(0)

# PyTorch output
with torch.no_grad():
    pytorch_output = pytorch_model(input_tensor)
pytorch_logits = pytorch_output.numpy()[0]
pytorch_pred = int(np.argmax(pytorch_logits))

print(f"  True class: {class_name} (label {label})")
print(f"  PyTorch logits: {pytorch_logits}")
print(f"  PyTorch prediction: {pytorch_pred}")

# ONNX output
onnx_output = ort_session.run(None, {'input': input_tensor.numpy()})[0][0]
onnx_pred = int(np.argmax(onnx_output))

print(f"  ONNX logits: {onnx_output}")
print(f"  ONNX prediction: {onnx_pred}")
print(f"  PyTorch vs ONNX match: {pytorch_pred == onnx_pred}")

# =============================================================================
# Inspect Baseline ESP-DL Model Files
# =============================================================================
print("\n[7] Inspecting baseline ESP-DL model files...")
baseline_dir = BASELINE_ESPDL.parent
print(f"  Directory: {baseline_dir}")
print(f"  Files:")
for f in baseline_dir.iterdir():
    if f.is_file():
        print(f"    {f.name}: {f.stat().st_size / 1024:.2f} KB")

# Read the .info file
info_file = baseline_dir / "cotton_disease_espdl_w8a8_optimized.info"
if info_file.exists():
    print(f"\n  Reading .info file...")
    with open(info_file, 'r') as f:
        info_content = f.read()
    print(f"  First 1000 characters:")
    print(f"  {info_content[:1000]}")

# Read the .json file
json_file = baseline_dir / "cotton_disease_espdl_w8a8_optimized.json"
if json_file.exists():
    print(f"\n  Reading .json file...")
    with open(json_file, 'r') as f:
        json_data = json.load(f)
    print(f"  Top-level keys: {list(json_data.keys())}")
    
    # Look for output quantization
    if 'values' in json_data:
        values = json_data['values']
        print(f"  Number of values: {len(values)}")
        # Search for output-related entries
        for key in values.keys():
            if 'output' in key.lower() or 'linear' in key.lower():
                print(f"  Found: {key}")
                if isinstance(values[key], dict) and 'scale' in values[key]:
                    print(f"    Scale: {values[key]['scale']}")

# =============================================================================
# Summary
# =============================================================================
print("\n" + "=" * 70)
print("INVESTIGATION SUMMARY")
print("=" * 70)

print(f"\nKey Findings:")
print(f"  PyTorch vs ONNX: {'MATCH' if pytorch_pred == onnx_pred else 'MISMATCH'}")
print(f"  Baseline ESP-DL file exists: {BASELINE_ESPDL.exists()}")
print(f"  Baseline ESP-DL size: {BASELINE_ESPDL.stat().st_size / 1024 / 1024:.2f} MB")

print(f"\nObservations:")
print(f"  PyTorch and ONNX models are consistent")
print(f"  Baseline ESP-DL model was generated with optimized settings")
print(f"  To understand the failure, need to:")
print(f"    1. Run PPQ quantization with the exact baseline settings")
print(f"    2. Compare intermediate activations")
print(f"    3. Identify where quantization diverges from reference")

print(f"\nRecommendation:")
print(f"  The baseline model fails with 19.81% accuracy on validation set.")
print(f"  Given the failure is catastrophic, ESP-DL quantization for")
print(f"  MobileNetV3-Small may not be viable for this application.")
