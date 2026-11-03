"""
PC vs ESP32 Preprocessing Validation
=====================================

Compares ESP32-generated preprocessing outputs against an independent PC reference
implementation to verify the preprocessing pipeline is correctly implemented.

Inputs (from microSD card):
- phase62_source.jpg: Original JPEG captured by OV3660
- phase62_tensor_int8.bin: ESP32-generated INT8 tensor (NHWC, 224x224x3)
- phase62_resized_rgb.bin: ESP32-generated RGB888 resized image (224x224x3)
- phase62_stats.txt: ESP32 timing and statistics

Output:
- Validation report comparing PC and ESP32 outputs
"""

import numpy as np
from PIL import Image
import hashlib
import struct
from pathlib import Path
from typing import Tuple, Dict, Any
import sys

# Configuration (must match ESP32 preprocessing exactly)
INPUT_WIDTH = 224
INPUT_HEIGHT = 224
INPUT_CHANNELS = 3
INPUT_ELEMENTS = INPUT_WIDTH * INPUT_HEIGHT * INPUT_CHANNELS

# ImageNet normalization constants (RGB order, torchvision)
MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float64)
STD = np.array([0.229, 0.224, 0.225], dtype=np.float64)

# Quantization parameters (from ESP-DL model metadata)
INPUT_EXPONENT = -6
INPUT_ZERO_POINT = 0


def fnv1a_hash(data: bytes) -> int:
    """FNV-1a 32-bit hash (matches ESP32 implementation)."""
    hash_val = 2166136261
    for byte in data:
        hash_val ^= byte
        hash_val *= 16777619
        hash_val &= 0xFFFFFFFF
    return hash_val


def sha256_hash(data: bytes) -> str:
    """SHA-256 hash for detailed comparison."""
    return hashlib.sha256(data).hexdigest()


def load_binary_file(path: Path) -> bytes:
    """Load binary file."""
    with open(path, 'rb') as f:
        return f.read()


def load_int8_tensor(path: Path, shape: Tuple[int, ...]) -> np.ndarray:
    """Load INT8 tensor from binary file."""
    data = load_binary_file(path)
    tensor = np.frombuffer(data, dtype=np.int8)
    return tensor.reshape(shape)


def load_rgb888_tensor(path: Path, shape: Tuple[int, ...]) -> np.ndarray:
    """Load RGB888 tensor from binary file."""
    data = load_binary_file(path)
    tensor = np.frombuffer(data, dtype=np.uint8)
    return tensor.reshape(shape)


def parse_stats_file(path: Path) -> Dict[str, Any]:
    """Parse ESP32 stats file."""
    stats = {}
    with open(path, 'r') as f:
        for line in f:
            line = line.strip()
            if '=' in line and not line.startswith('#'):
                key, value = line.split('=', 1)
                stats[key.strip()] = value.strip()
    return stats


def pc_preprocessing_pipeline(jpeg_path: Path) -> Tuple[np.ndarray, np.ndarray]:
    """
    PC reference preprocessing pipeline matching ESP32 implementation:
    1. JPEG decode to RGB888
    2. Pillow bilinear resize (antialiased) to 224x224
    3. ImageNet normalization
    4. INT8 quantization with exponent -6, zero_point 0
    """
    # Step 1: Load JPEG and decode to RGB
    img = Image.open(jpeg_path)
    img_rgb = img.convert('RGB')
    original_size = img_rgb.size

    # Step 2: Resize using Pillow's antialiased bilinear (matches torchvision)
    img_resized = img_rgb.resize((INPUT_WIDTH, INPUT_HEIGHT), Image.Resampling.BILINEAR)
    rgb_tensor = np.array(img_resized, dtype=np.uint8)  # HWC, RGB

    # Step 3: Convert to float [0, 1]
    rgb_float = rgb_tensor.astype(np.float64) / 255.0

    # Step 4: Apply ImageNet normalization
    normalized = (rgb_float - MEAN) / STD

    # Step 5: Quantize to INT8
    scale = 2.0 ** INPUT_EXPONENT
    quantized = np.floor(normalized / scale + INPUT_ZERO_POINT + 0.5)
    quantized = np.clip(quantized, -128, 127)
    int8_tensor = quantized.astype(np.int8)

    return rgb_tensor, int8_tensor


