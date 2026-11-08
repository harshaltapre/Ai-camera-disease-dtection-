"""Phase 7C addendum: recompute validation metrics on a content-deduplicated,
train-leak-free basis. Reads existing per-image prediction CSVs only - no model
is loaded and no inference is re-run.

Bases:
  A  as-reported            - all 207 manifest rows (what every existing report uses)
  B  deduplicated           - one representative per byte-identical group inside val
  C  deduplicated + leak-free - also drops val images that are byte-identical to a train image
"""

import csv
import hashlib
import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NUM = 5


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def load(rel):
    return list(csv.DictReader(open(ROOT / rel, encoding="utf-8")))


manifest = load("datasets/metadata/split_manifest.csv")
val_rows = [r for r in manifest if r["split"] == "val"]
train_rows = [r for r in manifest if r["split"] == "train"]

val_hash = {}
for r in val_rows:
    p = ROOT / "datasets/processed/val" / r["class_name"] / r["filename"]
    val_hash[r["filename"]] = sha(p)
train_hashes = {}
for r in train_rows:
    p = ROOT / "datasets/processed/train" / r["class_name"] / r["filename"]
    train_hashes.setdefault(sha(p), r["filename"])

# B: keep the first (filename-sorted) member of each duplicate group inside val.
groups = defaultdict(list)
for fn, h in val_hash.items():
    groups[h].append(fn)
dup_groups = {h: sorted(v) for h, v in groups.items() if len(v) > 1}
dropped_dupes = sorted(fn for v in dup_groups.values() for fn in v[1:])

# C: additionally drop any val representative whose bytes also appear in train.
leaked = sorted(fn for fn in val_hash
                if fn not in dropped_dupes and val_hash[fn] in train_hashes)
cross_class = [(h, v) for h, v in sorted(dup_groups.items(), key=lambda kv: kv[1][0])
               if len({next(r["class_name"] for r in val_rows if r["filename"] == f) for f in v}) > 1]

basis = {
    "A_as_reported": set(),
    "B_deduplicated": set(dropped_dupes),
    "C_dedup_and_leak_free": set(dropped_dupes) | set(leaked),
}


def metrics(rows, pred_key, keep):
    t = [int(r["true_label"]) for r in rows if r["filename"] not in keep]
    p = [int(r[pred_key]) for r in rows if r["filename"] not in keep]
    cm = [[0] * NUM for _ in range(NUM)]
    for a, b in zip(t, p):
        cm[a][b] += 1
    precs, recs, f1s = [], [], []
    for c in range(NUM):
        tp = cm[c][c]
        fp = sum(cm[r][c] for r in range(NUM)) - tp
        fn = sum(cm[c]) - tp
        pr = tp / (tp + fp) if tp + fp else 0.0
        rc = tp / (tp + fn) if tp + fn else 0.0
        precs.append(pr)
        recs.append(rc)
        f1s.append(2 * pr * rc / (pr + rc) if pr + rc else 0.0)
    return {"n": len(t), "accuracy": sum(a == b for a, b in zip(t, p)) / len(t),
            "macro_f1": sum(f1s) / NUM}


def run(path, keys):
    rows = list(csv.DictReader(open(ROOT / path, encoding="utf-8")))
    return {k: {b: metrics(rows, k, drop) for b, drop in basis.items()} for k in keys}


models = {}
models.update(run("model_deployment/phase7c_task2_results/phase7c_task2_per_image_results.csv",
                  ["pytorch_pred", "onnx_pred", "tflite_fp32_pred", "tflite_int8_pred"]))
e01 = run("model_deployment/phase7b_task3/experiments/E01_kl_eq_tqt_100/validation_predictions.csv",
          ["espdl_prediction"])
models["e01_espdl_prediction"] = e01["espdl_prediction"]

out = {
    "duplicate_groups_inside_val": [
        {"sha256": h, "filenames": v,
         "labels": sorted({next(r["class_name"] for r in val_rows if r["filename"] == f) for f in v})}
        for h, v in sorted(dup_groups.items(), key=lambda kv: kv[1][0])],
    "cross_class_duplicate_groups": [v for _, v in cross_class],
    "dropped_as_val_duplicates": dropped_dupes,
    "dropped_as_train_identical": leaked,
    "basis_sizes": {b: 207 - len(d) for b, d in basis.items()},
    "metrics": models,
}
dest = ROOT / "model_deployment/phase7c_task2_results/dataset_integrity_recompute.json"
dest.write_text(json.dumps(out, indent=2), encoding="utf-8")

print(f"val duplicate groups: {len(dup_groups)} -> dropped {len(dropped_dupes)} redundant copies")
for v in dup_groups.values():
    labels = {next(r['class_name'] for r in val_rows if r['filename'] == f) for f in v}
    print("   ", " <-> ".join(f"{f}({next(r['label'] for r in val_rows if r['filename']==f)})" for f in v),
          "  <-- CROSS-CLASS" if len(labels) > 1 else "")
print(f"val images byte-identical to a train image: {len(leaked)} -> {leaked}")
print()
print(f"{'model':22s} {'A: as reported':>22s} {'B: dedup':>20s} {'C: dedup+leak-free':>22s}")
for k, v in models.items():
    cells = []
    for b in basis:
        m = v[b]
        cells.append(f"{m['accuracy']:.4f}/{m['macro_f1']:.4f} (n={m['n']})")
    print(f"{k:22s} " + " ".join(f"{c:>{w}}" for c, w in zip(cells, (22, 20, 22))))
print(f"\nwrote {dest}")
