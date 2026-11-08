"""Task #68 Stage 1, brief item 2: identify the physical card before anything is read.

Why this step is not a formality: an earlier session assumed that the FAT32 volume
labelled "ESP" was the microSD card and wrote diskpart scripts to mount it as E:
(firmware/esp32/espdl_inference/task68_mount_esp.txt, task68_assign_drive.txt).
Measured now, that volume is

    Win32_Volume  Label=ESP  FileSystem=FAT32  Capacity=268,435,456  SystemVolume=True
    Get-Partition Disk 0, Partition 1, Type=System, IsSystem=True, Offset=1,048,576

i.e. this PC's UEFI System Partition on the internal NVMe SSD. Had that mount been used
for staging, the writes would have landed in the boot partition. The auditor therefore
excludes any disk that hosts C:, D:, a System partition or IsBoot/IsSystem, and says so
rather than imaging the wrong device.

Method notes, both learned on this machine:
  * IOCTL_VOLUME_GET_VOLUME_DISK_EXTENTS through CreateFileW fails here with
    ERROR_PATH_NOT_FOUND for every volume including C: and D:
    (stage1_probe_volume_to_disk.py), so volume -> disk comes from the Storage cmdlets.
  * Get-Volume does not list the ESP volume at all, so the complete volume inventory comes
    from Win32_Volume, which does. Property names are Size/SizeRemaining on Get-Volume and
    Capacity/FreeSpace on Win32_Volume; using the wrong pair silently yields None.

    python stage1_sd_identify.py
"""

from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from stage1_sd_common import is_elevated, volume_information  # noqa: E402

WORK = Path(__file__).resolve().parent / "stage1"
OUT = WORK / "sd_card_identity.json"

SYSTEM_LETTERS = {"C:", "D:"}  # C: OS, D: this project and therefore all audit output
INTERNAL_BUSES = ("NVMe", "SATA", "RAID", "iSCSI", "SAS", "ATA", "IDE")

CARD_EVIDENCE = (
    "the microSD card of this project has never been imaged or hashed, so there is no "
    "recorded model/serial to match against. Identification must therefore be argued "
    "from exclusion (not the disk that boots Windows or holds the project) plus positive "
    "signals (removable media type, USB/SD/MMC bus, card-sized capacity, FAT32 partition "
    "containing a plant_ai tree). If the card does not satisfy all three, stop.")


def ps(query: str, select: str) -> list[dict]:
    command = f"{query} | Select-Object {select} | ConvertTo-Json -Compress -Depth 2"
    result = subprocess.run(["powershell.exe", "-NoProfile", "-Command", command],
                            capture_output=True, text=True, timeout=180)
    if result.returncode != 0:
        raise RuntimeError(f"{query} failed: {result.stderr.strip()[:400]}")
    text = result.stdout.strip()
    if not text:
        return []
    payload = json.loads(text)
    return payload if isinstance(payload, list) else [payload]


