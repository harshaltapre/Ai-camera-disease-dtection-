# Final Google Colab Conversion Instructions

## Checkpoint Epoch Discrepancy - RESOLVED

**Issue:** Checkpoint shows epoch=23, but training history reported best accuracy at epoch 28.

**Explanation:** The checkpoint stores the 0-based loop index, not the 1-based epoch number.

- Checkpoint epoch=23 (0-based) = Epoch 24 (1-based)
- Checkpoint val_acc=95.65%, val_loss=0.1642
- Training history at index 23: val_acc=95.6522, val_loss=0.1642 ✓ **MATCHES**

**Multiple epochs achieved 95.65%:**
- Epoch 24 (index 23): 95.65% (FIRST occurrence - checkpoint saved here)
- Epoch 26 (index 25): 95.65%
- Epoch 28 (index 27): 95.65%
- Epoch 29 (index 28): 95.65%

The training script saves when `val_acc > best_val_acc`. Epoch 24 was the first to reach 95.65%, so it saved the checkpoint. Later epochs matched but did not exceed this value.

**Conclusion:** The checkpoint is correct. It contains the FIRST model that achieved the best validation accuracy (95.65%). This is the correct checkpoint to use for conversion.

---

## Dependency Audit

The conversion script now includes automatic dependency verification and installation.

**Required Packages:**
- `torch` 2.15.0+ (to match training environment)
- `onnx` 1.16.0+ (for PyTorch → ONNX export)
- `onnx-tf` 1.10.0+ (for ONNX → TensorFlow conversion)
- `tensorflow` 2.15.0+ (for TFLite conversion)

**ONNX is Required:**
Yes, ONNX is required as an intermediate format. The conversion pipeline is:
PyTorch → ONNX → TensorFlow → TFLite

This is necessary because PyTorch cannot directly export to TFLite format.

**Conversion Integrity:**
- The script uses strict state dict loading (`strict=True`) - will fail if architecture doesn't match
- Preprocessing is preserved (exact transform from training)
- HardSwish operator is preserved (MobileNetV3-Small uses it natively)
- Quantization parameters are recorded for verification

---

## Upload List (5 files)

Location: `model_training/outputs/colab_prep/`

| File | Size | Purpose |
|------|------|---------|
| `mobilenet_v3_small_best.pt` | 17.67 MB | Trained checkpoint (epoch 24, val_acc 95.65%) |
| `class_mapping.json` | 136 bytes | Class index mapping (0-4) |
| `model_metadata.json` | 668 bytes | Architecture and preprocessing config |
| `calibration_data.zip` | 9.84 MB | 100 representative training images (20 per class) |
| `colab_convert_to_tflite.py` | 15.8 KB | Conversion script with dependency verification |

**Total upload size:** ~46.5 MB

---

## Google Colab Execution

### Step 1: Upload Files

