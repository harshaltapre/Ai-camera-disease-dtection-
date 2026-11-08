"""Task #70 Stage 2: measure the TRUE float logits behind the INT8 saturation claims.

Why this exists
---------------
phase1_evaluate_pc.py records `logits` from ESP-PPQ's TorchExecutor, which returns the
*fake-quantised* output: value == int8 * 2^-6 to within rounding. Its range is therefore
[-2.0, 1.984375] by construction, and cannot be used as evidence that "the actual logit
range just barely fits the representable range". This script measures the unclamped
logits of the float model (mobilenet_v3_small_best.pt, the checkpoint the ONNX was
exported from) on the same 185 held-out validation images, so the overflow claim, the
exponent -4 proposal, and the "15.7% of predictions are tie-break artifacts" claim can
each be tested against real numbers.

This is PPQ/PyTorch PC evaluation. It is NOT bit-exact ESP-DL hardware parity, and the
float logits are not the quantised graph's own pre-quant values -- they are the nearest
available reference for "what the network really wants to say". Every divergence between
float argmax and int8 argmax is reported, not assumed away.
"""
import ast
import collections
import csv
import sys
from pathlib import Path

import numpy as np
import torch

ROOT = Path(r"D:\Student Projects\Plant_Disease_Identifier -loacal")
sys.path.insert(0, str(ROOT / "model_deployment" / "phase7b_task3"))
sys.path.insert(0, str(ROOT / "model_deployment" / "phase7d_task67"))

from common import (  # noqa: E402
    CLASS_NAMES, DATASET_ROOT, load_image, load_pytorch_model,
)

CSV_PATH = (ROOT / "model_deployment" / "phase7d_task67" / "phase1_eval"
            / "held_out_val_predictions.csv")
EXONENTS = (-6, -5, -4, -3, -2)
OUT_DIR = ROOT / "model_deployment" / "phase7e_task68" / "stage2"


def quantize(logits, scale):
    """round-half-up then clamp to int8 -- the same convention the PC evaluator used."""
    return np.clip(np.floor(logits / scale + 0.5), -128, 127).astype(np.int8)


def argmax_low_first(values):
    """TorchExecutor/numpy argmax and the firmware loop both return the first (lowest)
    index achieving the maximum."""
    return int(np.argmax(values))


