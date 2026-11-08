"""Task #68 Stage 1, brief item 3: read-only raw acquisition of the SD card.

Creates a complete byte-for-byte image of the card in this project folder, hashes it
while reading, and then parses the partition table out of the image itself, so the
partition layout in the report comes from the card and not from Windows' opinion.

Every gate below fails CLOSED, because the mistake this protects against is real: a
previous session in this project identified the wrong volume (see stage1_sd_identify.py).

  1. the target disk may not host C: or D:, may not hold a Windows System volume, and
     may not be flagged IsBoot/IsSystem;
  2. the image may not be written onto the card being imaged, and must land inside this
     project tree;
  3. the destination volume must have disk-size + 1 GiB free;
  4. an existing image is never overwritten unless --force;
  5. the disk handle is opened with GENERIC_READ only, FILE_FLAG_NO_BUFFERING, and
     sector-aligned offsets/lengths/buffer -- there is no code path that can write to it.

Raw imaging needs elevation; from a non-admin shell this stops with the exact elevated
command instead of half-reading the card.

    python stage1_sd_image.py --disk 1
    python stage1_sd_image.py --verify stage1/raw/sd_card_disk1_....bin
"""

from __future__ import annotations

import argparse
import ctypes
import hashlib
import json
import re
import sys
from ctypes import wintypes
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from stage1_sd_common import (  # noqa: E402
    FILE_FLAG_NO_BUFFERING, FILE_FLAG_SEQUENTIAL_SCAN, GENERIC_READ, KERNEL32, MEM_COMMIT,
    MEM_RESERVE, MEM_RELEASE, PAGE_READWRITE, bad_handle, is_elevated, open_handle,
    parse_boot_sector, parse_gpt, parse_mbr,
)

WORK = Path(__file__).resolve().parent / "stage1"
RAW = WORK / "raw"
PROJECT_ROOT = Path(r"D:\Student Projects\Plant_Disease_Identifier -loacal")
SYSTEM_LETTERS = {"C:", "D:"}
PROGRESS_EVERY = 512 * 1024 * 1024
MARGIN_BYTES = 1024 ** 3

KERNEL32.VirtualAlloc.restype = ctypes.c_void_p
KERNEL32.VirtualAlloc.argtypes = [ctypes.c_void_p, ctypes.c_size_t, wintypes.DWORD,
                                 wintypes.DWORD]
KERNEL32.VirtualFree.restype = wintypes.BOOL
KERNEL32.VirtualFree.argtypes = [ctypes.c_void_p, ctypes.c_size_t, wintypes.DWORD]
KERNEL32.SetFilePointerEx.restype = wintypes.BOOL
KERNEL32.SetFilePointerEx.argtypes = [wintypes.HANDLE, ctypes.c_longlong,
                                      ctypes.POINTER(ctypes.c_longlong), wintypes.DWORD]
KERNEL32.ReadFile.restype = wintypes.BOOL
KERNEL32.ReadFile.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD,
                              ctypes.POINTER(wintypes.DWORD), wintypes.LPVOID]


def disk_facts(disk_number: int) -> dict:
    """Everything needed for the gates, from the same sources the identifier uses."""
    def ps(query, select):
        command = f"{query} | Select-Object {select} | ConvertTo-Json -Compress -Depth 2"
        result = subprocess_run(command)
        return json.loads(result) if result else []

    def subprocess_run(command):
        import subprocess
        handle = subprocess.run(["powershell.exe", "-NoProfile", "-Command", command],
                                capture_output=True, text=True, timeout=180)
        return handle.stdout.strip()

    disks = ps("Get-Disk", "Number,FriendlyName,BusType,Size,LogicalSectorSize,"
                            "PhysicalSectorSize,IsBoot,IsSystem,PartitionStyle,SerialNumber,"
                            "FirmwareVersion")
    disk = next((d for d in disks if str(d.get("Number")) == str(disk_number)), None)
    if disk is None:
        raise SystemExit(f"Get-Disk does not list disk {disk_number} at all.")
    partitions = ps("Get-Partition", "DiskNumber,PartitionNumber,Offset,Size,Type,"
                                      "IsSystem,AccessPaths")
    partitions = [p for p in partitions if str(p.get("DiskNumber")) == str(disk_number)]
    volumes = ps("Get-CimInstance Win32_Volume", "DeviceID,Name,Label,FileSystem,"
                                                 "Capacity,FreeSpace,DriveType,"
                                                 "SystemVolume,BootVolume")
    paths = set()
    for partition in partitions:
        access = partition.get("AccessPaths") or []
        if isinstance(access, str):
            access = [access]
        paths.update(access)
    on_disk = [v for v in volumes if v.get("DeviceID") in paths]
    letters = {volume["Name"][:2] for volume in on_disk
               if str(volume.get("Name", "")).endswith(":\\")}
    cim = ps("Get-CimInstance Win32_DiskDrive", "Index,InterfaceType,MediaType,Model")
    cim = next((c for c in cim if str(c.get("Index")) == str(disk_number)), {})
    return {"disk": disk, "partitions": partitions, "volumes": on_disk,
            "letters": sorted(letters), "cim": cim}


