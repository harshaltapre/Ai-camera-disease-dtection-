"""
Phase 7C Gate A: compare ESP32-S3 device outputs against the PC reference for ALL
five parity inputs (one per class), not just index 0.

Consumes what the extended Task 3E/3F test firmware writes to the SD card:
  <device-dir>/task3c_results.json        -> "parity_samples": [{index, found,
        input_fnv1a, repeated_inference_identical, predicted_class, raw_int8_output,
        dequantized_output}, ...]  plus model_sha256_* and memory/benchmark fields
  <device-dir>/parity_raw_output_00.bin   -> 5 raw INT8 bytes, per index
  ...
  <device-dir>/parity_raw_output_04.bin

Compares each against parity_e01/parity_pc_reference.json samples[].pc_raw_int8_output.

Gate A rule: raw INT8 vectors must match exactly (tolerance 0) for every index, and
repeated inference on the same input must be identical. Any nonzero difference is
reported, never averaged away.

Usage:
  python compare_parity_all.py --device-dir <folder copied back from the SD card>
  python compare_parity_all.py --device-dir ... --ref parity_e01/parity_pc_reference.json \
      --out parity_e01/gate_a
"""

import argparse
import json
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CLASS_NAMES = ["Alternaria_Leaf", "Bacterial_Blight", "Fusarium_Wilt",
               "Healthy_Leaf", "Verticillium_Wilt"]


