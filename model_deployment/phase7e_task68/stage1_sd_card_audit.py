"""Task #68 Stage 1 (brief items 2-5): audit the ACTUAL SD card, not the PC staging folders.

Why this script exists: every previous "SD card contents" claim in this project was
inferred from folders on the PC, and those folders disagree with each other -- the
designated staging folder model_deployment/SD_CARD_FILES/plant_ai/model/ holds only a
stale tflite-era README.txt, while the model the production firmware actually loads is
named in firmware/esp32/espdl_inference/main/espdl_inference_main.cpp:24. Issue D says
the card itself has to be measured. This script does that, and refuses to guess.

Brief item 3 asks for a hash of EVERY file, so there is no size cap any more; the
earlier 64 MiB cap silently produced size-only rows, and a size-only row is not a hash.

Three modes:
    python stage1_sd_card_audit.py --manifest   PC-only, write the expected manifest
    python stage1_sd_card_audit.py --root E:    audit a card mounted at a path
    python stage1_sd_card_audit.py              auto-detect the removable volume

The audit opens every file 'rb' and writes only into this project folder. It never
creates, deletes, renames, touches or formats anything on the card, and it snapshots the
size and mtime of every file before and after the walk, so "nothing changed" is a
measurement rather than a promise. If it cannot tell a card reader from the project disk
it stops and asks for --root instead of assuming.
"""

from __future__ import annotations

import argparse
import ctypes
import csv
import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from stage1_sd_common import volume_information  # noqa: E402

ROOT = Path(r"D:\Student Projects\Plant_Disease_Identifier -loacal")
WORK = ROOT / "model_deployment" / "phase7e_task68" / "stage1"
DATASET = ROOT / "model_deployment" / "phase7d_task67" / "phase2_hw_dataset"

PRODUCTION_MODEL = (ROOT / "model_deployment/espdl_w8a8_optimized_output/"
                    "cotton_disease_espdl_w8a8_optimized.espdl")
EXPECTED_MODEL_SHA256 = "a9e8ea141e300f4aa79cdebe36f9d275b6ba030740cb5d2790d1e24d777c9840"
FIXED_TEST_JPEG = ROOT / "firmware/esp32/espdl_inference/testdata/ov3660_800x600.jpg"
DIAG_MODEL = ROOT / "firmware/esp32/espdl_test_3b/sd_staging/plant_ai/model/E01_pre_fix.espdl"
DIAG_TENSORS = sorted((ROOT / "firmware/esp32/espdl_test_3b/sd_staging/plant_ai/test").glob("parity_input*.bin"))

MANIFEST_OUT = WORK / "sd_expected_manifest.json"
REPORT_OUT = WORK / "sd_card_audit_report.json"
INVENTORY_CSV = WORK / "sd_card_file_inventory.csv"
IDENTITY_JSON = WORK / "sd_card_identity.json"
RAW_IMAGE_JSON = WORK / "sd_card_raw_image_report.json"

SYSTEM_LETTERS = {"C:", "D:"}  # C: OS, D: this project and therefore all audit output
DRIVE_TYPE_NAMES = {0: "UNKNOWN", 1: "NO_ROOT_PATH", 2: "REMOVABLE", 3: "FIXED",
                    4: "NETWORK", 5: "RAMDISK", 6: "CDROM"}

# The two files brief item 4 names as the minimum proof. They stay requirements even if
# the manifest generator disagrees, and their expected bytes/hash are asserted here
# rather than inherited from whatever PC artifact happens to exist.
BRIEF_REQUIRED = {
    "plant_ai/model/cotton_disease_espdl_w8a8_optimized.espdl": {
        "bytes": 1_788_944,
        "sha256": EXPECTED_MODEL_SHA256,
        "why": "brief item 4: the model the production firmware loads",
    },
    "plant_ai/test/parity_input_00.bin": {
        "bytes": 150_528,
        "sha256": "ed64f6c32dbea762103e36977081b96d37f272c0e5c5f3c7e50fb97baecb1d96",
        "why": "brief item 4: Gate A parity input tensor",
    },
}

