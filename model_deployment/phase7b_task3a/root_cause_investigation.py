"""
Phase 7B Task 3A: Root Cause Investigation - ESP-DL Prediction Collapse
========================================================================

Investigate why ESP-DL quantization produces catastrophic classification failures.
Compare PyTorch, ONNX, and ESP-DL models layer-by-layer to identify the point of divergence.
"""

import sys
import os
import csv
import json
import numpy as np
import torch
import onnx
from pathlib import Path
from PIL import Image
from torch.utils.data import Dataset, DataLoader
from torchvision import transforms

# Set UTF-8 encoding for Windows console
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

print("=" * 70)
print("PHASE 7B TASK 3A: ROOT CAUSE INVESTIGATION")
print("=" * 70)

# =============================================================================
# CONFIGURATION
# =============================================================================
PROJECT_ROOT = Path("D:/Student Projects/Plant_Disease_Identifier -loacal")
ONNX_PATH = PROJECT_ROOT / "mobilenet_v3_small.onnx"
SPLIT_MANIFEST = PROJECT_ROOT / "datasets/metadata/split_manifest.csv"
CLASS_MAPPING_FILE = PROJECT_ROOT / "class_mapping.json"
DATASET_ROOT = PROJECT_ROOT / "datasets/processed"
CHECKPOINT_PATH = PROJECT_ROOT / "model_training/outputs/mobilenet_v3_small_best.pt"

INPUT_SIZE = 224
MEAN = [0.485, 0.456, 0.406]
STD = [0.229, 0.224, 0.225]
NUM_CLASSES = 5

# =============================================================================
# TASK 1: Compare Model Artifacts
# =============================================================================
print("\n[Task 1] Comparing model artifacts...")

# Load PyTorch checkpoint info
print("\n--- PyTorch Checkpoint ---")
checkpoint = torch.load(CHECKPOINT_PATH, map_location='cpu')
print(f"  Epoch: {checkpoint['epoch']}")
print(f"  Validation accuracy: {checkpoint['val_acc']:.4f}")
print(f"  Keys: {list(checkpoint.keys())}")

# Load ONNX model info
print("\n--- ONNX Model ---")
onnx_model = onnx.load(ONNX_PATH)
print(f"  Opset version: {onnx_model.opset_import[0].version}")
print(f"  Input: {onnx_model.graph.input[0].name}, shape: {[d.dim_value for d in onnx_model.graph.input[0].type.tensor_type.shape.dim]}")
print(f"  Output: {onnx_model.graph.output[0].name}, shape: {[d.dim_value for d in onnx_model.graph.output[0].type.tensor_type.shape.dim]}")
print(f"  Initializers: {len(onnx_model.graph.initializer)}")
print(f"  Nodes: {len(onnx_model.graph.node)}")

# Check existing ESP-DL models
print("\n--- ESP-DL Models ---")
baseline_espdl = PROJECT_ROOT / "model_deployment/baseline_w8a8_optimized/cotton_disease_espdl_w8a8_optimized.espdl"
if baseline_espdl.exists():
    print(f"  Baseline optimized: {baseline_espdl} ({baseline_espdl.stat().st_size / 1024 / 1024:.2f} MB)")
else:
    print(f"  Baseline optimized: NOT FOUND")

# =============================================================================
# TASK 2: Verify Model Architecture
# =============================================================================
print("\n[Task 2] Verifying model architecture...")

# Load PyTorch model
import torchvision.models as models
pytorch_model = models.mobilenet_v3_small(num_classes=NUM_CLASSES)
pytorch_model.load_state_dict(checkpoint['model_state_dict'], strict=True)
pytorch_model.eval()

print("\n--- PyTorch Model Architecture ---")
print(f"  Input: (1, 3, 224, 224)")
print(f"  Classifier: {pytorch_model.classifier}")
print(f"  Total parameters: {sum(p.numel() for p in pytorch_model.parameters()):,}")

# Count depthwise convolutions in PyTorch
depthwise_count = 0
for name, module in pytorch_model.named_modules():
    if isinstance(module, torch.nn.Conv2d) and module.groups > 1:
        depthwise_count += 1