def compare_tensors(pc_tensor: np.ndarray,
                   esp32_tensor: np.ndarray,
                   name: str) -> Dict[str, Any]:
    """Compare PC and ESP32 tensors with detailed metrics."""
    if pc_tensor.shape != esp32_tensor.shape:
        return {
            'error': f'Shape mismatch: PC {pc_tensor.shape} vs ESP32 {esp32_tensor.shape}'
        }

    if pc_tensor.dtype != esp32_tensor.dtype:
        return {
            'error': f'Dtype mismatch: PC {pc_tensor.dtype} vs ESP32 {esp32_tensor.dtype}'
        }

    # Flatten for comparison
    pc_flat = pc_tensor.flatten()
    esp32_flat = esp32_tensor.flatten()

    # Statistics
    pc_stats = {
        'min': int(pc_flat.min()),
        'max': int(pc_flat.max()),
        'mean': float(pc_flat.mean()),
        'std': float(pc_flat.std())
    }

    esp32_stats = {
        'min': int(esp32_flat.min()),
        'max': int(esp32_flat.max()),
        'mean': float(esp32_flat.mean()),
        'std': float(esp32_flat.std())
    }

    # Differences
    diff = pc_flat.astype(np.int16) - esp32_flat.astype(np.int16)
    mse = float(np.mean(diff.astype(np.float64) ** 2))
    mae = float(np.mean(np.abs(diff.astype(np.float64))))
    max_abs_error = int(np.max(np.abs(diff)))

    # Exact match
    exact_matches = np.sum(pc_flat == esp32_flat)
    exact_match_pct = 100.0 * exact_matches / len(pc_flat)

    # Hashes
    pc_bytes = pc_tensor.tobytes()
    esp32_bytes = esp32_tensor.tobytes()
    pc_sha256 = sha256_hash(pc_bytes)
    esp32_sha256 = sha256_hash(esp32_bytes)
    pc_fnv1a = fnv1a_hash(pc_bytes)
    esp32_fnv1a = fnv1a_hash(esp32_bytes)

    return {
        'shape': pc_tensor.shape,
        'dtype': str(pc_tensor.dtype),
        'pc_stats': pc_stats,
        'esp32_stats': esp32_stats,
        'mse': mse,
        'mae': mae,
        'max_abs_error': max_abs_error,
        'exact_matches': int(exact_matches),
        'total_elements': int(len(pc_flat)),
        'exact_match_pct': exact_match_pct,
        'different_elements': int(len(pc_flat) - exact_matches),
        'pc_sha256': pc_sha256,
        'esp32_sha256': esp32_sha256,
        'sha256_match': pc_sha256 == esp32_sha256,
        'pc_fnv1a': f'0x{pc_fnv1a:08x}',
        'esp32_fnv1a': f'0x{esp32_fnv1a:08x}',
        'fnv1a_match': pc_fnv1a == esp32_fnv1a
    }


