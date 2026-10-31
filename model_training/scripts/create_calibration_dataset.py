"""
Create Representative Calibration Dataset for INT8 Quantization
===============================================================

This script creates a small representative dataset from the training set
for INT8 post-training quantization in Google Colab.

Usage (run on Windows before Colab):
    python create_calibration_dataset.py

This will create a zip file with representative images from all classes.
"""

import os
import shutil
import random
from pathlib import Path
from collections import defaultdict

# Configuration
TRAIN_DATA_PATH = Path("datasets/processed/train")
CALIB_DIR = Path("model_training/outputs/colab_prep/calibration_data")
IMAGES_PER_CLASS = 20  # 20 images per class = 100 total (sufficient for calibration)
RANDOM_SEED = 42

def create_calibration_dataset():
    """Create representative calibration dataset"""
    print("=" * 60)
    print("Creating Representative Calibration Dataset")
    print("=" * 60)

    # Clean existing calibration directory
    if CALIB_DIR.exists():
        shutil.rmtree(CALIB_DIR)
    CALIB_DIR.mkdir(parents=True, exist_ok=True)

    # Get class folders
    class_folders = sorted([f for f in TRAIN_DATA_PATH.iterdir() if f.is_dir()])
    print(f"\nFound {len(class_folders)} classes:")
    for folder in class_folders:
        print(f"  - {folder.name}")

    # Random seed for reproducibility
    random.seed(RANDOM_SEED)

    # Copy representative images from each class
    total_copied = 0
    for class_folder in class_folders:
        class_name = class_folder.name
        class_output_dir = CALIB_DIR / class_name
        class_output_dir.mkdir(exist_ok=True)

        # Get all images in class
        images = list(class_folder.glob("*.jpg")) + list(class_folder.glob("*.jpeg")) + list(class_folder.glob("*.png"))

        if len(images) == 0:
            print(f"  WARNING: No images found in {class_name}")
            continue

        # Randomly select images
        selected = random.sample(images, min(IMAGES_PER_CLASS, len(images)))

        # Copy images
        for img_path in selected:
            shutil.copy2(img_path, class_output_dir / img_path.name)
            total_copied += 1

        print(f"  {class_name}: {len(selected)} images")

    print(f"\nTotal images copied: {total_copied}")

    # Create zip file
    zip_path = CALIB_DIR.parent / "calibration_data.zip"
    print(f"\nCreating zip file: {zip_path}")
    shutil.make_archive(str(zip_path.with_suffix('')), 'zip', CALIB_DIR)

    print(f"Zip file created: {zip_path}")
    print(f"Size: {zip_path.stat().st_size / 1024 / 1024:.2f} MB")

    # Create metadata
    metadata = {
        "images_per_class": IMAGES_PER_CLASS,
        "total_images": total_copied,
        "random_seed": RANDOM_SEED,
        "classes": sorted([f.name for f in class_folders]),
        "purpose": "INT8 quantization calibration for TFLite conversion"
    }

    metadata_path = CALIB_DIR.parent / "calibration_metadata.json"
    import json
    with open(metadata_path, 'w') as f:
        json.dump(metadata, f, indent=2)
    print(f"Metadata saved: {metadata_path}")

    print("\n" + "=" * 60)
    print("Calibration Dataset Ready")
    print("=" * 60)
    print(f"\nUpload to Colab: {zip_path.name}")
    print(f"Extract to: calibration_data/")

if __name__ == "__main__":
    create_calibration_dataset()
