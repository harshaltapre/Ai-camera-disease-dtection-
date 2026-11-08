"""Firmware-equivalent preprocessing, reimplemented on the PC.

Mirrors firmware/esp32/espdl_inference/components/preprocessing/preprocessing.cpp:

  * resize      -- preprocessing_resize_rgb / build_coeff_table (Pillow-style
                   antialiased bilinear, separable, uint8 intermediate).  On the PC
                   we call Pillow directly, which is what that C code was written to
                   reproduce.
  * quantise    -- preprocessing_quantize_rgb: a 256-entry LUT per channel built from
                   floor((v/255 - mean)/std * 2**-exponent + zero_point + 0.5),
                   clamped to [-128, 127], emitted in NHWC order.
  * hash        -- preprocessing_tensor_hash: 32-bit FNV-1a over the int8 bytes.

This is deliberately independent of the model: it produces the exact bytes the device
puts in its input tensor, so PC and hardware can be compared on identical inputs.
It does NOT reproduce the device's JPEG decoder (dl::image::sw_decode_jpeg), so
tensor equality with the device still has to be measured, not assumed.
"""

import hashlib
from pathlib import Path

import numpy as np
from PIL import Image

MEAN = (0.485, 0.456, 0.406)
STD = (0.229, 0.224, 0.225)
INPUT_WIDTH = 224
INPUT_HEIGHT = 224
INPUT_ELEMENTS = INPUT_WIDTH * INPUT_HEIGHT * 3


def build_lut(input_exponent: int, zero_point: int = 0) -> np.ndarray:
    """The firmware's per-channel uint8 -> int8 table (preprocessing.cpp:332-348)."""
    lut = np.zeros((3, 256), dtype=np.int8)
    inv_scale = 2.0 ** (-input_exponent)
    for channel in range(3):
        values = np.arange(256, dtype=np.float64) / 255.0
        normalized = (values - MEAN[channel]) / STD[channel]
        quantised = np.floor(normalized * inv_scale + zero_point + 0.5)
        lut[channel] = np.clip(quantised, -128, 127).astype(np.int8)
    return lut


def resize_rgb(image: Image.Image) -> np.ndarray:
    """Pillow antialiased bilinear to 224x224, HxWx3 uint8 RGB."""
    resized = image.convert("RGB").resize((INPUT_WIDTH, INPUT_HEIGHT), Image.BILINEAR)
    return np.asarray(resized, dtype=np.uint8)


def rgb_to_tensor_nhwc(rgb: np.ndarray, input_exponent: int, zero_point: int = 0) -> np.ndarray:
    lut = build_lut(input_exponent, zero_point)
    flat = rgb.reshape(-1, 3)
    out = np.empty_like(flat, dtype=np.int8)
    for channel in range(3):
        out[:, channel] = lut[channel][flat[:, channel]]
    return out.reshape(INPUT_HEIGHT, INPUT_WIDTH, 3)


def tensor_to_float_nhwc(tensor: np.ndarray, input_exponent: int, zero_point: int = 0) -> np.ndarray:
    return tensor.astype(np.float32) * (2.0 ** input_exponent)


def fnv1a_int8(tensor: np.ndarray) -> int:
    """preprocessing_tensor_hash (preprocessing.cpp:508-516)."""
    digest = 2166136261
    for byte in np.asarray(tensor, dtype=np.uint8).reshape(-1):
        digest ^= int(byte)
        digest = (digest * 16777619) & 0xFFFFFFFF
    return digest


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def tensor_stats(tensor: np.ndarray) -> dict:
    values = np.asarray(tensor, dtype=np.int8).reshape(-1)
    return {
        "elements": int(values.size),
        "min": int(values.min()),
        "max": int(values.max()),
        "mean": float(values.mean()),
        "count_neg128": int(np.count_nonzero(values == -128)),
        "count_pos127": int(np.count_nonzero(values == 127)),
        "count_zero": int(np.count_nonzero(values == 0)),
    }


def preprocess_jpeg_file(path, input_exponent: int, zero_point: int = 0) -> dict:
    """JPEG on disk -> the NHWC int8 tensor the firmware would build from it."""
    raw = Path(path).read_bytes()
    image = Image.open(Path(path))
    rgb = resize_rgb(image)
    tensor = rgb_to_tensor_nhwc(rgb, input_exponent, zero_point)
    return {
        "source_bytes": len(raw),
        "source_sha256": sha256_bytes(raw),
        "source_fnv1a": fnv1a_int8(np.frombuffer(raw, dtype=np.uint8)),
        "decoded_size": image.size,
        "tensor_bytes": int(tensor.size),
        "tensor_sha256": sha256_bytes(tensor.tobytes()),
        "tensor_fnv1a": fnv1a_int8(tensor),
        "tensor_stats": tensor_stats(tensor),
        "tensor": tensor,
    }
