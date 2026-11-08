"""
Task 3C-4 (comparison): Compare ESP32-S3 hardware outputs against the PC reference.

Reads the device dumps copied back from the SD card:
  - task3c_results.json      (firmware-written; raw int8, dequantized, predicted class,
                              exponents, memory, latency, embedded test result)
  - parity_raw_output.bin    (5 raw INT8 bytes from the parity-input run)

and compares against parity/parity_pc_reference.json (sample index 0 = parity_input.bin).

Reports: raw INT8 exact match / max abs diff, dequantized diff, predicted-class agreement,
output scale/exponent agreement, repeated-inference stability flag.

Usage:
  python compare_parity.py --device-dir /path/to/sdcard/plant_ai/test
  python compare_parity.py --results task3c_results.json --parity-bin parity_raw_output.bin
"""

import argparse
import json
import sys
from pathlib import Path

import numpy as np

TASK_DIR = Path(__file__).resolve().parent
REF_PATH = TASK_DIR / "parity" / "parity_pc_reference.json"
CLASS_NAMES = ["Alternaria_Leaf", "Bacterial_Blight", "Fusarium_Wilt", "Healthy_Leaf", "Verticillium_Wilt"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--device-dir", help="directory with task3c_results.json + parity_raw_output.bin")
    ap.add_argument("--results", help="path to task3c_results.json")
    ap.add_argument("--parity-bin", help="path to parity_raw_output.bin")
    ap.add_argument("--ref", default=None, help="path to parity_pc_reference.json (default: parity/)")
    ap.add_argument("--out", default=None, help="dir to write parity_comparison.json (default: parity/)")
    ap.add_argument("--index", type=int, default=0, help="parity sample index (default 0 = parity_input.bin)")
    args = ap.parse_args()

    ref_path = Path(args.ref) if args.ref else (TASK_DIR / "parity" / "parity_pc_reference.json")
    out_dir = Path(args.out) if args.out else (TASK_DIR / "parity")

    results_path = args.results or (Path(args.device_dir) / "task3c_results.json" if args.device_dir else None)
    parity_bin_path = args.parity_bin or (Path(args.device_dir) / "parity_raw_output.bin" if args.device_dir else None)
    if not results_path:
        print("ERROR: provide --device-dir or --results", file=sys.stderr)
        sys.exit(2)

    with open(ref_path, "r", encoding="utf-8") as f:
        ref = json.load(f)
    ref_sample = ref["samples"][args.index]
    pc_raw = np.asarray(ref_sample["pc_raw_int8_output"], dtype=np.int64)
    pc_deq = np.asarray(ref_sample["pc_dequantized_output"], dtype=np.float64)
    pc_pred = ref_sample["pc_predicted_class"]
    out_scale = ref["output_quantization"]["scale"]
    out_exp = ref["output_quantization"]["exponent"]

    with open(results_path, "r", encoding="utf-8") as f:
        dev = json.load(f)

    print("=" * 68)
    print("Task 3C-4: PC vs ESP32-S3 parity comparison")
    print("=" * 68)
    print(f"Parity sample [{args.index}]: {ref_sample['filename']} ({ref_sample['class_name']})")
    print(f"  input FNV-1a (PC): {ref_sample['input_fnv1a']}  sha256: {ref_sample['input_sha256'][:16]}...")
    print()

    # --- Model load / embedded test ---
    print(f"Model loaded:            {dev.get('model_loaded')}")
    print(f"Embedded test passed:    {dev.get('embedded_test_passed')}")
    print(f"Parity input found:      {dev.get('parity_input_found')}")
    print(f"Repeated inference same: {dev.get('parity_repeated_inference_identical')}")
    print(f"Error field:             {dev.get('error')!r}")
    print()

    # --- Exponents / scale ---
    dev_in_exp = dev.get("input_exponent")
    dev_out_exp = dev.get("output_exponent")
    dev_out_scale = dev.get("output_scale")
    print(f"Input exponent:   device={dev_in_exp}  expected={ref['input_quantization']['exponent']}  "
          f"{'OK' if dev_in_exp == ref['input_quantization']['exponent'] else 'MISMATCH'}")
    print(f"Output exponent:  device={dev_out_exp}  PC={out_exp}  {'OK' if dev_out_exp == out_exp else 'MISMATCH'}")
    print(f"Output scale:     device={dev_out_scale}  PC={out_scale}  "
          f"{'OK' if dev_out_scale is not None and abs(dev_out_scale - out_scale) < 1e-9 else 'MISMATCH'}")
    print()

    # --- Raw INT8 comparison (prefer parity_raw_output.bin if present, else results raw) ---
    dev_raw = None
    if parity_bin_path and Path(parity_bin_path).exists():
        dev_raw = np.fromfile(parity_bin_path, dtype=np.int8).astype(np.int64)
        print(f"Device raw INT8 source: {parity_bin_path} ({dev_raw.size} bytes)")
    elif dev.get("raw_int8_output"):
        dev_raw = np.asarray(dev["raw_int8_output"], dtype=np.int64)
        print("Device raw INT8 source: task3c_results.json raw_int8_output")
        print("  NOTE: results raw_int8_output is the BENCHMARK (last) run, which uses the")
        print("        parity input when parity_input_found is true; otherwise embedded ref.")
    if dev_raw is None or dev_raw.size != pc_raw.size:
        print("ERROR: could not obtain device raw INT8 output of length 5", file=sys.stderr)
        sys.exit(2)

    dev_deq = np.asarray(dev.get("dequantized_output", dev_raw * out_scale), dtype=np.float64)
    dev_pred = dev.get("predicted_class")

    diff = dev_raw - pc_raw
    absdiff = np.abs(diff)
    exact = int(np.sum(diff == 0))
    print()
    print("Raw INT8 outputs (5 classes):")
    print(f"  PC:     {pc_raw.tolist()}")
    print(f"  Device: {dev_raw.tolist()}")
    print(f"  Diff:   {diff.tolist()}")
    print(f"  Exact match: {exact}/{pc_raw.size}   max abs diff: {int(absdiff.max())}   "
          f"mean abs diff: {absdiff.mean():.3f}")
    print()
    print(f"Dequantized outputs (scale {out_scale} = 2^{out_exp}):")
    print(f"  PC:     {[round(float(v),4) for v in pc_deq]}")
    print(f"  Device: {[round(float(v),4) for v in dev_deq]}")
    print()
    pc_name = CLASS_NAMES[pc_pred] if 0 <= pc_pred < 5 else "N/A"
    dev_name = CLASS_NAMES[dev_pred] if dev_pred is not None and 0 <= dev_pred < 5 else "N/A"
    print(f"Predicted class:  PC={pc_pred} ({pc_name})   Device={dev_pred} ({dev_name})   "
          f"{'AGREE' if pc_pred == dev_pred else 'DISAGREE'}")
    print(f"True label:       {ref_sample['true_label']} ({ref_sample['class_name']})   "
          f"device_correct={dev_pred == ref_sample['true_label']}")
    print()

    # --- Latency + memory ---
    print(f"Inference latency: avg={dev.get('inference_time_us')} us "
          f"({(dev.get('inference_time_us') or 0)/1000.0:.2f} ms), "
          f"min={dev.get('inference_min_us')} max={dev.get('inference_max_us')}")
    mem = dev.get("memory", {})
    print(f"Internal RAM used by model: {mem.get('internal_used_by_model')} B")
    print(f"PSRAM used by model:        {mem.get('psram_used_by_model')} B")
    print()

    # --- Verdict ---
    parity_input_ok = bool(dev.get("parity_input_found"))
    pred_agree = (pc_pred == dev_pred)
    raw_close = int(absdiff.max()) <= 2  # allow tiny rounding/kernel-order differences
    exact_match = int(absdiff.max()) == 0
    verdict_bits = {
        "model_loaded": bool(dev.get("model_loaded")),
        "embedded_test_passed": bool(dev.get("embedded_test_passed")),
        "parity_input_used": parity_input_ok,
        "repeated_inference_identical": bool(dev.get("parity_repeated_inference_identical")),
        "output_scale_match": dev_out_exp == out_exp,
        "predicted_class_agree": pred_agree,
        "raw_int8_exact_match": exact_match,
        "raw_int8_max_abs_diff": int(absdiff.max()),
    }
    print("VERDICT:")
    for k, v in verdict_bits.items():
        print(f"  {k}: {v}")
    overall = (verdict_bits["model_loaded"] and verdict_bits["embedded_test_passed"]
               and parity_input_ok and pred_agree and raw_close)
    print()
    print(f"OVERALL PARITY: {'PASS' if overall else 'FAIL/INCOMPLETE'} "
          f"({'exact' if exact_match else 'max_abs_diff=' + str(int(absdiff.max()))})")
    print("  (If parity_input_used is False, the device ran the embedded reference, not")
    print("   the PC parity tensor; copy parity/parity_input.bin to the SD card test dir.)")

    out = {
        "parity_sample": ref_sample,
        "device_results": dev,
        "comparison": verdict_bits,
        "overall_pass": overall,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    with open(out_dir / "parity_comparison.json", "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    print(f"\nSaved {out_dir / 'parity_comparison.json'}")
    sys.exit(0 if overall else 1)


if __name__ == "__main__":
    main()