1. Open [Google Colab](https://colab.research.google.com/)
2. Create a new notebook
3. Click the folder icon in the left sidebar
4. Click "Upload to session storage"
5. Upload all 5 files listed above

### Step 2: Run Conversion Script

The script now includes automatic dependency installation. Simply run:

```python
python colab_convert_to_tflite.py
```

The script will:
1. **Verify dependencies** - Install missing packages automatically
2. **Verify checkpoint** - Confirm epoch, val_acc, structure
3. **Reconstruct architecture** - Exact MobileNetV3-Small with strict loading
4. **Load calibration data** - 100 images from 5 classes
5. **Test PyTorch inference** - Verify model works
6. **Export to ONNX** - Intermediate format
7. **Convert to TensorFlow** - ONNX → TensorFlow
8. **Convert to INT8 TFLite** - Full integer quantization
9. **Verify TFLite model** - Tensors, operators, quantization
10. **Compare predictions** - PyTorch vs TFLite with numerical tolerance
11. **Generate deployment files** - labels.txt, model_config.json

### Step 3: Download Generated Files

After conversion completes, download these 3 files from `tflite_output/`:

1. `cotton_disease.tflite` (~1.5 MB expected)
2. `labels.txt`
3. `model_config.json`

---

## Expected Verification Output

The script will print 11 steps with detailed verification:

### Step 1: VERIFYING DEPENDENCIES
```
✓ PyTorch: 2.x.x
✓ ONNX: 1.x.x
✓ onnx-tf: installed
✓ TensorFlow: 2.x.x
```

### Step 2: Verify and Load Checkpoint
```
Checkpoint loaded successfully
  Epoch: 23 (0-based = Epoch 24)
  Validation accuracy: 95.6522
  Validation loss: 0.1642
  Model state dict keys: 125
```

### Step 3: Reconstruct Exact Architecture
```
Model reconstructed successfully
  Total parameters: 1,522,981
  Trainable parameters: 1,522,981
  Classifier structure: Sequential(...)
```

### Step 4: Load Calibration Dataset
```
Calibration dataset loaded
  Total images: 100
  Classes: ['Alternaria_Leaf', 'Bacterial_Blight', 'Fusarium_Wilt', 'Healthy_Leaf', 'Verticillium_Wilt']
```

### Step 5: Test PyTorch Inference
```
PyTorch inference test
  Input shape: torch.Size([1, 3, 224, 224])
  Output shape: torch.Size([1, 5])
  Output dtype: torch.float32
  Predicted class: X
  Prediction confidence: 0.XXXX
```

### Step 6: Export to ONNX
```
ONNX model exported: tflite_output/model.onnx
  Model size: X.XX MB
```

### Step 7: Convert ONNX to TensorFlow
```
TensorFlow model saved: tflite_output/tf_model
```

### Step 8: Convert to INT8 TFLite
```
TFLite model saved: tflite_output/cotton_disease.tflite
  Model size: X.XX MB (expected ~1.5 MB)
```

### Step 9: Verify TFLite Model
```
Input details:
  Name: input
  Shape: [1, 224, 224, 3]
  Type: <class 'numpy.uint8'>
  Quantization: {'scale': array([1.]), 'zero_point': array([0], dtype=int32)}

Output details:
  Name: output
  Shape: [1, 5]
  Type: <class 'numpy.int8'>
  Quantization: {'scale': array([0.XXXX]), 'zero_point': array([X], dtype=int32)}

Operators:
  Total operators: XX
  0: CONV_2D
  1: DEPTHWISE_CONV_2D
  ...
```

### Step 10: Compare PyTorch vs TFLite Predictions
```
Prediction comparison:
  PyTorch predicted: X (ClassName)
  TFLite predicted: X (ClassName)
  Class match: True
  Max probability difference: 0.XXXX
  Probability agreement (diff < 0.1): True

Prediction comparison verdict: PASS
```

### Step 11: Generate Deployment Files
```
Labels saved: tflite_output/labels.txt
Model config saved: tflite_output/model_config.json
```

---

## Critical Verification Checklist

**Do NOT proceed to Arduino integration unless ALL of these pass:**

- [ ] **Dependency verification** - All packages installed without errors
- [ ] **Checkpoint verification** - Epoch 23 (0-based), val_acc 95.65%
- [ ] **Architecture reconstruction** - 1,522,981 parameters, strict loading succeeded
- [ ] **PyTorch inference** - Input [1, 3, 224, 224] → Output [1, 5]
- [ ] **ONNX export** - Model valid, ONNX checker passes
- [ ] **TFLite conversion** - Model size ~1.5 MB (not >5 MB)
- [ ] **Input tensor** - Shape [1, 224, 224, 3], dtype uint8
- [ ] **Output tensor** - Shape [1, 5], dtype int8
- [ ] **Quantization** - Scale and zero-point values recorded
- [ ] **Operators** - All listed (will verify against TFLM later)
- [ ] **Prediction comparison** - Class match: True, probability agreement: True
- [ ] **Verdict** - "PASS" (not "FAIL")
- [ ] **labels.txt** - Exactly 5 lines, correct order
- [ ] **model_config.json** - Contains quantization details, input/output specs

---

## Place in Project

After successful conversion, copy the downloaded files to:

```
model_deployment/SD_CARD_FILES/plant_ai/model/
├── cotton_disease.tflite
├── labels.txt
└── model_config.json
```

---

## What Conversion Does NOT Guarantee

Successful TFLite conversion ≠ ESP32-S3 deployment readiness.

Still required after conversion:
- [ ] TFLM runtime compatibility test (specific Arduino TFLM library version)
- [ ] Operator support verification (all operators in converted model must be in TFLM)
- [ ] Actual tensor arena measurement on ESP32-S3 (not estimated)
- [ ] PSRAM allocation test (8 MB PSRAM on ESP32-S3-WROOM-1-N16R8)
- [ ] Arduino IDE compilation (must compile without errors)
- [ ] Hardware inference with real camera images (OV3660, not just test images)

---

## Troubleshooting

### Dependency Installation Fails

If automatic installation fails, try manual installation:

```python
!pip install torch==2.15.0 torchvision==0.29.2
!pip install onnx==1.16.0 onnx-tf==1.10.0
!pip install tensorflow==2.15.0
```

### ONNX-TF Conversion Fails

If ONNX → TensorFlow conversion fails with operator errors:
- Check the operator list in Step 9 output
- Verify opset_version=14 is compatible with onnx-tf
- Try adjusting opset_version to 13 or 15

### Prediction Comparison Fails

If prediction comparison verdict is "FAIL":
- Check that preprocessing matches training (mean, std, resize)
- Verify input dtype is uint8 (0-255 range)
- Check quantization parameters (scale, zero-point)
- A small probability difference (<0.1) is acceptable due to INT8 quantization
- Class match is more important than exact probability values

### Model Size Too Large

If model size is >5 MB:
- Check that INT8 quantization was applied
- Verify `converter.inference_input_type = tf.uint8`
- Verify `converter.inference_output_type = tf.int8`
- Check that representative dataset was used (not random data)

---

## Share After Conversion

When you complete the Colab run, please share:

1. **Full conversion log** - All 11 steps output
2. **model_config.json** - Complete deployment configuration
3. **Verification checklist status** - Which checks passed/failed

These will tell us how to implement the model loader correctly in the Arduino firmware.
