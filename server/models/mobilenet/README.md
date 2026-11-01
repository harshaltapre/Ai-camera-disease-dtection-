# MobileNetV3-Small Classification Module

## Overview

MobileNetV3-Small model for multi-crop plant disease classification.

## Requirements

- Python 3.9+
- PyTorch
- Torchvision
- Pillow
- scikit-learn
- matplotlib
- seaborn
- tqdm

## Dataset Structure

Organize your dataset as follows:

```
datasets/classification/
├── train/
│   ├── tomato_healthy/
│   ├── tomato_early_blight/
│   ├── tomato_late_blight/
│   ├── potato_healthy/
│   ├── potato_early_blight/
│   ├── grape_healthy/
│   └── cotton_healthy/
├── validation/
│   └── (same structure as train)
└── test/
    └── (same structure as train)
```

## Usage

### 1. Verify Dataset

```bash
cd server/models/mobilenet
python -c "from dataset import verify_dataset_structure; verify_dataset_structure('datasets/classification')"
```

### 2. Train Model

```bash
python trainer.py
```

Update `NUM_CLASSES` in `trainer.py` to match your dataset.

### 3. Evaluate Model

```bash
python evaluate.py
```

### 4. Test Inference

```bash
python inference.py
```

## Configuration

Edit `trainer.py` to configure:

- `DATA_ROOT`: Path to dataset
- `NUM_CLASSES`: Number of disease classes
- `BATCH_SIZE`: Batch size (default: 32)
- `IMAGE_SIZE`: Image size (default: 224)
- `NUM_EPOCHS`: Training epochs (default: 50)
- `LEARNING_RATE`: Learning rate (default: 0.001)

## Model Architecture

- Base: MobileNetV3-Small (pretrained on ImageNet)
- Modified classifier for custom classes
- Input: 224x224 RGB images
- Output: Softmax probabilities for each class

## Output Files

Training produces:

- `models/mobilenet_v3_small_best.pt` - Best model checkpoint
- `models/mobilenet_v3_small_final.pt` - Final model
- `models/class_mapping.json` - Class name to index mapping
- `models/training_history.json` - Training metrics
- `models/confusion_matrix.png` - Confusion matrix visualization
- `models/evaluation_results.json` - Test set metrics

## Integration with Server

After training, update the FastAPI server to use the trained model:

1. Copy model and class mapping to server directory
2. Import `MobileNetInference` in server code
3. Initialize with model paths
4. Call `predict()` on uploaded images

## Notes

- Model accuracy depends on dataset quality and size
- Aim for at least 5,000 images per class for good performance
- Use plant/session-based splits to prevent data leakage
- Do not fabricate datasets or accuracy values
