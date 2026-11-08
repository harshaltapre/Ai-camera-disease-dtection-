"""Task #68 Stage 1: check what the volume labelled "ESP" actually contains.

Earlier project notes (firmware/esp32/espdl_inference/task68_mount_esp.txt and
task68_assign_drive.txt) assumed that the FAT32 volume labelled "ESP" was the microSD
card and planned to mount it as E:. Get-Partition says it is Disk 0 / Partition 1,
Type=System, IsSystem=True -- i.e. this PC's UEFI System Partition, not a card.

This script lists that volume read-only to answer two questions:
  1. does it hold Windows boot files (confirming it is the EFI system partition), and
  2. does it hold any plant_ai / .espdl / .jpg files, which would prove a previous
     session wrote project files into the boot partition.

It opens nothing for writing and never passes a write handle to any path.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

WORK = Path(__file__).resolve().parent / "stage1"
OUT = WORK / "esp_volume_inspection.json"

ESP = "\\\\?\\Volume{f40a1254-d63b-425e-bb2e-f1deba4c0681}\\"
PROJECT_MARKERS = ("plant_ai", ".espdl", ".jpg", ".jpeg", ".tflite", "model")


def walk(root: str, max_depth: int = 4):
    tree, errors = [], []

    def visit(path, depth):
        try:
            names = sorted(os.listdir(path))
        except OSError as error:
            errors.append({"path": path, "error": str(error)})
            return
        for name in names:
            full = os.path.join(path, name)
            is_dir = os.path.isdir(full)
            entry = {"path": full.replace(root, ""), "directory": is_dir}
            if not is_dir:
                try:
                    stat = os.stat(full)
                    entry["bytes"] = stat.st_size
                    entry["modified"] = datetime.fromtimestamp(stat.st_mtime).isoformat()
                except OSError as error:
                    entry["error"] = str(error)
            tree.append(entry)
            if is_dir and depth < max_depth:
                visit(full, depth + 1)

    visit(root, 0)
    return tree, errors


def main():
    try:
        tree, errors = walk(ESP)
    except OSError as error:
        tree, errors = [], [{"path": ESP, "error": str(error)}]

    hits = [entry for entry in tree
            if any(marker in entry["path"].lower() for marker in PROJECT_MARKERS)]
    boot_files = [entry["path"] for entry in tree
                  if entry["path"].lower().startswith("efi") or entry["path"].lower()
                  .endswith((".efi",)) or "boot" in entry["path"].lower()]

    report = {
        "task": "Task #68 Stage 1: is the volume labelled ESP the SD card or the PC's "
                "EFI system partition?",
        "generated": datetime.now(timezone.utc).isoformat(),
        "volume_path": ESP,
        "read_only": "os.listdir/os.stat only; no handle opened for writing anywhere",
        "entries_seen": len(tree),
        "errors": errors,
        "project_marker_files": hits,
        "boot_related_paths": boot_files[:40],
        "tree": tree,
    }
    WORK.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")

    print(f"volume: {ESP}")
    print(f"entries seen: {len(tree)}   errors: {len(errors)}")
    if errors:
        for error in errors[:5]:
            print(f"  {error['path']}: {error['error']}")
    print("\nproject-marker files (plant_ai / .espdl / .jpg / model): "
          f"{len(hits)}")
    for hit in hits[:20]:
        print(f"  {hit['path']}  {'DIR' if hit['directory'] else str(hit.get('bytes'))}")
    print("\nboot-related paths (first 15):")
    for path in boot_files[:15]:
        print(f"  {path}")
    print("\ntop-level tree:")
    for entry in tree[:30]:
        print(f"  {'DIR ' if entry['directory'] else '     '}{entry['path']}"
              f"{'' if entry['directory'] else '  ' + str(entry.get('bytes'))}")
    print(f"\nwrote {OUT}")


if __name__ == "__main__":
    main()
