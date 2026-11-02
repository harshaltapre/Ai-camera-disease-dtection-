"""
ESP-PPQ Conversion: ONNX to ESP-DL
===================================

Convert the verified ONNX model to ESP-DL .espdl format using ESP-PPQ.
Target: ESP32-S3
Quantization: W8A8 (initial)
"""

import sys
import os
import torch
import numpy as np
import onnx
from esp_ppq.api import espdl_quantize_onnx
from PIL import Image
import json

# Set UTF-8 encoding for Windows console
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

print("=" * 70)
print("ESP-PPQ CONVERSION: ONNX TO ESP-DL")
print("=" * 70)

# =============================================================================
# CONFIGURATION
# =============================================================================
ONNX_PATH = "mobilenet_v3_small.onnx"
TEST_DATASET_PATH = "datasets/processed/test"
OUTPUT_DIR = "model_deployment/espdl_output"
TARGET_PLATFORM = "esp32s3"
QUANTIZATION_CONFIG = "W8A8"  # Initial quantization

INPUT_SIZE = 224
MEAN = [0.485, 0.456, 0.406]
STD = [0.229, 0.224, 0.225]

CLASS_ORDER = ['Alternaria_Leaf', 'Bacterial_Blight', 'Fusarium_Wilt', 'Healthy_Leaf', 'Verticillium_Wilt']

# =============================================================================
# STEP 1: Verify ONNX Model
# =============================================================================
print("\n[1] Verifying ONNX model...")

if not os.path.exists(ONNX_PATH):
    print(f"  [ERROR] ONNX model not found: {ONNX_PATH}")
    sys.exit(1)

onnx_model = onnx.load(ONNX_PATH)
onnx.checker.check_model(onnx_model)
print("  [OK] ONNX model is valid")

# =============================================================================
# STEP 2: ESP-PPQ Conversion
# =============================================================================
print("\n[2] Converting ONNX to ESP-DL using ESP-PPQ...")
print(f"  Target platform: {TARGET_PLATFORM}")
print(f"  Quantization: {QUANTIZATION_CONFIG}")

OUTPUT_ESPDL = f"{OUTPUT_DIR}/cotton_disease_espdl.espdl"

try:
    # Prepare calibration data using PyTorch DataLoader
    print("  Preparing calibration DataLoader...")
    
    from torch.utils.data import Dataset, DataLoader
    from torchvision import transforms
    
    class CalibrationDataset(Dataset):
        def __init__(self, dataset_path, num_samples=100):
            self.dataset_path = dataset_path
            self.num_samples = num_samples
            self.samples = []
            
            if os.path.exists(dataset_path):
                class_folders = sorted([d for d in os.listdir(dataset_path) if os.path.isdir(os.path.join(dataset_path, d))])
                for class_name in class_folders:
                    class_path = os.path.join(dataset_path, class_name)
                    img_files = [f for f in os.listdir(class_path) if f.lower().endswith(('.jpg', '.jpeg', '.png'))]
                    for img_file in img_files:
                        self.samples.append(os.path.join(class_path, img_file))
                        if len(self.samples) >= num_samples:
                            break
                    if len(self.samples) >= num_samples:
                        break
            
            # If not enough real images, pad with random data
            while len(self.samples) < num_samples:
                self.samples.append('random')
        
        def __len__(self):
            return len(self.samples)
        
        def __getitem__(self, idx):
            if self.samples[idx] == 'random':
                return torch.randn(1, 3, 224, 224)
            
            img_path = self.samples[idx]
            img = Image.open(img_path).convert('RGB')
            img = img.resize((INPUT_SIZE, INPUT_SIZE))
            img_array = np.array(img, dtype=np.float32) / 255.0
            img_array = (img_array - np.array(MEAN, dtype=np.float32)) / np.array(STD, dtype=np.float32)
            # Convert to NCHW with batch dimension
            img_array = img_array.transpose(2, 0, 1)  # HWC to CHW
            img_array = np.expand_dims(img_array, axis=0)  # Add batch dimension
            return torch.from_numpy(img_array)
    
    calib_dataset = CalibrationDataset(TEST_DATASET_PATH, num_samples=100)
    calib_dataloader = DataLoader(calib_dataset, batch_size=None, shuffle=False)
    
    print(f"  Calibration samples: {len(calib_dataset)}")
    
    # Perform conversion with correct API
    print("  Calling espdl_quantize_onnx...")
    espdl_quantize_onnx(
        onnx_import_file=ONNX_PATH,
        espdl_export_file=OUTPUT_ESPDL,
        calib_dataloader=calib_dataloader,
        calib_steps=100,
        input_shape=[1, 3, 224, 224],
        target_platform=TARGET_PLATFORM,
        config=QUANTIZATION_CONFIG
    )
    
    print("  [OK] Conversion completed")
    
except Exception as e:
    print(f"  [ERROR] Conversion failed: {e}")
    print(f"  Error type: {type(e).__name__}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

# =============================================================================
# STEP 3: Verify ESP-DL Model
# =============================================================================
print("\n[3] Verifying ESP-DL model...")

if os.path.exists(OUTPUT_ESPDL):
    file_size = os.path.getsize(OUTPUT_ESPDL)
    print(f"  [OK] ESP-DL model created: {OUTPUT_ESPDL}")
    print(f"  File size: {file_size:,} bytes ({file_size/1024/1024:.2f} MB)")
else:
    print(f"  [ERROR] ESP-DL model not created: {OUTPUT_ESPDL}")
    sys.exit(1)

# =============================================================================
# STEP 4: Generate Conversion Report
# =============================================================================
print("\n[4] Generating conversion report...")

conversion_report = {
    'onnx_source': ONNX_PATH,
    'output_path': OUTPUT_ESPDL,
    'target_platform': TARGET_PLATFORM,
    'quantization_config': QUANTIZATION_CONFIG,
    'file_size_bytes': file_size,
    'file_size_mb': file_size / 1024 / 1024,
    'calibration_samples': len(calib_dataset),
    'status': 'SUCCESS'
}

report_path = f"{OUTPUT_DIR}/conversion_report.json"
with open(report_path, 'w') as f:
    json.dump(conversion_report, f, indent=2)

print(f"  Saved: {report_path}")

# =============================================================================
# SUMMARY
# =============================================================================
print("\n" + "=" * 70)
print("CONVERSION COMPLETE")
print("=" * 70)

print(f"\nOutput:")
print(f"  ESP-DL model: {OUTPUT_ESPDL}")
print(f"  Size: {file_size:,} bytes ({file_size/1024/1024:.2f} MB)")
print(f"  Report: {report_path}")

print(f"\nNext steps:")
print(f"  1. Inspect the .espdl model format")
print(f"  2. Evaluate on 207 test images")
print(f"  3. Compare with ONNX baseline (94.20% accuracy)")
print(f"  4. If accuracy >= 90%, proceed to ESP-IDF hardware test")
