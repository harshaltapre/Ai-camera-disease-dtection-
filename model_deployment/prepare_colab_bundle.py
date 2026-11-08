"""
Phase 7C Task 2 - build the Colab validation bundle.

Packages ONLY the validation split plus the pinned artifacts so the held-out
test images are physically absent from the upload: they cannot be used for
calibration or tuning even by accident.

Usage:
    python model_deployment/prepare_colab_bundle.py

Output:
    model_deployment/phase7c_task2_colab_bundle.zip
    model_deployment/phase7c_task2_colab_bundle_manifest.json
"""

import csv
import hashlib
import json
import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEPLOY = ROOT / "model_deployment"
STAGE = DEPLOY / "phase7c_task2_colab_bundle_stage"
ZIP = DEPLOY / "phase7c_task2_colab_bundle.zip"
MANIFEST_OUT = DEPLOY / "phase7c_task2_colab_bundle_manifest.json"

FILES = {
    "mobilenet_v3_small_best.pt": ROOT / "mobilenet_v3_small_best.pt",
    "mobilenet_v3_small.onnx": ROOT / "mobilenet_v3_small.onnx",
    "class_mapping.json": ROOT / "class_mapping.json",
    "cotton_disease_deployment/cotton_disease.tflite":
        DEPLOY / "cotton_disease_deployment/cotton_disease.tflite",
    "cotton_disease_deployment_int8/cotton_disease_int8.tflite":
        DEPLOY / "cotton_disease_deployment_int8/cotton_disease_int8.tflite",
    "datasets/metadata/split_manifest.csv": ROOT / "datasets/metadata/split_manifest.csv",
    "phase7c_task2_colab_validation.py": DEPLOY / "phase7c_task2_colab_validation.py",
}

EXPECTED_SHA256 = {
    "mobilenet_v3_small_best.pt":
        "af830de18e2e543e296652aab8448602b4c3abdb4bac7cc8d4343e874c899a4a",
    "mobilenet_v3_small.onnx":
        "418a30abb08d4d0b6cacb133510cc63f4b5fcbf7021a02093d1e9c747d1154f5",
    "class_mapping.json":
        "28170e52c82a767b6e81a947e187cc1144885749a5df03e474faba094b44784b",
    "cotton_disease_deployment/cotton_disease.tflite":
        "00845dacee817a0a98777b290172c130135beaf72fad03ba2c6659cd191c4632",
    "cotton_disease_deployment_int8/cotton_disease_int8.tflite":
        "abc0fd795b0d7e16fb6765b6512b481aafc6f43300dc69bcecf75998dce8f0ef",
    "datasets/metadata/split_manifest.csv":
        "4e7575899177625829b1f41226f2b25e9519613fa8381e34f34d898a1e64812a",
}


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def stage_files():
    if STAGE.exists():
        shutil.rmtree(STAGE)
    STAGE.mkdir(parents=True)

    for rel, src in FILES.items():
        if not src.exists():
            raise SystemExit(f"FATAL: missing {src}")
        digest = sha256(src)
        exp = EXPECTED_SHA256.get(rel)
        if exp and digest != exp:
            raise SystemExit(f"FATAL: {rel} sha256 {digest} != pinned {exp}")
        dst = STAGE / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        print(f"  staged {rel:60s} {src.stat().st_size:>10,} B")

    rows = list(csv.DictReader(open(FILES["datasets/metadata/split_manifest.csv"])))
    mapping = {int(k): v for k, v in json.load(open(FILES["class_mapping.json"])).items()}
    val_rows = [r for r in rows if r["split"] == "val"]
    if len(val_rows) != 207:
        raise SystemExit(f"FATAL: expected 207 val rows, got {len(val_rows)}")

    n_bytes = 0
    for r in val_rows:
        label = int(r["label"])
        if mapping[label] != r["class_name"]:
            raise SystemExit(f"FATAL: manifest label {label} != class_mapping "
                             f"{r['class_name']} for {r['filename']}")
        src = ROOT / "datasets/processed/val" / r["class_name"] / r["filename"]
        if not src.exists():
            raise SystemExit(f"FATAL: val image missing on disk: {src}")
        dst = STAGE / "datasets/processed/val" / r["class_name"] / r["filename"]
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        n_bytes += src.stat().st_size
    print(f"  staged {len(val_rows)} validation images ({n_bytes:,} B)")

    # Safety: only val/ may exist under datasets/processed inside the bundle.
    leaked = [p for p in (STAGE / "datasets/processed").iterdir()
              if p.is_dir() and p.name != "val"]
    if leaked:
        raise SystemExit(f"FATAL: non-val split staged: {[p.name for p in leaked]}")
    return len(val_rows), n_bytes


def main():
    print("=" * 70)
    print("PHASE 7C TASK 2  COLAB BUNDLE")
    print("=" * 70)
    n_val, val_bytes = stage_files()

    if ZIP.exists():
        ZIP.unlink()
    entries = sorted(p for p in STAGE.rglob("*") if p.is_file())
    with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as z:
        for p in entries:
            z.write(p, p.relative_to(STAGE).as_posix())

    manifest = {
        "bundle": ZIP.name,
        "zip_bytes": ZIP.stat().st_size,
        "file_count": len(entries),
        "val_images_included": n_val,
        "test_images_included": 0,
        "train_images_included": 0,
        "sha256": {p.relative_to(STAGE).as_posix(): sha256(p) for p in entries},
        "run_instructions": "unzip -q -o phase7c_task2_colab_bundle.zip && "
                            "python phase7c_task2_colab_validation.py",
        "note": "Validation split only. The held-out test images are not in this "
                "archive, so they cannot be used for calibration or tuning.",
    }
    MANIFEST_OUT.write_text(json.dumps(manifest, indent=2))

    print("-" * 70)
    print(f"  zip      : {ZIP}")
    print(f"  size     : {ZIP.stat().st_size / 1024 / 1024:.1f} MB "
          f"({manifest['file_count']} files)")
    print(f"  manifest : {MANIFEST_OUT}")
    print(f"  contents : val split={n_val} images, test split=0, train=0")
    print(f"\n  staging copy kept at {STAGE} for local dry-runs; delete it when done.")


if __name__ == "__main__":
    main()
