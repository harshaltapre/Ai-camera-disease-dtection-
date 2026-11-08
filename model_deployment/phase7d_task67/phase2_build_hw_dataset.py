"""Task #67 Phase 2: five-class held-out hardware test set.

Selection rules, all recorded in the manifest so the set can be rebuilt exactly:

  * source is datasets/processed/val, never test -- the production pipeline calibrated
    on test, so test images cannot be held-out;
  * images whose file bytes duplicate anything in test or train are dropped, along with
    within-val duplicates and the one val image a diagnostic calibration run consumed;
  * every candidate must be a baseline (non-progressive) JPEG, because the device
    decodes with esp_new_jpeg, which README.md:162-164 states is baseline-only;
  * two images per class, chosen at evenly spaced ranks in sorted-filename order.

For each image the manifest reserves hardware_output / hardware_predicted_class /
hardware_latency_ms as null. Those get filled only from a real device run, which is
why the PC-side fake-quant result is stored in a separate, clearly named field rather
than in the reserved slots.

Nothing outside phase2_hw_dataset is written; the dataset itself is read-only.
"""

import json
import shutil
import sys
from pathlib import Path

import numpy as np
import torch
from PIL import Image

ROOT = Path(r"D:\Student Projects\Plant_Disease_Identifier -loacal")
sys.path.insert(0, str(ROOT / "model_deployment" / "phase7b_task3"))
sys.path.insert(0, str(ROOT / "model_deployment" / "phase7d_task67"))

from common import (  # noqa: E402
    CLASS_NAMES,
    DATASET_ROOT,
    NUM_CLASSES,
    manifest_samples,
    restore_graph_links,
    set_deterministic,
)
from firmware_preprocess import (  # noqa: E402
    INPUT_ELEMENTS,
    preprocess_jpeg_file,
    sha256_bytes,
)

WORK = ROOT / "model_deployment" / "phase7d_task67" / "phase2_hw_dataset"
GRAPH = ROOT / "model_deployment" / "phase7d_task67" / "phase1" / "graph_full.pkl"
PRODUCTION_ESPDL = ROOT / "model_deployment" / "espdl_w8a8_optimized_output" / "cotton_disease_espdl_w8a8_optimized.espdl"
INPUT_EXPONENT = -6
PER_CLASS = 2
VAL_CALIBRATION_IMAGE = "val_00065.jpg"
# Fixed path the current production firmware reads (espdl_inference_main.cpp:28).
FIRMWARE_JPEG_PATH = "/sdcard/plant_ai/test/ov3660_800x600.jpg"


def file_hashes(split):
    base = DATASET_ROOT / split
    return {path.relative_to(DATASET_ROOT).as_posix(): sha256_bytes(path.read_bytes())
            for path in sorted(base.rglob("*"))
            if path.is_file() and path.suffix.lower() in {".jpg", ".jpeg", ".png"}}


def is_baseline_jpeg(path):
    image = Image.open(path)
    return image.format == "JPEG" and not image.info.get("progressive", 0)


def select():
    val_hashes = file_hashes("val")
    train_bytes = set(file_hashes("train").values())
    test_bytes = set(file_hashes("test").values())
    first_seen, duplicate_keys = {}, set()
    for key, value in sorted(val_hashes.items()):
        if value in first_seen:
            duplicate_keys.add(key)
        else:
            first_seen[value] = key

    eligible = {}
    excluded = []
    for sample in manifest_samples("val"):
        key = f"val/{sample['class_name']}/{sample['filename']}"
        value = val_hashes[key]
        reason = None
        if value in test_bytes:
            reason = "byte-identical to a test image (test is the production calibration pool)"
        elif value in train_bytes:
            reason = "byte-identical to a train image"
        elif key in duplicate_keys:
            reason = "duplicate of another val image"
        elif sample["filename"] == VAL_CALIBRATION_IMAGE:
            reason = "used as calibration input by phase7b_task3a/root_cause_investigation.py"
        elif not is_baseline_jpeg(DATASET_ROOT / key):
            reason = "not a baseline JPEG (device decoder is baseline-only)"
        if reason:
            excluded.append({"image": key, "reason": reason})
        else:
            eligible.setdefault(sample["label"], []).append(sample)

    chosen = []
    for class_idx in range(NUM_CLASSES):
        pool = sorted(eligible[class_idx], key=lambda s: s["filename"])
        ranks = [round((i + 1) * len(pool) / (PER_CLASS + 1)) for i in range(PER_CLASS)]
        for rank, index in enumerate(ranks):
            chosen.append({"slot": f"t67_{class_idx}_{rank}", "label": class_idx, "sample": pool[index],
                           "pool_size": len(pool), "rank": index})
    return chosen, excluded, {c: len(v) for c, v in eligible.items()}


