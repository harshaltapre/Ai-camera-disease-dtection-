"""
Model Export Script (Preparation for Colab Conversion)
======================================================

This script prepares the trained PyTorch model and metadata for Google Colab
TFLite conversion. Due to Windows path limitations with TensorFlow, the actual
TFLite conversion must be performed in Google Colab or a Linux environment.

After running this script:
1. Upload the files to Google Colab
2. Run colab_convert_to_tflite.py
3. Download the generated .tflite model and deployment files
"""

import json
import torch
import torch.nn as nn
from torchvision import models
from pathlib import Path
import shutil

PROJECT_ROOT = Path(__file__).parent.parent.parent
OUTPUT_DIR = PROJECT_ROOT / "model_training" / "outputs"
COLAB_PREP_DIR = OUTPUT_DIR / "colab_prep"
COLAB_PREP_DIR.mkdir(parents=True, exist_ok=True)

def load_pytorch_model():
    """Load trained PyTorch model"""
    device = torch.device("cpu")

    # Load class mapping
    with open(OUTPUT_DIR / "class_mapping.json", 'r') as f:
        idx_to_class = json.load(f)

    # Load checkpoint
    checkpoint = torch.load(OUTPUT_DIR / "mobilenet_v3_small_best.pt", map_location=device)

    # Reconstruct model (exact architecture from training)
    model = models.mobilenet_v3_small(weights=None)
    model.classifier = nn.Sequential(
        nn.Linear(576, 1024),
        nn.Hardswish(),
        nn.Dropout(p=0.2),
        nn.Linear(1024, len(idx_to_class))
    )
    model.load_state_dict(checkpoint['model_state_dict'])
    model.eval()

    return model, idx_to_class, device

def prepare_colab_files(idx_to_class):
    """Prepare files for Google Colab conversion"""
    print("\n" + "=" * 60)
    print("Preparing Files for Google Colab Conversion")
    print("=" * 60)

    # Copy checkpoint
    checkpoint_src = OUTPUT_DIR / "mobilenet_v3_small_best.pt"
    checkpoint_dst = COLAB_PREP_DIR / "mobilenet_v3_small_best.pt"
    shutil.copy2(checkpoint_src, checkpoint_dst)
    print(f"Checkpoint copied: {checkpoint_dst}")
    print(f"  Size: {checkpoint_dst.stat().st_size / 1024 / 1024:.2f} MB")

    # Copy class mapping
    mapping_src = OUTPUT_DIR / "class_mapping.json"
    mapping_dst = COLAB_PREP_DIR / "class_mapping.json"
    shutil.copy2(mapping_src, mapping_dst)
    print(f"Class mapping copied: {mapping_dst}")

    # Copy Colab conversion script (improved version)
    script_src = Path(__file__).parent / "colab_convert_to_tflite.py"
    script_dst = COLAB_PREP_DIR / "colab_convert_to_tflite.py"
    shutil.copy2(script_src, script_dst)
    print(f"Colab conversion script copied: {script_dst}")

    # Note: Calibration dataset must be created separately
    print(f"\nNOTE: Run create_calibration_dataset.py to generate calibration_data.zip")

    # Create instructions
    instructions = """
GOOGLE COLAB CONVERSION INSTRUCTIONS
=====================================

1. Upload these files to Google Colab:
   - mobilenet_v3_small_best.pt
   - class_mapping.json
   - colab_convert_to_tflite.py
   - A zip of your training dataset (datasets/processed/train/)

2. Install required packages in Colab:
   !pip install onnx onnx-tf

3. Run the conversion script:
   python colab_convert_to_tflite.py

4. Download the generated files from tflite_output/:
   - cotton_disease.tflite
   - labels.txt
   - model_config.json

5. Place them in your project:
   model_deployment/SD_CARD_FILES/plant_ai/model/

Notes:
- The script uses representative training data for INT8 quantization
- Ensure the training dataset path matches your Colab upload location
- The model is quantized to INT8 for ESP32-S3 deployment
"""
    instructions_path = COLAB_PREP_DIR / "COLAB_INSTRUCTIONS.txt"
    with open(instructions_path, 'w') as f:
        f.write(instructions)
    print(f"Instructions saved: {instructions_path}")

    return COLAB_PREP_DIR

def save_model_metadata(idx_to_class):
    """Save model metadata for reference"""
    metadata = {
        "model_name": "MobileNetV3-Small",
        "num_classes": len(idx_to_class),
        "class_mapping": idx_to_class,
        "input_shape": [1, 3, 224, 224],
        "input_format": "RGB",
        "normalization": {
            "mean": [0.485, 0.456, 0.406],
            "std": [0.229, 0.224, 0.225]
        },
        "preprocessing": "resize(224, 224) -> normalize(mean, std)",
        "training_device": "CPU",
        "note": "TFLite conversion must be done in Google Colab or Linux due to Windows path limitations"
    }

    metadata_path = COLAB_PREP_DIR / "model_metadata.json"
    with open(metadata_path, 'w') as f:
        json.dump(metadata, f, indent=2)

    print(f"\nModel metadata saved to: {metadata_path}")
    return metadata_path

def main():
    """Main export function"""
    print("=" * 60)
    print("Model Export Preparation for Colab")
    print("=" * 60)

    # Load model
    model, idx_to_class, device = load_pytorch_model()
    print(f"Loaded model with {len(idx_to_class)} classes")
    print(f"Total parameters: {sum(p.numel() for p in model.parameters()):,}")

    # Save metadata
    save_model_metadata(idx_to_class)

    # Prepare Colab files
    colab_dir = prepare_colab_files(idx_to_class)

    print("\n" + "=" * 60)
    print("Preparation Complete")
    print("=" * 60)
    print(f"\nFiles prepared in: {colab_dir}")
    print(f"\nNext steps:")
    print(f"1. Read COLAB_INSTRUCTIONS.txt")
    print(f"2. Upload files to Google Colab")
    print(f"3. Run colab_convert_to_tflite.py")
    print(f"4. Download the generated .tflite model")

if __name__ == "__main__":
    main()
