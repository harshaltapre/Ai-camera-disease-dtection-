"""Task #70 Stage 2: check the claims made in the "INT8 Output Saturation Root Cause Report".

Reads the existing PPQ PC-evaluation CSVs (no inference re-run) and prints, for each
claim, the number computed from the data.

Claims under test (held-out val set, 185 images):
  1. output exponent -6, scale 0.015625, representable range [-2.0, 1.984375]
  2. "Actual Logit Range: [-2.0000, 1.9844]"
  3. 98.4% of images hit both rails (127 and -128)
  4. 52.3% of all output values are -128, 22.8% are 127
  5. 15.7% of images have INT8 argmax ties (= 29/185)
  6. 85.95% validation accuracy

Also tests whether the "logits" column is an independent float measurement or just
int8_output * 2^-6 (a clamped, quantized value). That distinction decides whether
claim 2 can support claim 3's "just barely contains the actual logit range".
"""
import ast
import collections
import csv
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent / "phase7d_task67" / "phase1_eval"
VAL = HERE / "held_out_val_predictions.csv"
TEST = HERE / "test_calibration_contaminated_predictions.csv"
SCALE = 2.0 ** -6


def parse(s):
    return ast.literal_eval(s)


def load(path):
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def bool_(s):
    return str(s).strip().lower() == "true"


def analyze(path, rows):
    n = len(rows)
    print(f"\n=== {path.name}  (n={n}) ===")

    # ---- claim 1 + the logits-vs-int8 dependency test -------------------
    max_abs_dev = 0.0
    n_exact = 0
    for r in rows:
        lg, i8 = parse(r["logits"]), parse(r["int8_output"])
        for a, b in zip(lg, i8):
            max_abs_dev = max(max_abs_dev, abs(a - b * SCALE))
        if all(abs(a - b * SCALE) < 1e-9 for a, b in zip(lg, i8)):
            n_exact += 1
    print(f"[1] scale={SCALE!r} range=[{-128 * SCALE:.6f}, {127 * SCALE:.6f}]")
    print(f"    'logits' column == int8_output * 2^-6 for {n_exact}/{n} rows "
          f"(max abs deviation {max_abs_dev:.3e})")
    print(f"    -> {'DEPENDENT (no independent float measurement in this CSV)' if n_exact == n else 'independent float values present'}")

    flat_i8 = [v for r in rows for v in parse(r["int8_output"])]
    print(f"[2] min/max int8 = {min(flat_i8)}/{max(flat_i8)}  "
          f"-> dequantized [{min(flat_i8) * SCALE:.4f}, {max(flat_i8) * SCALE:.4f}]")

    # ---- claim 3: both rails -------------------------------------------
    both = sum(1 for r in rows if bool_(r["at_positive_rail"]) and bool_(r["at_negative_rail"]))
    pos = sum(1 for r in rows if bool_(r["at_positive_rail"]))
    neg = sum(1 for r in rows if bool_(r["at_negative_rail"]))
    print(f"[3] positive rail(127): {pos}/{n} = {100 * pos / n:.1f}%   "
          f"negative rail(-128): {neg}/{n} = {100 * neg / n:.1f}%   "
          f"BOTH: {both}/{n} = {100 * both / n:.1f}%")

    # verify the flags against the raw ints (the flags could be stale)
    recomputed = sum(1 for r in rows
                     if (127 in parse(r["int8_output"])) and (-128 in parse(r["int8_output"])))
    print(f"    recomputed from int8_output directly: BOTH rails {recomputed}/{n} "
          f"-> {'flags consistent' if recomputed == both else 'FLAG MISMATCH'}")

    # ---- claim 4: value distribution -----------------------------------
    hist = collections.Counter(flat_i8)
    total = len(flat_i8)
    for value in (-128, 127):
        print(f"[4] value {value:>4}: {hist[value]}/{total} = {100 * hist[value] / total:.1f}%")
    print(f"    distinct int8 values used: {len(hist)}   "
          f"top 6: {hist.most_common(6)}")

    # ---- claim 5: ties, and what they mean -----------------------------
    tied_rows = [r for r in rows if bool_(r["int8_argmax_tied"])]
    print(f"[5] int8_argmax_tied: {len(tied_rows)}/{n} = {100 * len(tied_rows) / n:.1f}%")

    # recompute ties independently
    recomputed_ties = 0
    mismatch = 0
    for r in rows:
        i8 = parse(r["int8_output"])
        is_tie = i8.count(max(i8)) > 1
        recomputed_ties += is_tie
        if is_tie != bool_(r["int8_argmax_tied"]):
            mismatch += 1
    print(f"    recomputed: {recomputed_ties}/{n} ({100 * recomputed_ties / n:.1f}%), "
          f"disagreeing with the column in {mismatch} rows")

    tie_sizes = collections.Counter([parse(r["int8_output"]).count(max(parse(r["int8_output"])))
                                     for r in rows])
    print(f"    tie-set size distribution: {dict(sorted(tie_sizes.items()))}")

    pairs = collections.Counter()
    for r in rows:
        i8 = parse(r["int8_output"])
        m = max(i8)
        idx = [k for k, v in enumerate(i8) if v == m]
        if len(idx) > 1:
            pairs[tuple(idx)] += 1
    print(f"    tied index sets: {pairs.most_common()}")

    names = None
    # does the lowest-index tie-break ever change the answer vs float argmax?
    disagree = sum(1 for r in rows
                   if r["predicted_class"] != r["predicted_class_float_argmax"])
    print(f"    predicted_class != predicted_class_float_argmax in {disagree}/{n} rows")

    correct_int8 = sum(1 for r in rows if bool_(r["correct"]))
    print(f"[6] accuracy (as recorded, int8 argmax): {correct_int8}/{n} = {100 * correct_int8 / n:.2f}%")

    # accuracy restricted to the tied subset, and to the non-tied subset
    tc = sum(1 for r in tied_rows if bool_(r["correct"]))
    nt = n - len(tied_rows)
    ntc = correct_int8 - tc
    print(f"    tied subset accuracy:     {tc}/{len(tied_rows)} = "
          f"{100 * tc / len(tied_rows):.1f}%" if tied_rows else "    no ties")
    print(f"    non-tied subset accuracy: {ntc}/{nt} = {100 * ntc / nt:.1f}%")

    # rails vs ties: is the tie almost always the 127 rail?
    tie_at_rail = sum(1 for r in tied_rows if max(parse(r["int8_output"])) == 127)
    print(f"    ties whose max is the +128 rail (127): {tie_at_rail}/{len(tied_rows)}")

    # what margin in float space would a tie require?
    print(f"    a tie needs the two top float logits to fall in one "
          f"{SCALE:.5f} bin (or both be clipped at 127)")


for p, rows in ((VAL, load(VAL)), (TEST, load(TEST))):
    analyze(p, rows)
