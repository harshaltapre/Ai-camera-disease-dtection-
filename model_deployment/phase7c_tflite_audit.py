"""
Phase 7C: TFLite Micro Migration Feasibility and Deployment Audit
================================================================

Comprehensive audit of TFLite Micro as an alternative to ESP-DL for
ESP32-S3 deployment of MobileNetV3-Small cotton leaf disease classifier.
"""

import sys
import os
import csv
import json
import hashlib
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
print("PHASE 7C: TFLITE MICRO MIGRATION FEASIBILITY AUDIT")
print("=" * 70)

# =============================================================================
# CONFIGURATION
# =============================================================================
PROJECT_ROOT = Path("D:/Student Projects/Plant_Disease_Identifier -loacal")
ONNX_PATH = PROJECT_ROOT / "mobilenet_v3_small.onnx"
CHECKPOINT_PATH = PROJECT_ROOT / "model_training/outputs/mobilenet_v3_small_best.pt"
SPLIT_MANIFEST = PROJECT_ROOT / "datasets/metadata/split_manifest.csv"
CLASS_MAPPING_FILE = PROJECT_ROOT / "class_mapping.json"
DATASET_ROOT = PROJECT_ROOT / "datasets/processed"

# Existing TFLite models
TFLITE_FP32 = PROJECT_ROOT / "model_deployment/cotton_disease_deployment/cotton_disease.tflite"
TFLITE_INT8 = PROJECT_ROOT / "model_deployment/cotton_disease_deployment_int8/cotton_disease_int8.tflite"

INPUT_SIZE = 224
MEAN = [0.485, 0.456, 0.406]
STD = [0.229, 0.224, 0.225]
NUM_CLASSES = 5

# =============================================================================
# TASK 1: Repository and Artifact Audit
# =============================================================================
print("\n[Task 1] Repository and Artifact Audit")
print("-" * 70)

def get_file_hash(filepath):
    """Calculate SHA-256 hash of a file."""
    if not filepath.exists():
        return None
    sha256 = hashlib.sha256()
    with open(filepath, 'rb') as f:
        for chunk in iter(lambda: f.read(4096), b''):
            sha256.update(chunk)
    return sha256.hexdigest()

# Check PyTorch checkpoint
print("\n--- PyTorch Checkpoint ---")
if CHECKPOINT_PATH.exists():
    checkpoint_hash = get_file_hash(CHECKPOINT_PATH)
    checkpoint_size = CHECKPOINT_PATH.stat().st_size / 1024 / 1024
    print(f"  Path: {CHECKPOINT_PATH}")
    print(f"  Size: {checkpoint_size:.2f} MB")
    print(f"  SHA-256: {checkpoint_hash}")
    
    checkpoint = torch.load(CHECKPOINT_PATH, map_location='cpu')
    print(f"  Epoch: {checkpoint['epoch']}")
    print(f"  Validation accuracy: {checkpoint['val_acc']:.4f}")
    print(f"  Keys: {list(checkpoint.keys())}")
else:
    print(f"  NOT FOUND: {CHECKPOINT_PATH}")

# Check ONNX model
print("\n--- ONNX Model ---")
if ONNX_PATH.exists():
    onnx_hash = get_file_hash(ONNX_PATH)
    onnx_size = ONNX_PATH.stat().st_size / 1024 / 1024
    print(f"  Path: {ONNX_PATH}")
    print(f"  Size: {onnx_size:.2f} MB")
    print(f"  SHA-256: {onnx_hash}")
    
    onnx_model = onnx.load(ONNX_PATH)
    print(f"  Opset version: {onnx_model.opset_import[0].version}")
    print(f"  Input: {onnx_model.graph.input[0].name}")
    print(f"  Output: {onnx_model.graph.output[0].name}")
    print(f"  Nodes: {len(onnx_model.graph.node)}")
else:
    print(f"  NOT FOUND: {ONNX_PATH}")

