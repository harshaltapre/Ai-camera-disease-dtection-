"""Task #67 Phase 3 -- expected device-observable values.

The production firmware exposes only a small set of measurable identity values:
an EDL2 magic check and a 32-bit FNV-1a of the model file on the SD card, plus
the preprocessing dumps written during the Phase 6.2 block. This script computes
what those values MUST be if the device is running the retained production
model on the Phase 2 images, so a hardware run has concrete numbers to compare
against instead of vague "should match" expectations.

No hardware is touched here. Everything is derived from files already on disk.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(r"D:\Student Projects\Plant_Disease_Identifier -loacal")
sys.path.insert(0, str(ROOT / "model_deployment" / "phase7d_task67"))

from firmware_preprocess import INPUT_ELEMENTS, fnv1a_int8  # noqa: E402

WORK = ROOT / "model_deployment" / "phase7d_task67"
DATASET = WORK / "phase2_hw_dataset"
PRODUCTION_ESPDL = (
    ROOT
    / "model_deployment"
    / "espdl_w8a8_optimized_output"
    / "cotton_disease_espdl_w8a8_optimized.espdl"
)
OUT = WORK / "phase3_expected_device_values.json"


def fnv1a_bytes(data: bytes) -> int:
    """Mirror of fnv1a_hash_file() in espdl_inference_main.cpp:117."""
    h = 2166136261
    for byte in data:
        h ^= byte
        h = (h * 16777619) & 0xFFFFFFFF
    return h


def main():
    manifest = json.loads((DATASET / "manifest.json").read_text(encoding="utf-8"))

    model_bytes = PRODUCTION_ESPDL.read_bytes()
    result = {
        "model_on_sd_card": {
            "device_path": "/sdcard/plant_ai/model/cotton_disease_espdl_w8a8_optimized.espdl",
            "pc_source": str(PRODUCTION_ESPDL),
            "bytes": len(model_bytes),
            "sha256": hashlib.sha256(model_bytes).hexdigest(),
            "magic": model_bytes[:4].decode("ascii", "replace"),
            "expected_device_fnv1a": f"0x{fnv1a_bytes(model_bytes):08x}",
            "device_observable": "EDL2 magic + FNV-1a logged by check_model_header()",
            "note": (
                "The firmware hashes the file it reads from the SD card, so this value "
                "confirms the SD copy, not the PC copy. It is only as strong as a 32-bit "
                "checksum; SHA-256 of the SD copy requires reading the card on a PC."
            ),
        },
        "input_tensor_identity": {
            "device_dump_path": "/sdcard/plant_ai/test/phase62_tensor_int8.bin",
            "written_by": "Phase 6.2 block, run 0 only (espdl_inference_main.cpp:1031)",
            "source_jpeg_device_path": "/sdcard/plant_ai/test/ov3660_800x600.jpg",
            "elements": INPUT_ELEMENTS,
            "how_to_use": (
                "Copy one Phase 2 image to ov3660_800x600.jpg on the SD card, boot the "
                "device, then read phase62_tensor_int8.bin back and compare its SHA-256 "
                "with preprocessed_tensor_sha256 below. Byte equality proves the device "
                "and PC fed the classifier identical input, without any firmware change."
            ),
            "limitation": (
                "The Phase 6.2 block preprocesses but does NOT run inference on this "
                "tensor, so identical-input comparison proves input equality only. "
                "Comparing classifications for the same image still needs the SD-JPEG "
                "inference path described in the protocol."
            ),
        },
        "images": [],
    }

    for entry in manifest["images"]:
        jpeg = DATASET / "sd_card" / "plant_ai" / "test" / f"{entry['slot']}.jpg"
        tensor = DATASET / "tensors" / entry["preprocessed_tensor_file"]
        tensor_data = np.frombuffer(tensor.read_bytes(), dtype=np.int8)
        result["images"].append(
            {
                "slot": entry["slot"],
                "true_class": entry["true_class"],
                "label_verdict": entry["label_verified_by_visual_inspection"]["verdict"],
                "counts_as_ground_truth": (
                    entry["label_verified_by_visual_inspection"]["verdict"] != "not_supported"
                ),
                "sd_jpeg_bytes": jpeg.stat().st_size,
                "sd_jpeg_sha256": hashlib.sha256(jpeg.read_bytes()).hexdigest(),
                "sd_jpeg_fnv1a": f"0x{fnv1a_bytes(jpeg.read_bytes()):08x}",
                "expected_device_tensor_sha256": entry["preprocessed_tensor_sha256"],
                "expected_device_tensor_fnv1a": entry["preprocessed_tensor_fnv1a"],
                "expected_device_tensor_elements": int(tensor_data.size),
                "pc_fakequant_int8_output": entry["pc_fakequant_int8_output"],
                "pc_fakequant_predicted_class": entry["pc_fakequant_predicted_class_name"],
                "pc_fakequant_int8_tie": entry["pc_fakequant_int8_tie"],
            }
        )

    OUT.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(f"  model fnv1a (device log): {result['model_on_sd_card']['expected_device_fnv1a']}")
    print(f"  model sha256: {result['model_on_sd_card']['sha256']}")
    ties = [i["slot"] for i in result["images"] if i["pc_fakequant_int8_tie"]]
    disputed = [i["slot"] for i in result["images"] if not i["counts_as_ground_truth"]]
    print(f"  int8 ties: {ties or 'none'}")
    print(f"  label-disputed slots: {disputed or 'none'}")
    print(f"  wrote: {OUT}")


if __name__ == "__main__":
    main()
