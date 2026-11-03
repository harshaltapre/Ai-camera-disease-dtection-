#!/usr/bin/env python3
"""Phase 6.2 reference and device comparison.

Builds two references for a fixed OV3660 JPEG:
  A. training-parity: torchvision Resize((224,224), BILINEAR) on a PIL image,
     ToTensor, ImageNet Normalize, per-tensor int8 quantization.
  B. firmware emulation: Pillow-compatible Q22 separable bilinear resize plus
     the exact per-channel LUT used on the ESP32-S3, in float64.

If --device-dir (or --tensor/--resized) is given, compares the device dumps
against both references and prints MSE / max-abs / exact-match statistics.

Usage:
  python phase62_reference.py --jpeg ov3660_800x600.jpg
  python phase62_reference.py --jpeg ov3660_800x600.jpg --device-dir /path/to/plant_ai/test
"""

import argparse
import json
import os
import sys

import numpy as np
from PIL import Image

INPUT_SIZE = 224
EXPONENT = -6
SCALE = 2.0 ** EXPONENT  # 0.015625
ZERO_POINT = 0
MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float64)
STD = np.array([0.229, 0.224, 0.225], dtype=np.float64)
Q22 = 1 << 22


def coeff_table(src, dst):
    """Pillow's precompute_coeffs for a triangle filter with antialiasing."""
    scale = float(src) / float(dst)
    filterscale = scale if scale > 1.0 else 1.0
    support = 1.0 * filterscale
    ss = 1.0 / filterscale
    table = []
    for i in range(dst):
        center = (i + 0.5) * scale
        lo = int(center - support + 0.5)
        hi = int(center + support + 0.5)
        lo = max(lo, 0)
        hi = min(hi, src)
        weights = []
        total = 0.0
        for x in range(lo, hi):
            offset = (x - center + 0.5) * ss
            w = 1.0 - abs(offset)
            if w < 0.0:
                w = 0.0
            weights.append(w)
            total += w
        if total != 0.0:
            weights = [w / total for w in weights]
        else:
            weights = [0.0] * len(weights)
        qweights = np.array([int(w * Q22 + 0.5) for w in weights], dtype=np.int64)
        table.append((lo, qweights))
    return table


def clip8_q22(acc):
    if acc <= 0:
        return 0
    if acc >= (255 << 22):
        return 255
    return (acc + (1 << 21)) >> 22


def resize_q22(rgb):
    """Separable antialiased bilinear resize, bit-compatible with the firmware."""
    src_h, src_w, _ = rgb.shape
    cx = coeff_table(src_w, INPUT_SIZE)
    cy = coeff_table(src_h, INPUT_SIZE)

    src = rgb.astype(np.int64)
    horizontal = np.zeros((src_h, INPUT_SIZE, 3), dtype=np.uint8)
    for x, (lo, weights) in enumerate(cx):
        seg = src[:, lo:lo + len(weights), :]
        acc = (seg * weights[None, :, None]).sum(axis=1)
        horizontal[:, x, :] = np.clip((acc + (1 << 21)) >> 22, 0, 255).astype(np.uint8)

    out = np.zeros((INPUT_SIZE, INPUT_SIZE, 3), dtype=np.uint8)
    hidx = horizontal.astype(np.int64)
    for y, (lo, weights) in enumerate(cy):
        seg = hidx[lo:lo + len(weights), :, :]
        acc = (seg * weights[:, None, None]).sum(axis=0)
        out[y, :, :] = np.clip((acc + (1 << 21)) >> 22, 0, 255).astype(np.uint8)
    return out


def quantize_lut(rgb):
    inv_scale = 2.0 ** (-EXPONENT)
    lut = np.zeros((3, 256), dtype=np.int64)
    for c in range(3):
        for v in range(256):
            pixel = float(v) / 255.0
            normalized = (pixel - MEAN[c]) / STD[c]
            q = int(np.floor(normalized * inv_scale + ZERO_POINT + 0.5))
            lut[c, v] = min(127, max(-128, q))
    out = np.empty((INPUT_SIZE, INPUT_SIZE, 3), dtype=np.int8)
    for c in range(3):
        out[:, :, c] = lut[c, rgb[:, :, c]]
    return out


def torchvision_reference(image):
    import torch
    from torchvision import transforms

    tf = transforms.Compose([
        transforms.Resize((INPUT_SIZE, INPUT_SIZE)),
        transforms.ToTensor(),
        transforms.Normalize(mean=MEAN.tolist(), std=STD.tolist()),
    ])
    x = tf(image)  # CHW float32
    q = torch.round(x / SCALE + ZERO_POINT).clamp(-128, 127).to(torch.int8)
    return q.permute(1, 2, 0).contiguous().numpy()


def fnv1a(data):
    h = 2166136261
    for b in np.asarray(data, dtype=np.uint8).tobytes():
        h ^= b
        h = (h * 16777619) & 0xFFFFFFFF
    return h