# Check TFLite FP32 model
print("\n--- TFLite FP32 Model ---")
if TFLITE_FP32.exists():
    tflite_fp32_hash = get_file_hash(TFLITE_FP32)
    tflite_fp32_size = TFLITE_FP32.stat().st_size / 1024 / 1024
    print(f"  Path: {TFLITE_FP32}")
    print(f"  Size: {tflite_fp32_size:.2f} MB")
    print(f"  SHA-256: {tflite_fp32_hash}")
    
    # Check companion files
    tflite_dir = TFLITE_FP32.parent
    for f in ['model_config.json', 'labels.txt', 'conversion_report.json']:
        filepath = tflite_dir / f
        if filepath.exists():
            print(f"  Companion: {f} ({filepath.stat().st_size} bytes)")
else:
    print(f"  NOT FOUND: {TFLITE_FP32}")

# Check TFLite INT8 model
print("\n--- TFLite INT8 Model ---")
if TFLITE_INT8.exists():
    tflite_int8_hash = get_file_hash(TFLITE_INT8)
    tflite_int8_size = TFLITE_INT8.stat().st_size / 1024 / 1024
    print(f"  Path: {TFLITE_INT8}")
    print(f"  Size: {tflite_int8_size:.2f} MB")
    print(f"  SHA-256: {tflite_int8_hash}")
    
    # Check companion files
    tflite_int8_dir = TFLITE_INT8.parent
    for f in ['model_config.json', 'labels.txt', 'esp32_s3_quantization_report.json']:
        filepath = tflite_int8_dir / f
        if filepath.exists():
            print(f"  Companion: {f} ({filepath.stat().st_size} bytes)")
else:
    print(f"  NOT FOUND: {TFLITE_INT8}")

# Check class mapping
print("\n--- Class Mapping ---")
if CLASS_MAPPING_FILE.exists():
    with open(CLASS_MAPPING_FILE, 'r') as f:
        class_mapping = json.load(f)
    print(f"  Path: {CLASS_MAPPING_FILE}")
    print(f"  Classes: {list(class_mapping.values())}")
else:
    print(f"  NOT FOUND: {CLASS_MAPPING_FILE}")

# Check split manifest
print("\n--- Split Manifest ---")
if SPLIT_MANIFEST.exists():
    manifest_hash = get_file_hash(SPLIT_MANIFEST)
    print(f"  Path: {SPLIT_MANIFEST}")
    print(f"  SHA-256: {manifest_hash}")
    
    split_data = []
    with open(SPLIT_MANIFEST, 'r') as f:
        reader = csv.DictReader(f)
        for row in reader:
            split_data.append(row)
    
    train_count = sum(1 for r in split_data if r['split'] == 'train')
    val_count = sum(1 for r in split_data if r['split'] == 'val')
    test_count = sum(1 for r in split_data if r['split'] == 'test')
    
    print(f"  Total entries: {len(split_data)}")
    print(f"  Train: {train_count}")
    print(f"  Validation: {val_count}")
    print(f"  Test: {test_count}")
else:
    print(f"  NOT FOUND: {SPLIT_MANIFEST}")

# =============================================================================
# TASK 2: TFLite Conversion Feasibility
# =============================================================================
print("\n[Task 2] TFLite Conversion Feasibility")
print("-" * 70)

# Check if TFLite interpreter is available
try:
    import tensorflow as tf
    print(f"  TensorFlow version: {tf.__version__}")
    tflite_available = True
except ImportError:
    print(f"  TensorFlow/TFLite NOT available")
    tflite_available = False

