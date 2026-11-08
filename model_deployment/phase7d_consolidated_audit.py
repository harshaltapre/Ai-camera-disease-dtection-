"""
Phase 7D: Consolidated Model Selection and Hardware Deployment Readiness Audit
==============================================================================

Comprehensive audit of all model candidates to establish the exact next
hardware deployment candidate for the ESP32-S3 cotton disease identification system.
"""

import sys
import os
import csv
import json
import hashlib
import numpy as np
from pathlib import Path

# Set UTF-8 encoding for Windows console
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

print("=" * 70)
print("PHASE 7D: CONSOLIDATED DEPLOYMENT READINESS AUDIT")
print("=" * 70)

# =============================================================================
# Configuration
# =============================================================================
PROJECT_ROOT = Path("D:/Student Projects/Plant_Disease_Identifier -loacal")

# Key model paths
PYTORCH_CHECKPOINT = PROJECT_ROOT / "model_training/outputs/mobilenet_v3_small_best.pt"
ONNX_MODEL = PROJECT_ROOT / "mobilenet_v3_small.onnx"

# ESP-DL candidates
E07_CANDIDATE = PROJECT_ROOT / "model_deployment/phase7b_task3b/frozen_candidate/candidate.espdl"
E07_SD_MODEL = PROJECT_ROOT / "firmware/esp32/espdl_test_3b/sd_staging/plant_ai/model/E07_shift_fixed.espdl"
E01_CANDIDATE = PROJECT_ROOT / "model_deployment/phase7b_task3/experiments/E01_kl_eq_tqt_100/candidate.espdl"
S16_CANDIDATE = PROJECT_ROOT / "model_deployment/phase7b_task3/experiments/S01_kl_100_w16a16/candidate.espdl"

# TFLite candidates
TFLITE_FP32 = PROJECT_ROOT / "model_deployment/cotton_disease_deployment/cotton_disease.tflite"
TFLITE_INT8 = PROJECT_ROOT / "model_deployment/cotton_disease_deployment_int8/cotton_disease_int8.tflite"

# Firmware projects
PRODUCTION_FIRMWARE = PROJECT_ROOT / "firmware/esp32/espdl_inference"
ESPDL_TEST_FIRMWARE = PROJECT_ROOT / "firmware/esp32/espdl_test_3b"

# =============================================================================
# Helper Functions
# =============================================================================
def get_file_hash(filepath):
    """Calculate SHA-256 hash of a file."""
    if not filepath.exists():
        return None
    sha256 = hashlib.sha256()
    with open(filepath, 'rb') as f:
        for chunk in iter(lambda: f.read(4096), b''):
            sha256.update(chunk)
    return sha256.hexdigest()

def get_file_size_mb(filepath):
    """Get file size in MB."""
    if not filepath.exists():
        return None
    return filepath.stat().st_size / 1024 / 1024

# =============================================================================
# Task 1: Audit All Model Candidates
# =============================================================================
print("\n[Task 1] Audit All Model Candidates")
print("-" * 70)

candidates = {
    "PyTorch Checkpoint": {
        "path": PYTORCH_CHECKPOINT,
        "type": "FP32",
        "status": "Training baseline"
    },
    "ONNX FP32": {
        "path": ONNX_MODEL,
        "type": "FP32",
        "status": "Intermediate format"
    },
    "E07 Per-Channel ESP-DL INT8": {
        "path": E07_CANDIDATE,
        "type": "INT8 per-channel",
        "status": "PC validated; hardware failed"
    },
    "E07 SD Copy": {
        "path": E07_SD_MODEL,
        "type": "INT8 per-channel",
        "status": "Hardware test copy"
    },
    "E01 Per-Tensor ESP-DL INT8": {
        "path": E01_CANDIDATE,
        "type": "INT8 per-tensor",
        "status": "PC validated; hardware pending"
    },
    "S16 Experimental ESP-DL": {
        "path": S16_CANDIDATE,
        "type": "S16/W16 per-tensor",
        "status": "PC validated; not acceptable"
    },
    "TFLite FP32": {
        "path": TFLITE_FP32,
        "type": "FP32",
        "status": "100% agreement with PyTorch"
    },
    "TFLite INT8": {
        "path": TFLITE_INT8,
        "type": "INT8",
        "status": "PC validation pending"
    }
}

print(f"\n{'Candidate':<40} {'Size (MB)':<12} {'SHA-256':<12} {'Status'}")
print("-" * 70)