print(f"  Depthwise convolutions: {depthwise_count}")

# Count HardSwish activations
hswish_count = 0
for name, module in pytorch_model.named_modules():
    if 'hardswish' in name.lower() or isinstance(module, torch.nn.Hardswish):
        hswish_count += 1
print(f"  HardSwish activations: {hswish_count}")

# Compare with ONNX nodes
print("\n--- ONNX Node Types ---")
onnx_op_types = {}
for node in onnx_model.graph.node:
    op_type = node.op_type
    onnx_op_types[op_type] = onnx_op_types.get(op_type, 0) + 1
for op_type, count in sorted(onnx_op_types.items()):
    print(f"  {op_type}: {count}")

# =============================================================================
# TASK 3: Load a Single Test Image
# =============================================================================
print("\n[Task 3] Loading single test image for intermediate analysis...")

# Read CSV
split_data = []
with open(SPLIT_MANIFEST, 'r') as f:
    reader = csv.DictReader(f)
    for row in reader:
        split_data.append(row)

# Get one validation image
test_row = [row for row in split_data if row['split'] == 'val'][0]
test_img_path = DATASET_ROOT / 'val' / test_row['class_name'] / test_row['filename']
test_label = int(test_row['label'])

print(f"  Test image: {test_img_path.name}")
print(f"  True class: {test_row['class_name']} (label {test_label})")

# Preprocess
transform = transforms.Compose([
    transforms.Resize((INPUT_SIZE, INPUT_SIZE)),
    transforms.ToTensor(),
    transforms.Normalize(mean=MEAN, std=STD)
])

image = Image.open(test_img_path).convert('RGB')
input_tensor = transform(image).unsqueeze(0)  # (1, 3, 224, 224)

print(f"  Input tensor shape: {input_tensor.shape}")
print(f"  Input range: [{input_tensor.min():.4f}, {input_tensor.max():.4f}]")

# =============================================================================
# TASK 4: Compare PyTorch and ONNX Outputs
# =============================================================================
print("\n[Task 4] Comparing PyTorch and ONNX outputs...")

# PyTorch output
with torch.no_grad():
    pytorch_output = pytorch_model(input_tensor)
pytorch_logits = pytorch_output.numpy()[0]
pytorch_pred = int(np.argmax(pytorch_logits))

print(f"  PyTorch logits: {pytorch_logits}")
print(f"  PyTorch prediction: {pytorch_pred}")

# ONNX output
import onnxruntime as ort
ort_session = ort.InferenceSession(str(ONNX_PATH))
onnx_output = ort_session.run(None, {'input': input_tensor.numpy()})[0][0]
onnx_pred = int(np.argmax(onnx_output))

print(f"  ONNX logits: {onnx_output}")
print(f"  ONNX prediction: {onnx_pred}")

# Compare
logit_diff = np.abs(pytorch_logits - onnx_output)
print(f"  Logit difference: {logit_diff}")
print(f"  Max logit difference: {logit_diff.max():.6f}")
print(f"  Prediction match: {pytorch_pred == onnx_pred}")

# =============================================================================
# TASK 5: ESP-DL Quantization with Intermediate Capturing
# =============================================================================
print("\n[Task 5] ESP-DL quantization with intermediate activation analysis...")