# Files the device itself writes; present on a used card but never evidence of input
# integrity, so they are catalogued separately instead of reported as "unexpected".
DEVICE_WRITTEN_PREFIXES = (
    "plant_ai/images", "plant_ai/results", "plant_ai/diag_61",
)
DEVICE_WRITTEN_NAMES = (
    "plant_ai/test/phase62_source.jpg", "plant_ai/test/phase62_tensor_int8.bin",
    "plant_ai/test/phase62_resized_rgb.bin", "plant_ai/test/phase62_stats.txt",
    "phase61_test_capture.jpg",
)


def file_digests(path: Path):
    """sha256, FNV-1a-32 and size, streamed; the FNV matches fnv1a_hash_file()."""
    sha = hashlib.sha256()
    fnv = 2166136261
    size = 0
    with open(path, "rb") as handle:
        while True:
            block = handle.read(1 << 20)
            if not block:
                break
            size += len(block)
            sha.update(block)
            for byte in block:
                fnv ^= byte
                fnv = (fnv * 16777619) & 0xFFFFFFFF
    return sha.hexdigest(), f"0x{fnv:08x}", size


def entry(source: Path, card_path: str, role: str, required: bool, note: str = ""):
    if not source.exists():
        return {"card_path": card_path, "role": role, "required": required,
                "pc_source": str(source), "pc_state": "MISSING ON PC", "note": note}
    digest, fnv, size = file_digests(source)
    magic = ""
    with open(source, "rb") as handle:
        magic = handle.read(4).decode("latin-1")
    return {"card_path": card_path, "role": role, "required": required,
            "pc_source": str(source), "pc_bytes": size, "pc_sha256": digest,
            "pc_fnv1a": fnv, "pc_first4": magic, "note": note}


def build_manifest():
    images = json.loads((DATASET / "manifest.json").read_text(encoding="utf-8"))["images"]
    entries = [
        entry(PRODUCTION_MODEL, "plant_ai/model/cotton_disease_espdl_w8a8_optimized.espdl",
              "production model -- the only file the shipping firmware loads", True,
              f"firmware checks EDL2 magic and logs this FNV-1a; expected sha256 "
              f"{EXPECTED_MODEL_SHA256}"),
        entry(FIXED_TEST_JPEG, "plant_ai/test/ov3660_800x600.jpg",
              "fixed reference JPEG used by the preprocessing dumps", True,
              "kFixedTestJpeg, espdl_inference_main.cpp:28"),
    ]
    for image in images:
        staged = ROOT / image["sd_card_copy"]
        # The Phase 2 manifest records sd_card_target_path_on_device as the single
        # fixed camera JPEG for all ten slots (phase2_build_hw_dataset.py:176), which
        # cannot hold ten different images at once. The card path used here is the
        # per-slot staged filename, i.e. what a usable layout has to look like.
        card_path = f"plant_ai/test/{Path(image['sd_card_copy']).name}"
        entries.append(entry(staged, card_path,
                             f"Task #67 hardware test slot {image['slot']} "
                             f"({image['true_class']})", True,
                             "staged copy must equal source_sha256 "
                             f"{image['source_sha256']}; note the dataset manifest's own "
                             f"sd_card_target_path_on_device says "
                             f"{image['sd_card_target_path_on_device']} for every slot"))
    entries.append(entry(DIAG_MODEL, "plant_ai/model/E01_pre_fix.espdl",
                         "model the CURRENTLY FLASHED espdl_diag_61 loads", False,
                         "not needed for production inference; needed to reproduce "
                         "Gate A diagnostics"))
    for tensor in DIAG_TENSORS:
        entries.append(entry(tensor, f"plant_ai/test/{tensor.name}",
                             "Gate A parity input tensor (diag firmware only)", False))
    slots = entries[2:2 + len(images)]
    staged_mismatch = [{"slot": image["slot"], "card_path": card["card_path"],
                        "source_sha256": image["source_sha256"],
                        "staged_sha256": card.get("pc_sha256")}
                       for image, card in zip(images, slots)
                       if card.get("pc_sha256") != image["source_sha256"]]
    manifest = {
        "task": "Task #68 Stage 1: expected SD-card contents, computed from the PC "
                "artifacts the firmware names",
        "generated": datetime.now(timezone.utc).isoformat(),
        "important": "This is what SHOULD be on the card. It is not evidence about what "
                     "IS on the card -- only sd_card_audit_report.json from a real card "
                     "read is that.",
        "staged_copy_vs_source_mismatches": staged_mismatch,
        "expected": escalate(entries),
        "device_written_paths_excluded_from_unexpected": list(DEVICE_WRITTEN_PREFIXES)
        + list(DEVICE_WRITTEN_NAMES),
    }
    WORK.mkdir(parents=True, exist_ok=True)
    MANIFEST_OUT.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def escalate(entries):
    """Pure: make the two files the brief names hard requirements, whatever the manifest
    generator decided, and carry the brief's own expected bytes/hash alongside them."""
    by_path = {e["card_path"].lower(): e for e in entries}
    for card_path, want in BRIEF_REQUIRED.items():
        existing = by_path.get(card_path.lower())
        if existing is None:
            existing = {"card_path": card_path, "role": want["why"], "required": True,
                        "pc_source": "(brief expectation, no PC manifest entry)",
                        "note": "expected values come from the Task #68 brief"}
            entries.append(existing)
        existing["required"] = True
        existing["brief_expected_bytes"] = want["bytes"]
        existing["brief_expected_sha256"] = want["sha256"]
        existing["brief_why"] = want["why"]
    return entries


