# Model Training

This directory contains the training pipeline for the MobileNetV3-Small cotton leaf disease classification model.

## Dataset

**Source:** Project-AgML Cotton Leaf Disease Classification (CC-BY-NC-4.0)

**Classes (5 total):**
1. Alternaria_Leaf
2. Bacterial_Blight
3. Fusarium_Wilt
4. Healthy_Leaf
5. Verticillium_Wilt

**Splits:**
- Train: 959 images (70%)
- Validation: 207 images (15%)
- Test: 207 images (15%)
- Total: 1,373 images

## Prerequisites

Install Python dependencies:

```bash
pip install -r requirements.txt
```

## Training Pipeline

### 1. Download Dataset (if not already downloaded)

```bash
python scripts/download_cotton.py
```

### 2. Process Dataset (if not already processed)

```bash
python scripts/process_cotton_v2.py
```

This converts parquet files to JPEG images and organizes into train/val/test splits.

### 3. Verify Dataset

```bash
python scripts/verify_dataset.py
```

This checks:
- File counts match metadata
- Class distribution is correct
- No corrupted images

### 4. Train Model

```bash
python scripts/train_mobilenet.py
```

**Training Configuration:**
- Model: MobileNetV3-Small (pretrained on ImageNet)
- Epochs: 50 (with early stopping, patience=10)
- Batch Size: 32
- Learning Rate: 0.001 (Adam)
- LR Scheduler: ReduceLROnPlateau (factor=0.5, patience=5)
- Loss: CrossEntropyLoss with class weighting
- Augmentation: Random horizontal flip, rotation (15°), color jitter
- Input: 224x224 RGB, ImageNet normalization

**Outputs:**
- `models/training/mobilenet_v3_small_best.pt` - Best validation checkpoint
- `models/training/training_history.json` - Training metrics
- `models/training/class_mapping.json` - Class index mapping
- `models/training/results/` - Evaluation plots

### 5. Evaluate on Test Set

```bash
python scripts/evaluate_model.py
```

This evaluates the best validation checkpoint on the untouched test set and generates:
- Test accuracy
- Per-class precision, recall, F1-score
- Confusion matrix
- Classification report

### 6. Export Model

```bash
python scripts/export_model.py
```

This exports the model to:
- ONNX format (for general deployment)
- TFLite format (if TensorFlow dependencies are installed)
- Model metadata (input dimensions, normalization, class mapping)

**Note:** TFLite export requires TensorFlow and onnx-tf. Install with:
```bash
pip install tensorflow onnx-tf
```

## Model Architecture

**Base:** MobileNetV3-Small (pretrained on ImageNet)
**Classifier Head:**
- Linear (input_features → 1024)
- Hardswish activation
- Dropout (0.2)
- Linear (1024 → 5 classes)

## Expected Performance

Target accuracy: >75% on test set

## Deployment

After training and export, the model files will be prepared for ESP32-S3 deployment in the `model_deployment/` directory.

See `model_deployment/README.md` for deployment instructions.
