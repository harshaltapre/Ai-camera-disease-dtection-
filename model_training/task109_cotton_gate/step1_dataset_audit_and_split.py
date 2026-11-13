"""
Task 109 - Step 1: Dataset Audit, Provenance, Duplicate Check & Leakage-Free Splits
Generates:
  - manifests/train_manifest.csv
  - manifests/val_manifest.csv
  - manifests/test_manifest.csv
  - manifests/external_cotton_manifest.csv
  - dataset_audit_summary.json
  - non_leaf_data/{train,val,test}/...
"""

import os
import csv
import json
import glob
import hashlib
import random
from collections import defaultdict
import numpy as np
from PIL import Image, ImageFilter, ImageDraw

BASE_DIR = r"d:\Student Projects\Plant_Disease_Identifier -loacal"
OUT_DIR = os.path.join(BASE_DIR, "model_training", "task109_cotton_gate")
MANIFEST_DIR = os.path.join(OUT_DIR, "manifests")
NONLEAF_DIR = os.path.join(OUT_DIR, "non_leaf_data")

os.makedirs(MANIFEST_DIR, exist_ok=True)
os.makedirs(NONLEAF_DIR, exist_ok=True)

def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()

def dhash_image(path, hash_size=8):
    with Image.open(path) as img:
        img = img.convert("L").resize((hash_size + 1, hash_size), Image.BILINEAR)
        pixels = np.asarray(img, dtype=np.int16)
        diff = pixels[:, 1:] > pixels[:, :-1]
        val = 0
        for b in diff.flatten():
            val = (val << 1) | int(b)
        return val