def main():
    set_deterministic(0)
    if WORK.exists():
        shutil.rmtree(WORK)
    (WORK / "orig").mkdir(parents=True)
    (WORK / "tensors").mkdir(parents=True)
    (WORK / "sd_card" / "plant_ai" / "test").mkdir(parents=True)

    chosen, excluded, pool_sizes = select()
    print(f"eligible pool per class: {pool_sizes}")
    print(f"excluded from val: {len(excluded)}")

    from esp_ppq.executor import TorchExecutor
    with open(GRAPH, "rb") as handle:
        graph = restore_graph_links(pickle_load(handle))
    out_var = list(graph.outputs.values())[0]
    output_scale = float(np.asarray(
        out_var.source_op.config.output_quantization_config[0].scale.detach().cpu()).ravel()[0])
    executor = TorchExecutor(graph=graph, device="cpu")

    records = []
    for entry in chosen:
        sample = entry["sample"]
        rel = f"val/{sample['class_name']}/{sample['filename']}"
        source = DATASET_ROOT / rel
        image = Image.open(source)
        result = preprocess_jpeg_file(source, INPUT_EXPONENT)
        tensor = result["tensor"]

        slot = entry["slot"]
        orig_dir = WORK / "orig" / sample["class_name"]
        orig_dir.mkdir(parents=True, exist_ok=True)
        copied = orig_dir / sample["filename"]
        shutil.copyfile(source, copied)
        assert sha256_bytes(copied.read_bytes()) == result["source_sha256"], "copy altered the image"

        tensor_path = WORK / "tensors" / f"{slot}_{sample['filename'].rsplit('.', 1)[0]}_int8_nhwc.bin"
        tensor_path.write_bytes(tensor.tobytes())
        assert tensor_path.stat().st_size == INPUT_ELEMENTS

        sd_copy = WORK / "sd_card" / "plant_ai" / "test" / f"{slot}.jpg"
        shutil.copyfile(source, sd_copy)

        # PC fake-quant reference on exactly the exported bytes
        dequant = torch.from_numpy(
            tensor_to_float(tensor, result).transpose(2, 0, 1)[np.newaxis].copy())
        with torch.no_grad():
            logits = executor.forward(dequant, output_names=["output"])[0].detach().cpu().numpy().ravel()
        int8_out = np.clip(np.floor(logits / output_scale + 0.5), -128, 127).astype(np.int8).tolist()
        pc_pred = int(np.argmax(int8_out))

        records.append({
            "slot": slot,
            "true_label": sample["label"],
            "true_class": CLASS_NAMES[sample["label"]],
            "label_verified_by_visual_inspection": None,
            "source_image": rel,
            "source_sha256": result["source_sha256"],
            "source_bytes": result["source_bytes"],
            "source_fnv1a": f"0x{result['source_fnv1a']:08x}",
            "decoded_width": result["decoded_size"][0],
            "decoded_height": result["decoded_size"][1],
            "jpeg_baseline": True,
            "sd_card_copy": str(sd_copy.relative_to(WORK.parent.parent.parent).as_posix()),
            "sd_card_target_path_on_device": FIRMWARE_JPEG_PATH,
            "preprocessed_tensor_sha256": result["tensor_sha256"],
            "preprocessed_tensor_fnv1a": f"0x{result['tensor_fnv1a']:08x}",
            "preprocessed_tensor_file": str(tensor_path.name),
            "preprocessed_tensor_bytes": int(tensor.size),
            "preprocessed_tensor_layout": "NHWC int8, 224x224x3, exponent -6, zero_point 0, round-half-up, clamp [-128,127]",
            "tensor_int8_min": int(tensor.min()),
            "tensor_int8_max": int(tensor.max()),
            "tensor_count_neg128": int(np.count_nonzero(tensor == -128)),
            "tensor_count_pos127": int(np.count_nonzero(tensor == 127)),
            # ---- reserved for the device run; deliberately empty ----
            "hardware_output_int8": None,
            "hardware_predicted_class": None,
            "hardware_latency_ms": None,
            "hardware_model_sha256": None,
            "hardware_tensor_sha256": None,
            "hardware_run_id": None,
            # ---- PC reference, separate from the reserved slots ----
            "pc_fakequant_logits": [round(float(v), 5) for v in logits],
            "pc_fakequant_int8_output": int8_out,
            "pc_fakequant_predicted_class": pc_pred,
            "pc_fakequant_predicted_class_name": CLASS_NAMES[pc_pred],
            "pc_fakequant_int8_tie": bool(np.count_nonzero(np.array(int8_out) == max(int8_out)) > 1),
            "pc_reference_status": "PPQ TorchExecutor fake-quant on the PC-preprocessed tensor; "
                                   "not an ESP-DL hardware result and not an independent ground truth",
        })
        print(f"  {slot} {rel} -> pc_pred={CLASS_NAMES[pc_pred]} "
              f"tensor={result['tensor_sha256'][:12]}... ties={records[-1]['pc_fakequant_int8_tie']}")

    manifest = {
        "task": "Task #67 Phase 2: five-class held-out hardware test set",
        "model": {
            "name": "cotton_disease_espdl_w8a8_optimized.espdl",
            "sha256": sha256_bytes(PRODUCTION_ESPDL.read_bytes()),
            "path": str(PRODUCTION_ESPDL),
            "input_exponent": INPUT_EXPONENT,
            "output_exponent": -6,
        },
        "selection": {
            "source_split": "val",
            "reason": "the production pipeline calibrated on datasets/processed/test "
                      "(candidate_a_optimized_w8a8.py:34,84), so only val can be held out",
            "per_class": PER_CLASS,
            "eligible_pool_per_class": pool_sizes,
            "excluded_from_val": excluded,
            "rank_rule": "evenly spaced ranks in sorted-filename order",
        },
        "device_readback_note": (
            "The current firmware infers on camera frames only; its SD path "
            "(Phase 6.2) preprocesses without inference but dumps the exact int8 tensor "
            "to plant_ai/test/phase62_tensor_int8.bin. hardware_tensor_sha256 is meant to "
            "be filled from that dump so PC and device can be compared on identical bytes."),
        "images": records,
    }
    (WORK / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    import csv
    with open(WORK / "manifest.csv", "w", encoding="utf-8", newline="") as handle:
        keys = [k for k in records[0]]
        writer = csv.DictWriter(handle, fieldnames=keys)
        writer.writeheader()
        for record in records:
            writer.writerow({k: (json.dumps(v) if isinstance(v, list) else v) for k, v in record.items()})
    print(f"\n  manifest: {WORK / 'manifest.json'}")
    print(f"  {len(records)} images, {len(pool_sizes)} classes")


def pickle_load(handle):
    import pickle
    return pickle.load(handle)


def tensor_to_float(tensor, result):
    return tensor.astype(np.float32) * (2.0 ** INPUT_EXPONENT)


if __name__ == "__main__":
    main()
