import csv
import random
from pathlib import Path

# Set seed for reproducible calibration selection
SEED = 42
random.seed(SEED)

ROOT = Path(".").resolve()
expanded_manifest_path = ROOT / "datasets" / "metadata" / "train_expanded_manifest.csv"
calib_manifest_path = ROOT / "model_deployment" / "task99_int8" / "calibration_manifest.csv"

with open(expanded_manifest_path, 'r', encoding='utf-8') as f:
    rows = list(csv.DictReader(f))

# Strictly filter to training splits only
train_rows = [r for r in rows if r['split'] in ('train', 'train_expanded')]
val_rows = [r for r in rows if r['split'] == 'val']
test_rows = [r for r in rows if r['split'] == 'test']

print(f"Total rows in expanded manifest: {len(rows)}")
print(f"  Training pool:   {len(train_rows)}")
print(f"  Frozen Val pool: {len(val_rows)} (Strictly excluded)")
print(f"  Frozen Test pool:{len(test_rows)} (Strictly excluded)")

# Group by class
by_class = {i: [] for i in range(5)}
for r in train_rows:
    by_class[int(r['class_id'])].append(r)

TARGET_PER_CLASS = 25
selected_calib = []

for c in range(5):
    c_rows = by_class[c]
    # For classes 1 and 3, balance internal and external
    if c in (1, 3):
        orig = [r for r in c_rows if r['split'] == 'train']
        ext = [r for r in c_rows if r['split'] == 'train_expanded']
        # Sort for deterministic selection then sample with fixed seed
        orig.sort(key=lambda x: x['rel_path'])
        ext.sort(key=lambda x: x['rel_path'])
        
        take_orig = 12
        take_ext = 13
        sel = orig[:take_orig] + ext[:take_ext]
    else:
        c_rows.sort(key=lambda x: x['rel_path'])
        sel = c_rows[:TARGET_PER_CLASS]
        
    print(f"Class {c} ({sel[0]['class_name']}): selected {len(sel)} calibration images (total pool: {len(c_rows)})")
    selected_calib.extend(sel)

selected_calib.sort(key=lambda x: (int(x['class_id']), x['rel_path']))
print(f"\nTotal selected calibration images: {len(selected_calib)}")

# Leakage checks
calib_rel_paths = set(r['rel_path'] for r in selected_calib)
val_rel_paths = set(r['rel_path'] for r in val_rows)
test_rel_paths = set(r['rel_path'] for r in test_rows)

assert len(calib_rel_paths.intersection(val_rel_paths)) == 0, "CRITICAL: Validation leakage detected!"
assert len(calib_rel_paths.intersection(test_rel_paths)) == 0, "CRITICAL: Test leakage detected!"

# Check against external field eval manifest
ext_eval_path = ROOT / "datasets" / "metadata" / "external_field_eval_manifest.csv"
with open(ext_eval_path, 'r', encoding='utf-8') as f:
    ext_eval_rows = list(csv.DictReader(f))
ext_eval_paths = set(r['rel_path'] for r in ext_eval_rows)
assert len(calib_rel_paths.intersection(ext_eval_paths)) == 0, "CRITICAL: External evaluation leakage detected!"

print("LEAKAGE AUDIT PASSED: 0 overlap with validation, test, or external evaluation sets.")

# Write calibration manifest
with open(calib_manifest_path, 'w', newline='', encoding='utf-8') as f:
    writer = csv.DictWriter(f, fieldnames=list(selected_calib[0].keys()))
    writer.writeheader()
    writer.writerows(selected_calib)

print(f"Calibration manifest successfully written to: {calib_manifest_path}")