if tflite_available:
    # Try to load existing TFLite models
    if TFLITE_FP32.exists():
        print(f"\n  Loading TFLite FP32 model...")
        try:
            interpreter_fp32 = tf.lite.Interpreter(model_path=str(TFLITE_FP32))
            interpreter_fp32.allocate_tensors()
            
            input_details = interpreter_fp32.get_input_details()
            output_details = interpreter_fp32.get_output_details()
            
            print(f"    [OK] Loaded successfully")
            print(f"    Inputs: {len(input_details)}")
            for i, inp in enumerate(input_details):
                print(f"      Input {i}: {inp['name']}, shape={inp['shape']}, dtype={inp['dtype']}")
            print(f"    Outputs: {len(output_details)}")
            for i, out in enumerate(output_details):
                print(f"      Output {i}: {out['name']}, shape={out['shape']}, dtype={out['dtype']}")
        except Exception as e:
            print(f"    [ERROR] Failed to load: {e}")
    
    if TFLITE_INT8.exists():
        print(f"\n  Loading TFLite INT8 model...")
        try:
            interpreter_int8 = tf.lite.Interpreter(model_path=str(TFLITE_INT8))
            interpreter_int8.allocate_tensors()
            
            input_details = interpreter_int8.get_input_details()
            output_details = interpreter_int8.get_output_details()
            
            print(f"    [OK] Loaded successfully")
            print(f"    Inputs: {len(input_details)}")
            for i, inp in enumerate(input_details):
                print(f"      Input {i}: {inp['name']}, shape={inp['shape']}, dtype={inp['dtype']}")
                if 'quantization' in inp:
                    q = inp['quantization']
                    print(f"        Scale: {q['scale']}, Zero point: {q['zero_point']}")
            print(f"    Outputs: {len(output_details)}")
            for i, out in enumerate(output_details):
                print(f"      Output {i}: {out['name']}, shape={out['shape']}, dtype={out['dtype']}")
                if 'quantization' in out:
                    q = out['quantization']
                    print(f"        Scale: {q['scale']}, Zero point: {q['zero_point']}")
        except Exception as e:
            print(f"    [ERROR] Failed to load: {e}")

# =============================================================================
# TASK 3: Operator Compatibility Audit
# =============================================================================
print("\n[Task 3] Operator Compatibility Audit")
print("-" * 70)

if tflite_available and TFLITE_INT8.exists():
    print(f"\n  Inspecting TFLite INT8 model operators...")
    try:
        # Use flatbuffer inspection
        from tflite_support import flatbuffers
        import tflite.Model
        
        with open(TFLITE_INT8, 'rb') as f:
            model_data = f.read()
        
        model = tflite.Model.Model.GetRootAsModel(model_data, 0)
        
        print(f"  Description: {model.Description().decode('utf-8') if model.Description() else 'N/A'}")
        print(f"  Version: {model.Version()}")
        
        subgraphs = model.Subgraphs()
        if subgraphs and subgraphs.Length() > 0:
            subgraph = subgraphs[0]
            operators = subgraph.Operators()
            if operators:
                print(f"  Operator count: {operators.Length()}")
                
                op_codes = model.OperatorCodes()
                op_types = {}
                
                for i in range(operators.Length()):
                    op = operators[i]
                    op_code_index = op.OpcodeIndex()
                    if op_code_index < op_codes.Length():
                        op_code = op_codes[op_code_index]
                        op_type = op_code.BuiltinCode()
                        op_type_name = tflite.SchemaBuiltinCode.BuiltinCodeName(op_type)
                        op_types[op_type_name] = op_types.get(op_type_name, 0) + 1
                
                print(f"\n  Operator types:")
                for op_type, count in sorted(op_types.items()):
                    print(f"    {op_type}: {count}")
    except Exception as e:
        print(f"  [ERROR] Failed to inspect operators: {e}")
        import traceback
        traceback.print_exc()

# =============================================================================
# TASK 4: PC Numerical Validation
# =============================================================================
print("\n[Task 4] PC Numerical Validation")
print("-" * 70)

# Load PyTorch model
print(f"\n  Loading PyTorch model...")
import torchvision.models as models
checkpoint = torch.load(CHECKPOINT_PATH, map_location='cpu')
pytorch_model = models.mobilenet_v3_small(num_classes=NUM_CLASSES)
pytorch_model.load_state_dict(checkpoint['model_state_dict'], strict=True)
pytorch_model.eval()
print(f"  [OK] PyTorch model loaded")