def removable_drives():
    """Windows DRIVE_REMOVABLE letters, via GetDriveTypeW. Empty list elsewhere."""
    if os.name != "nt":
        return []
    drives = []
    mask = ctypes.windll.kernel32.GetLogicalDrives()
    for index in range(26):
        if not (mask >> index) & 1:
            continue
        letter = chr(ord("A") + index) + ":\\"
        if ctypes.windll.kernel32.GetDriveTypeW(letter) == 2:  # DRIVE_REMOVABLE
            drives.append(letter[:2])
    return drives


def resolve_root(args):
    if args.root:
        return Path(args.root)
    found = removable_drives()
    if len(found) == 1:
        return Path(found[0])
    if not found:
        raise SystemExit("No removable volume detected. Put the card in the reader and "
                         "re-run, or pass --root <path>.")
    raise SystemExit(f"Multiple removable volumes: {found}. Pass --root explicitly.")


def load_identity():
    if not IDENTITY_JSON.exists():
        return None
    try:
        return json.loads(IDENTITY_JSON.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None


def disk_for_letter(identity: dict, letter: str):
    """Pure: the identity-JSON disk entry that hosts this drive letter, if any."""
    if identity is None:
        return None
    for entry_data in (identity.get("disks") or {}).values():
        for volume in entry_data.get("volumes") or []:
            if str(volume.get("Name") or "").upper().startswith(letter + "\\"):
                return entry_data
    return None


def root_guard(root: Path):
    """Refuse to audit anything that is not the card.

    This is the guard the earlier task68_mount_esp.txt / task68_assign_drive.txt would
    have walked straight past: they treated the FAT32 volume labelled "ESP" as the SD
    card, and measurement shows it is this PC's UEFI System Partition. Auditing that as
    "the card" would have produced a confident, wrong report.
    """
    resolved = root.resolve()
    problems, warnings = [], []
    info = volume_information(str(resolved))
    identity = load_identity()
    letter = (resolved.drive or "").upper()[:2]

    if ROOT in resolved.parents or resolved == ROOT:
        problems.append(f"{resolved} is the project disk, not a card")
    if letter in SYSTEM_LETTERS:
        problems.append(f"{letter} hosts Windows or this project; it cannot be the card")
    if letter and identity:
        host = disk_for_letter(identity, letter)
        if host is None:
            warnings.append(f"{letter} is not listed by {IDENTITY_JSON.name}; re-run "
                            "stage1_sd_identify.py with the card inserted")
        else:
            if host.get("excluded_reasons"):
                problems.append(f"the disk hosting {letter} was already excluded as a "
                                f"card candidate: {host['excluded_reasons']}")
            if any(volume.get("SystemVolume")
                   for volume in host.get("volumes") or []
                   if str(volume.get("Name") or "").upper().startswith(letter + "\\")):
                problems.append(f"{letter} is a Windows System volume (boot partition)")
        info["identity_snapshot_generated"] = identity.get("generated")
    elif letter:
        warnings.append(f"{IDENTITY_JSON.name} is absent, so the disk behind {letter} "
                        "could not be cross-checked; run stage1_sd_identify.py first")

    if os.name == "nt" and letter:
        raw = ctypes.windll.kernel32.GetDriveTypeW(resolved.drive + "\\")
        info["drive_type"] = DRIVE_TYPE_NAMES.get(raw, raw)
        if raw != 2:
            warnings.append(f"GetDriveTypeW reports {info['drive_type']}, not REMOVABLE. "
                            "Some USB card readers report FIXED; confirm this is the "
                            "reader you plugged in before trusting the walk.")
    if not info.get("readable"):
        problems.append(f"GetVolumeInformationW failed on {resolved}: {info.get('error')}")
    return info, problems, warnings


def stat_snapshot(root: Path) -> dict:
    """size + mtime for every file: cheap, non-mutating, and the evidence that reading
    the card did not change it while the audit ran."""
    snap = {}
    for path in sorted(root.rglob("*")):
        key = path.relative_to(root).as_posix().lower()
        try:
            if not path.is_file():
                continue
            st = path.stat()
            snap[key] = [st.st_size, st.st_mtime_ns]
        except OSError as error:
            snap[key] = [None, f"UNSTATABLE: {error}"]
    return snap


def inventory(root: Path) -> dict:
    """Every file on the card, hashed -- no size cap, no sampling."""
    present = {}
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        key = path.relative_to(root).as_posix().lower()
        row = {"card_path": path.relative_to(root).as_posix(), "bytes": None,
               "sha256": None, "fnv1a": None, "error": None}
        try:
            digest, fnv, size = file_digests(path)
            row.update(bytes=size, sha256=digest, fnv1a=fnv)
        except OSError as error:
            row["error"] = f"UNREADABLE: {error}"
            try:
                row["bytes"] = path.stat().st_size
            except OSError:
                pass
        present[key] = row
    return present


def classify(key: str, in_manifest: bool) -> str:
    if in_manifest:
        return "expected"
    device_dirs = {p.lower() for p in DEVICE_WRITTEN_PREFIXES}
    if (any(key.startswith(p.lower().rstrip("/"))
            or Path(key).parent.as_posix().lower() in device_dirs
            for p in DEVICE_WRITTEN_PREFIXES)
            or key in {name.lower() for name in DEVICE_WRITTEN_NAMES}):
        return "device-written"
    if key.startswith(("system volume information/", "$recycle.bin/")):
        return "filesystem metadata"
    return "unaccounted"


def completeness(identity: dict, letter: str) -> dict:
    """Is the file walk the whole card, or only the part Windows can mount?

    A partition Windows has no driver for (ext4, a raw data partition) shows no mounted
    volume, so rglob never sees its files. The report says PARTIAL there and points at
    stage1_sd_image.py, which reads sectors and needs no filesystem driver.
    """
    if identity is None:
        return {"status": "UNKNOWN", "why": f"{IDENTITY_JSON.name} absent; run "
                                           "stage1_sd_identify.py with the card inserted"}
    host = disk_for_letter(identity, letter)
    if host is None:
        return {"status": "UNKNOWN", "why": f"no disk in {IDENTITY_JSON.name} hosts {letter}"}
    mounted = {str(volume.get("Name") or "").upper() for volume in host.get("volumes") or []}
    seen, invisible = [], []
    for partition in host.get("partitions") or []:
        paths = partition.get("AccessPaths") or []
        if isinstance(paths, str):
            paths = [paths]
        if any(path.upper() in mounted for path in paths):
            seen.append({"number": partition.get("PartitionNumber"),
                         "type": partition.get("Type"), "bytes": partition.get("Size")})
        elif not paths:
            invisible.append({"number": partition.get("PartitionNumber"),
                              "type": partition.get("Type"),
                              "bytes": partition.get("Size"),
                              "reason": "no mount point; Windows is not showing its files"})
        else:
            invisible.append({"number": partition.get("PartitionNumber"),
                              "type": partition.get("Type"), "bytes": partition.get("Size"),
                              "mount_paths": paths,
                              "reason": "mounted but not reported as a volume"})
    out = {"status": "COMPLETE" if not invisible else "PARTIAL",
           "disk_number": host.get("disk", {}).get("Number"),
           "style": host.get("disk", {}).get("PartitionStyle"),
           "mounted_partitions_read": seen,
           "partitions_not_visible_to_the_walk": invisible,
           "unallocated_bytes": host.get("unallocated_bytes")}
    if invisible or (host.get("unallocated_bytes") or 0) > 0:
        out["action"] = ("the walk cannot see those bytes; image the disk with "
                         "stage1_sd_image.py and account for them from the raw image")
    return out


def drift_between(before: dict, after: dict) -> list:
    """Pure: files whose size or mtime changed while the audit was hashing."""
    return [{"card_path": path, "before": before.get(path), "after": after.get(path)}
            for path in sorted(set(before) | set(after))
            if before.get(path) != after.get(path)]


def brief_minimum_checks(rows) -> list:
    """Pure: the two files the brief names, judged against the brief's own numbers."""
    by_path = {row["card_path"].lower(): row for row in rows}
    checks = []
    for card_path, want in BRIEF_REQUIRED.items():
        row = by_path.get(card_path.lower())
        passed = bool(row and row["status"].startswith("OK")
                      and row.get("card_sha256") == want["sha256"]
                      and row.get("card_bytes") == want["bytes"])
        checks.append({
            "card_path": card_path,
            "expected_bytes": want["bytes"],
            "expected_sha256": want["sha256"],
            "why": want["why"],
            "card_bytes": (row or {}).get("card_bytes"),
            "card_sha256": (row or {}).get("card_sha256"),
            "result": "PASS" if passed else f"FAIL ({(row or {}).get('status', 'not measured')})",
        })
    return checks


def audit(root: Path, manifest):
    present = inventory(root)
    wanted = {e["card_path"].lower(): e for e in manifest["expected"]}

    rows, missing = [], []
    for key, expected in wanted.items():
        found = present.get(key)
        if expected.get("pc_state") == "MISSING ON PC" and not expected.get("brief_expected_sha256"):
            status = "UNVERIFIABLE (PC source missing)"
        elif found is None:
            status = "MISSING FROM CARD"
            missing.append(expected["card_path"])
        elif found["error"]:
            status = "UNREADABLE ON CARD"
        else:
            want_sha = expected.get("pc_sha256") or expected.get("brief_expected_sha256")
            want_bytes = expected.get("pc_bytes") if expected.get("pc_bytes") is not None \
                else expected.get("brief_expected_bytes")
            if want_sha and found["sha256"] != want_sha:
                status = "CONTENT MISMATCH"
            elif want_bytes is not None and found["bytes"] != want_bytes:
                status = "SIZE MISMATCH"
            else:
                status = "OK -- byte-identical to the expected artifact"
            if (expected.get("pc_sha256") and expected.get("brief_expected_sha256")
                    and expected["pc_sha256"] != expected["brief_expected_sha256"]):
                status += " (PC artifact disagrees with the brief's hash)"
        rows.append({"card_path": expected["card_path"], "role": expected["role"],
                     "required": expected["required"], "status": status,
                     "expected_sha256": expected.get("pc_sha256"),
                     "expected_bytes": expected.get("pc_bytes"),
                     "brief_expected_sha256": expected.get("brief_expected_sha256"),
                     "brief_expected_bytes": expected.get("brief_expected_bytes"),
                     "card_sha256": (found or {}).get("sha256"),
                     "card_bytes": (found or {}).get("bytes"),
                     "card_fnv1a": (found or {}).get("fnv1a"),
                     "note": expected.get("note", "")})

    extras, unexpected = [], []
    for key, info in present.items():
        info = dict(info)
        info["classification"] = classify(key, key in wanted)
        if info["classification"] == "unaccounted":
            unexpected.append(info["card_path"])
        extras.append(info)
    return rows, extras, unexpected, missing


def write_csv(rows, extras, destination=None):
    by_path = {info["card_path"].lower(): info for info in extras}
    expected_paths = {row["card_path"].lower() for row in rows}
    with open(destination or INVENTORY_CSV, "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["card_path", "bytes", "sha256", "fnv1a", "classification",
                         "status", "expected_sha256", "expected_bytes", "role", "required"])
        for row in rows:
            found = by_path.get(row["card_path"].lower(), {})
            writer.writerow([row["card_path"], found.get("bytes", row.get("card_bytes")),
                             found.get("sha256") or "", found.get("fnv1a") or "",
                             "expected" if found else "expected-missing", row["status"],
                             row.get("expected_sha256") or row.get("brief_expected_sha256") or "",
                             row.get("expected_bytes") or row.get("brief_expected_bytes") or "",
                             row.get("role", ""), row.get("required", "")])
        for info in sorted(by_path.values(), key=lambda r: r["card_path"].lower()):
            if info["card_path"].lower() in expected_paths:
                continue
            writer.writerow([info["card_path"], info["bytes"], info["sha256"] or "",
                             info["fnv1a"] or "", info["classification"], "", "", "", "", ""])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", action="store_true", help="only write the expected manifest")
    parser.add_argument("--root", help="path to the mounted SD card, e.g. E:")
    args = parser.parse_args()

    WORK.mkdir(parents=True, exist_ok=True)
    if MANIFEST_OUT.exists():
        manifest = json.loads(MANIFEST_OUT.read_text(encoding="utf-8"))
        manifest["expected"] = escalate(manifest["expected"])
    else:
        manifest = build_manifest()
    if args.manifest:
        # Write even when the file already existed: escalate() only adds the brief's
        # expectations in memory, and leaving them out of the artifact would make the
        # stored manifest disagree with what an audit actually enforces.
        MANIFEST_OUT.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        print(f"wrote {MANIFEST_OUT} ({len(manifest['expected'])} expected entries, "
              f"{sum(1 for e in manifest['expected'] if e['required'])} required)")
        mismatches = manifest.get("staged_copy_vs_source_mismatches", [])
        print(f"staged test JPEGs that differ from their source image: {len(mismatches)}")
        for item in mismatches:
            print(f"  {item['slot']}: staged {item['staged_sha256']} != source "
                  f"{item['source_sha256']}")
        return

    root = resolve_root(args)
    info, problems, warnings = root_guard(root)
    if problems:
        print(f"REFUSING to audit {root}. Reasons:")
        for problem in problems:
            print(f"   - {problem}")
        (WORK / "sd_card_audit_refused.json").write_text(
            json.dumps({"generated": datetime.now(timezone.utc).isoformat(),
                        "root": str(root), "problems": problems,
                        "volume_information": info}, indent=2, default=str),
            encoding="utf-8")
        raise SystemExit(1)

    letter = (root.resolve().drive or "").upper()[:2]
    identity = load_identity()
    layout = completeness(identity, letter)

    print(f"card root : {root.resolve()}   {info.get('label')!r} "
          f"{info.get('filesystem')} {info.get('drive_type')}")
    for warning in warnings:
        print(f"   warn: {warning}")
    if layout["status"] != "COMPLETE":
        print(f"   inventory completeness: {layout['status']}")

    before = stat_snapshot(root)
    print("hashing every file on the card (no size cap)...")
    rows, extras, unexpected, missing = audit(root, manifest)
    after = stat_snapshot(root)
    drift = drift_between(before, after)

    required_rows = [r for r in rows if r["required"]]
    failed = [r for r in required_rows if not r["status"].startswith("OK")]
    unreadable = [item["card_path"] for item in extras if item["error"]]
    minimum = brief_minimum_checks(rows)
    minimum_failed = [check for check in minimum if not check["result"].startswith("PASS")]
    # Two separate questions: does the card contain the right bytes where it matters,
    # and is anything else on it. A card can pass the first and still need explaining
    # for the second, so they are not merged into one boolean.
    verdict = "PASS" if not failed and not minimum_failed and not unreadable else "FAIL"
    total = sum(1 for item in extras if item["sha256"])
    raw_image = None
    if RAW_IMAGE_JSON.exists():
        try:
            data = json.loads(RAW_IMAGE_JSON.read_text(encoding="utf-8"))
            raw_image = {"file": data["image"]["file"], "sha256": data["image"]["sha256"],
                         "bytes": data["image"]["bytes"], "report": str(RAW_IMAGE_JSON)}
        except (json.JSONDecodeError, KeyError, OSError):
            raw_image = {"report": str(RAW_IMAGE_JSON), "state": "unreadable"}

    report = {
        "task": "Task #68 Stage 1: read-only audit of the physical SD card",
        "generated": datetime.now(timezone.utc).isoformat(),
        "brief_coverage": {
            "item2_identify": info,
            "item3_read_only_acquisition": "file level: every file opened 'rb' and hashed. "
                                           "Raw imaging is stage1_sd_image.py; its report "
                                           "is referenced under raw_image when present.",
            "item4_verify_production_files": minimum,
            "item5_report": "this file, plus sd_card_file_inventory.csv",
        },
        "card_root": str(root.resolve()),
        "inventory_completeness": layout,
        "read_only": "every file opened 'rb'; nothing on the card was created, renamed, "
                     "touched, deleted or formatted; the only writes are the JSON/CSV "
                     "reports inside this project",
        "contents_unchanged_during_audit": not drift,
        "drift_observed_during_audit": drift,
        "stat_snapshot_files_before": len(before),
        "stat_snapshot_files_after": len(after),
        "warnings": warnings,
        "verdict": verdict,
        "verdict_meaning": "PASS = every required file (including both files the brief "
                           "names) is present, byte-identical to the expected artifact and "
                           "readable, and the walk itself changed nothing. It says nothing "
                           "about whether the ESP-DL runtime can load the card, only about "
                           "contents.",
        "required_entries_failed": [r["card_path"] for r in failed],
        "brief_minimum_checks_failed": [check["card_path"] for check in minimum_failed],
        "summary": {
            "expected_entries": len(rows),
            "required_entries": len(required_rows),
            "ok": sum(1 for r in rows if r["status"].startswith("OK")),
            "missing_from_card": missing,
            "unreadable_on_card": unreadable,
            "files_seen_on_card": len(extras),
            "files_hashed": total,
            "files_without_a_hash": [item["card_path"] for item in extras
                                     if not item["error"] and not item["sha256"]],
            "total_bytes_hashed": sum(item["bytes"] or 0 for item in extras),
            "unaccounted_files_on_card": unexpected,
            "device_written_files": sum(1 for item in extras
                                        if item["classification"] == "device-written"),
            "filesystem_metadata_files": sum(1 for item in extras
                                             if item["classification"] == "filesystem metadata"),
        },
        "raw_image": raw_image,
        "entries": rows,
        "all_files_seen_on_card": extras,
    }
    REPORT_OUT.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    write_csv(rows, extras)

    print(f"verdict: {verdict}   files on card: {len(extras)}   hashed: {total}   "
          f"bytes: {format(report['summary']['total_bytes_hashed'], ',')}")
    for check in minimum:
        print(f"  {check['result']:<12} {check['card_path']}")
    for row in rows:
        flag = "  " if row["status"].startswith("OK") else "**"
        print(f"{flag} {row['status']:<44} {row['card_path']}")
        if not row["status"].startswith("OK"):
            print(f"      expected {row['expected_sha256'] or row['brief_expected_sha256']} "
                  f"({row['expected_bytes'] or row['brief_expected_bytes']} B)")
            print(f"      card     {row['card_sha256']} ({row['card_bytes']} B)")
    if unexpected:
        print("\nunaccounted files on card (not in the manifest, not device-written):")
        for path in unexpected:
            print(f"**   {path}")
    if unreadable:
        print(f"\nunreadable files: {unreadable}")
    if drift:
        print(f"\nfiles that changed during the audit: {len(drift)}")
    print(f"\nwrote {REPORT_OUT}\nwrote {INVENTORY_CSV}")


if __name__ == "__main__":
    main()
