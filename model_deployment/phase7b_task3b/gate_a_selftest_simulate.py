"""
Gate A comparator SELF-TEST (tooling check, NOT device evidence).

Builds a synthetic "device" folder whose raw INT8 vectors are taken from
parity_e01/parity_pc_reference.json, writes it in the exact schema the extended
Task 3E/3F test firmware emits, then runs compare_parity_all.py twice:

  case 1 - vectors identical to the PC reference      -> expect GATE A: PASS
  case 2 - one logit of index 2 shifted by +7         -> expect GATE A: FAIL

Output goes to  gate_a_selftest_simulated/  with a marker file stating that the
contents are PC-generated. This script proves the five-index comparator works
before real card data arrives; it makes no claim about the ESP32-S3.

Usage: python gate_a_selftest_simulate.py
"""

import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REF = HERE / "parity_e01" / "parity_pc_reference.json"
SIM_DIR = HERE / "gate_a_selftest_simulated"
COMPARATOR = HERE / "compare_parity_all.py"


def write_simulated_device(perturb_index=None, perturb_delta=7):
    ref = json.loads(REF.read_text(encoding="utf-8"))
    scale = ref["output_quantization"]["scale"]
    SIM_DIR.mkdir(parents=True, exist_ok=True)

    samples = []
    for s in ref["samples"]:
        raw = list(s["pc_raw_int8_output"])
        if perturb_index is not None and s["index"] == perturb_index:
            raw = raw[:]
            raw[0] = max(-128, min(127, raw[0] + perturb_delta))
        predicted = max(range(len(raw)), key=lambda i: raw[i])
        samples.append({
            "index": s["index"],
            "found": True,
            "input_fnv1a": s["input_fnv1a"],
            "repeated_inference_identical": True,
            "predicted_class": predicted,
            "raw_int8_output": raw,
            "dequantized_output": [round(v * scale, 6) for v in raw],
        })
        (SIM_DIR / f"parity_raw_output_{s['index']:02d}.bin").write_bytes(
            bytes((v & 0xFF) for v in raw))

    results = {
        "test_name": "SIMULATED_gate_a_comparator_selftest_NOT_device_data",
        "model_path": "/sdcard/plant_ai/model/E01_shift_fixed.espdl",
        "model_sha256_expected": ref["model"]["espdl_sha256"],
        "model_sha256_device": ref["model"]["espdl_sha256"],
        "model_sha256_computed": True,
        "model_sha256_matches": True,
        "model_loaded": True,
        "embedded_test_passed": True,
        "parity_input_found": True,
        "parity_repeated_inference_identical": True,
        "input_exponent": ref["input_quantization"]["exponent"],
        "output_exponent": ref["output_quantization"]["exponent"],
        "output_scale": scale,
        "inference_time_us": None,
        "inference_min_us": None,
        "inference_max_us": None,
        "memory": {"internal_used_by_model": None, "psram_used_by_model": None},
        "parity_samples": samples,
        "error": "",
    }
    (SIM_DIR / "task3c_results.json").write_text(json.dumps(results, indent=2),
                                                encoding="utf-8")
    (SIM_DIR / "SIMULATED_DO_NOT_TREAT_AS_DEVICE_EVIDENCE.txt").write_text(
        "This folder is a tooling self-test for compare_parity_all.py.\n"
        "The 'device' results here were generated on the PC from\n"
        "parity_e01/parity_pc_reference.json. They are NOT ESP32-S3 evidence.\n"
        "Gate A remains NOT RUN until real SD-card data replaces these files.\n",
        encoding="utf-8")


def run_comparator():
    return subprocess.run(
        [sys.executable, str(COMPARATOR), "--device-dir", str(SIM_DIR),
         "--out", str(SIM_DIR)],
        capture_output=True, text=True)


def main():
    print("### CASE 1: simulated vectors identical to PC reference (expect PASS)")
    write_simulated_device(perturb_index=None)
    r1 = run_comparator()
    print(r1.stdout[-1200:])
    if r1.stderr.strip():
        print("STDERR:", r1.stderr.strip())
    print(f"exit code = {r1.returncode}  ({'PASS' if r1.returncode == 0 else 'FAIL'})")
    case1_ok = r1.returncode == 0

    print("\n### CASE 2: index 2 first logit shifted by +7 (expect FAIL)")
    write_simulated_device(perturb_index=2)
    r2 = run_comparator()
    print(r2.stdout[-1200:])
    if r2.stderr.strip():
        print("STDERR:", r2.stderr.strip())
    print(f"exit code = {r2.returncode}  ({'PASS' if r2.returncode == 0 else 'FAIL'})")
    case2_ok = r2.returncode == 1

    print("\n### SELF-TEST VERDICT")
    print(f"  detects exact match      : {'OK' if case1_ok else 'BROKEN'}")
    print(f"  detects a 1-logit mismatch: {'OK' if case2_ok else 'BROKEN'}")
    print("  Reminder: this validates the COMPARATOR only. Gate A is still NOT RUN.")
    sys.exit(0 if (case1_ok and case2_ok) else 1)


if __name__ == "__main__":
    main()
