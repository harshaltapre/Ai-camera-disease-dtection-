# Google Colab Upload Checklist

## Files to Upload (5 files)

Location: `model_training/outputs/colab_prep/`

| File | Size | Purpose |
|------|------|---------|
| `mobilenet_v3_small_best.pt` | 17.67 MB | Trained PyTorch checkpoint (epoch 23, val_acc 95.65%) |
| `class_mapping.json` | 136 bytes | Class index mapping (0-4) |
| `model_metadata.json` | 668 bytes | Architecture and preprocessing configuration |
| `calibration_data.zip` | 9.84 MB | 100 representative training images (20 per class) |
| `colab_convert_to_tflite.py` | 15.1 KB | Complete conversion script |

**Total upload size:** ~46.5 MB

---

## Upload Order (Recommended)

1. First upload the conversion script: `colab_convert_to_tflite.py`
2. Upload the checkpoint: `mobilenet_v3_small_best.pt`
3. Upload the JSON files: `class_mapping.json`, `model_metadata.json`
4. Upload the calibration data: `calibration_data.zip`

---

## Colab Execution Steps

### Step 1: Install Dependencies
```python
!pip install onnx onnx-tf
```

### Step 2: Extract Calibration Data
```python
import zipfile
with zipfile.ZipFile('calibration_data.zip', 'r') as zip_ref:
    zip_ref.extractall('.')
```

### Step 3: Run Conversion
```python
python colab_convert_to_tflite.py
```

---

## Expected Verification Checks

The script will verify:

1. **Checkpoint Structure**
   - [ ] Contains all required keys (epoch, model_state_dict, optimizer_state_dict, val_acc, val_loss, idx_to_class)
   - [ ] Validation accuracy: 95.65%
   - [ ] Epoch: 23

2. **Architecture Reconstruction**
   - [ ] Total parameters: 1,522,981
   - [ ] Classifier: Linear(576→1024) → Hardswish → Dropout(0.2) → Linear(1024→5)
   - [ ] State dict loads with strict=True (no missing/unexpected keys)

3. **Calibration Dataset**
   - [ ] 100 images loaded
   - [ ] 5 classes represented
   - [ ] 20 images per class

4. **PyTorch Inference Test**
   - [ ] Input shape: [1, 3, 224, 224]
   - [ ] Output shape: [1, 5]
   - [ ] Prediction succeeds

5. **ONNX Export**
   - [ ] ONNX model valid
   - [ ] ONNX checker passes

6. **TFLite Conversion**
   - [ ] TensorFlow model saved
   - [ ] INT8 quantization applied
   - [ ] Model size: ~1.5 MB

7. **TFLite Verification**
   - [ ] Input: [1, 224, 224, 3] uint8
   - [ ] Output: [1, 5] int8
   - [ ] Operators listed

8. **Prediction Comparison**
   - [ ] PyTorch and TFLite predictions match
   - [ ] Probabilities similar

9. **Deployment Files**
   - [ ] labels.txt generated (5 classes, correct order)
   - [ ] model_config.json generated (includes quantization details)

---

## Download After Conversion

Download these 3 files from `tflite_output/`:

1. `cotton_disease.tflite` (~1.5 MB)
2. `labels.txt` (~100 bytes)
3. `model_config.json` (~1 KB)

---

## Place in Project

Copy to: `model_deployment/SD_CARD_FILES/plant_ai/model/`

```
model_deployment/SD_CARD_FILES/plant_ai/model/
├── cotton_disease.tflite
├── labels.txt
└── model_config.json
```

---

## Critical Verification Before Arduino Integration

Do NOT proceed to Arduino IDE integration unless ALL of these are verified:

- [ ] Prediction match (PyTorch vs TFLite) is **True**
- [ ] Model size is reasonable (~1.5 MB, not >5 MB)
- [ ] Input shape is exactly [1, 224, 224, 3] uint8
- [ ] Output shape is exactly [1, 5] int8
- [ ] labels.txt has exactly 5 lines in this order:
  1. Alternaria_Leaf
  2. Bacterial_Blight
  3. Fusarium_Wilt
  4. Healthy_Leaf
  5. Verticillium_Wilt
- [ ] model_config.json contains:
  - quantization: "INT8"
  - input_size: [224, 224, 3]
  - normalization mean/std
  - input/output quantization parameters

---

## What This Does NOT Guarantee

After successful TFLite conversion, you still need to verify:

- [ ] TFLM runtime compatibility (specific TFLM build)
- [ ] All operators supported by Arduino TFLM library
- [ ] Actual tensor arena size on ESP32-S3
- [ ] PSRAM allocation works correctly
- [ ] Arduino IDE compilation succeeds
- [ ] Hardware inference succeeds with real camera images

**TFLite conversion ≠ ESP32-S3 deployment.** Runtime compatibility must be tested separately.