# Create validation dataset
print(f"\n  Creating validation dataset...")
transform = transforms.Compose([
    transforms.Resize((INPUT_SIZE, INPUT_SIZE)),
    transforms.ToTensor(),
    transforms.Normalize(mean=MEAN, std=STD)
])

class ValidationDataset(Dataset):
    def __init__(self, split_name, data_root, manifest, transform=None):
        self.data_root = Path(data_root)
        self.transform = transform
        self.samples = []
        
        filtered_data = [row for row in manifest if row['split'] == split_name]
        for row in filtered_data:
            class_name = row['class_name']
            filename = row['filename']
            img_path = self.data_root / split_name / class_name / filename
            if img_path.exists():
                self.samples.append({
                    'path': img_path,
                    'label': int(row['label']),
                    'class_name': class_name
                })
    
    def __len__(self):
        return len(self.samples)
    
    def __getitem__(self, idx):
        sample = self.samples[idx]
        img = Image.open(sample['path']).convert('RGB')
        if self.transform:
            img = self.transform(img)
        return img, sample['label'], sample['class_name']

val_dataset = ValidationDataset('val', DATASET_ROOT, split_data, transform)
print(f"  [OK] Loaded {len(val_dataset)} validation images")

# Evaluate PyTorch on a subset for comparison
print(f"\n  Evaluating PyTorch on first 50 validation images...")
pytorch_preds = []
pytorch_labels = []

with torch.no_grad():
    for i in range(min(50, len(val_dataset))):
        img, label, _ = val_dataset[i]
        input_tensor = img.unsqueeze(0)
        output = pytorch_model(input_tensor)
        pred = int(np.argmax(output.numpy()[0]))
        pytorch_preds.append(pred)
        pytorch_labels.append(label)

pytorch_accuracy = sum(1 for p, l in zip(pytorch_preds, pytorch_labels) if p == l) / len(pytorch_preds)
print(f"  PyTorch accuracy (50 images): {pytorch_accuracy:.4f}")

# Evaluate TFLite INT8 if available
if tflite_available and TFLITE_INT8.exists():
    print(f"\n  Evaluating TFLite INT8 on first 50 validation images...")
    
    interpreter = tf.lite.Interpreter(model_path=str(TFLITE_INT8))
    interpreter.allocate_tensors()
    
    input_details = interpreter.get_input_details()
    output_details = interpreter.get_output_details()
    
    tflite_preds = []
    
    for i in range(min(50, len(val_dataset))):
        img, label, _ = val_dataset[i]
        
        # TFLite expects float32 input for INT8 models (it handles quantization internally)
        # or we need to manually quantize based on the model's quantization parameters
        input_data = img.unsqueeze(0).numpy().astype(np.float32)
        
        interpreter.set_tensor(input_details[0]['index'], input_data)
        interpreter.invoke()
        output_data = interpreter.get_tensor(output_details[0]['index'])
        
        pred = int(np.argmax(output_data[0]))
        tflite_preds.append(pred)
    
    tflite_accuracy = sum(1 for p, l in zip(tflite_preds, pytorch_labels) if p == l) / len(tflite_preds)
    print(f"  TFLite INT8 accuracy (50 images): {tflite_accuracy:.4f}")
    
    # Prediction agreement
    agreement = sum(1 for p, py in zip(tflite_preds, pytorch_preds) if p == py) / len(tflite_preds)
    print(f"  Prediction agreement with PyTorch: {agreement:.4f}")

# =============================================================================
# TASK 5: ESP32-S3 Resource Feasibility
# =============================================================================
print("\n[Task 5] ESP32-S3 Resource Feasibility")
print("-" * 70)

print(f"\n  Hardware Specifications:")
print(f"    Controller: ESP32-S3 CAM MB0184")
print(f"    Flash: 16 MB")
print(f"    PSRAM: 8 MB")
print(f"    Camera: OV3660")