def generate_nonleaf_image(category, rng, split_shift=0.0):
    """
    Generate realistic 224x224 synthetic non-leaf images with domain randomization.
    split_shift shifts color/frequency distributions for independent_test generalization.
    """
    W, H = 224, 224
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)

    if category == "skin":
        base = np.array([195, 142, 112], dtype=np.float32) + rng.uniform(-35, 30, 3) + split_shift * 10
        base = np.clip(base, [110, 70, 50], [245, 210, 185])
        # Smooth lighting gradient + palm crease lines
        grad = (xx / W - 0.5) * rng.uniform(-30, 30) + (yy / H - 0.5) * rng.uniform(-25, 25)
        arr = np.full((H, W, 3), base, dtype=np.float32) + grad[:, :, None]
        img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
        draw = ImageDraw.Draw(img)
        for _ in range(rng.randint(3, 8)):
            x0, y0 = rng.randint(0, W), rng.randint(0, H)
            x1, y1 = rng.randint(0, W), rng.randint(0, H)
            c = tuple(int(np.clip(v - rng.uniform(15, 35), 0, 255)) for v in base)
            draw.line([(x0, y0), (x1, y1)], fill=c, width=rng.randint(1, 3))
        img = img.filter(ImageFilter.GaussianBlur(rng.uniform(0.8, 1.8)))
        arr = np.asarray(img, dtype=np.float32) + rng.normal(0, rng.uniform(3, 8), (H, W, 3))
        return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))

    elif category == "wood":
        base = np.array([145, 100, 65], dtype=np.float32) + rng.uniform(-30, 30, 3) + split_shift * 8
        base = np.clip(base, [60, 40, 25], [210, 175, 130])
        freq = rng.uniform(0.08, 0.25)
        angle = rng.uniform(0, np.pi)
        coord = xx * np.cos(angle) + yy * np.sin(angle)
        grain = np.sin(coord * freq + np.sin(coord * 0.03) * 3.0) * rng.uniform(8, 22)
        arr = np.full((H, W, 3), base, dtype=np.float32) + grain[:, :, None]
        arr += rng.normal(0, rng.uniform(3, 7), (H, W, 3))
        return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(rng.uniform(0.5, 1.2)))

    elif category == "green_plastic":
        # Specifically models Task 89/108 green plastic/glass bottle with specular highlights
        g_val = rng.uniform(110, 210)
        r_val = g_val * rng.uniform(0.15, 0.65)
        b_val = g_val * rng.uniform(0.15, 0.60)
        base = np.array([r_val, g_val, b_val], dtype=np.float32)
        # Cylindrical shading + specular highlight
        cx = rng.uniform(0.2, 0.8) * W
        cyl = -((xx - cx) / (W * 0.5)) ** 2 * rng.uniform(30, 70)
        spec = np.exp(-((xx - cx * 0.9) ** 2) / rng.uniform(80, 400)) * rng.uniform(40, 95)
        arr = np.full((H, W, 3), base, dtype=np.float32) + cyl[:, :, None] + spec[:, :, None]
        arr += rng.normal(0, rng.uniform(4, 12), (H, W, 3))
        return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(rng.uniform(0.5, 1.4)))

    elif category == "grass":
        base = np.array([45, 125, 38], dtype=np.float32) + rng.uniform(-15, 25, 3)
        arr = np.full((H, W, 3), base, dtype=np.float32)
        img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
        draw = ImageDraw.Draw(img)
        for _ in range(rng.randint(60, 140)):
            x0 = rng.randint(0, W)
            y0 = rng.randint(0, H)
            dx = rng.randint(-12, 12)
            dy = rng.randint(25, 90)
            col = (
                int(np.clip(base[0] + rng.uniform(-20, 35), 0, 255)),
                int(np.clip(base[1] + rng.uniform(-35, 45), 0, 255)),
                int(np.clip(base[2] + rng.uniform(-15, 25), 0, 255)),
            )
            draw.line([(x0, y0), (x0 + dx, y0 - dy)], fill=col, width=rng.randint(1, 3))
        return img.filter(ImageFilter.GaussianBlur(rng.uniform(0.3, 1.0)))

    elif category == "background_wall":
        val = rng.uniform(100, 235)
        base = np.array([val, val + rng.uniform(-8, 8), val + rng.uniform(-8, 8)], dtype=np.float32)
        grad = (xx / W - 0.5) * rng.uniform(-35, 35) + (yy / H - 0.5) * rng.uniform(-35, 35)
        arr = np.full((H, W, 3), base, dtype=np.float32) + grad[:, :, None]
        arr += rng.normal(0, rng.uniform(2, 8), (H, W, 3))
        return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))

    elif category == "random_clutter":
        bg = rng.integers(40, 210, size=3)
        img = Image.new("RGB", (W, H), tuple(int(c) for c in bg))
        draw = ImageDraw.Draw(img)
        for _ in range(rng.randint(8, 25)):
            x0, y0 = rng.randint(0, W - 20), rng.randint(0, H - 20)
            x1, y1 = x0 + rng.randint(10, 80), y0 + rng.randint(10, 80)
            col = tuple(int(c) for c in rng.integers(0, 255, size=3))
            if rng.random() < 0.5:
                draw.rectangle([x0, y0, x1, y1], fill=col)
            else:
                draw.ellipse([x0, y0, x1, y1], fill=col)
        arr = np.asarray(img, dtype=np.float32) + rng.normal(0, rng.uniform(3, 10), (H, W, 3))
        return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))

    else:  # dark_or_overexposed
        if rng.random() < 0.5:
            # Very dark
            arr = rng.uniform(2, 22, (H, W, 3))
        else:
            # Overexposed
            arr = rng.uniform(238, 255, (H, W, 3))
        return Image.fromarray(arr.astype(np.uint8))