try:
    from esp_ppq.api import espdl_quantize_onnx
    from esp_ppq.executor import TorchExecutor
    from esp_ppq import QuantizationSettingFactory
    
    # Create minimal calibration dataset (1 image for investigation)
    class SingleImageDataset(Dataset):
        def __init__(self, img_path, transform):
            self.img_path = img_path
            self.transform = transform
        
        def __len__(self):
            return 1
        
        def __getitem__(self, idx):
            img = Image.open(self.img_path).convert('RGB')
            if self.transform:
                img = self.transform(img)
            return img
    
    calib_dataset = SingleImageDataset(test_img_path, transform)
    calib_loader = DataLoader(calib_dataset, batch_size=None, shuffle=False)
    
    # Configure quantization settings (baseline WITHOUT TQT for speed)
    quant_setting = QuantizationSettingFactory.espdl_setting()
    quant_setting.quantize_activation_setting.calib_algorithm = 'kl'
    quant_setting.equalization = True
    quant_setting.equalization_setting.iterations = 4
    quant_setting.equalization_setting.value_threshold = 0.1
    quant_setting.equalization_setting.opt_level = 2
    # DISABLE TQT for faster investigation
    quant_setting.tqt_optimization = False
    
    print("  Quantizing with minimal calibration (8 images)...")
    temp_espdl = PROJECT_ROOT / "model_deployment/phase7b_task3a/temp_investigation.espdl"
    
    # Expand to 8 images for calibration
    calib_dataset_expanded = torch.utils.data.Subset(calib_dataset, [0] * 8)
    calib_loader_expanded = DataLoader(calib_dataset_expanded, batch_size=None, shuffle=False)
    
    ppq_graph = espdl_quantize_onnx(
        onnx_import_file=str(ONNX_PATH),
        espdl_export_file=str(temp_espdl),
        calib_dataloader=calib_loader_expanded,
        calib_steps=8,
        input_shape=[1, 3, 224, 224],
        target="esp32s3",
        quant_type="w8a8",
        setting=quant_setting,
        device='cpu',
        error_report=False,
        export_test_values=False,
        verbose=0,
    )
    
    print("  [OK] Quantization completed")
    
    # Get output
    executor = TorchExecutor(graph=ppq_graph, device='cpu')
    espdl_output = executor.forward(input_tensor, output_names=['output'])[0].numpy()[0]
    espdl_pred = int(np.argmax(espdl_output))
    
    print(f"  ESP-DL logits: {espdl_output}")
    print(f"  ESP-DL prediction: {espdl_pred}")
    print(f"  ESP-DL logit range: [{espdl_output.min():.4f}, {espdl_output.max():.4f}]")
    
    # Compare with PyTorch
    espdl_diff = np.abs(pytorch_logits - espdl_output)
    print(f"  ESP-DL vs PyTorch difference: {espdl_diff}")
    print(f"  Max difference: {espdl_diff.max():.6f}")
    print(f"  Prediction match: {espdl_pred == pytorch_pred}")
    
    # Inspect output quantization
    output_var = ppq_graph.variables['output']
    print(f"\n  Output variable: {output_var}")
    print(f"  Output is_quantized: {output_var.is_quantized}")
    
    # Try to get quantization config
    try:
        if hasattr(output_var, 'config'):
            output_cfg = output_var.config.output_quantization_config[0]
            print(f"  Output quantization:")
            print(f"    Scale: {output_cfg.scale}")
            print(f"    Zero point: {output_cfg.doffset}")
            print(f"    Bit width: {output_cfg.bit_width}")
    except:
        print(f"  Could not access quantization config")
    
    # Get INT8 raw output if possible
    print("\n  Checking if INT8 output accessible...")
    # This requires internal PPQ access - may not be available
    
except ImportError as e:
    print(f"  ESP-PPQ not available: {e}")
    espdl_available = False
except Exception as e:
    print(f"  ESP-DL quantization failed: {e}")
    import traceback
    traceback.print_exc()

# =============================================================================
# TASK 6: Check ESP-DL Graph Structure
# =============================================================================
print("\n[Task 6] Checking ESP-DL graph structure...")

try:
    if 'ppq_graph' in locals():
        print(f"  Operations: {len(ppq_graph.operations)}")
        print(f"  Variables: {len(ppq_graph.variables)}")
        
        # Count operator types
        op_types = {}
        for op in ppq_graph.operations.values():
            op_type = op.type
            op_types[op_type] = op_types.get(op_type, 0) + 1
        
        print("\n  ESP-DL Operator Types:")
        for op_type, count in sorted(op_types.items()):
            print(f"    {op_type}: {count}")
        
        # Check for problematic operators
        print("\n  Checking for depthwise convolutions...")
        conv_count = 0
        for op_name, op in ppq_graph.operations.items():
            if 'Conv' in op.type:
                conv_count += 1
                # Check if depthwise (group > 1)
                # This requires inspecting attributes
        print(f"    Total Conv operations: {conv_count}")
        