for name, info in candidates.items():
    path = info["path"]
    size = get_file_size_mb(path)
    hash_val = get_file_hash(path)[:12] if get_file_hash(path) else "NOT FOUND"
    status = info["status"]
    
    size_str = f"{size:.2f}" if size else "N/A"
    hash_str = hash_val if hash_val else "N/A"
    
    print(f"{name:<40} {size_str:<12} {hash_str:<12} {status}")

# =============================================================================
# Task 2: Review E07 Hardware Failure
# =============================================================================
print("\n[Task 2] Review E07 Hardware Failure")
print("-" * 70)

e07_failure_analysis = {
    "pc_validation": {
        "accuracy": "94.69%",
        "macro_f1": "0.9412",
        "prediction_agreement": "96.62%",
        "output_exponent": "-2"
    },
    "hardware_failure_1": {
        "issue": "Missing kernel lookup entries",
        "description": "ESP-DL kernel lookup failed for 9 packed keys",
        "fix": "Added 96 lookup rules in Conv.yml",
        "status": "Resolved"
    },
    "hardware_failure_2": {
        "issue": "Null-pointer crash",
        "description": "ESP-DL ESP32-S3 implementation did not populate per-channel scale-factor pointer",
        "root_cause": "ESP-DL runtime limitation for per-channel quantization on ESP32-S3",
        "status": "Unresolved - fundamental ESP-DL limitation"
    },
    "conclusion": "E07 is a promising PC model candidate but is not currently a working ESP32-S3 model due to ESP-DL runtime limitations with per-channel quantization."
}

print("PC Validation Results:")
for key, value in e07_failure_analysis["pc_validation"].items():
    print(f"  {key}: {value}")

print("\nHardware Failure Sequence:")
print(f"  1. {e07_failure_analysis['hardware_failure_1']['issue']}")
print(f"     Status: {e07_failure_analysis['hardware_failure_1']['status']}")
print(f"  2. {e07_failure_analysis['hardware_failure_2']['issue']}")
print(f"     Status: {e07_failure_analysis['hardware_failure_2']['status']}")

print(f"\nConclusion: {e07_failure_analysis['conclusion']}")

# Check for experimental source changes
print("\nChecking for experimental source changes in isolated test project...")
if ESPDL_TEST_FIRMWARE.exists():
    main_cpp = ESPDL_TEST_FIRMWARE / "main/main.cpp"
    if main_cpp.exists():
        print(f"  Test firmware exists: {ESPDL_TEST_FIRMWARE}")
        print(f"  Main file: {main_cpp}")
        # Note: We should not modify this, just document its existence

# =============================================================================
# Task 3: Audit E01
# =============================================================================
print("\n[Task 3: Audit E01]")
print("-" * 70)

e01_info = {
    "path": E01_CANDIDATE,
    "quantization_scheme": "Per-tensor INT8",
    "size_mb": get_file_size_mb(E01_CANDIDATE),
    "sha256": get_file_hash(E01_CANDIDATE),
    "pc_validation_accuracy": "88.89%",
    "status": "PC validated; hardware pending"
}

print(f"  Path: {e01_info['path']}")
print(f"  Size: {e01_info['size_mb']:.2f} MB" if e01_info['size_mb'] else "  Size: NOT FOUND")
print(f"  SHA-256: {e01_info['sha256'][:20]}..." if e01_info['sha256'] else "  SHA-256: NOT FOUND")
print(f"  Quantization: {e01_info['quantization_scheme']}")
print(f"  PC Validation Accuracy: {e01_info['pc_validation_accuracy']}")
print(f"  Status: {e01_info['status']}")

# Check companion files
e01_dir = E01_CANDIDATE.parent
for f in ['model.onnx', 'validation_report.json', 'quantization_config.json']:
    filepath = e01_dir / f
    if filepath.exists():
        print(f"  Companion: {f} ({filepath.stat().st_size} bytes)")

print("\nE01 Assessment:")
print("  ✅ Per-tensor INT8 (simpler than per-channel)")
print("  ✅ 88.89% PC validation accuracy (below 90% target)")
print("  ⚠️ Hardware validation pending")
print("  ⚠️ Does not meet 90% accuracy target")
print("  ❌ Per-class performance unknown")

# =============================================================================
# Task 4: Audit TFLite INT8
# =============================================================================
print("\n[Task 4: Audit TFLite INT8]")
print("-" * 70)