def generate_validation_report(
    jpeg_path: Path,
    esp32_tensor_path: Path,
    esp32_rgb_path: Path,
    esp32_stats_path: Path,
    output_path: Path
) -> str:
    """Generate validation report."""

    # Load ESP32 outputs
    esp32_tensor = load_int8_tensor(esp32_tensor_path, (INPUT_HEIGHT, INPUT_WIDTH, INPUT_CHANNELS))
    esp32_rgb = load_rgb888_tensor(esp32_rgb_path, (INPUT_HEIGHT, INPUT_WIDTH, INPUT_CHANNELS))
    esp32_stats = parse_stats_file(esp32_stats_path)

    # Run PC preprocessing
    pc_rgb, pc_tensor = pc_preprocessing_pipeline(jpeg_path)

    # Compare tensors
    rgb_comparison = compare_tensors(pc_rgb, esp32_rgb, "RGB888")
    tensor_comparison = compare_tensors(pc_tensor, esp32_tensor, "INT8")

    # Generate report
    report = f"""# Phase 6.2: PC vs ESP32 Preprocessing Validation

## Summary

**Date:** {Path(__file__).stat().st_mtime}
**JPEG Source:** {jpeg_path.name}
**ESP32 Tensor:** {esp32_tensor_path.name}
**ESP32 RGB:** {esp32_rgb_path.name}

## Configuration

- Input size: {INPUT_WIDTH}x{INPUT_HEIGHT}x{INPUT_CHANNELS}
- ImageNet mean: {MEAN.tolist()}
- ImageNet std: {STD.tolist()}
- Input exponent: {INPUT_EXPONENT}
- Input zero point: {INPUT_ZERO_POINT}
- Quantization formula: `floor(((v/255 - mean) / std) / 2^exponent + zero_point + 0.5)`

## ESP32 Statistics (from device)

"""

    for key, value in esp32_stats.items():
        report += f"- {key}: {value}\n"

    report += f"""
## RGB888 Comparison (224x224x3)

### PC Statistics
- Min: {rgb_comparison['pc_stats']['min']}
- Max: {rgb_comparison['pc_stats']['max']}
- Mean: {rgb_comparison['pc_stats']['mean']:.6f}
- Std: {rgb_comparison['pc_stats']['std']:.6f}

### ESP32 Statistics
- Min: {rgb_comparison['esp32_stats']['min']}
- Max: {rgb_comparison['esp32_stats']['max']}
- Mean: {rgb_comparison['esp32_stats']['mean']:.6f}
- Std: {rgb_comparison['esp32_stats']['std']:.6f}

### Comparison Metrics
- MSE: {rgb_comparison['mse']:.6f}
- MAE: {rgb_comparison['mae']:.6f}
- Max absolute error: {rgb_comparison['max_abs_error']}
- Exact matches: {rgb_comparison['exact_matches']} / {rgb_comparison['total_elements']} ({rgb_comparison['exact_match_pct']:.2f}%)
- Different elements: {rgb_comparison['different_elements']}
- SHA-256 match: {'YES' if rgb_comparison['sha256_match'] else 'NO'}
- FNV-1a match: {'YES' if rgb_comparison['fnv1a_match'] else 'NO'}
  - PC: {rgb_comparison['pc_fnv1a']}
  - ESP32: {rgb_comparison['esp32_fnv1a']}

"""

    if 'error' in rgb_comparison:
        report += f"### ERROR\n{rgb_comparison['error']}\n"

    report += f"""
## INT8 Tensor Comparison (224x224x3, NHWC)

### PC Statistics
- Min: {tensor_comparison['pc_stats']['min']}
- Max: {tensor_comparison['pc_stats']['max']}
- Mean: {tensor_comparison['pc_stats']['mean']:.6f}
- Std: {tensor_comparison['pc_stats']['std']:.6f}

### ESP32 Statistics
- Min: {tensor_comparison['esp32_stats']['min']}
- Max: {tensor_comparison['esp32_stats']['max']}
- Mean: {tensor_comparison['esp32_stats']['mean']:.6f}
- Std: {tensor_comparison['esp32_stats']['std']:.6f}

### Comparison Metrics
- MSE: {tensor_comparison['mse']:.6f}
- MAE: {tensor_comparison['mae']:.6f}
- Max absolute error: {tensor_comparison['max_abs_error']}
- Exact matches: {tensor_comparison['exact_matches']} / {tensor_comparison['total_elements']} ({tensor_comparison['exact_match_pct']:.2f}%)
- Different elements: {tensor_comparison['different_elements']}
- SHA-256 match: {'YES' if tensor_comparison['sha256_match'] else 'NO'}
- FNV-1a match: {'YES' if tensor_comparison['fnv1a_match'] else 'NO'}
  - PC: {tensor_comparison['pc_fnv1a']}
  - ESP32: {tensor_comparison['esp32_fnv1a']}

"""

    if 'error' in tensor_comparison:
        report += f"### ERROR\n{tensor_comparison['error']}\n"

    # Analysis
    report += """
## Analysis

### RGB888 Match
"""

    if rgb_comparison['sha256_match']:
        report += "[PASS] RGB tensors are bit-identical. Pillow resize on PC matches ESP32 implementation.\n"
    else:
        report += f"[FAIL] RGB tensors differ. Max error: {rgb_comparison['max_abs_error']}\n"
        report += "Possible causes:\n"
        report += "- Resize interpolation method differences\n"
        report += "- Rounding/clip differences in fixed-point implementation\n"
        report += "- Anti-aliasing filter parameter differences\n"

    report += """
### INT8 Tensor Match
"""

    if tensor_comparison['sha256_match']:
        report += "[PASS] INT8 tensors are bit-identical. Full preprocessing pipeline matches.\n"
    else:
        report += f"[FAIL] INT8 tensors differ. MSE: {tensor_comparison['mse']:.6f}\n"
        report += "Possible causes:\n"
        report += "- RGB differences propagated through quantization\n"
        report += "- Normalization constant differences\n"
        report += "- Quantization rounding/clip differences\n"

    # Final conclusion
    report += "\n## Conclusion\n\n"

    if tensor_comparison['sha256_match']:
        report += "[OVERALL: PASS]\n\n"
        report += "The ESP32 preprocessing pipeline produces bit-identical outputs to the PC reference implementation.\n"
        report += "The preprocessing is validated and ready for camera-to-model inference integration.\n"
    else:
        report += "[OVERALL: FAIL]\n\n"
        report += "The ESP32 preprocessing pipeline does not match the PC reference implementation.\n"
        report += "Investigation required to identify and fix the differences.\n"

    # Save report
    with open(output_path, 'w') as f:
        f.write(report)

    return report