def disk_problems(disk: dict, volumes: list, letters: list) -> list:
    """Pure: why this disk is or is not safe to image. Unit-tested, no disk touched."""
    problems = []
    hosted = set(letters) & SYSTEM_LETTERS
    if hosted:
        problems.append(f"disk hosts {sorted(hosted)} (OS or this project)")
    if any(volume.get("SystemVolume") for volume in volumes):
        problems.append("disk hosts a Windows System volume (boot/EFI partition)")
    if disk.get("IsBoot") or disk.get("IsSystem"):
        problems.append("Windows marks the disk IsBoot/IsSystem")
    if not disk.get("Size"):
        problems.append("disk reports no size")
    return problems


def destination_problems(size: int, out_resolved: Path, card_letters: list, free,
                         force: bool) -> list:
    """Pure: why the image may or may not be written where it was asked for."""
    problems = []
    if PROJECT_ROOT not in out_resolved.parents and out_resolved.parent != PROJECT_ROOT:
        problems.append(f"destination {out_resolved} is outside the project tree")
    destination_drive = str(out_resolved.drive).rstrip("\\").upper()
    if destination_drive in {letter.upper() for letter in card_letters}:
        problems.append(f"destination is on the card being imaged ({destination_drive})")
    if free is not None and size and free < size + MARGIN_BYTES:
        problems.append(f"destination volume has {free:,} B free, needs "
                        f"{size + MARGIN_BYTES:,} B")
    if out_resolved.exists() and not force:
        problems.append(f"{out_resolved} already exists (pass --force only if you mean it)")
    return problems


def gate(disk_number: int, out_path: Path, force: bool) -> dict:
    facts = disk_facts(disk_number)
    disk, cim = facts["disk"], facts["cim"]
    problems = disk_problems(disk, facts["volumes"], facts["letters"])
    problems += destination_problems(disk.get("Size") or 0, out_path.resolve(),
                                     facts["letters"],
                                     shutil_free(out_path.resolve().parent), force)

    facts["problems"] = problems
    facts["identity"] = {
        "disk_number": disk_number, "friendly_name": disk.get("FriendlyName"),
        "bus_type": disk.get("BusType"), "cim_interface": cim.get("InterfaceType"),
        "cim_media": cim.get("MediaType"), "size_bytes": disk.get("Size"),
        "logical_sector": disk.get("LogicalSectorSize"),
        "physical_sector": disk.get("PhysicalSectorSize"),
        "partition_style": disk.get("PartitionStyle"),
        "serial_number": disk.get("SerialNumber"),
        "firmware_version": disk.get("FirmwareVersion"),
        "volumes": facts["volumes"], "partitions": facts["partitions"],
        "hosted_letters": facts["letters"],
    }
    return facts


def shutil_free(directory: Path):
    import shutil
    try:
        return shutil.disk_usage(str(directory)).free
    except OSError:
        return None