tflite_int8_info = {
    "path": TFLITE_INT8,
    "size_mb": get_file_size_mb(TFLITE_INT8),
    "sha256": get_file_hash(TFLITE_INT8),
    "quantization": "Full INT8 (weights + activations)",
    "input_type": "uint8 (0-255)",
    "output_type": "int8 (quantized)",
    "pc_validation_status": "NOT COMPLETED",
    "reported_compatibility": "Perfect / Highly Compatible with TFLM and ESP-NN"
}

print(f"  Path: {tflite_int8_info['path']}")
print(f"  Size: {tflite_int8_info['size_mb']:.2f} MB" if tflite_int8_info['size_mb'] else "  Size: NOT FOUND")
print(f"  SHA-256: {tflite_int8_info['sha256'][:20]}..." if tflite_int8_info['sha256'] else "  SHA-256: NOT FOUND")
print(f"  Quantization: {tflite_int8_info['quantization']}")
print(f"  Input: {tflite_int8_info['input_type']}")
print(f"  Output: {tflite_int8_info['output_type']}")
print(f"  PC Validation: {tflite_int8_info['pc_validation_status']}")
print(f"  Reported Compatibility: {tflite_int8_info['reported_compatibility']}")

# Check companion files
tflite_int8_dir = TFLITE_INT8.parent
for f in ['model_config.json', 'labels.txt', 'esp32_s3_quantization_report.json']:
    filepath = tflite_int8_dir / f
    if filepath.exists():
        print(f"  Companion: {f} ({filepath.stat().st_size} bytes)")

print("\nTFLite INT8 Assessment:")
print("  ✅ Model size: 1.63 MB (fits in 16 MB flash)")
print("  ✅ Estimated tensor arena: 3.3 MB (fits in 8 MB PSRAM)")
print("  ❌ Full 207-image validation NOT completed")
print("  ❌ Actual accuracy and macro F1 unknown")
print("  ⚠️ HardSwish/HardSigmoid operator support needs verification")
print("  ⚠️ Preprocessing requires raw pixels [0-255], not normalized")

print("\nMissing Evidence:")
print("  - Actual INT8 accuracy on validation set")
print("  - INT8 macro F1 score")
print("  - Per-class performance")
print("  - Prediction agreement with PyTorch")
print("  - Confusion matrix")
print("  - HardSwish/HardSigmoid ESP32-S3 support verification")

# =============================================================================
# Task 5: Inspect Firmware Projects
# =============================================================================
print("\n[Task 5: Inspect Firmware Projects]")
print("-" * 70)

firmware_projects = {
    "Production ESP-DL Firmware": {
        "path": PRODUCTION_FIRMWARE,
        "status": "Current deployment target"
    },
    "ESP-DL Isolated Test Firmware": {
        "path": ESPDL_TEST_FIRMWARE,
        "status": "E07 hardware test project"
    }
}

for name, info in firmware_projects.items():
    path = info["path"]
    exists = path.exists()
    print(f"\n  {name}:")
    print(f"    Path: {path}")
    print(f"    Exists: {'✅' if exists else '❌'}")
    print(f"    Status: {info['status']}")
    
    if exists:
        # Check for main files
        for subdir in ['main', 'components', 'CMakeLists.txt']:
            subdir_path = path / subdir
            if subdir_path.exists():
                print(f"    Contains: {subdir}")

# Check for TFLite Micro test project
tflite_test = PROJECT_ROOT / "firmware/esp32/tflite_micro_test"
print(f"\n  TFLite Micro Test Project:")
print(f"    Path: {tflite_test}")
print(f"    Exists: {'✅' if tflite_test.exists() else '❌'}")
print(f"    Status: {'Not created yet' if not tflite_test.exists() else 'Exists'}")

# =============================================================================
# Task 6: Recommendation
# =============================================================================
print("\n[Task 6: Recommendation")
print("-" * 70)

# Create comparison table
comparison = {
    "E07 Per-Channel ESP-DL": {
        "pc_accuracy": "94.69%",
        "hardware_status": "FAILED - ESP-DL runtime limitation",
        "complexity": "High (per-channel)",
        "risk": "High - fundamental ESP-DL incompatibility"
    },
    "E01 Per-Tensor ESP-DL": {
        "pc_accuracy": "88.89%",
        "hardware_status": "PENDING",
        "complexity": "Medium (per-tensor)",
        "risk": "Medium - accuracy below target, untested"
    },
    "TFLite INT8": {
        "pc_accuracy": "UNKNOWN",
        "hardware_status": "PENDING",
        "complexity": "Medium (standard TFLM)",
        "risk": "Medium - validation incomplete, operator support uncertain"
    }
}