def main():
    print("=== TASK 109 STEP 1: DATASET AUDIT & SPLITTING ===")
    audit = {"provenance": {}, "duplicates": {}, "splits": {}}

    # 1. Audit Cotton Baseline (datasets/processed/{train, val, test})
    cotton_splits = {"train": [], "val": [], "test": []}
    cotton_hashes = {}
    dup_cotton_within = 0
    dup_cotton_cross = {"train_val": 0, "train_test": 0, "val_test": 0}
    excluded_dups = []

    for sp in ["train", "val", "test"]:
        sp_dir = os.path.join(BASE_DIR, "datasets", "processed", sp)
        for cls in sorted(os.listdir(sp_dir)):
            cls_dir = os.path.join(sp_dir, cls)
            if not os.path.isdir(cls_dir):
                continue
            for p in sorted(glob.glob(os.path.join(cls_dir, "*.*"))):
                h = sha256_file(p)
                if h in cotton_hashes:
                    orig_sp, orig_cls, orig_p = cotton_hashes[h]
                    if orig_sp == sp:
                        dup_cotton_within += 1
                    else:
                        key = f"{orig_sp}_{sp}"
                        if key in dup_cotton_cross:
                            dup_cotton_cross[key] += 1
                    excluded_dups.append({"duplicate": p, "split": sp, "original": orig_p, "original_split": orig_sp, "sha256": h})
                    continue
                cotton_hashes[h] = (sp, cls, p)
                cotton_splits[sp].append({
                    "path": p,
                    "binary_label": "Cotton_Leaf",
                    "three_class_label": "Cotton_Leaf",
                    "sub_category": cls,
                    "source": f"Mendeley_Cotton_{sp}",
                    "sha256": h
                })

    print(f"Cotton Processed (deduped): train={len(cotton_splits['train'])}, val={len(cotton_splits['val'])}, test={len(cotton_splits['test'])}")
    print(f"  Removed duplicates: within_split={dup_cotton_within}, cross_split={dup_cotton_cross}")
    audit["duplicates"]["cotton_processed_within_split_removed"] = dup_cotton_within
    audit["duplicates"]["cotton_processed_cross_split_removed"] = dup_cotton_cross

    # 2. Audit External Cotton (SAR_CLD_2024) - Held out 100%
    ext_cotton = []
    ext_dir = os.path.join(BASE_DIR, "datasets", "external", "cotton", "SAR_CLD_2024")
    ext_cross_dups = 0
    for cls in sorted(os.listdir(ext_dir)):
        cls_dir = os.path.join(ext_dir, cls)
        if not os.path.isdir(cls_dir):
            continue
        for p in sorted(glob.glob(os.path.join(cls_dir, "*.*"))):
            h = sha256_file(p)
            if h in cotton_hashes:
                ext_cross_dups += 1
            ext_cotton.append({
                "path": p,
                "binary_label": "Cotton_Leaf",
                "three_class_label": "Cotton_Leaf",
                "sub_category": cls,
                "source": "SAR_CLD_2024_heldout",
                "sha256": h
            })
    print(f"External Cotton (SAR_CLD_2024): N={len(ext_cotton)}, cross_dups_with_processed={ext_cross_dups}")
    audit["duplicates"]["external_cotton_cross_sha256_collisions"] = ext_cross_dups

    # 3. Audit Non-Cotton Leaves (PlantVillage Color)
    pv_dir = os.path.join(BASE_DIR, "datasets", "raw", "plantvillage", "raw", "color")
    pv_by_crop = defaultdict(list)
    pv_seen_hashes = set()
    pv_dups = 0

    for cls_folder in sorted(os.listdir(pv_dir)):
        full_cls = os.path.join(pv_dir, cls_folder)
        if not os.path.isdir(full_cls):
            continue
        crop_name = cls_folder.split("___")[0]
        files = sorted(glob.glob(os.path.join(full_cls, "*.*")))
        for p in files:
            pv_by_crop[crop_name].append((cls_folder, p))

    # Sample & deduplicate per crop cleanly into train / threshold_val / independent_test
    # Major 8 crops get 150 independent_test images each (=1200 test), plus train & val
    rng = random.Random(2026109)
    nc_train, nc_val, nc_test = [], [], []

    for crop_name, items in sorted(pv_by_crop.items()):
        rng.shuffle(items)
        unique_items = []
        for cls_folder, p in items:
            # Cap scan per crop to max 450 so SHA-256 hashing is fast & balanced
            if len(unique_items) >= 450:
                break
            h = sha256_file(p)
            if h in pv_seen_hashes or h in cotton_hashes:
                pv_dups += 1
                continue
            pv_seen_hashes.add(h)
            unique_items.append((cls_folder, p, h))

        # Partition without overlap:
        # Take 150 for independent_test (if available, else 35%), 40 for val, up to 140 for train
        n_avail = len(unique_items)
        n_test = min(150, int(n_avail * 0.40))
        n_val = min(40, int(n_avail * 0.12))
        n_train = min(140, n_avail - n_test - n_val)

        for idx, (cls_folder, p, h) in enumerate(unique_items):
            rec = {
                "path": p,
                "binary_label": "Non_Cotton",
                "three_class_label": "Non_Cotton_Leaf",
                "sub_category": crop_name,
                "source": f"PlantVillage_{cls_folder}",
                "sha256": h
            }
            if idx < n_train:
                nc_train.append(rec)
            elif idx < n_train + n_val:
                nc_val.append(rec)
            elif idx < n_train + n_val + n_test:
                nc_test.append(rec)

    print(f"PlantVillage Non-Cotton (14 crops): train={len(nc_train)}, val={len(nc_val)}, test={len(nc_test)}, dups_skipped={pv_dups}")
    audit["duplicates"]["plantvillage_sha256_dups_skipped"] = pv_dups

    # 4. Generate Non-Leaf Dataset (Disjoint seeds & distributions per split)
    categories = ["skin", "wood", "green_plastic", "grass", "background_wall", "random_clutter", "dark_or_overexposed"]
    nl_counts = {"train": 150, "val": 40, "test": 50}
    nl_splits = {"train": [], "val": [], "test": []}

    class PyRng:
        def __init__(self, seed):
            self.r = random.Random(seed)
            self.np_r = np.random.default_rng(seed)
        def uniform(self, a, b, size=None):
            if size is None:
                return self.r.uniform(a, b)
            return self.np_r.uniform(a, b, size=size)
        def randint(self, a, b):
            return self.r.randint(a, b)
        def random(self):
            return self.r.random()
        def integers(self, a, b, size=None):
            return self.np_r.integers(a, b, size=size)
        def normal(self, loc, scale, size):
            return self.np_r.normal(loc, scale, size)

    split_seeds = {"train": 1001, "val": 2002, "test": 9999}
    split_shifts = {"train": 0.0, "val": 0.5, "test": -0.8}

    for sp in ["train", "val", "test"]:
        sp_rng = PyRng(split_seeds[sp])
        for cat in categories:
            cat_dir = os.path.join(NONLEAF_DIR, sp, cat)
            os.makedirs(cat_dir, exist_ok=True)
            for i in range(nl_counts[sp]):
                out_p = os.path.join(cat_dir, f"{cat}_{sp}_{i:03d}.png")
                if not os.path.exists(out_p):
                    img = generate_nonleaf_image(cat, sp_rng, split_shift=split_shifts[sp])
                    img.save(out_p)
                h = sha256_file(out_p)
                nl_splits[sp].append({
                    "path": out_p,
                    "binary_label": "Non_Cotton",
                    "three_class_label": "Non_Leaf_Object",
                    "sub_category": cat,
                    "source": f"Synthetic_NonLeaf_{sp}",
                    "sha256": h
                })

    print(f"Non-Leaf Objects (7 categories): train={len(nl_splits['train'])}, val={len(nl_splits['val'])}, test={len(nl_splits['test'])}")

    # 5. Write Manifests & Verify Zero Hash Overlap Across Splits
    all_train = cotton_splits["train"] + nc_train + nl_splits["train"]
    all_val = cotton_splits["val"] + nc_val + nl_splits["val"]
    all_test = cotton_splits["test"] + nc_test + nl_splits["test"]

    train_hashes = set(r["sha256"] for r in all_train)
    val_hashes = set(r["sha256"] for r in all_val)
    test_hashes = set(r["sha256"] for r in all_test)

    ov_tv = len(train_hashes & val_hashes)
    ov_tt = len(train_hashes & test_hashes)
    ov_vt = len(val_hashes & test_hashes)
    print(f"Cross-split SHA-256 overlap: train-val={ov_tv}, train-test={ov_tt}, val-test={ov_vt}")
    assert ov_tv == 0 and ov_tt == 0 and ov_vt == 0, "LEAKAGE DETECTED!"

    def write_manifest(filename, rows):
        p = os.path.join(MANIFEST_DIR, filename)
        with open(p, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=["path", "binary_label", "three_class_label", "sub_category", "source", "sha256"])
            w.writeheader()
            w.writerows(rows)

    write_manifest("train_manifest.csv", all_train)
    write_manifest("val_manifest.csv", all_val)
    write_manifest("test_manifest.csv", all_test)
    write_manifest("external_cotton_manifest.csv", ext_cotton)

    audit["splits"] = {
        "train": {"cotton": len(cotton_splits["train"]), "non_cotton_leaf": len(nc_train), "non_leaf": len(nl_splits["train"]), "total": len(all_train)},
        "threshold_val": {"cotton": len(cotton_splits["val"]), "non_cotton_leaf": len(nc_val), "non_leaf": len(nl_splits["val"]), "total": len(all_val)},
        "independent_test": {"cotton": len(cotton_splits["test"]), "non_cotton_leaf": len(nc_test), "non_leaf": len(nl_splits["test"]), "total": len(all_test)},
        "external_cotton_heldout": {"cotton": len(ext_cotton)}
    }
    audit["duplicates"]["cross_split_overlap"] = {"train_val": ov_tv, "train_test": ov_tt, "val_test": ov_vt}

    with open(os.path.join(OUT_DIR, "dataset_audit_summary.json"), "w") as f:
        json.dump(audit, f, indent=2)
    print("Step 1 completed cleanly. Manifests saved to:", MANIFEST_DIR)

if __name__ == "__main__":
    main()