if TFLITE_INT8.exists():
    model_size_mb = TFLITE_INT8.stat().st_size / 1024 / 1024
    print(f"\n  Model Storage:")
    print(f"    TFLite INT8 model size: {model_size_mb:.2f} MB")
    print(f"    Flash available after model: {16 - model_size_mb:.2f} MB")
    print(f"    Status: {'✅ FITS' if model_size_mb < 14 else '❌ TOO LARGE'}")
    
    # Estimate tensor arena (typically 2-4x model size for complex models)
    estimated_arena_kb = model_size_mb * 1024 * 2  # Conservative estimate
    print(f"\n  Memory Estimates:")
    print(f"    Estimated tensor arena: {estimated_arena_kb:.0f} KB")
    print(f"    PSRAM available: 8192 KB")
    print(f"    Status: {'✅ FITS' if estimated_arena_kb < 6000 else '⚠️ TIGHT'}")
    
    print(f"\n  Latency Estimate:")
    print(f"    NOTE: This is an estimate. Actual performance depends on:")
    print(f"    - TFLite Micro kernel optimizations")
    print(f"    - PSRAM access speed")
    print(f"    - CPU frequency (typically 160-240 MHz)")
    print(f"    Typical MobileNetV3-Small INT8 on ESP32-S3: 200-500 ms")

# =============================================================================
# TASK 6: Isolated Deployment Preparation
# =============================================================================
print("\n[Task 6] Isolated Deployment Preparation")
print("-" * 70)

tflite_test_dir = PROJECT_ROOT / "firmware/esp32/tflite_micro_test"
print(f"\n  Target directory: {tflite_test_dir}")
print(f"  Status: Will create after feasibility confirmed")

print(f"\n  Planned components:")
print(f"    - TFLite Micro library integration")
print(f"    - Model loader (from SD card)")
print(f"    - Single inference test")
print(f"    - Memory usage reporting")
print(f"    - Inference timing")

# =============================================================================
# Summary
# =============================================================================
print("\n" + "=" * 70)
print("AUDIT SUMMARY")
print("=" * 70)

print(f"\nKey Findings:")
print(f"  PyTorch checkpoint: {'✅ FOUND' if CHECKPOINT_PATH.exists() else '❌ NOT FOUND'}")
print(f"  ONNX model: {'✅ FOUND' if ONNX_PATH.exists() else '❌ NOT FOUND'}")
print(f"  TFLite FP32 model: {'✅ FOUND' if TFLITE_FP32.exists() else '❌ NOT FOUND'}")
print(f"  TFLite INT8 model: {'✅ FOUND' if TFLITE_INT8.exists() else '❌ NOT FOUND'}")
print(f"  TensorFlow/TFLite: {'✅ AVAILABLE' if tflite_available else '❌ NOT AVAILABLE'}")

if tflite_available and TFLITE_INT8.exists():
    print(f"\n  Validation Results (50 images):")
    print(f"    PyTorch accuracy: {pytorch_accuracy:.4f}")
    print(f"    TFLite INT8 accuracy: {tflite_accuracy:.4f}")
    print(f"    Prediction agreement: {agreement:.4f}")
    
    print(f"\n  Resource Estimates:")
    print(f"    Model size: {model_size_mb:.2f} MB")
    print(f"    Estimated tensor arena: {estimated_arena_kb:.0f} KB")
    
    print(f"\n  Preliminary Recommendation:")
    if tflite_accuracy > 0.85 and agreement > 0.90 and model_size_mb < 14:
        print(f"    ✅ GO - TFLite Micro appears viable")
    else:
        print(f"    ⚠️ CAUTION - Investigate accuracy drop if significant")
else:
    print(f"\n  Cannot complete validation - TensorFlow/TFLite not available")

print(f"\nNext step: Generate comprehensive PHASE_7C_TFLITE_MICRO_FEASIBILITY_REPORT.md")