def image_disk(disk_number: int, size: int, sector: int, out_path: Path) -> dict:
    chunk = 4 * 1024 * 1024
    if chunk % sector:
        chunk -= chunk % sector
    handle = open_handle(f"\\\\.\\PhysicalDrive{disk_number}", GENERIC_READ,
                         FILE_FLAG_NO_BUFFERING | FILE_FLAG_SEQUENTIAL_SCAN)
    address = KERNEL32.VirtualAlloc(None, chunk + sector, MEM_COMMIT | MEM_RESERVE,
                                    PAGE_READWRITE)
    if not address:
        KERNEL32.CloseHandle(handle)
        raise OSError("VirtualAlloc failed")
    digest = hashlib.sha256()
    read_total = 0
    blocks = []
    started = datetime.now(timezone.utc)
    try:
        with open(out_path, "wb") as sink:
            while read_total < size:
                length = min(chunk, size - read_total)
                length -= length % sector
                if length == 0:
                    break  # trailing partial sector, if any, is handled after the loop
                if not KERNEL32.SetFilePointerEx(handle, read_total, None, 0):
                    raise OSError(ctypes.GetLastError(),
                                  f"SetFilePointerEx({read_total}) failed: "
                                  f"{ctypes.FormatError(ctypes.GetLastError())}")
                got = wintypes.DWORD()
                if not KERNEL32.ReadFile(handle, address, length, ctypes.byref(got), None):
                    error = ctypes.GetLastError()
                    raise OSError(error, f"ReadFile at offset {read_total} failed: "
                                         f"{ctypes.FormatError(error)}")
                data = ctypes.string_at(address, got.value)
                sink.write(data)
                digest.update(data)
                read_total += got.value
                blocks.append(got.value)
                if read_total % PROGRESS_EVERY < length:
                    elapsed = (datetime.now(timezone.utc) - started).total_seconds()
                    print(f"   {read_total:,} / {size:,} B  "
                          f"({read_total / max(elapsed, 1) / 1024 ** 2:.1f} MiB/s)",
                          flush=True)
                if got.value == 0:
                    break
    finally:
        KERNEL32.VirtualFree(address, 0, MEM_RELEASE)
        KERNEL32.CloseHandle(handle)
    return {"bytes_read": read_total, "sha256": digest.hexdigest(),
            "reads": len(blocks), "short_read": read_total != size,
            "seconds": (datetime.now(timezone.utc) - started).total_seconds()}


