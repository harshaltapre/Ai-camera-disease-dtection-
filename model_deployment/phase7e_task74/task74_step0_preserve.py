"""Task #74 Step 6 precondition: preserve the Task #73 build before any rebuild.

`idf.py fullclean` deletes build/, so the Task #73 app binary has to be copied
out first.  This script writes into a new folder only; it refuses to touch an
existing folder whose contents no longer match its own manifest, so a re-run
can never overwrite an earlier capture.
"""
from __future__ import annotations

import hashlib
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(r"D:\Student Projects\Plant_Disease_Identifier -loacal")
BUILD = ROOT / "firmware/esp32/espdl_inference/build"
DEST = ROOT / "firmware/esp32/flash_backups/20261107_task74_preaudit_task73_build"
OUT = ROOT / "model_deployment/phase7e_task74/task74_step0_preserve.json"

# Hashes recorded by Task #73 (model_deployment/phase7e_task73/task73_verification.json).
TASK73 = {
    "espdl_inference.bin": ("1c1bd4c973b6e38e1edb2de2208a7d7c8ca3cb7368d8f2fda4b4d1b553863fc9", 1410544),
    "espdl_inference.elf": ("ade43256c451665bd4bccd544bd81f09d9712bc535cf444dd3c0666c97bf4ef3", 22987096),
    "bootloader.bin": ("be24e180025b1afe58ac649da3ea4a9a5f947bd22b745df737d29074fd509e14", 20464),
    "partition-table.bin": ("fd8026bff850ca0dee41c41305160317fffe604dda30a9bd5a701ac82d96fa17", 3072),
}
SOURCES = {
    "espdl_inference.bin": BUILD / "espdl_inference.bin",
    "espdl_inference.elf": BUILD / "espdl_inference.elf",
    "bootloader.bin": BUILD / "bootloader/bootloader.bin",
    "partition-table.bin": BUILD / "partition_table/partition-table.bin",
}
MANIFEST = DEST / "PRESERVE_MANIFEST.json"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    report = {
        "task": "Task #74 Step 6 precondition: preserve Task #73 build",
        "generated": datetime.now(timezone.utc).isoformat(),
        "writes": f"only {DEST}; nothing existing was modified or deleted",
        "files": {},
    }

    if DEST.exists() and any(DEST.iterdir()):
        if not MANIFEST.exists():
            raise SystemExit(f"REFUSING: {DEST} already has content but no manifest")
        recorded = json.loads(MANIFEST.read_text(encoding="utf-8"))
        drift = []
        for name, facts in recorded.get("files", {}).items():
            here = DEST / name
            if not here.exists() or sha256(here) != facts["sha256"]:
                drift.append(name)
        if drift:
            raise SystemExit(f"REFUSING: {DEST} content differs from its manifest: {drift}")
        report["preserved_copy"] = {"path": str(DEST), "status": "PRE-EXISTING, left untouched"}
        for name in TASK73:
            src, here = SOURCES[name], DEST / name
            report["files"][name] = {
                "existing_copy_sha256": sha256(here),
                "matches_task73_record": sha256(here) == TASK73[name][0],
                "current_build_sha256": sha256(src) if src.exists() else None,
                "note": "copy not re-taken; build/ may already be a later build",
            }
        OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(f"{DEST} already holds a verified capture; nothing written.")
        for name, facts in report["files"].items():
            print(f"  {name:<22} manifest_ok={facts['matches_task73_record']}")
        return

    DEST.mkdir(parents=True, exist_ok=True)
    for name, (expected_sha, expected_bytes) in TASK73.items():
        src = SOURCES[name]
        if not src.exists():
            raise SystemExit(f"MISSING source: {src}")
        digest = sha256(src)
        if src.stat().st_size != expected_bytes or digest != expected_sha:
            raise SystemExit(
                f"{name} is not the Task #73 build: {src.stat().st_size} B / {digest} "
                f"(expected {expected_bytes} B / {expected_sha})")
        dst = DEST / name
        shutil.copy2(src, dst)
        report["files"][name] = {
            "source": str(src),
            "bytes": dst.stat().st_size,
            "sha256": sha256(dst),
            "matches_task73_record": sha256(dst) == expected_sha,
            "byte_identical_copy": sha256(dst) == digest,
        }
        if sha256(dst) != digest:
            raise SystemExit(f"COPY CORRUPTION detected for {name}")

    report["preserved_copy"] = {"path": str(DEST), "status": "written by this task"}
    report["all_match_task73_record"] = all(
        f["matches_task73_record"] for f in report["files"].values())
    MANIFEST.write_text(json.dumps(report, indent=2), encoding="utf-8")
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")

    for name, facts in report["files"].items():
        print(f"  {name:<22} {facts['bytes']:>10,} B  ok="
              f"{facts['matches_task73_record']}  identical={facts['byte_identical_copy']}")
    print(f"\nall_match_task73_record={report['all_match_task73_record']}")
    print(f"manifest -> {MANIFEST}")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
