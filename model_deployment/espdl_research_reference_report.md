# ESP-DL Research Reference Report

## Source Documentation

Official Espressif resources studied:
1. https://docs.espressif.com/projects/esp-dl/en/latest/tutorials/how_to_quantize_model.html
2. https://docs.espressif.com/projects/esp-dl/en/latest/tutorials/how_to_deploy_mobilenetv2.html
3. https://docs.espressif.com/projects/esp-dl/en/latest/tutorials/quantize_model_with_TQT.html
4. https://github.com/espressif/esp-dl/tree/master/tools/agents/skills/espdl-quantize/assets/example_quantize_mobilenetv2

---

## Phase 1: Official MobileNetV2 Implementation Study

### Model Preprocessing
**Official MobileNetV2 preprocessing:**
```python
transforms.Compose([
    transforms.Resize(256),
    transforms.CenterCrop(224),
    transforms.ToTensor(),
    transforms.Normalize(
        mean=[0.485, 0.456, 0.406],
        std=[0.229, 0.224, 0.225]
    ),
])
```

**Our preprocessing:** Identical (ImageNet normalization, 224×224)

### Calibration Data Preparation
**Official approach:**
- Use ImageNet calibration subset (1024 images)
- DataLoader with batch_size=32
- shuffle=False, num_workers=2
- Custom collate_fn to extract only image tensors

**Our approach:**
- 100 images balanced across 5 classes (20 per class)
- batch_size=None (single images)
- This is acceptable but smaller than official recommendation

### KL Calibration Configuration
**Official MobileNetV2 (ESP32-P4) settings:**
```python
quant_setting = QuantizationSettingFactory.espdl_setting()
quant_setting.quantize_activation_setting.calib_algorithm = 'kl'
```

**Our previous attempt:** Not configured (used default, likely MinMax)

### Weight Equalization Settings
**Official MobileNetV2 settings:**
```python
quant_setting.equalization = True
quant_setting.equalization_setting.iterations = 4
quant_setting.equalization_setting.value_threshold = 0.1
quant_setting.equalization_setting.opt_level = 2
quant_setting.equalization_setting.interested_layers = None
```

**Purpose:** Balance weight ranges across channels to reduce quantization error

**Our previous attempt:** Not enabled

### TQT Optimization Settings
**Official MobileNetV2 settings:**
```python
quant_setting.tqt_optimization = True
tqt_setting = quant_setting.tqt_optimization_setting
tqt_setting.lr = 5e-5
tqt_setting.steps = 800
tqt_setting.block_size = 4
tqt_setting.is_scale_trainable = True
tqt_setting.gamma = 0.0
tqt_setting.int_lambda = 0.0
tqt_setting.collecting_device = 'cuda'
```

**Purpose:** Jointly optimize quantization thresholds (scale) and weights via backpropagation

**Our previous attempt:** Not enabled

### ReLU6 to ReLU Replacement
**Official approach:**
```python
def _convert_relu6_to_relu(model: nn.Module) -> nn.Module:
    """MobileNet-V2 uses ReLU6, which interacts badly with weight equalization.
    Swapping in ReLU before quantization keeps the model behaviour identical
    (ReLU6 is just clip(x, 0, 6); ImageNet activations rarely exceed 6)."""
    for child_name, child in model.named_children():
        if isinstance(child, nn.ReLU6):
            setattr(model, child_name, nn.ReLU())
        else:
            _convert_relu6_to_relu(child)
    return model
```

**Purpose:** Weight equalization works better with plain ReLU

**Our model:** MobileNetV3-Small uses HardSwish, not ReLU6. This is a key difference.

### PPQ Graph Evaluation
**Official approach:**
- Use TorchExecutor for evaluation
- Export test values with export_test_values=True
- Layer-wise quantization error analysis (noise:signal power ratio)

**Our approach:** Used TorchExecutor but without advanced quantization settings

### Export Test Values
**Official approach:**
```python
export_test_values=True,
```

**Generated files:**
- `.espdl`: Binary model file
- `.info`: Text file with structure, weights, test input/output
- `.json`: Quantization information

**Our approach:** Enabled export_test_values in W8A16, not in W8A8

### Hardware Model Loading
**Official approach:**
- ESP-DL Model::load() to load .espdl
- Model::test() for verification
- Exported test values compared between PC and hardware

**Our approach:** Not yet attempted (waiting for PC validation)

---

## Key Differences Between MobileNetV2 and MobileNetV3-Small

### Activation Functions
- **MobileNetV2:** ReLU6 (converted to ReLU for quantization)
- **MobileNetV3-Small:** HardSwish (no official guidance for replacement)

### Architecture
- **MobileNetV2:** Simpler, wider layers
- **MobileNetV3-Small:** Squeeze-and-excite modules, efficient channel attention

### Quantization Sensitivity
- **MobileNetV2:** Well-studied, quantization-friendly
- **MobileNetV3-Small:** HardSwish and SE modules are quantization-sensitive

---

## Adaptation Strategy for MobileNetV3-Small

### Candidate A: Optimized W8A8
**Apply official MobileNetV2 settings:**
1. KL calibration algorithm
2. Weight equalization (4 iterations, threshold 0.1, opt_level 2)
3. TQT optimization (lr=5e-5, steps=800, block_size=4)
4. **Do NOT replace HardSwish** (no evidence this helps for MobileNetV3)
5. Export test values
6. Compare with baseline

**Rationale:** Official settings may improve quantization despite architecture differences

### Candidate B: W8A16
**Configuration:**
- Target platform: ESPDL_S3_W8A16
- Same calibration dataset
- KL calibration (if supported)
- No weight equalization (not applicable to mixed precision)
- No TQT (not needed for 16-bit activations)

**Rationale:** Higher precision activations may preserve accuracy

### Candidate C: W16A16
**Configuration:**
- Target platform: ESPDL_S3_W16A16 (or ESPDL_S3_INT16)
- Reference for maximum accuracy
- Measure memory/latency costs

**Rationale:** Establish upper bound on quantized accuracy

---

## Quantization Error Analysis

**Official MobileNetV2 error distribution (ESP32-P4):**
- Top layers: ~16.9% (features.17)
- Mid layers: ~10-15%
- Most layers: <10%
- Best layers: <1%

**Our W8A16 error distribution (ESP32-S3):**
- node_conv2d_3: 32.934% (very high)
- node_Conv_506: 3.517%
- Most layers: <1%

**Key finding:** Our W8A16 has one layer with extremely high error (32.934%), which may explain the accuracy loss.

---

## Platform Differences

### ESP32-P4
- Per-channel quantization for Conv/Gemm weights
- Per-tensor for other operators
- Rounding: ROUND_HALF_EVEN
- Better quantization accuracy than ESP32-S3

### ESP32-S3 (our target)
- Per-tensor quantization for all operators
- Rounding: ROUND_HALF_UP
- ISA limits prevent per-channel
- Lower quantization accuracy

**Implication:** Our ESP32-S3 will have worse quantization than ESP32-P4 even with identical settings.

---

## Next Steps

1. **Phase 2:** Audit existing model (versions, operators, quantization details)
2. **Phase 3:** Create Candidate A (optimized W8A8 with KL + equalization + TQT)
3. **Phase 3:** Create Candidate B (W8A16 with same calibration)
4. **Phase 3:** Create Candidate C (W16A16 reference)
5. **Phase 4:** Evaluate all candidates on 207 test images
6. **Phase 5:** Hardware verification for best candidate