def main():
    # Default paths (user should extract SD card files to this location)
    base_dir = Path(__file__).parent.parent / "esp32_validation"
    base_dir.mkdir(exist_ok=True)

    jpeg_path = base_dir / "phase62_source.jpg"
    esp32_tensor_path = base_dir / "phase62_tensor_int8.bin"
    esp32_rgb_path = base_dir / "phase62_resized_rgb.bin"
    esp32_stats_path = base_dir / "phase62_stats.txt"
    output_path = base_dir / "PHASE_6_2_PC_DEVICE_VALIDATION.md"

    # Check if files exist
    missing = []
    if not jpeg_path.exists():
        missing.append(jpeg_path)
    if not esp32_tensor_path.exists():
        missing.append(esp32_tensor_path)
    if not esp32_rgb_path.exists():
        missing.append(esp32_rgb_path)
    if not esp32_stats_path.exists():
        missing.append(esp32_stats_path)

    if missing:
        print("ERROR: Missing input files:")
        for path in missing:
            print(f"  - {path}")
        print(f"\nPlease extract the following files from the microSD card to:")
        print(f"  {base_dir}")
        sys.exit(1)

    print("Running PC vs ESP32 preprocessing validation...")
    print(f"Input directory: {base_dir}")

    report = generate_validation_report(
        jpeg_path,
        esp32_tensor_path,
        esp32_rgb_path,
        esp32_stats_path,
        output_path
    )

    print("\n" + "=" * 70)
    print(report)
    print("=" * 70)
    print(f"\nReport saved to: {output_path}")


if __name__ == "__main__":
    main()
