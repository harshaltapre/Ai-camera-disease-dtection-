"""Task #68 Stage 1: prove the imaging gates, the partition parsers and the card auditor
all behave, without touching a single disk.

The gates in stage1_sd_image.py are the only thing standing between this audit and an
image of the wrong device -- and this project already has a recorded case of identifying
the wrong volume (the PC's EFI System Partition was assumed to be the SD card in
task68_mount_esp.txt). Rather than testing the gates by running them against real disks,
they are pure functions fed synthetic facts here, so the behaviour is pinned down while
no card and no system disk is involved.

Also parses synthetic MBR/FAT32 and GPT images so the layout section of the report is
known to be correct arithmetic rather than a guess about on-flash formats, and runs the
auditor's status logic over a scratch card tree in %TEMP% -- including a deliberately
corrupted model file -- because a first real card read that silently reports "OK" for a
damaged file would be worse than no read at all.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import struct
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import stage1_sd_card_audit as auditor  # noqa: E402
import stage1_sd_image as imaging  # noqa: E402
from stage1_sd_card_audit import (  # noqa: E402
    audit, brief_minimum_checks, classify, completeness, disk_for_letter,
    drift_between, escalate, stat_snapshot, write_csv,
)
from stage1_sd_common import (  # noqa: E402
    parse_boot_sector, parse_gpt, parse_mbr,
)

OUT = Path(__file__).resolve().parent / "stage1" / "stage1_sd_tool_selftest.json"
SECTOR = 512

CARD_LIKE_DISK = {"Number": 1, "FriendlyName": "USB Storage Device", "BusType": "USB",
                  "Size": 32 * 1024 ** 3, "LogicalSectorSize": 512,
                  "PhysicalSectorSize": 512, "IsBoot": False, "IsSystem": False,
                  "PartitionStyle": "MBR", "SerialNumber": None,
                  "FirmwareVersion": None}
CARD_VOLUMES = [{"DeviceID": "\\\\?\\Volume{card-1}\\\\", "Name": "E:\\",
                 "Label": "ESP", "FileSystem": "FAT32", "SystemVolume": False}]
CARD_LETTERS = ["E:"]

SYSTEM_LIKE_DISK = dict(CARD_LIKE_DISK, Number=0, FriendlyName="Phison NVMe",
                        BusType="NVMe", IsBoot=True, IsSystem=True, Size=512110190592)
# The actual measured topology of this PC, used as the negative control: imaging this
# disk must be refused for several independent reasons.
SYSTEM_VOLUMES = [
    {"Name": "C:\\", "SystemVolume": False},
    {"Name": "D:\\", "SystemVolume": False},
    {"Name": "\\\\?\\Volume{f40a1254-d63b-425e-bb2e-f1deba4c0681}\\", "Label": "ESP",
     "FileSystem": "FAT32", "SystemVolume": True, "DriveType": 3},
]


def build_mbr_fat32_image() -> bytes:
    """A 2-partition MBR image whose second partition carries a FAT32 boot sector."""
    total = SECTOR * 64
    blob = bytearray(b"\0" * total)
    fat_start, fat_sectors = 8, 16
    boot = bytearray(SECTOR)
    boot[0:3] = b"\xeb\x58\x00"
    boot[3:11] = b"MSDOS5.0"
    struct.pack_into("<HBHHBBHBIH", boot, 11, SECTOR, 8, 32, 2, 0, 0, 0xF8, 0, 0, 0)
    struct.pack_into("<IIH", boot, 32, fat_sectors * 2, 0, 0)
    struct.pack_into("<IHHHH", boot, 36, fat_sectors, 0, 0, 1, 6)
    boot[43:54] = b"ESP        "
    boot[82:90] = b"FAT32   "
    boot[510:512] = b"\x55\xaa"
    blob[0:SECTOR] = boot
    record = bytearray(16)
    record[0] = 0x00
    record[4] = 0x0C                      # FAT32 LBA
    struct.pack_into("<II", record, 8, fat_start, fat_sectors)
    blob[446:462] = record
    other = bytearray(16)
    other[4] = 0x06                        # FAT16
    struct.pack_into("<II", other, 8, fat_start + fat_sectors, 8)
    blob[462:478] = other
    blob[SECTOR - 2:SECTOR] = b"\x55\xaa"
    return bytes(blob)


def build_gpt_image() -> bytes:
    blob = bytearray(b"\0" * SECTOR * 64)
    mbr = bytearray(SECTOR)
    mbr[0] = 0xEE
    struct.pack_into("<II", mbr, 8, 1, 0xFFFFFFFF)
    mbr[510:512] = b"\x55\xaa"
    blob[0:SECTOR] = mbr
    header = bytearray(SECTOR)
    header[0:8] = b"EFI PART"
    struct.pack_into("<QII", header, 24, 1, 2, 6)
    struct.pack_into("<QII", header, 40, 2, 4, 3)
    struct.pack_into("<QII", header, 72, 3, 2, 128)
    header[510:512] = b"\x55\xaa"
    blob[SECTOR:2 * SECTOR] = header
    entry = bytearray(128)
    entry[0:16] = bytes.fromhex("ebd0a0a8b0a944 7b9ca127f007d177".replace(" ", ""))
    struct.pack_into("<QQ", entry, 32, 2, 5)
    entry[56:56 + len("ESP".encode("utf-16-le"))] = "ESP".encode("utf-16-le")
    blob[3 * SECTOR:4 * SECTOR] = entry
    return bytes(blob)


def synthetic_card(base: Path):
    """A scratch card tree plus the manifest it is supposed to be checked against.

    Deliberately broken in four independent ways so each status string is produced by
    measurement and not by assumption: one corrupted byte in the production model, a
    truncated JPEG, a file that is on the PC list but not on the card, and a file on the
    card that nobody accounted for.
    """
    pc = {
        "plant_ai/model/cotton_disease_espdl_w8a8_optimized.espdl": b"EDL2" + bytes(range(64)) * 8,
        "plant_ai/test/parity_input_00.bin": b"\x11" * 512,
        "plant_ai/test/ov3660_800x600.jpg": b"\xff\xd8" + b"jpeg" * 3,
        "plant_ai/test/t67_0_0.jpg": b"\xff\xd8t67",
        "plant_ai/model/E01_pre_fix.espdl": b"EDL2pre",
    }
    card = dict(pc)
    corrupted = pc["plant_ai/model/cotton_disease_espdl_w8a8_optimized.espdl"]
    card["plant_ai/model/cotton_disease_espdl_w8a8_optimized.espdl"] = corrupted[:-1] + b"\x00"
    card["plant_ai/test/ov3660_800x600.jpg"] = b"\xff\xd8"
    card.pop("plant_ai/test/t67_0_0.jpg")
    card["plant_ai/model/unlisted_note.txt"] = b"nobody staged this"
    card["plant_ai/results/inference.json"] = b"{}"
    card["System Volume Information/index.bin"] = b"meta"
    card["plant_ai/datasets/index.csv"] = b"x" * 10

    for rel, data in card.items():
        target = base / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)

    entries = []
    for rel, data in pc.items():
        expected = {"card_path": rel, "role": f"synthetic {rel}",
                    "required": rel != "plant_ai/model/E01_pre_fix.espdl",
                    "pc_bytes": len(data),
                    "pc_sha256": hashlib.sha256(data).hexdigest()}
        if rel == "plant_ai/test/ov3660_800x600.jpg":
            expected.pop("pc_sha256")  # exercises the size-only comparison branch
        entries.append(expected)
    entries.append({"card_path": "plant_ai/datasets/index.csv", "role": "no PC hash either",
                    "required": False, "pc_bytes": 4096})
    return entries


def identity_with(partitions, volumes, unallocated=0):
    """A stand-in for sd_card_identity.json describing one card-like disk."""
    return {"disks": {"1": {"disk": {"Number": 1, "PartitionStyle": "MBR"},
                            "partitions": partitions, "volumes": volumes,
                            "excluded_reasons": [], "unallocated_bytes": unallocated}}}


def main():
    results = {}

    # 1. the negative control: this PC's own disk must be refused, for every reason at once
    results["refuse_system_disk"] = imaging.disk_problems(SYSTEM_LIKE_DISK,
                                                          SYSTEM_VOLUMES,
                                                          ["C:", "D:", "E:"])
    # 2. a plausible card must be accepted
    results["accept_card_like_disk"] = imaging.disk_problems(CARD_LIKE_DISK,
                                                            CARD_VOLUMES, CARD_LETTERS)
    # 3. a card that happens to be mounted as D: (i.e. the project disk) must be refused
    results["refuse_card_mounted_over_project_disk"] = imaging.disk_problems(
        CARD_LIKE_DISK, [{"Name": "D:\\", "SystemVolume": False}], ["D:"])
    # 4. a disk with no reported size must be refused rather than imaged to zero bytes
    results["refuse_zero_size"] = imaging.disk_problems(dict(CARD_LIKE_DISK, Size=0),
                                                        CARD_VOLUMES, CARD_LETTERS)

    inside = Path(r"D:\Student Projects\Plant_Disease_Identifier -loacal"
                  r"\model_deployment\phase7e_task68\stage1\raw\sd_card_disk1.bin")
    outside = Path(r"C:\Users\Acer\Desktop\sd_card_disk1.bin")
    size = CARD_LIKE_DISK["Size"]
    results["accept_destination_in_project"] = imaging.destination_problems(
        size, inside, CARD_LETTERS, free=size + 2 * 1024 ** 3, force=False)
    results["refuse_destination_outside_project"] = imaging.destination_problems(
        size, outside, CARD_LETTERS, free=size + 2 * 1024 ** 3, force=False)
    results["refuse_destination_on_the_card"] = imaging.destination_problems(
        size, Path(r"E:\sd_card_disk1.bin"), CARD_LETTERS, free=size, force=False)
    results["refuse_destination_too_small"] = imaging.destination_problems(
        size, inside, CARD_LETTERS, free=1024 ** 3, force=False)
    results["refuse_existing_image_without_force"] = imaging.destination_problems(
        size, Path(__file__), CARD_LETTERS, free=size + 2 * 1024 ** 3, force=False)
    results["accept_existing_image_with_force"] = imaging.destination_problems(
        size, Path(__file__), CARD_LETTERS, free=size + 2 * 1024 ** 3, force=True)

    mbr_image = build_mbr_fat32_image()
    parsed_mbr = parse_mbr(mbr_image, SECTOR)
    parsed_boot = parse_boot_sector(mbr_image[:SECTOR])
    gpt_image = build_gpt_image()
    parsed_gpt = parse_gpt(gpt_image, SECTOR)

    results["synthetic_mbr"] = parsed_mbr
    results["synthetic_fat32_boot_sector"] = parsed_boot
    results["synthetic_gpt"] = parsed_gpt

    # 5. the auditor itself, against a scratch card tree in %TEMP% -- no volume handle,
    #    no PhysicalDrive, nothing outside the scratch directory is written.
    scratch = Path(tempfile.mkdtemp(prefix="t68_stage1_fake_card_"))
    card_root = scratch / "card"
    card_root.mkdir()
    try:
        manifest = {"expected": escalate(synthetic_card(card_root))}
        rows, extras, unexpected, missing = audit(card_root, manifest)
        by_path = {row["card_path"]: row["status"] for row in rows}
        results["auditor_statuses"] = by_path
        results["auditor_unaccounted"] = unexpected
        results["auditor_missing"] = missing
        results["auditor_classifications"] = {info["card_path"]: info["classification"]
                                              for info in extras}

        real = brief_minimum_checks(rows)
        results["brief_with_real_expectations"] = real
        matching = {path: {"bytes": want["bytes"], "sha256": want["sha256"],
                           "why": want["why"]}
                    for path, want in auditor.BRIEF_REQUIRED.items()}
        on_card = {info["card_path"]: info for info in extras}
        matching["plant_ai/test/parity_input_00.bin"].update(
            sha256=on_card["plant_ai/test/parity_input_00.bin"]["sha256"],
            bytes=on_card["plant_ai/test/parity_input_00.bin"]["bytes"])
        original = auditor.BRIEF_REQUIRED
        auditor.BRIEF_REQUIRED = matching
        try:
            patched = brief_minimum_checks(rows)
        finally:
            auditor.BRIEF_REQUIRED = original
        results["brief_with_matching_expectations"] = patched

        csv_path = scratch / "inventory.csv"
        write_csv(rows, extras, csv_path)
        csv_lines = csv_path.read_text(encoding="utf-8").splitlines()
        results["csv_header"] = csv_lines[0].split(",")
        results["csv_row_count"] = len(csv_lines) - 1

        before = stat_snapshot(card_root)
        results["drift_without_change"] = drift_between(before, stat_snapshot(card_root))
        (card_root / "plant_ai/test/parity_input_00.bin").write_bytes(b"\x22" * 600)
        results["drift_after_change"] = drift_between(before, stat_snapshot(card_root))
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
        results["scratch_tree_removed"] = not scratch.exists()

    mounted = [{"PartitionNumber": 1, "Type": "Basic", "Size": 31_000_000_000,
                "AccessPaths": ["E:\\"]}]
    volumes = [{"Name": "E:\\", "FileSystem": "FAT32", "SystemVolume": False}]
    complete_layout = completeness(identity_with(mounted, volumes), "E:")
    hidden = dict(mounted[0], PartitionNumber=2, Type="Unknown", AccessPaths=[])
    partial_layout = completeness(identity_with(mounted + [hidden], volumes), "E:")
    results["layout_complete"] = complete_layout
    results["layout_partial"] = partial_layout
    prefix = auditor.DEVICE_WRITTEN_PREFIXES[0]
    classify_samples = {
        "under_device_directory": classify(f"{prefix}/capture.jpg", False),
        "device_written_exact_name": classify(auditor.DEVICE_WRITTEN_NAMES[0], False),
        "filesystem_metadata": classify("system volume information/index.bin", False),
        "unaccounted": classify("plant_ai/model/other.espdl", False),
        "in_manifest": classify("plant_ai/model/other.espdl", True),
    }
    results["classify_samples"] = classify_samples
    escalation = escalate([{"card_path": "plant_ai/test/ov3660_800x600.jpg",
                            "role": "unrelated", "required": False}])
    results["escalation"] = [{k: e.get(k) for k in ("card_path", "required",
                                                    "brief_expected_sha256")}
                             for e in escalation]

    checks = {
        "system_disk_refused": len(results["refuse_system_disk"]) >= 3,
        "card_like_disk_accepted": results["accept_card_like_disk"] == [],
        "project_letter_refused": any("hosts" in p and "D:" in p
                                      for p in results["refuse_card_mounted_over_project_disk"]),
        "zero_size_refused": results["refuse_zero_size"] != [],
        "in_project_destination_ok": results["accept_destination_in_project"] == [],
        "outside_project_refused": results["refuse_destination_outside_project"] != [],
        "on_card_destination_refused": results["refuse_destination_on_the_card"] != [],
        "tiny_destination_refused": results["refuse_destination_too_small"] != [],
        "existing_image_refused": results["refuse_existing_image_without_force"] != [],
        "force_allows_existing": results["accept_existing_image_with_force"] == [],
        "mbr_records_parsed": len(parsed_mbr.get("records", [])) == 2,
        "fat32_boot_sector_identified": parsed_boot.get("filesystem") == "FAT32",
        "fat32_label_read": parsed_boot.get("label_in_boot_sector") == "ESP",
        "gpt_entry_parsed": len(parsed_gpt.get("entries", [])) == 1,
        "auditor_flags_corrupted_model":
            by_path["plant_ai/model/cotton_disease_espdl_w8a8_optimized.espdl"]
            .startswith("CONTENT MISMATCH"),
        "auditor_flags_size_only_mismatch":
            by_path["plant_ai/test/ov3660_800x600.jpg"] == "SIZE MISMATCH",
        "auditor_flags_missing_file": "plant_ai/test/t67_0_0.jpg" in missing,
        "auditor_flags_unaccounted_file":
            unexpected == ["plant_ai/model/unlisted_note.txt"],
        "auditor_ok_for_matching_file":
            by_path["plant_ai/test/parity_input_00.bin"].startswith("OK"),
        "auditor_buckets_device_written":
            results["auditor_classifications"]["plant_ai/results/inference.json"]
            == "device-written",
        "auditor_buckets_metadata":
            results["auditor_classifications"]["System Volume Information/index.bin"]
            == "filesystem metadata",
        "brief_fails_when_card_hash_disagrees":
            all(check["result"].startswith("FAIL") for check in real),
        "brief_passes_when_card_hash_matches":
            patched[1]["result"] == "PASS" and patched[0]["result"].startswith("FAIL"),
        "csv_has_every_file": results["csv_row_count"] == len(rows) + 3,
        "drift_not_claimed_without_change": results["drift_without_change"] == [],
        "drift_detected_when_content_changes":
            len(results["drift_after_change"]) == 1,
        "scratch_tree_cleaned_up": results["scratch_tree_removed"],
        "complete_layout_reported_complete": complete_layout["status"] == "COMPLETE",
        "unmounted_partition_reported_partial":
            partial_layout["status"] == "PARTIAL" and "action" in partial_layout,
        "disk_found_by_letter": disk_for_letter(identity_with(mounted, volumes), "E:")
                                is not None,
        "unknown_letter_has_no_disk":
            disk_for_letter(identity_with(mounted, volumes), "F:") is None,
        "classify_buckets": list(classify_samples.values()) == [
            "device-written", "device-written", "filesystem metadata",
            "unaccounted", "expected"],
        "escalate_makes_brief_files_required":
            all(e["required"] and e["brief_expected_sha256"]
                for e in escalation if e["card_path"] in auditor.BRIEF_REQUIRED),
    }
    results["checks"] = checks
    results["all_passed"] = all(checks.values())

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({
        "task": "Task #68 Stage 1: imaging gates and partition parsers, tested with no "
                "disk access",
        "generated": datetime.now(timezone.utc).isoformat(),
        "no_disk_touched": "only pure functions, in-memory synthetic images and a "
                          "temporary scratch card tree under %TEMP% (deleted afterwards) "
                          "were used; no PhysicalDrive handle, volume handle or drive-letter "
                          "access happened in this script",
        "results": results}, indent=2), encoding="utf-8")

    for name, passed in checks.items():
        print(f"  {'PASS' if passed else 'FAIL'}  {name}")
    print(f"\nall_passed={results['all_passed']}")
    print("\nauditor statuses on the synthetic card:")
    for path, status in sorted(by_path.items()):
        print(f"   {status:<44} {path}")
    print(f"   unaccounted: {unexpected}   missing: {missing}")
    print("\nbrief item 4, judged against the brief's own hashes:")
    for check in real:
        print(f"   {check['result']:<32} {check['card_path']}")
    print("brief item 4, judged against hashes that match the card:")
    for check in patched:
        print(f"   {check['result']:<32} {check['card_path']}")
    print("system disk refusal reasons:")
    for reason in results["refuse_system_disk"]:
        print(f"   - {reason}")
    print("card-like acceptance reasons (empty means allowed): "
          f"{results['accept_card_like_disk']}")
    print(f"\nsynthetic MBR records: {json.dumps(parsed_mbr['records'], indent=2)[:600]}")
    print(f"\nwrote {OUT}")
    if not results["all_passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
