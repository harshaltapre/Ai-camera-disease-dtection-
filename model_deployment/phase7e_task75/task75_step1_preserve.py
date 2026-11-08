"""Task #75 Step 1: preserve artifacts, then work only on copies.

Three groups are captured with SHA-256 + size:
  * the Task #73 firmware build (already preserved by Task #74),
  * the Task #74 regression-build output,
  * the production W8A8 model artifacts (.espdl, .info, .json) from BOTH
    directories that hold them, plus the SD-card path the firmware loads.

Copies are written once and never overwritten: a re-run with a non-empty
destination aborts rather than silently re-copying.  Every source is hashed
before and after copying, so an accidental write-through to a production file
would show up as a changed post-hash instead of going unnoticed.

Read-only with respect to everything it preserves; creates files only under
flash_backups/20261107_task75_preaudit/ and this folder.
"""

import hashlib
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(r"D:\Student Projects\Plant_Disease_Identifier -loacal")
OUT_DIR = Path(__file__).resolve().parent
CAPTURE = ROOT / "firmware/esp32/flash_backups/20261107_task75_preaudit"

EXPECTED_PRODUCTION_SHA = (
    "a9e8ea141e300f4aa79cdebe36f9d275b6ba030740cb5d2790d1e24d777c9840")
EXPECTED_PRODUCTION_SIZE = 1788944
# The path the firmware actually opens (espdl_inference_main.cpp kModelPath).
SD_MODEL_PATH_ON_DEVICE = "/sdcard/plant_ai/model/cotton_disease_espdl_w8a8_optimized.espdl"

TASK73_DIR = ROOT / "firmware/esp32/flash_backups/20261107_task74_preaudit_task73_build"
TASK74_BUILD = ROOT / "firmware/esp32/espdl_inference/build"

# Names are relative to the source dir, so the IDF's build subdirectories are
# captured too (bootloader/ and partition_table/ are not top-level in build/).
GROUPS = {
    "task73_firmware": (TASK73_DIR, [
        "espdl_inference.bin", "espdl_inference.elf",
        "bootloader.bin", "partition-table.bin", "PRESERVE_MANIFEST.json"]),
    "task74_firmware": (TASK74_BUILD, [
        "espdl_inference.bin", "espdl_inference.elf",
        "bootloader/bootloader.bin", "partition_table/partition-table.bin",
        "flash_args"]),
    "production_model": (ROOT / "model_deployment/espdl_w8a8_optimized_output", [
        "cotton_disease_espdl_w8a8_optimized.espdl",
        "cotton_disease_espdl_w8a8_optimized.info",
        "cotton_disease_espdl_w8a8_optimized.json"]),
    "production_model_baseline_copy": (ROOT / "model_deployment/baseline_w8a8_optimized", [
        "cotton_disease_espdl_w8a8_optimized.espdl",
        "cotton_disease_espdl_w8a8_optimized.info",
        "cotton_disease_espdl_w8a8_optimized.json"]),
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    for group, (src_dir, _) in GROUPS.items():
        if not src_dir.is_dir():
            raise SystemExit(f"missing source directory for {group}: {src_dir}")

    report = {
        "task": "Task #75 Step 1: artifact preservation (copies only)",
        "capture_dir": str(CAPTURE),
        "groups": {},
        "checks": {},
    }

    for group, (src_dir, names) in GROUPS.items():
        dest_dir = CAPTURE / group
        dest_dir.mkdir(parents=True, exist_ok=True)
        entries = []
        for name in names:
            src = src_dir / name
            if not src.exists():
                entries.append({"file": name, "status": "ABSENT_IN_SOURCE"})
                continue
            before = sha256(src)
            size_before = src.stat().st_size
            dest = dest_dir / Path(name).name
            # Never overwrite.  An existing copy must already be identical, so a
            # re-run verifies the earlier capture instead of quietly replacing it.
            if dest.exists():
                existing = sha256(dest)
                if existing != before:
                    raise SystemExit(
                        f"REFUSING TO OVERWRITE {dest}: existing sha256 {existing} "
                        f"!= source sha256 {before}")
                entries.append({
                    "file": name, "source_path": str(src), "copy_path": str(dest),
                    "size_bytes": size_before,
                    "sha256_source_before_copy": before,
                    "sha256_source_after_copy": before,
                    "sha256_copy": existing,
                    "copy_matches_source": True,
                    "source_unmodified_by_copy": True,
                    "status": "ALREADY_PRESERVED",
                })
                continue
            shutil.copy2(src, dest)
            after_src = sha256(src)
            copied = sha256(dest)
            entries.append({
                "file": name,
                "source_path": str(src),
                "copy_path": str(dest),
                "size_bytes": size_before,
                "sha256_source_before_copy": before,
                "sha256_source_after_copy": after_src,
                "sha256_copy": copied,
                "copy_matches_source": copied == before,
                "source_unmodified_by_copy": after_src == before,
                "status": "PRESERVED",
            })
        report["groups"][group] = {"source_dir": str(src_dir), "files": entries}

    files = [f for g in report["groups"].values() for f in g["files"]
             if f["status"] in ("PRESERVED", "ALREADY_PRESERVED")]
    report["checks"] = {
        "all_copies_match_source": all(f["copy_matches_source"] for f in files),
        "no_source_changed_during_copy": all(f["source_unmodified_by_copy"] for f in files),
        "production_espdl_hash_matches_expected":
            report["groups"]["production_model"]["files"][0]["sha256_source_before_copy"]
            == EXPECTED_PRODUCTION_SHA,
        "production_espdl_size_matches_expected":
            report["groups"]["production_model"]["files"][0]["size_bytes"]
            == EXPECTED_PRODUCTION_SIZE,
        "baseline_copy_is_identical_to_production_copy":
            report["groups"]["production_model"]["files"][0]["sha256_copy"]
            == report["groups"]["production_model_baseline_copy"]["files"][0]["sha256_copy"],
        "task73_and_task74_binaries_are_different_files":
            report["groups"]["task73_firmware"]["files"][0]["sha256_copy"]
            != report["groups"]["task74_firmware"]["files"][0]["sha256_copy"],
        "task73_bin_size": next(f["size_bytes"] for f in
                                report["groups"]["task73_firmware"]["files"] if f["file"] == "espdl_inference.bin"),
        "task74_bin_size": next(f["size_bytes"] for f in
                                report["groups"]["task74_firmware"]["files"] if f["file"] == "espdl_inference.bin"),
        "expected_production_sha256": EXPECTED_PRODUCTION_SHA,
        "firmware_sd_model_path": SD_MODEL_PATH_ON_DEVICE,
        "total_files_preserved": len(files),
    }
    report["checks"]["every_check_passed"] = all(
        v for k, v in report["checks"].items() if isinstance(v, bool))

    (OUT_DIR / "task75_step1_preserve.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8")

    for group, body in report["groups"].items():
        print(f"\n{group}  <-  {body['source_dir']}")
        for f in body["files"]:
            if f["status"] not in ("PRESERVED", "ALREADY_PRESERVED"):
                print(f"  {f['file']:<45} {f['status']}")
                continue
            print(f"  {f['file']:<45} {f['size_bytes']:>10,} B  {f['sha256_copy'][:24]}...  [{f['status']}]")
    print("\nchecks:")
    for key, value in report["checks"].items():
        print(f"  {key}: {value}")
    return 0 if report["checks"]["every_check_passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