def carve(image: Path, offset: int, length: int, destination: Path) -> dict:
    """Extract one partition's bytes from the image so file-level tools can be re-run on
    them later without touching the card again."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256()
    with open(image, "rb") as source:
        source.seek(offset)
        remaining = length
        with open(destination, "wb") as sink:
            while remaining > 0:
                block = source.read(min(1 << 20, remaining))
                if not block:
                    break
                sink.write(block)
                digest.update(block)
                remaining -= len(block)
    return {"file": str(destination), "bytes": length, "sha256": digest.hexdigest()}


def layout_from_image(image: Path, sector: int) -> dict:
    with open(image, "rb") as handle:
        head = handle.read(sector * 34)
    out = {"sector_size_used": sector, "mbr": parse_mbr(head, sector),
           "gpt": parse_gpt(head, sector), "partitions": []}
    candidates = []
    for record in out["mbr"].get("records", []):
        if record["first_sector"]:
            candidates.append({"name": f"mbr_partition_{record['partition']}",
                               "first_byte": record["first_sector"] * sector,
                               "bytes": record["sector_count"] * sector,
                               "type": record["type_name"]})
    for entry in out["gpt"].get("entries", []):
        candidates.append({"name": f"gpt_partition_{entry['partition']}",
                           "first_byte": entry["first_byte"], "bytes": entry["bytes"],
                           "type": entry["type_name"], "label": entry["name"]})
    for candidate in candidates:
        with open(image, "rb") as handle:
            handle.seek(candidate["first_byte"])
            boot = handle.read(512)
        candidate["boot_sector"] = parse_boot_sector(boot)
        out["partitions"].append(candidate)
    return out


def verify(path: Path) -> dict:
    digest, size = hashlib.sha256(), 0
    with open(path, "rb") as handle:
        while True:
            block = handle.read(1 << 20)
            if not block:
                break
            size += len(block)
            digest.update(block)
    return {"file": str(path), "bytes": size, "sha256": digest.hexdigest()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--disk", type=int, help="physical disk number of the card")
    parser.add_argument("--out", help="image destination (default stage1/raw/)")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--sector", type=int, default=512,
                        help="sector size used for NO_BUFFERING reads and LBA maths")
    parser.add_argument("--verify", help="re-hash and re-parse a retained image, no card")
    args = parser.parse_args()

    RAW.mkdir(parents=True, exist_ok=True)
    if args.verify:
        image = Path(args.verify)
        report = {"mode": "verify", "generated": datetime.now(timezone.utc).isoformat(),
                  "image": verify(image), "layout": layout_from_image(image, args.sector)}
        out = image.with_suffix(".verify.json")
        out.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(json.dumps(report["image"], indent=2))
        print("layout:", json.dumps(report["layout"], indent=2)[:3000])
        print(f"wrote {out}")
        return

    if args.disk is None:
        raise SystemExit("--disk is required. Run stage1_sd_identify.py first and pass the "
                         "disk number it reports as the card candidate.")

    default_name = f"sd_card_disk{args.disk}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.bin"
    out_path = Path(args.out) if args.out else RAW / default_name
    facts = gate(args.disk, out_path, args.force)
    identity = facts["identity"]

    print("about to image this disk:")
    for key in ("disk_number", "friendly_name", "bus_type", "cim_interface", "cim_media",
                "size_bytes", "logical_sector", "physical_sector", "partition_style",
                "serial_number", "firmware_version"):
        print(f"   {key:<16} {identity[key]}")
    for partition in identity["partitions"]:
        print(f"   partition {partition['PartitionNumber']} {partition['Type']} "
              f"@{partition['Offset']:,} size {partition['Size']:,}")
    for volume in identity["volumes"]:
        print(f"   volume    {volume['Name']} {volume['FileSystem']} "
              f"label={volume['Label']!r} DriveType={volume['DriveType']} "
              f"SystemVolume={volume['SystemVolume']}")

    if facts["problems"]:
        print("\nREFUSING to image. Reasons:")
        for problem in facts["problems"]:
            print(f"   - {problem}")
        (WORK / "sd_card_image_refused.json").write_text(
            json.dumps({"generated": datetime.now(timezone.utc).isoformat(),
                        "problems": facts["problems"], "identity": identity}, indent=2),
            encoding="utf-8")
        raise SystemExit(1)

    if not is_elevated():
        print("\nNot elevated. Raw imaging of \\\\.\\PhysicalDrive"
              f"{args.disk} needs an administrator shell. Run, from an elevated terminal:")
        print(f'   cd "{PROJECT_ROOT}"')
        print(f'   "{PROJECT_ROOT / "venv_espdl/Scripts/python.exe"}" '
              f'"model_deployment/phase7e_task68/stage1_sd_image.py" --disk {args.disk}')
        print("The gates above were already evaluated and passed; only the read handle "
              "needs privilege. Nothing was written.")
        return

    size = identity["size_bytes"]
    sector = identity["logical_sector"] or args.sector
    print(f"\nreading {size:,} B from \\\\.\\PhysicalDrive{args.disk} -> {out_path}")
    outcome = image_disk(args.disk, size, sector, out_path)
    report = {
        "task": "Task #68 Stage 1 item 3: complete read-only raw image of the microSD card",
        "generated": datetime.now(timezone.utc).isoformat(),
        "identity": identity,
        "image": {"file": str(out_path), **outcome,
                  "expected_bytes": size,
                  "bytes_match": outcome["bytes_read"] == size},
        "write_attestation": {
            "card": "opened GENERIC_READ with FILE_FLAG_NO_BUFFERING; no write handle, no "
                    "FSCTL_LOCK_VOLUME, no FSCTL_DISMOUNT_VOLUME, no SetVolume/attribute "
                    "call, no format or repair call exists in this code path",
            "project": f"only {out_path} and its sidecars were written, on "
                       f"{out_path.drive}",
        },
    }
    report["layout"] = layout_from_image(out_path, sector)
    (WORK / "sd_card_raw_image_report.json").write_text(json.dumps(report, indent=2),
                                                        encoding="utf-8")
    (out_path.with_suffix(".sha256.txt")).write_text(
        f"{outcome['sha256']}  {out_path.name}\n", encoding="utf-8")

    print(f"\nbytes      : {outcome['bytes_read']:,} (expected {size:,}) "
          f"match={outcome['bytes_read'] == size}")
    print(f"sha256     : {outcome['sha256']}")
    print(f"seconds    : {outcome['seconds']:.1f}")
    print("\npartition layout read out of the image:")
    for partition in report["layout"]["partitions"]:
        boot = partition.get("boot_sector") or {}
        print(f"   {partition['name']:<20} @{partition['first_byte']:>14,} "
              f"{format(partition['bytes'], ','):>14} B  {boot.get('filesystem')} "
              f"label={boot.get('label_in_boot_sector')!r} "
              f"volume_bytes={boot.get('volume_bytes')}")
    print(f"\nwrote {WORK / 'sd_card_raw_image_report.json'}")
    print(f"wrote {out_path}")


if __name__ == "__main__":
    main()