def main():
    WORK.mkdir(parents=True, exist_ok=True)
    disks = ps("Get-Disk", "Number,FriendlyName,BusType,Size,AllocatedSize,IsOffline,"
                            "IsReadOnly,IsBoot,IsSystem,PartitionStyle,HealthStatus,"
                            "OperationalStatus,LogicalSectorSize,PhysicalSectorSize,"
                            "NumberOfPartitions,LargestFreeExtent,SerialNumber,"
                            "FirmwareVersion,Manufacturer,Model,UniqueId,Guid,Path,"
                            "ProvisioningType,Location")
    partitions = ps("Get-Partition", "DiskNumber,PartitionNumber,Offset,Size,Type,"
                                      "IsSystem,IsBoot,AccessPaths,"
                                      "NoDefaultDriveLetter,MbrType,GptType")
    win32_disks = ps("Get-CimInstance Win32_DiskDrive", "Index,Model,InterfaceType,"
                                                         "MediaType,Size,PartitionCount,"
                                                         "Status,Capabilities,SerialNumber")
    win32_volumes = ps("Get-CimInstance Win32_Volume", "DeviceID,Name,Label,FileSystem,"
                                                       "Capacity,FreeSpace,BlockSize,"
                                                       "DriveType,SystemVolume,BootVolume,"
                                                       "SegmentId")

    by_disk: dict[str, dict] = {str(disk.get("Number")): {"disk": disk, "partitions": [],
                                                           "volumes": [],
                                                           "cim_disk": None}
                               for disk in disks}
    for partition in partitions:
        entry = by_disk.setdefault(str(partition.get("DiskNumber")),
                                  {"disk": {"Number": partition.get("DiskNumber"),
                                            "not_listed_by_Get_Disk": True},
                                   "partitions": [], "volumes": [], "cim_disk": None})
        entry["partitions"].append(partition)
        paths = partition.get("AccessPaths") or []
        if isinstance(paths, str):
            paths = [paths]
        entry["partition_access_paths"] = entry.get("partition_access_paths", []) + paths
        for volume in win32_volumes:
            if volume.get("DeviceID") in paths:
                entry["volumes"].append(volume)
    for entry in by_disk.values():
        number = entry["disk"].get("Number")
        for cim in win32_disks:
            if str(cim.get("Index")) == str(number):
                entry["cim_disk"] = cim

    candidates = []
    for number, entry in sorted(by_disk.items(), key=lambda kv: (len(kv[0]), kv[0])):
        disk, cim = entry["disk"], entry["cim_disk"] or {}
        letters = sorted({volume["Name"][:2] for volume in entry["volumes"]
                          if volume.get("Name", "").endswith(":\\")})
        hosted = sorted(set(letters) & SYSTEM_LETTERS)
        system_volume_present = any(volume.get("SystemVolume")
                                    for volume in entry["volumes"])
        partition_bytes = sum(p.get("Size") or 0 for p in entry["partitions"])
        reasons = []
        if hosted:
            reasons.append(f"hosts {'/'.join(hosted)} (OS or this project)")
        if disk.get("IsBoot") or disk.get("IsSystem"):
            reasons.append("Windows marks it IsBoot/IsSystem")
        if system_volume_present:
            reasons.append("contains a Windows System volume (EFI/boot partition)")
        if disk.get("BusType") in INTERNAL_BUSES:
            reasons.append(f"internal bus {disk.get('BusType')}")
        if cim.get("MediaType") == "Fixed hard disk media":
            reasons.append("MediaType reports fixed hard disk")
        entry["hosted_system_letters"] = hosted
        entry["system_volume_present"] = system_volume_present
        entry["cim_interface_type"] = cim.get("InterfaceType")
        entry["cim_media_type"] = cim.get("MediaType")
        entry["partitioned_bytes"] = partition_bytes
        entry["unallocated_bytes"] = (disk.get("Size") or 0) - partition_bytes
        entry["candidate_card"] = not reasons
        entry["excluded_reasons"] = reasons
        if not reasons:
            candidates.append(number)

    for volume in win32_volumes:
        volume["win32_information"] = volume_information(volume.get("DeviceID") or "") \
            if volume.get("DeviceID", "").startswith("\\\\?\\Volume{") else None

    report = {
        "task": "Task #68 Stage 1 item 2: identify the microSD card before reading it",
        "generated": datetime.now(timezone.utc).isoformat(),
        "elevated_for_raw_imaging": is_elevated(),
        "method": "Get-Disk + Get-Partition + Win32_DiskDrive + Win32_Volume "
                  "(all unprivileged) + GetVolumeInformationW/GetDiskFreeSpaceExW for the "
                  "read-only flag",
        "method_rejected": "IOCTL_VOLUME_GET_VOLUME_DISK_EXTENTS -> ERROR_PATH_NOT_FOUND "
                           "for every volume on this machine; Get-Volume omits the ESP "
                           "volume entirely, so Win32_Volume is used for volumes",
        "read_only": "queries only; no lock, no dismount, no drive-letter change, no write",
        "identification_warning": CORRECTION_TEXT,
        "how_the_card_will_be_recognised": CARD_EVIDENCE,
        "candidate_disk_numbers": candidates,
        "disks": by_disk,
        "volumes": win32_volumes,
    }
    OUT.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")

    print(f"elevated (required for raw imaging): {report['elevated_for_raw_imaging']}")
    for number, entry in sorted(by_disk.items(), key=lambda kv: (len(kv[0]), kv[0])):
        disk = entry["disk"]
        size = disk.get("Size") or 0
        print(f"\nDisk #{number}  {disk.get('FriendlyName')}")
        print(f"   bus={disk.get('BusType')} cim_interface={entry['cim_interface_type']} "
              f"cim_media={entry['cim_media_type']} style={disk.get('PartitionStyle')}")
        print(f"   size={format(size, ',')} B{'' if not size else f' ({round(size / 1024 ** 3, 2)} GiB)'} "
              f"sector={disk.get('LogicalSectorSize')}/{disk.get('PhysicalSectorSize')} "
              f"partitions={len(entry['partitions'])} "
              f"unallocated={format(entry['unallocated_bytes'], ',')}")
        print(f"   IsBoot={disk.get('IsBoot')} IsSystem={disk.get('IsSystem')} "
              f"IsReadOnly={disk.get('IsReadOnly')} health={disk.get('HealthStatus')} "
              f"serial={disk.get('SerialNumber')!r}")
        print(f"   candidate card: {entry['candidate_card']}  "
              f"{entry['excluded_reasons'] or ''}")
        for partition in entry["partitions"]:
            paths = partition.get("AccessPaths") or []
            if isinstance(paths, str):
                paths = [paths]
            letter = next((p for p in paths if p.endswith(":\\")), "(no letter)")
            print(f"      part {partition.get('PartitionNumber')} "
                  f"type={partition.get('Type')} system={partition.get('IsSystem')} "
                  f"boot={partition.get('IsBoot')} offset={format(partition.get('Offset') or 0, ',')} "
                  f"size={format(partition.get('Size') or 0, ',')} {letter}")
        for volume in entry["volumes"]:
            info = volume.get("win32_information") or {}
            capacity, free = volume.get("Capacity") or 0, volume.get("FreeSpace") or 0
            print(f"      volume {volume.get('Name')} {volume.get('FileSystem')} "
                  f"label={volume.get('Label')!r} capacity={format(capacity, ',')} "
                  f"used={format(capacity - free, ',')} free={format(free, ',')} "
                  f"DriveType={volume.get('DriveType')} "
                  f"SystemVolume={volume.get('SystemVolume')} "
                  f"write_protected={info.get('read_only_volume')}")

    print(f"\ncandidate card disks: {candidates or 'NONE'}")
    if not candidates:
        print("No SD card is attached. Nothing was imaged and nothing was read from a "
              "card. Power the board OFF, insert the card in the reader, then re-run.")
    print(f"\nwrote {OUT}")


CORRECTION_TEXT = (
    "task68_mount_esp.txt and task68_assign_drive.txt assumed the FAT32 volume labelled "
    "'ESP' (268,435,456 bytes) was the SD card and planned to mount it as E:. Measurement "
    "now: that volume is Disk 0 Partition 1, Type=System, IsSystem=True, "
    "Win32_Volume.SystemVolume=True, on an NVMe/SCSI internal SSD -- this PC's UEFI "
    "System Partition. Any earlier claim about 'SD card contents' observed through that "
    "mount is void, and writing to it would have modified the boot partition.")

if __name__ == "__main__":
    main()
