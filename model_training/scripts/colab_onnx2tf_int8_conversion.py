"""
Calibration Data Preparation for onnx2tf Full INT8 Quantization
================================================================

This script prepares calibration data in the format required by onnx2tf
for full integer quantization.

Requirements:
- calibration_data.zip (100 training images)
- Output: calib_data.npy (NHWC format, normalized 0-1)
"""

import zipfile
import numpy as np
from PIL import Image
from pathlib import Path
import os

# Configuration
CALIB_DATA_ZIP = "calibration_data.zip"
CALIB_DATA_DIR = "calibration_data"
OUTPUT_NPY = "calib_data.npy"
INPUT_SIZE = 224
MEAN = [0.485, 0.456, 0.406]
STD = [0.229, 0.224, 0.225]

print("=" * 70)
print("CALIBRATION DATA PREPARATION FOR ONNX2TF")
print("=" * 70)

# Extract calibration data if needed
if not os.path.exists(CALIB_DATA_DIR):
    print(f"Extracting {CALIB_DATA_ZIP}...")
    with zipfile.ZipFile(CALIB_DATA_ZIP, 'r') as zip_ref:
        zip_ref.extractall(".")
    print(f"Extracted to {CALIB_DATA_DIR}")

# Load all calibration images
calib_path = Path(CALIB_DATA_DIR)
img_datas = []

print(f"\nLoading calibration images...")
for class_dir in sorted(calib_path.iterdir()):
    if class_dir.is_dir():
        print(f"  Processing class: {class_dir.name}")
        for img_file in sorted(class_dir.glob("*.jpg")) + sorted(class_dir.glob("*.png")):
            img = Image.open(img_file).convert('RGB')
            img = img.resize((INPUT_SIZE, INPUT_SIZE))
            img_array = np.array(img, dtype=np.float32)
            img_array = img_array / 255.0  # Normalize to 0-1 range
            img_datas.append(img_array)

# Stack into calibration array
calib_datas = np.stack(img_datas, axis=0)  # [N, H, W, 3]

print(f"\nCalibration data shape: {calib_datas.shape}")
print(f"  Number of images: {calib_datas.shape[0]}")
print(f"  Height: {calib_datas.shape[1]}")
print(f"  Width: {calib_datas.shape[2]}")
print(f"  Channels: {calib_datas.shape[3]}")
print(f"  Data range: [{calib_datas.min():.3f}, {calib_datas.max():.3f}]")

# Save calibration data
np.save(OUTPUT_NPY, calib_datas)
print(f"\nCalibration data saved: {OUTPUT_NPY}")

# Verify saved data
loaded_data = np.load(OUTPUT_NPY)
print(f"Verification - Loaded shape: {loaded_data.shape}")
print(f"Data matches: {np.allclose(calib_datas, loaded_data)}")

print("\n" + "=" * 70)
print("CALIBRATION DATA PREPARATION COMPLETE")
print("=" * 70)
print(f"\nFile: {OUTPUT_NPY}")
print(f"Shape: {calib_datas.shape}")
print(f"Format: NHWC [N, H, W, 3]")
print(f"Normalization: 0-1 range")
print(f"\nThis file is ready for onnx2tf -cind calibration")