def compare(name, a, b):
    a = a.astype(np.int64)
    b = b.astype(np.int64)
    diff = a - b
    absdiff = np.abs(diff)
    mse = float(np.mean(diff.astype(np.float64) ** 2))
    return {
        "comparison": name,
        "exact_pct": 100.0 * float(np.mean(diff == 0)),
        "max_abs": int(absdiff.max()),
        "mean_abs": float(absdiff.mean()),
        "mse": mse,
        "mse_normalized": mse * (SCALE * SCALE),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--jpeg", required=True, help="800x600 OV3660 JPEG")
    ap.add_argument("--device-dir", help="directory containing phase62_*.bin dumps")
    ap.add_argument("--tensor", help="device int8 tensor dump")
    ap.add_argument("--resized", help="device resized RGB dump")
    ap.add_argument("--out-dir", default="phase62_pc", help="where to write expected files")
    args = ap.parse_args()

    image = Image.open(args.jpeg).convert("RGB")
    if image.size != (800, 600):
        print(f"WARNING: expected 800x600, got {image.size}", file=sys.stderr)

    rgb = np.asarray(image)
    resized = resize_q22(rgb)
    emu_q = quantize_lut(resized)
    ref_q = torchvision_reference(image)

    pil_resized = np.asarray(image.resize((INPUT_SIZE, INPUT_SIZE), Image.BILINEAR))
    pil_diff = np.abs(pil_resized.astype(np.int64) - resized.astype(np.int64))
    print(f"resize emulation vs Pillow: exact={100.0 * np.mean(pil_diff == 0):.4f}% "
          f"max_abs={int(pil_diff.max())}")

    os.makedirs(args.out_dir, exist_ok=True)
    resized.tofile(os.path.join(args.out_dir, "expected_resized_rgb.bin"))
    emu_q.tofile(os.path.join(args.out_dir, "expected_tensor_int8.bin"))

    summary = {
        "jpeg": os.path.abspath(args.jpeg),
        "jpeg_sha256_note": "record separately if needed",
        "decoded_size": list(image.size),
        "formula": "RGB -> antialiased bilinear (Q22) 224x224 -> "
                   "(v/255 - mean[c]) / std[c] / 2^-6 + 0 -> floor(x+0.5), clamp[-128,127], NHWC",
        "exponent": EXPONENT,
        "scale": SCALE,
        "zero_point": ZERO_POINT,
        "resize_emulation_vs_pillow": {
            "exact_pct": 100.0 * float(np.mean(pil_diff == 0)),
            "max_abs": int(pil_diff.max()),
        },
        "emulated_tensor": {
            "hash_fnv1a": fnv1a(emu_q),
            "min": int(emu_q.min()),
            "max": int(emu_q.max()),
            "mean": float(emu_q.astype(np.float64).mean()),
            "stddev": float(emu_q.astype(np.float64).std()),
            "pos127_pct": 100.0 * float(np.mean(emu_q == 127)),
            "neg128_pct": 100.0 * float(np.mean(emu_q == -128)),
        },
        "torchvision_tensor": {
            "hash_fnv1a": fnv1a(ref_q),
            "min": int(ref_q.min()),
            "max": int(ref_q.max()),
            "mean": float(ref_q.astype(np.float64).mean()),
        },
        "emulated_vs_torchvision": compare("emulated_vs_torchvision", emu_q, ref_q),
    }

    tensor_path = args.tensor
    resized_path = args.resized
    if args.device_dir:
        tensor_path = tensor_path or os.path.join(args.device_dir, "phase62_tensor_int8.bin")
        resized_path = resized_path or os.path.join(args.device_dir, "phase62_resized_rgb.bin")

    if tensor_path and os.path.exists(tensor_path):
        dev = np.fromfile(tensor_path, dtype=np.int8)
        if dev.size != INPUT_SIZE * INPUT_SIZE * 3:
            print(f"ERROR: tensor dump has {dev.size} bytes", file=sys.stderr)
            sys.exit(2)
        dev = dev.reshape(INPUT_SIZE, INPUT_SIZE, 3)
        summary["device_tensor"] = {
            "hash_fnv1a": fnv1a(dev),
            "min": int(dev.min()),
            "max": int(dev.max()),
            "mean": float(dev.astype(np.float64).mean()),
            "stddev": float(dev.astype(np.float64).std()),
            "pos127_pct": 100.0 * float(np.mean(dev == 127)),
            "neg128_pct": 100.0 * float(np.mean(dev == -128)),
        }
        summary["device_vs_torchvision"] = compare("device_vs_torchvision", dev, ref_q)
        summary["device_vs_emulated"] = compare("device_vs_emulated", dev, emu_q)

    if resized_path and os.path.exists(resized_path):
        dev_rgb = np.fromfile(resized_path, dtype=np.uint8)
        if dev_rgb.size != INPUT_SIZE * INPUT_SIZE * 3:
            print(f"ERROR: resized dump has {dev_rgb.size} bytes", file=sys.stderr)
            sys.exit(2)
        dev_rgb = dev_rgb.reshape(INPUT_SIZE, INPUT_SIZE, 3)
        summary["device_resized_vs_pillow"] = compare(
            "device_resized_vs_pillow", dev_rgb, pil_resized)
        summary["device_resized_vs_emulated"] = compare(
            "device_resized_vs_emulated", dev_rgb, resized)

    print(json.dumps(summary, indent=2))

    if "device_vs_torchvision" in summary:
        d = summary["device_vs_torchvision"]
        passed = (d["mse_normalized"] < 0.05 and d["max_abs"] <= 8 and
                  d["exact_pct"] >= 90.0)
        print(f"\nDEVICE CHECK: {'PASS' if passed else 'FAIL'} "
              f"(normalized MSE={d['mse_normalized']:.6f} < 0.05, "
              f"max_abs={d['max_abs']} <= 8, exact={d['exact_pct']:.2f}% >= 90%)")
        sys.exit(0 if passed else 1)


if __name__ == "__main__":
    main()
