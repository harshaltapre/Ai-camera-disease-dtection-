"""
Task 3C-4 (PC side): Export identical parity input tensors + PC reference outputs.

Selects one validation image per class (5 total, deterministic). For each image:
  1. Applies the PC evaluation transform (Resize 224 bilinear, ToTensor, ImageNet Normalize).
  2. Quantizes to INT8 with the model input scale (2^-6, zero_point 0), round-half-up,
     clamp [-128, 127], and writes raw NHWC bytes (150528 bytes) - the exact bytes the
     ESP32-S3 firmware will load from /sdcard/plant_ai/test/parity_input*.bin.
  3. Feeds the dequantized tensor back through the corrected E07 graph so the executor
     re-quantizes to the identical INT8 values, producing the PC reference output
     (dequantized logits, recovered raw INT8, predicted class).

The first sample is also written as parity_input.bin (the primary single-input path
used by firmware/esp32/espdl_test_3b).

No camera images are used, per Task 3C-4 requirements.
"""

import hashlib
import json
import pickle
import sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "phase7b_task3"))
from common import (
    CLASS_NAMES,
    NUM_CLASSES,
    ROOT,
    load_image,
    manifest_samples,
    restore_graph_links,
    set_deterministic,
)

from esp_ppq.executor import TorchExecutor

TASK_DIR = ROOT / "model_deployment" / "phase7b_task3b"
FIXED_DIR = TASK_DIR / "E01_shift_fixed"
OUT_DIR = TASK_DIR / "parity_e01"


def fnv1a(data: bytes) -> int:
    h = 2166136261
    for b in data:
        h ^= b
        h = (h * 16777619) & 0xFFFFFFFF
    return h


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def select_parity_samples():
    samples = manifest_samples("val")
    by_class = {i: [s for s in samples if s["label"] == i] for i in range(NUM_CLASSES)}
    selected = []
    for class_idx in range(NUM_CLASSES):
        pool = sorted(by_class[class_idx], key=lambda s: s["filename"])
        selected.append(pool[0])
    return selected


def main():
    set_deterministic(0)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    with open(FIXED_DIR / "graph.pkl", "rb") as f:
        graph = restore_graph_links(pickle.load(f))

    input_var = list(graph.inputs.values())[0]
    # Input quantization config lives on the first op's input config
    first_op = input_var.dest_ops[0]
    in_cfg = first_op.config.input_quantization_config[0]
    input_scale = float(np.asarray(in_cfg.scale.detach().cpu()).ravel()[0])
    input_zp = float(np.asarray(in_cfg.offset.detach().cpu()).ravel()[0]) if in_cfg.offset is not None else 0.0
    input_exponent = int(round(np.log2(input_scale)))

    output_var = list(graph.outputs.values())[0]
    out_cfg = output_var.source_op.config.output_quantization_config[0]
    output_scale = float(np.asarray(out_cfg.scale.detach().cpu()).ravel()[0])
    output_zp = float(np.asarray(out_cfg.offset.detach().cpu()).ravel()[0]) if out_cfg.offset is not None else 0.0
    output_exponent = int(round(np.log2(output_scale)))

    print(f"Input: scale={input_scale} exponent={input_exponent} zero_point={input_zp}")
    print(f"Output: scale={output_scale} exponent={output_exponent} zero_point={output_zp}")
    assert input_zp == 0.0 and output_zp == 0.0, "Parity export assumes zero points of 0"
    assert abs(input_scale - 2.0 ** input_exponent) < 1e-12, "Input scale must be power of two"

    executor = TorchExecutor(graph=graph, device="cpu")
    samples = select_parity_samples()
    inv_scale = 1.0 / input_scale

    entries = []
    for idx, sample in enumerate(samples):
        tensor = load_image(sample)  # (1, 3, 224, 224) float32
        array = tensor.numpy()
        # Round-half-up to match the firmware LUT convention: floor(x * inv_scale + 0.5)
        q = np.floor(array * inv_scale + 0.5).clip(-128, 127).astype(np.int8)
        nhwc = np.transpose(q[0], (1, 2, 0)).copy()  # (224, 224, 3)
        raw = nhwc.tobytes()
        assert len(raw) == 224 * 224 * 3

        bin_name = f"parity_input_{idx:02d}.bin"
        (OUT_DIR / bin_name).write_bytes(raw)
        if idx == 0:
            (OUT_DIR / "parity_input.bin").write_bytes(raw)

        # PC reference on the identical quantized input: feed dequantized values so the
        # executor's input quantization reproduces exactly the exported INT8 bytes.
        dequant = torch.from_numpy(q.astype(np.float32) * input_scale)
        with torch.no_grad():
            logits = executor.forward(dequant, output_names=["output"])[0].detach().cpu().numpy().ravel()
        raw_out = np.rint(logits / output_scale + output_zp).astype(np.int64)
        predicted = int(np.argmax(raw_out))

        entry = {
            "index": idx,
            "bin_file": bin_name,
            "filename": sample["filename"],
            "class_name": sample["class_name"],
            "true_label": sample["label"],
            "input_bytes": len(raw),
            "input_fnv1a": f"0x{fnv1a(raw):08x}",
            "input_sha256": sha256_bytes(raw),
            "input_int8_min": int(q.min()),
            "input_int8_max": int(q.max()),
            "pc_raw_int8_output": raw_out.tolist(),
            "pc_dequantized_output": [float(v) for v in logits],
            "pc_predicted_class": predicted,
            "pc_predicted_class_name": CLASS_NAMES[predicted],
            "pc_prediction_correct": bool(predicted == sample["label"]),
        }
        entries.append(entry)
        print(f"[{idx}] {sample['filename']} label={sample['class_name']} "
              f"fnv={entry['input_fnv1a']} raw_out={raw_out.tolist()} pred={predicted}")

    reference = {
        "task": "Phase7B Task 3C-4 PC-side parity export",
        "model": {
            "name": "E01_shift_fixed (per-tensor int8, SE-shift-fixed)",
            "espdl_path": str(FIXED_DIR / "candidate.espdl"),
            "espdl_sha256": "45cff79b75040ce0291f110c14dcbd1ad82501b1096fbe675c0501c65c71fe21",
        },
        "input_quantization": {
            "scale": input_scale,
            "exponent": input_exponent,
            "zero_point": input_zp,
            "layout": "NHWC (224, 224, 3) int8, round-half-up, clamp [-128, 127]",
            "preprocessing": "PIL Resize((224,224), bilinear) -> ToTensor -> ImageNet Normalize",
        },
        "output_quantization": {
            "scale": output_scale,
            "exponent": output_exponent,
            "zero_point": output_zp,
        },
        "sd_card_targets": {
            "primary": "/sdcard/plant_ai/test/parity_input.bin",
            "per_index": "/sdcard/plant_ai/test/parity_input_{index:02d}.bin",
            "firmware_output": "/sdcard/plant_ai/test/parity_raw_output.bin",
            "firmware_results": "/sdcard/plant_ai/test/task3c_results.json",
        },
        "samples": entries,
        "note": "PC reference computed by feeding dequantized exported INT8 back through the "
                "corrected E07 graph, so executor input quantization reproduces the exact "
                "exported bytes. Hardware comparison pending device run (no auto-flash).",
    }
    with open(OUT_DIR / "parity_pc_reference.json", "w", encoding="utf-8") as f:
        json.dump(reference, f, indent=2)
    print(f"\nSaved {OUT_DIR / 'parity_pc_reference.json'}")
    print(f"Primary parity input: {OUT_DIR / 'parity_input.bin'} (150528 bytes)")


if __name__ == "__main__":
    main()