def main():
    rows = list(csv.DictReader(CSV_PATH.open(newline="", encoding="utf-8")))
    model, meta = load_pytorch_model()
    print(f"checkpoint epoch={meta['epoch']} val_acc={meta['val_acc']:.4f}", flush=True)

    float_logits = np.zeros((len(rows), 5), dtype=np.float64)
    int8_recorded = np.zeros((len(rows), 5), dtype=np.int64)
    true_labels = np.zeros(len(rows), dtype=np.int64)

    with torch.no_grad():
        for i, row in enumerate(rows):
            sample = {"path": DATASET_ROOT / row["filename"]}
            out = model(load_image(sample)).numpy().ravel().astype(np.float64)
            float_logits[i] = out
            int8_recorded[i] = ast.literal_eval(row["int8_output"])
            true_labels[i] = int(row["true_label"])

    print(f"\nn={len(rows)} images, 5 classes -> {float_logits.size} logit values")
    print(f"float logit range: [{float_logits.min():.4f}, {float_logits.max():.4f}]")
    print(f"per-class float range:")
    for c, name in enumerate(CLASS_NAMES):
        col = float_logits[:, c]
        print(f"  {name:<18} [{col.min():7.3f}, {col.max():7.3f}]  mean {col.mean():7.3f}")
    q = np.percentile(float_logits, [1, 5, 50, 95, 99])
    print(f"float logit percentiles 1/5/50/95/99: {np.round(q, 3).tolist()}")

    print(f"\n{'exp':>4} {'scale':>9} {'range':>18} {'clipped vals':>13} "
          f"{'imgs w/ clip':>13} {'ties':>8} {'acc':>8} {'tie-vs-float':>13}")
    summary = {}
    for exp in EXONENTS:
        scale = 2.0 ** exp
        lo, hi = -128 * scale, 127 * scale
        q8 = np.array([[quantize(v, scale) for v in row] for row in float_logits])
        clipped = int(((float_logits < lo) | (float_logits > hi)).sum())
        imgs_clip = int(np.any((float_logits < lo) | (float_logits > hi), axis=1).sum())
        ties = np.array([np.sum(row == row.max()) > 1 for row in q8])
        preds = np.array([argmax_low_first(row) for row in q8])
        acc = float(np.mean(preds == true_labels))
        # among the tied images, how many of the int8 tie-breaks pick the float winner?
        fl_pred = np.array([int(np.argmax(row)) for row in float_logits])
        tie_idx = np.nonzero(ties)[0]
        agree = int(np.sum(preds[tie_idx] == fl_pred[tie_idx])) if tie_idx.size else 0
        summary[exp] = dict(scale=scale, ties=int(ties.sum()), acc=acc,
                            tie_agree_with_float=agree, imgs_clip=imgs_clip,
                            clipped=clipped)
        print(f"{exp:>4} {scale:>9.5f} [{lo:>7.3f},{hi:>7.4f}] {clipped:>6}/{q8.size} "
              f"{imgs_clip:>6}/{len(rows)} {int(ties.sum()):>8} "
              f"{acc * 100:>7.2f}% {agree:>6}/{tie_idx.size}")

    fl_pred = np.array([int(np.argmax(row)) for row in float_logits])
    fl_acc = float(np.mean(fl_pred == true_labels))
    print(f"\nfloat argmax accuracy on the same 185: {fl_acc * 100:.2f}%")
    print(f"int8@-6 (as recorded from the W8A8 graph) accuracy: "
          f"{np.mean([argmax_low_first(r) for r in int8_recorded] == true_labels) * 100:.2f}%")

    print("\n=== the 29 recorded INT8 ties, judged against the float logits ===")
    tie_rows = [(i, r) for i, r in enumerate(rows)
                if list(int8_recorded[i]).count(int(int8_recorded[i].max())) > 1]
    print(f"count: {len(tie_rows)}")
    outcomes = collections.Counter()
    details = []
    for i, row in tie_rows:
        i8 = int8_recorded[i]
        tied = [k for k, v in enumerate(i8) if v == i8.max()]
        fl = float_logits[i]
        fwin = int(np.argmax(fl))
        chosen = argmax_low_first(i8)
        truth = int(true_labels[i])
        if chosen == fwin:
            tag = "tie-break matches float winner"
        else:
            tag = "tie-break != float winner"
        outcomes[(tag, chosen == truth, fwin == truth)] += 1
        details.append({
            "filename": row["filename"], "true": CLASS_NAMES[truth],
            "tied_classes": [CLASS_NAMES[k] for k in tied],
            "int8_chosen": CLASS_NAMES[chosen], "float_winner": CLASS_NAMES[fwin],
            "float_top2_gap": float(np.sort(fl)[-1] - np.sort(fl)[-2]),
            "float_values": [round(float(v), 4) for v in fl],
        })
    for (tag, chosen_ok, float_ok), n in sorted(outcomes.items()):
        print(f"  {tag:<32} int8 correct={chosen_ok} float correct={float_ok}: {n}")

    gaps = np.array([d["float_top2_gap"] for d in details])
    print(f"\ntop1-top2 float gap on the 29 tie images: "
          f"min {gaps.min():.4f} median {np.median(gaps):.4f} max {gaps.max():.4f}")
    print(f"  gaps below the -6 bin width (0.0156): "
          f"{int((gaps < 0.015625).sum())}/29   below the -4 bin width (0.0625): "
          f"{int((gaps < 0.0625).sum())}/29")
    gaps_all = np.sort(float_logits, axis=1)[:, -1] - np.sort(float_logits, axis=1)[:, -2]
    print(f"all 185: top1-top2 float gap  min {gaps_all.min():.4f} "
          f"median {np.median(gaps_all):.4f} max {gaps_all.max():.4f}")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    import json
    (OUT_DIR / "float_vs_int8_logits.json").write_text(json.dumps({
        "source_csv": str(CSV_PATH),
        "checkpoint": meta,
        "n_images": len(rows),
        "float_logit_min": float(float_logits.min()),
        "float_logit_max": float(float_logits.max()),
        "float_argmax_accuracy": fl_acc,
        "per_exponent": {str(k): v for k, v in summary.items()},
        "tie_details": details,
        "note": ("float logits from mobilenet_v3_small_best.pt on identical "
                 "common.load_image preprocessing; int8 columns are the W8A8 "
                 "fake-quant graph outputs already recorded by Task #67"),
    }, indent=2), encoding="utf-8")
    print(f"\nwrote {OUT_DIR / 'float_vs_int8_logits.json'}")


if __name__ == "__main__":
    main()
