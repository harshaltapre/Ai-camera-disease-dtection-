# Model Training Guide

This guide explains how to train the MobileNetV3-Small model for cotton leaf disease classification.

## Prerequisites

- Python 3.8 or later
- pip package manager
- 4GB+ RAM for training
- 10GB+ disk space for dataset

## Setup

### 1. Install Dependencies

```bash
cd model_training
pip install -r requirements.txt
```

### 2. Download Dataset

The cotton dataset from Project-AgML must be downloaded first:

```bash
python scripts/download_cotton.py
```

This downloads the dataset to `datasets/raw/cotton/`.

### 3. Process Dataset

Convert parquet files to JPEG images and organize into train/val/test splits:

```bash
python scripts/process_cotton_v2.py
```

This creates:
- `datasets/processed/train/` - 959 images
- `datasets/processed/val/` - 207 images
- `datasets/processed/test/` - 207 images
- `datasets/metadata/` - class mapping and dataset summary

### 4. Verify Dataset

```bash
python scripts/verify_dataset.py
```

This checks:
- File counts match expected values
- Class distribution is correct
- No corrupted images

Expected output:
```
VERIFICATION PASSED
Train: 959 files
Val: 207 files
Test: 207 files
No corrupted images found
```

## Training

### Train the Model

```bash
python scripts/train_mobilenet.py
```

### Training Configuration

The training script uses these settings:

| Parameter | Value |
|-----------|-------|
| Model | MobileNetV3-Small (pretrained on ImageNet) |
| Epochs | 50 (with early stopping, patience=10) |
| Batch Size | 32 |
| Learning Rate | 0.001 (Adam optimizer) |
| LR Scheduler | ReduceLROnPlateau (factor=0.5, patience=5) |
| Loss Function | CrossEntropyLoss with class weighting |
| Image Size | 224x224 |
| Augmentation | Random horizontal flip, rotation (15°), color jitter |
| Normalization | ImageNet (mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]) |

### Training Outputs

The script saves these files to `model_training/`:

- `mobilenet_v3_small_best.pt` - Best validation checkpoint
- `training_history.json` - Training metrics per epoch
- `class_mapping.json` - Class index to name mapping
- `results/loss_curves.png` - Training/validation loss plot
- `results/accuracy_curves.png` - Training/validation accuracy plot

### Expected Training Time

- CPU: 2-4 hours
- GPU (CUDA): 15-30 minutes

## Evaluation

### Evaluate on Test Set

After training completes, evaluate the best model on the untouched test set:

```bash
python scripts/evaluate_model.py
```

This generates:
- Test accuracy
- Per-class precision, recall, F1-score
- Macro F1-score
- Confusion matrix (visualized)
- Classification report (JSON)

### Evaluation Metrics

The script prints metrics to console and saves detailed results to `results/test_report.json`.

**Target accuracy:** >75% on test set

If accuracy is below target, consider:
- Training for more epochs
- Adjusting data augmentation
- Trying different learning rates
- Using class weighting (already implemented)

## Model Export

### Export to ONNX

```bash
python scripts/export_model.py
```

This exports the model to:
- ONNX format (`exports/mobilenet_v3_small.onnx`)
- Model metadata (`exports/model_metadata.json`)

### Export to TFLite (Optional)

For TFLite export, additional dependencies are required:

```bash
pip install tensorflow onnx-tf
```

Then run:

```bash
python scripts/export_model.py
```

This will also generate:
- Float32 TFLite model (`exports/mobilenet_v3_small_float32.tflite`)
- INT8 quantized TFLite model (`exports/mobilenet_v3_small_int8.tflite`)

**Note:** TFLite export is optional. The ONNX model can be converted to TFLite later if needed.

## Classes

The model classifies cotton leaves into 5 categories:

| Index | Class Name |
|-------|------------|
| 0 | Alternaria_Leaf |
| 1 | Bacterial_Blight |
| 2 | Fusarium_Wilt |
| 3 | Healthy_Leaf |
| 4 | Verticillium_Wilt |

## Troubleshooting

### Out of Memory

Reduce batch size in `train_mobilenet.py`:
```python
BATCH_SIZE = 16  # or 8
```

### Slow Training

If training is slow on CPU:
- Use a GPU if available (CUDA-compatible NVIDIA GPU)
- Reduce image size (not recommended, may affect accuracy)
- Reduce number of epochs

### Poor Accuracy

If accuracy is below 75%:
- Verify dataset quality (check for mislabeled images)
- Increase training epochs
- Adjust learning rate
- Try different augmentation settings
- Consider using PlantVillage dataset as backup

### Model Export Fails

If TFLite export fails:
- Ensure TensorFlow and onnx-tf are installed
- Check model operator compatibility
- Use ONNX export instead (convert to TFLite later)

## Next Steps

After successful training and evaluation:

1. Export the model to TFLite format
2. Copy model files to `model_deployment/SD_CARD_FILES/plant_ai/model/`
3. Follow `SD_CARD_SETUP.md` to prepare the SD card
4. Implement TFLM inference in firmware (Stage 3)

## Reproducibility

Training uses fixed random seeds (SEED=42) for reproducibility:
- Python random
- NumPy random
- PyTorch random
- CUDA deterministic mode (if GPU available)

## References

- MobileNetV3 Paper: https://arxiv.org/abs/1905.02244
- Project-AgML Cotton Dataset: https://huggingface.co/datasets/Project-AgML/cotton_leaf_disease_classification
- PyTorch Documentation: https://pytorch.org/docs/
