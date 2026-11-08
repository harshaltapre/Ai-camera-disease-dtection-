"""
Task 3E-2: run the Task 3C-1 verification harness over the E01 candidate.

E01_shift_fixed declares output exponent -5 (scale 0.03125), which represents only
[-4.00, 3.97]. All five parity samples already pin at least two of the five logits to
the int8 rails, so the E07-style saturation count has to be measured before E01 can be
compared with E07 on the pending candidate-selection decision.

Reuses run_full_validation() from full_verification.py so the numbers are directly
comparable with the archived corrected-E07 report. Writes a separate JSON; the E07
evidence is not touched.
"""

import hashlib
import json
import pickle
import sys
from pathlib import Path

TASK_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TASK_DIR))
sys.path.insert(0, str(TASK_DIR.parent / "phase7b_task3"))

from common import restore_graph_links, set_deterministic  # noqa: E402
from full_verification import run_full_validation  # noqa: E402

E01_DIR = TASK_DIR / "E01_shift_fixed"
OUTPUT = TASK_DIR / "full_verification_e01.json"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    set_deterministic(42)

    print("=" * 70)
    print("TASK 3E-2: FULL VERIFICATION OF E01_shift_fixed (per-tensor int8)")
    print("=" * 70)

    with open(E01_DIR / "graph.pkl", "rb") as f:
        graph = restore_graph_links(pickle.load(f))
    print(f"\nOperations: {len(graph.operations)}  Variables: {len(graph.variables)}")

    print("\n[1] Running full validation on E01_shift_fixed...")
    e01 = run_full_validation(graph, "val")

    oq = e01["output_quantization"]
    print(f"  Accuracy:            {e01['accuracy'] * 100:.4f}%")
    print(f"  Macro F1:            {e01['macro_f1']:.4f}")
    print(f"  PyTorch agreement:   {e01['pytorch_agreement']:.4f}")
    print(f"  Logit correlation:   {e01['logit_correlation']:.4f}")
    print(f"  Output scale:        {oq['scale']} (exponent {oq['exponent']})")
    print(f"  Representable:       [{oq['min_representable']:.4f}, {oq['max_representable']:.4f}]")
    print(f"  Observed logits:     [{oq['observed_logit_min']:.4f}, {oq['observed_logit_max']:.4f}]")
    print(f"  Saturated high:      {oq['saturated_high_values']}")
    print(f"  Saturated low:       {oq['saturated_low_values']}")
    print(f"  Positive-rail imgs:  {oq['positive_rail_images']} / {e01['num_images']}")

    print("\n[2] Re-reading the archived corrected-E07 report for comparison...")
    with open(TASK_DIR / "full_verification.json", "r", encoding="utf-8") as f:
        e07 = json.load(f)["corrected_e07"]["metrics"]
    e07oq = e07["output_quantization"]

    compare = {
        "e01_accuracy": e01["accuracy"],
        "e07_accuracy": e07["accuracy"],
        "accuracy_diff": e01["accuracy"] - e07["accuracy"],
        "e01_macro_f1": e01["macro_f1"],
        "e07_macro_f1": e07["macro_f1"],
        "macro_f1_diff": e01["macro_f1"] - e07["macro_f1"],
        "e01_pytorch_agreement": e01["pytorch_agreement"],
        "e07_pytorch_agreement": e07["pytorch_agreement"],
        "e01_output_exponent": oq["exponent"],
        "e07_output_exponent": e07oq["exponent"],
        "e01_saturated_high": oq["saturated_high_values"],
        "e01_saturated_low": oq["saturated_low_values"],
        "e07_saturated_high": e07oq["saturated_high_values"],
        "e07_saturated_low": e07oq["saturated_low_values"],
    }
    print(f"  accuracy E01={compare['e01_accuracy'] * 100:.4f}%  "
          f"E07={compare['e07_accuracy'] * 100:.4f}%  diff={compare['accuracy_diff'] * 100:+.4f} pp")
    print(f"  macro_f1 E01={compare['e01_macro_f1']:.4f}  E07={compare['e07_macro_f1']:.4f}  "
          f"diff={compare['macro_f1_diff']:+.4f}")
    print(f"  saturation E01 high/low={compare['e01_saturated_high']}/{compare['e01_saturated_low']}"
          f"   E07 high/low={compare['e07_saturated_high']}/{compare['e07_saturated_low']}")

    report = {
        "task": "Phase7B Task 3E-2: full-validation verification of E01_shift_fixed",
        "model": {
            "name": "E01_shift_fixed (per-tensor int8, SE-shift-fixed)",
            "path": str(E01_DIR / "candidate.espdl"),
            "sha256": sha256(E01_DIR / "candidate.espdl"),
            "size_bytes": (E01_DIR / "candidate.espdl").stat().st_size,
        },
        "metrics": e01,
        "comparison_to_e07": compare,
        "note": "Device parity for E01 remains NOT MEASURED; this is PC-side simulation only.",
    }
    with open(OUTPUT, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, default=str)
    print(f"\nSaved: {OUTPUT}")


if __name__ == "__main__":
    main()
