"""
Task 3E-3: how wide does E01's output exponent have to be to stop clipping logits?

E01_shift_fixed declares output exponent -5, which represents only [-4.0, +3.97] while
the frozen PyTorch baseline's validation logits reach +38.47. Measured consequence
(full_verification_e01.json): 163/207 images pin the top logit at the ceiling and 426 of
1035 output values are clipped, so several classes collapse onto the same int8 rail and
the argmax is decided by tie-breaking rather than by the model.

The archived recommendation was "re-export at -4", but measured on this quantized path -4
still leaves 95/207 images pinned to a rail (the selection doc's 155/207 figure came from
clipping the FP32 logits instead of the executor's int8 output, so the two are not the same
measurement). This sweep measures, per candidate exponent, the three things that actually
matter for a re-export decision: accuracy, how many values clip, and how many images
develop an exact tie at the top (which makes the prediction order-dependent).

It changes the in-memory quantization config only. It does not touch candidate.espdl,
candidate.json or any frozen artifact, so no re-export happens here.

Usage:
  venv_espdl/Scripts/python.exe sweep_e01_output_exponent.py
"""

import json
import pickle
import sys
from pathlib import Path

import numpy as np
import torch

TASK_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TASK_DIR))
sys.path.insert(0, str(TASK_DIR.parent / "phase7b_task3"))

from common import (  # noqa: E402
    calculate_metrics,
    load_image,
    manifest_samples,
    restore_graph_links,
    set_deterministic,
)

from esp_ppq.executor import TorchExecutor  # noqa: E402

E01_DIR = TASK_DIR / "E01_shift_fixed"
OUTPUT = TASK_DIR / "sweep_e01_output_exponent.json"
EXPONENTS = [-6, -5, -4, -3, -2, -1, 0, 1, 2]


def run_at_exponent(executor, graph, samples, exponent):
    """Score the validation split with the graph output quantized at 2**exponent."""
    out_op = graph.variables["output"].source_op
    cfg = out_op.config.output_quantization_config[0]
    cfg.scale = torch.tensor(2.0 ** exponent, dtype=torch.float32)
    cfg.offset = torch.tensor(0.0)

    scale = 2.0 ** exponent
    ceiling, floor = 127 * scale, -128 * scale
    labels, preds = [], []
    sat_high = sat_low = tie_images = rail_images = 0

    for i, sample in enumerate(samples):
        tensor = load_image(sample)
        labels.append(sample["label"])
        with torch.no_grad():
            logits = executor.forward(tensor, output_names=["output"])[0]
        arr = logits.detach().cpu().numpy().ravel()

        raw = np.rint(arr / scale).clip(-128, 127).astype(np.int64)
        sat_high += int(np.sum(raw == 127))
        sat_low += int(np.sum(raw == -128))
        if np.any(raw == 127) or np.any(raw == -128):
            rail_images += 1
        top = raw.max()
        if int(np.sum(raw == top)) > 1:
            tie_images += 1
        # argmax on the clipped int8 vector, i.e. exactly what the firmware reports
        preds.append(int(np.argmax(raw)))

        if (i + 1) % 50 == 0:
            print(f"    exp {exponent:+d}: {i + 1}/{len(samples)}", flush=True)

    metrics = calculate_metrics(labels, preds)
    return {
        "exponent": exponent,
        "scale": scale,
        "representable_range": [floor, ceiling],
        "accuracy": metrics["accuracy"],
        "macro_f1": metrics["macro_f1"],
        "saturated_high_values": sat_high,
        "saturated_low_values": sat_low,
        "images_touching_a_rail": rail_images,
        "images_with_argmax_tie": tie_images,
    }


def main():
    set_deterministic(42)
    print("=" * 70)
    print("TASK 3E-3: E01 output-exponent sweep (207-image validation split)")
    print("=" * 70)

    with open(E01_DIR / "graph.pkl", "rb") as f:
        graph = restore_graph_links(pickle.load(f))
    executor = TorchExecutor(graph=graph, device="cpu")
    samples = manifest_samples("val")
    declared_scale = float(graph.variables["output"].source_op
                           .config.output_quantization_config[0].scale)
    declared_exp = int(round(np.log2(declared_scale)))
    print(f"\n{len(samples)} validation images; declared output exponent {declared_exp:+d}\n")

    results = []
    for exp in EXPONENTS:
        r = run_at_exponent(executor, graph, samples, exp)
        results.append(r)
        print(f"  exponent {exp:+d}: acc={r['accuracy'] * 100:7.4f}%  "
              f"F1={r['macro_f1']:.4f}  "
              f"clip_hi={r['saturated_high_values']:4d} clip_lo={r['saturated_low_values']:4d}  "
              f"rail_imgs={r['images_touching_a_rail']:3d}  ties={r['images_with_argmax_tie']:3d}")

    best = max(results, key=lambda r: r["accuracy"])
    no_clip = [r for r in results
               if r["saturated_high_values"] == 0 and r["saturated_low_values"] == 0]
    no_clip_no_tie = [r for r in no_clip if r["images_with_argmax_tie"] == 0]
    narrowest_no_clip = min(no_clip, key=lambda r: r["exponent"]) if no_clip else None
    narrowest_both = (min(no_clip_no_tie, key=lambda r: r["exponent"])
                      if no_clip_no_tie else None)

    print("\nVERDICT:")
    print(f"  best accuracy in sweep: exponent {best['exponent']:+d} "
          f"({best['accuracy'] * 100:.4f}%)")
    if narrowest_no_clip:
        print(f"  narrowest exponent with zero clipped values: {narrowest_no_clip['exponent']:+d} "
              f"({narrowest_no_clip['accuracy'] * 100:.4f}%, "
              f"{narrowest_no_clip['images_with_argmax_tie']} tie images)")
    else:
        print("  no exponent in range avoids clipping entirely")
    print(f"  narrowest with zero clipping AND zero ties: "
          + (f"{narrowest_both['exponent']:+d} ({narrowest_both['accuracy'] * 100:.4f}%)"
             if narrowest_both else "none in range"))

    with open(OUTPUT, "w", encoding="utf-8") as f:
        json.dump({
            "task": "Phase7B Task 3E-3: E01 output exponent sweep (PC simulation only)",
            "model": "E01_shift_fixed (in-memory scale override; artifact bytes unchanged)",
            "espdl_sha256": "45cff79b75040ce0291f110c14dcbd1ad82501b1096fbe675c0501c65c71fe21",
            "num_images": len(samples),
            "results": results,
            "best_accuracy": best,
            "narrowest_zero_clipping_exponent": narrowest_no_clip,
            "narrowest_zero_clipping_and_zero_tie_exponent": narrowest_both,
            "note": "PC-side ESP-PPQ simulation. No device run; E01 hardware parity remains NOT MEASURED.",
        }, f, indent=2, default=str)
    print(f"\nSaved: {OUTPUT}")


if __name__ == "__main__":
    main()