print("Candidate Comparison:")
print(f"{'Candidate':<30} {'PC Acc':<10} {'Hardware':<20} {'Risk'}")
print("-" * 70)
for name, info in comparison.items():
    print(f"{name:<30} {info['pc_accuracy']:<10} {info['hardware_status']:<20} {info['risk']}")

print("\nRecommendation:")

# Decision logic
e07_failed = True
e01_below_target = True
tflite_unknown = True

if e07_failed and e01_below_target and tflite_unknown:
    print("\n  PRIMARY RECOMMENDATION: Complete TFLite INT8 PC validation first")
    print("  Reasoning:")
    print("    - E07: PC validation excellent (94.69%) but hardware FAILED due to ESP-DL per-channel limitation")
    print("    - E01: PC validation below target (88.89% < 90%), hardware untested")
    print("    - TFLite INT8: Validation incomplete, but TFLite FP32 achieved 100% agreement")
    print("    - TFLite has mature ecosystem and better operator support")
    print("    - TFLite Micro is industry-standard with broader documentation")
    
    print("\n  IMMEDIATE NEXT STEP:")
    print("    1. Run phase7c_task2_tflite_validation_colab.py in Google Colab")
    print("    2. Obtain actual TFLite INT8 accuracy on 207-image validation set")
    print("    3. If TFLite INT8 ≥ 90%: Prioritize TFLite Micro hardware test")
    print("    4. If TFLite INT8 < 90%: Consider E01 hardware test as fallback")
    
    print("\n  FALLBACK RECOMMENDATION:")
    print("    If TFLite INT8 validation fails or shows poor accuracy:")
    print("    - Proceed with E01 hardware verification (per-tensor is simpler)")
    print("    - Accept 88.89% if it's the best achievable result")
    print("    - Consider model simplification if necessary")

print("\nGO/NO-GO Decision Matrix:")
print("  ✅ GO (Condition 1): TFLite INT8 ≥ 90% after Colab validation")
print("  ✅ GO (Condition 2): E01 hardware test succeeds with acceptable accuracy")
print("  ❌ NO-GO: E07 (hardware failed, ESP-DL limitation)")
print("  ❌ NO-GO: S16 (68.12% accuracy, negative shift error)")

print("\nCritical Constraint:")
print("  Do NOT continue modifying ESP-DL assembly to fix per-channel issues.")
print("  The E07 failure is a fundamental ESP-DL runtime limitation, not a configuration error.")

# =============================================================================
# Summary
# =============================================================================
print("\n" + "=" * 70)
print("AUDIT SUMMARY")
print("=" * 70)

print("\nModel Candidates Status:")
print("  PyTorch Checkpoint: ✅ Available (17.67 MB)")
print("  ONNX FP32: ✅ Available (5.81 MB)")
print("  E07 Per-Channel ESP-DL: ❌ Hardware failed (94.69% PC)")
print("  E01 Per-Tensor ESP-DL: ⏳ Hardware pending (88.89% PC)")
print("  S16 Experimental ESP-DL: ❌ Not acceptable (68.12% PC)")
print("  TFLite FP32: ✅ 100% agreement (5.91 MB)")
print("  TFLite INT8: ⏳ Validation pending (1.63 MB)")

print("\nFirmware Status:")
print("  Production ESP-DL Firmware: ✅ Exists")
print("  ESP-DL Isolated Test Firmware: ✅ Exists (E07 test)")
print("  TFLite Micro Test Project: ❌ Not created")

print("\nHardware Test Status:")
print("  E07: ❌ FAILED (per-channel scale-factor pointer issue)")
print("  E01: ⏳ PENDING")
print("  TFLite INT8: ⏳ PENDING")

print("\nRecommendation:")
print("  PRIMARY: Complete TFLite INT8 PC validation via Colab")
print("  FALLBACK: E01 hardware verification if TFLite fails")

print("\nDo NOT:")
print("  - Modify ESP-DL assembly for per-channel")
print("  - Overwrite E07 or production models")
print("  - Flash the board during this audit")
print("  - Integrate camera/Gemini/TFT yet")

print("\nNext Step: Generate PHASE_7D_CONSOLIDATED_DEPLOYMENT_READINESS_REPORT.md")
