# MobileNetV3-Small Training Report

## Training Environment

- **Platform:** Windows 10 (64-bit)
- **Python:** 3.13.14
- **PyTorch:** 2.15.0+cpu
- **torchvision:** 0.29.2+cpu
- **NumPy:** 2.4.4
- **matplotlib:** 3.11.2
- **Device:** CPU-only training

## Dataset

- **Source:** Project-AgML/cotton_leaf_disease_classification
- **License:** cc-by-nc-4.0
- **Total images:** 1,373
- **Train:** 959 images
- **Validation:** 207 images
- **Test:** 207 images (independent, never used for training/validation)

### Class Distribution

| Class | Train | Val | Test |
|-------|-------|-----|------|
| Alternaria_Leaf | 121 | 26 | 26 |
| Bacterial_Blight | 152 | 33 | 33 |
| Fusarium_Wilt | 235 | 51 | 51 |
| Healthy_Leaf | 233 | 50 | 50 |
| Verticillium_Wilt | 218 | 47 | 47 |

### Class Order (Index 0-4)

1. Alternaria_Leaf
2. Bacterial_Blight
3. Fusarium_Wilt
4. Healthy_Leaf
5. Verticillium_Wilt

## Training Configuration

- **Model:** MobileNetV3-Small (transfer learning)
- **Pretrained weights:** ImageNet
- **Classifier:** 5 outputs (replaces original 1000-class classifier)
- **Input size:** 224x224 RGB
- **Batch size:** 32
- **Epochs:** 50 (early stopping patience=10)
- **Optimizer:** Adam (lr=0.001)
- **Loss:** CrossEntropyLoss
- **Class weights:** [1.585, 1.262, 0.816, 0.823, 0.880] (handles class imbalance)
- **Data augmentation:** RandomHorizontalFlip, RandomRotation(10), ColorJitter (training only)
- **Normalization:** mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]
- **Learning rate scheduler:** ReduceLROnPlateau (factor=0.1, patience=5)
- **Early stopping:** Monitor validation accuracy, patience=10

## Training Results

### Training Progress

- **Total epochs:** 34 (early stopping triggered)
- **Best epoch:** 28
- **Best validation accuracy:** 95.65%
- **Final training accuracy:** 99.58%
- **Final validation accuracy:** 95.17%

### Training History

| Epoch | Train Loss | Train Acc | Val Loss | Val Acc |
|-------|------------|-----------|----------|---------|
| 1 | 0.6841 | 75.70% | 2.7607 | 63.29% |
| 2 | 0.3158 | 89.05% | 0.7335 | 79.71% |
| 3 | 0.2180 | 93.01% | 0.2608 | 92.27% |
| 4 | 0.1352 | 96.35% | 0.1723 | 94.20% |
| 5 | 0.1170 | 96.04% | 0.9353 | 80.19% |
| ... | ... | ... | ... | ... |
| 28 | 0.0084 | 99.79% | 0.1293 | **95.65%** (best) |
| 34 | 0.0076 | 99.58% | 0.1595 | 95.17% |

## Test Set Evaluation (Independent)

### Overall Metrics

- **Accuracy:** 93.72%
- **Macro F1:** 0.9312
- **Macro Precision:** 0.9351
- **Macro Recall:** 0.9294

### Per-Class Performance

| Class | Precision | Recall | F1-Score | Support |
|-------|-----------|--------|----------|---------|
| Alternaria_Leaf | 0.8889 | 0.9231 | 0.9057 | 26 |
| Bacterial_Blight | 0.9655 | 0.8485 | 0.9032 | 33 |
| Fusarium_Wilt | 0.9434 | 0.9804 | 0.9615 | 51 |
| Healthy_Leaf | 1.0000 | 0.9800 | 0.9899 | 50 |
| Verticillium_Wilt | 0.8776 | 0.9149 | 0.8958 | 47 |

### Confusion Matrix

The confusion matrix is saved at:
`model_training/outputs/results/confusion_matrix.png`

## Model Artifacts

### Saved Files

- **Checkpoint:** `model_training/outputs/mobilenet_v3_small_best.pt` (17.67 MB)
- **Class mapping:** `model_training/outputs/class_mapping.json`
- **Training history:** `model_training/outputs/training_history.json`
- **Test report:** `model_training/outputs/results/test_report.json`
- **Training curves:** `model_training/outputs/results/accuracy_curves.png`
- **Loss curves:** `model_training/outputs/results/loss_curves.png`
- **Confusion matrix:** `model_training/outputs/results/confusion_matrix.png`

### Model Architecture

- **Total parameters:** 1,522,981
- **Trainable parameters:** 1,522,981
- **Backbone:** MobileNetV3-Small (pretrained on ImageNet)
- **Classifier:**
  - Linear(576 → 1024)
  - Hardswish
  - Dropout(0.2)
  - Linear(1024 → 5)

## Preprocessing Configuration

For inference, images must be preprocessed as follows:

1. **Resize:** 224x224 pixels
2. **Convert to RGB:** 3 channels
3. **Normalize:**
   - mean = [0.485, 0.456, 0.406]
   - std = [0.229, 0.224, 0.225]
4. **Input format:** CHW (Channel, Height, Width) for PyTorch

## Next Steps: TFLite Conversion (Google Colab)

Due to Windows path limitations with TensorFlow, the TFLite conversion must be performed in Google Colab or a Linux environment.

### Files Prepared for Colab

Location: `model_training/outputs/colab_prep/`

- `mobilenet_v3_small_best.pt` - Trained checkpoint (17.67 MB)
- `class_mapping.json` - Class index mapping
- `colab_convert_to_tflite.py` - Conversion script
- `COLAB_INSTRUCTIONS.txt` - Step-by-step instructions
- `model_metadata.json` - Model configuration

### Conversion Process

1. Upload the files from `colab_prep/` to Google Colab
2. Upload a zip of the training dataset (`datasets/processed/train/`)
3. Run `colab_convert_to_tflite.py` in Colab
4. Download the generated files:
   - `cotton_disease.tflite` - INT8 quantized model
   - `labels.txt` - Class labels
   - `model_config.json` - Deployment configuration

### Expected TFLite Model Specifications

- **Format:** TensorFlow Lite
- **Quantization:** INT8 (full integer quantization)
- **Input:** [1, 224, 224, 3] uint8 (0-255 range)
- **Output:** [1, 5] int8 (logits)
- **Estimated size:** ~1.5 MB (INT8)
- **Estimated tensor arena:** ~4.4 MB

## Status

- [x] Dataset verified
- [x] PyTorch training completed
- [x] Test set evaluation completed
- [x] Model checkpoint saved
- [x] Colab conversion files prepared
- [ ] TFLite conversion (pending - requires Google Colab)
- [ ] ESP32-S3 deployment (pending - requires TFLite model)
- [ ] Arduino IDE integration (pending - requires TFLite model)
- [ ] Hardware testing (pending - requires TFLite model)

## Important Notes

1. **Test set was not used for training or model selection** - it was only used for final evaluation.

2. **The trained PyTorch checkpoint is not directly deployable on ESP32-S3** - it must be converted to TFLite format first.

3. **TFLite conversion must use representative training data** for INT8 quantization. Do not use test images for calibration.

4. **Input preprocessing must match training** - the ESP32 firmware must apply the same normalization (mean/std) before inference.

5. **Class order must be preserved** - index 0 is Alternaria_Leaf, index 4 is Verticillium_Wilt. This order must match the labels.txt file.

6. **ESP32-S3 compatibility is not yet verified** - the actual TFLite model must be tested against the specific TFLM runtime used in Arduino IDE before deployment is confirmed.