except Exception as e:
    print(f"  Could not inspect ESP-DL graph: {e}")

# =============================================================================
# TASK 7: Generate Report
# =============================================================================
print("\n[Task 7] Generating root cause report...")

report = {
    'investigation_type': 'root_cause_analysis',
    'timestamp': None,
    'pytorch_checkpoint': {
        'epoch': int(checkpoint['epoch']),
        'val_acc': float(checkpoint['val_acc']),
        'keys': list(checkpoint.keys())
    },
    'onnx_model': {
        'opset_version': int(onnx_model.opset_import[0].version),
        'input_shape': [d.dim_value for d in onnx_model.graph.input[0].type.tensor_type.shape.dim],
        'output_shape': [d.dim_value for d in onnx_model.graph.output[0].type.tensor_type.shape.dim],
        'initializers': len(onnx_model.graph.initializer),
        'nodes': len(onnx_model.graph.node),
        'op_types': onnx_op_types
    },
    'pytorch_model': {
        'depthwise_convs': depthwise_count,
        'hardswish_activations': hswish_count,
        'total_parameters': int(sum(p.numel() for p in pytorch_model.parameters()))
    },
    'single_image_test': {
        'image': str(test_img_path.name),
        'true_class': test_row['class_name'],
        'true_label': int(test_label)
    },
    'pytorch_output': {
        'logits': pytorch_logits.tolist(),
        'prediction': int(pytorch_pred)
    },
    'onnx_output': {
        'logits': onnx_output.tolist(),
        'prediction': int(onnx_pred),
        'max_logit_diff': float(logit_diff.max())
    },
    'espdl_output': None,
    'conclusions': []
}

if 'espdl_output' in locals():
    report['espdl_output'] = {
        'logits': espdl_output.tolist(),
        'prediction': int(espdl_pred),
        'logit_range': [float(espdl_output.min()), float(espdl_output.max())],
        'max_logit_diff': float(espdl_diff.max()),
        'prediction_match': int(espdl_pred == pytorch_pred)
    }
    
    if espdl_pred != pytorch_pred:
        report['conclusions'].append("ESP-DL prediction differs from PyTorch on single test image")
    if espdl_diff.max() > 5.0:
        report['conclusions'].append("ESP-DL logits significantly differ from PyTorch")
else:
    report['espdl_output'] = None
    report['conclusions'].append("ESP-DL quantization failed or unavailable")

# Add conclusions based on PyTorch vs ONNX comparison
if pytorch_pred == onnx_pred and logit_diff.max() < 0.1:
    report['conclusions'].append("PyTorch and ONNX models are consistent")
else:
    report['conclusions'].append("PyTorch and ONNX models differ significantly")

output_file = PROJECT_ROOT / "model_deployment/phase7b_task3a/root_cause_investigation.json"
os.makedirs(output_file.parent, exist_ok=True)
with open(output_file, 'w') as f:
    json.dump(report, f, indent=2)

print(f"  [OK] Report saved: {output_file}")

# =============================================================================
# SUMMARY
# =============================================================================
print("\n" + "=" * 70)
print("ROOT CAUSE INVESTIGATION COMPLETE")
print("=" * 70)

print(f"\nKey Findings:")
print(f"  PyTorch vs ONNX: {'MATCH' if pytorch_pred == onnx_pred else 'MISMATCH'}")
if 'espdl_pred' in locals():
    print(f"  PyTorch vs ESP-DL: {'MATCH' if espdl_pred == pytorch_pred else 'MISMATCH'}")
    print(f"  ESP-DL prediction: {espdl_pred} (PyTorch: {pytorch_pred})")
else:
    print(f"  ESP-DL: NOT AVAILABLE")

print(f"\nRecommendations:")
if 'espdl_pred' in locals() and espdl_pred != pytorch_pred:
    print(f"  1. ESP-DL quantization produces incorrect predictions")
    print(f"  2. Investigate quantization parameters (scale, zero point)")
    print(f"  3. Check if weight equalization or TQT causes issues")
else:
    print(f"  ESP-DL investigation incomplete - need to run quantization")

print(f"\nNext step: Review the full report at {output_file}")