def load_device_raw(dev_dir: Path, index: int, sample: dict):
    """Prefer the per-index .bin dump; fall back to the JSON-embedded vector."""
    bin_path = dev_dir / f"parity_raw_output_{index:02d}.bin"
    if bin_path.is_file():
        raw = list(bin_path.read_bytes())
        if len(raw) < 5:
            return None, f"{bin_path.name} too short ({len(raw)} bytes)"
        return [struct.unpack("b", bytes([b]))[0] for b in raw[:5]], bin_path.name
    embedded = sample.get("raw_int8_output")
    if embedded:
        return list(embedded), "task3c_results.json"
    return None, "no device output found"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--device-dir", required=True,
                    help="folder copied back from the SD card test directory")
    ap.add_argument("--ref", default=str(HERE / "parity_e01" / "parity_pc_reference.json"))
    ap.add_argument("--out", default=None, help="folder for gate_a_comparison.json")
    ap.add_argument("--tolerance", type=int, default=0,
                    help="max accepted abs diff per logit (default 0 = bit-exact)")
    args = ap.parse_args()

    dev_dir = Path(args.device_dir)
    results_path = dev_dir / "task3c_results.json"
    if not results_path.is_file():
        print(f"FATAL: {results_path} not found - did you copy the results off the card?",
              file=sys.stderr)
        sys.exit(2)

    ref = json.loads(Path(args.ref).read_text(encoding="utf-8"))
    dev = json.loads(results_path.read_text(encoding="utf-8"))
    dev_samples = {int(s["index"]): s for s in dev.get("parity_samples", [])}
    out_scale = ref["output_quantization"]["scale"]

    print("=" * 78)
    print("Phase 7C Gate A: PC vs ESP32-S3 parity, all five inputs")
    print("=" * 78)
    print(f"Model on PC reference : {ref['model']['name']}")
    print(f"Device model path     : {dev.get('model_path')}")
    print(f"Device sha256 expected: {str(dev.get('model_sha256_expected'))[:16]}...")
    print(f"Device sha256 computed: {str(dev.get('model_sha256_device'))[:16]}... "
          f"({dev.get('model_sha256_computed')}) match={dev.get('model_sha256_matches')}")
    print(f"Exponents  device in/out: {dev.get('input_exponent')}/{dev.get('output_exponent')}"
          f"   PC in/out: {ref['input_quantization']['exponent']}/"
          f"{ref['output_quantization']['exponent']}")
    print(f"Embedded self-test    : {dev.get('embedded_test_passed')}")
    print(f"Error field           : {dev.get('error')!r}")
    print()

    rows = []
    all_exact = True
    any_missing = False
    agree_class = 0
    correct_class = 0
    for pos, ref_sample in enumerate(ref["samples"]):
        idx = int(ref_sample["index"])
        pc_raw = list(ref_sample["pc_raw_int8_output"])
        sample = dev_samples.get(idx, {})
        dev_raw, source = load_device_raw(dev_dir, idx, sample)
        if dev_raw is None:
            any_missing = True
            print(f"[{idx}] {ref_sample['filename']}: NO DEVICE OUTPUT ({source})")
            rows.append({"index": idx, "status": "missing", "source": source})
            continue

        diffs = [d - p for d, p in zip(dev_raw, pc_raw)]
        absdiff = [abs(d) for d in diffs]
        exact = all(d == 0 for d in diffs)
        within = all(d <= args.tolerance for d in absdiff)
        all_exact &= exact
        dev_pred = sample.get("predicted_class", -1)
        if dev_pred == ref_sample["pc_predicted_class"]:
            agree_class += 1
        if dev_pred == ref_sample["true_label"]:
            correct_class += 1
        repeat = sample.get("repeated_inference_identical")
        print(f"[{idx}] {ref_sample['filename']:<16} {ref_sample['class_name']:<17} "
              f"src={source}")
        print(f"      PC   raw: {pc_raw}")
        print(f"      Dev  raw: {dev_raw}   max|diff|={max(absdiff)}  "
              f"{'EXACT' if exact else ('within tolerance' if within else 'MISMATCH')}")
        print(f"      class: PC={ref_sample['pc_predicted_class']} "
              f"dev={dev_pred} true={ref_sample['true_label']}  "
              f"{'AGREE' if dev_pred == ref_sample['pc_predicted_class'] else 'DISAGREE'}"
              f"   repeated_identical={repeat}")
        rows.append({
            "index": idx,
            "status": "exact" if exact else ("within_tolerance" if within else "mismatch"),
            "source": source,
            "filename": ref_sample["filename"],
            "class_name": ref_sample["class_name"],
            "true_label": ref_sample["true_label"],
            "pc_raw": pc_raw,
            "device_raw": dev_raw,
            "max_abs_diff": max(absdiff),
            "device_predicted_class": dev_pred,
            "pc_predicted_class": ref_sample["pc_predicted_class"],
            "predicted_class_agrees": dev_pred == ref_sample["pc_predicted_class"],
            "device_prediction_correct": dev_pred == ref_sample["true_label"],
            "repeated_inference_identical": repeat,
            "device_input_fnv1a": sample.get("input_fnv1a"),
            "pc_input_fnv1a": ref_sample["input_fnv1a"],
            "device_dequantized": [round(v * out_scale, 6) for v in dev_raw],
        })
        print()

    mem = dev.get("memory", {})
    print(f"Memory: internal used by model={mem.get('internal_used_by_model')} B, "
          f"PSRAM used by model={mem.get('psram_used_by_model')} B")
    print(f"Latency: avg={dev.get('inference_time_us')} us "
          f"({(dev.get('inference_time_us') or 0) / 1000.0:.2f} ms) "
          f"min={dev.get('inference_min_us')} max={dev.get('inference_max_us')}")
    print(f"Class agreement PC vs device: {agree_class}/{len(ref['samples'])}   "
          f"device predictions matching true label: {correct_class}/{len(ref['samples'])}")
    print()

    gate_a = bool(all_exact and not any_missing
                  and dev.get("model_loaded")
                  and dev.get("model_sha256_matches")
                  and str(dev.get("error", "")) == "")
    print(f"GATE A (device parity, tolerance={args.tolerance}): "
          f"{'PASS' if gate_a else 'FAIL / INCOMPLETE'}")
    if not gate_a:
        print("  Required for PASS: all five raw INT8 vectors bit-identical to the PC "
              "reference, model loaded, model SHA-256 verified on device, empty error field.")

    out_dir = Path(args.out) if args.out else dev_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        "gate_a_pass": gate_a,
        "tolerance": args.tolerance,
        "device_results_meta": {
            "model_loaded": dev.get("model_loaded"),
            "embedded_test_passed": dev.get("embedded_test_passed"),
            "model_sha256_computed": dev.get("model_sha256_computed"),
            "model_sha256_matches": dev.get("model_sha256_matches"),
            "input_exponent": dev.get("input_exponent"),
            "output_exponent": dev.get("output_exponent"),
            "error": dev.get("error"),
            "memory": mem,
            "latency_us": {
                "avg": dev.get("inference_time_us"),
                "min": dev.get("inference_min_us"),
                "max": dev.get("inference_max_us"),
            },
        },
        "per_index": rows,
        "class_agreement": {"agreed": agree_class, "of": len(ref["samples"])},
    }
    dest = out_dir / "gate_a_comparison.json"
    dest.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"\nSaved {dest}")
    sys.exit(0 if gate_a else 1)


if __name__ == "__main__":
    main()
