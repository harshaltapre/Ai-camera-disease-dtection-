"""Read-only Win32 plumbing for the Task #68 Stage 1 physical SD-card audit.

Every handle opened here uses dwDesiredAccess == 0 (query-only) or GENERIC_READ, and
every control code issued here is a QUERY:

  IOCTL_VOLUME_GET_VOLUME_DISK_EXTENTS  volume -> (disk number, offset, length)
  IOCTL_STORAGE_QUERY_PROPERTY          device model / serial / bus / removable flag
  IOCTL_DISK_GET_DRIVE_GEOMETRY_EX      disk size, sector size, media type

There is no write call, no FSCTL_LOCK_VOLUME, no FSCTL_DISMOUNT_VOLUME, no SetVolume
attribute and no format/repair API anywhere in this module. Dismounting or locking a
volume would change the OS view of the card, and the brief forbids that.

The partition-table parsers work on bytes already read into a file or buffer, so they
can be re-run by anyone from the retained raw image without touching the card again.
"""

from __future__ import annotations

import ctypes
import hashlib
import struct
from ctypes import wintypes
from pathlib import Path

GENERIC_READ = 0x80000000
FILE_SHARE_READ = 0x00000001
FILE_SHARE_WRITE = 0x00000002
OPEN_EXISTING = 3
FILE_FLAG_NO_BUFFERING = 0x20000000
FILE_FLAG_SEQUENTIAL_SCAN = 0x08000000
MEM_COMMIT = 0x00001000
MEM_RESERVE = 0x00002000
PAGE_READWRITE = 0x04
MEM_RELEASE = 0x00008000

IOCTL_VOLUME_GET_VOLUME_DISK_EXTENTS = 0x00070050
IOCTL_STORAGE_QUERY_PROPERTY = 0x002D1400
IOCTL_DISK_GET_DRIVE_GEOMETRY_EX = 0x000700A0

# GetVolumeInformationW flag bit -- the hardware write-protect switch of an adapter, or
# a read-only volume, shows up here. Used to PROVE the adapter claim in brief item 1
# instead of assuming it.
FILE_READ_ONLY_VOLUME = 0x00080000

KERNEL32 = ctypes.windll.kernel32
SHRIVE = FILE_SHARE_READ | FILE_SHARE_WRITE

# Win32 handles are pointer-sized. Without these prototypes ctypes truncates the return
# value of FindFirstVolumeW/CreateFileW to a 32-bit int, which then faults the first time
# the truncated handle is used (observed on this machine, so it is not hypothetical).
KERNEL32.FindFirstVolumeW.restype = wintypes.HANDLE
KERNEL32.FindFirstVolumeW.argtypes = [wintypes.LPWSTR, wintypes.DWORD]
KERNEL32.FindNextVolumeW.restype = wintypes.BOOL
KERNEL32.FindNextVolumeW.argtypes = [wintypes.HANDLE, wintypes.LPWSTR, wintypes.DWORD]
KERNEL32.FindVolumeClose.restype = wintypes.BOOL
KERNEL32.FindVolumeClose.argtypes = [wintypes.HANDLE]
KERNEL32.CreateFileW.restype = wintypes.HANDLE
KERNEL32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                                 wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD,
                                 wintypes.HANDLE]
KERNEL32.CloseHandle.restype = wintypes.BOOL
KERNEL32.CloseHandle.argtypes = [wintypes.HANDLE]
KERNEL32.DeviceIoControl.restype = wintypes.BOOL
KERNEL32.DeviceIoControl.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPVOID,
                                     wintypes.DWORD, wintypes.LPVOID, wintypes.DWORD,
                                     ctypes.POINTER(wintypes.DWORD), wintypes.LPVOID]
KERNEL32.GetVolumeInformationW.restype = wintypes.BOOL
KERNEL32.GetVolumeInformationW.argtypes = [wintypes.LPCWSTR, wintypes.LPWSTR,
                                           wintypes.DWORD, ctypes.POINTER(wintypes.DWORD),
                                           ctypes.POINTER(wintypes.DWORD),
                                           ctypes.POINTER(wintypes.DWORD), wintypes.LPWSTR,
                                           wintypes.DWORD]
KERNEL32.GetVolumeNameForVolumeMountPointW.restype = wintypes.BOOL
KERNEL32.GetVolumeNameForVolumeMountPointW.argtypes = [wintypes.LPCWSTR, wintypes.LPWSTR,
                                                       wintypes.DWORD]
KERNEL32.GetDiskFreeSpaceExW.restype = wintypes.BOOL
KERNEL32.GetDiskFreeSpaceExW.argtypes = [wintypes.LPCWSTR, ctypes.POINTER(ctypes.c_ulonglong),
                                         ctypes.POINTER(ctypes.c_ulonglong),
                                         ctypes.POINTER(ctypes.c_ulonglong)]
KERNEL32.GetDriveTypeW.restype = wintypes.UINT
KERNEL32.GetDriveTypeW.argtypes = [wintypes.LPCWSTR]

BUS_TYPES = {0: "Unknown", 1: "Scsi", 2: "Atapi", 3: "Ata", 4: "Ide", 5: "Ibus",
             6: "Sas", 7: "Sata", 8: "Sspi", 9: "Mmc", 10: "Virtual", 11: "Pmc",
             12: "USB", 13: "FileBacked", 14: "Raid", 15: "NVMe",
             16: "IntelRSTTemp", 17: "IntelOptaneTemp", 18: "UFS", 19: "EmbeddedUFS"}

# MEDIA_TYPE from winnt.h, counting from zero. Values above 19 are printer/zip/Jaz
# generations that no SD reader will ever report.
MEDIA_TYPES = {0: "Unknown", 1: "F5_1Pt2_512", 2: "F3_1Pt44_512", 3: "F3_2Pt88_512",
               4: "F3_20Pt8_512", 5: "F3_720_512", 6: "F5_360_512", 7: "F5_320_512",
               8: "F5_180_512", 9: "F5_160_512", 10: "RemovableMedia",
               11: "FixedMedia", 12: "Remote", 13: "Printer", 14: "CDROM", 15: "Tape",
               16: "ActiveDisk", 17: "FloppyDisk", 18: "DiskJaz_1GB", 19: "DiskJaz_2GB",
               -1: "NO_MEDIA"}

GPT_PARTITION_TYPE_NAMES = {
    "ebd0a0a8": "Microsoft Basic Data (GPT-MBR-mapped, holds FAT32/exFAT on SD cards)",
    "c12a7328": "Microsoft System / Basic Data",
    "ebd8a887": "Microsoft Reserved",
    "de94bba4": "Recovery Image (GPT protective MS Recover)",
    "0657fd6d": "Logical Disk Manager data",
    "a06006f5": "Linux swap",
    "0fc63daf": "Linux filesystem data",
    "b926b161": "Windows Recovery Environment",
}


def bad_handle(handle) -> bool:
    """CreateFileW/FindFirstVolumeW return INVALID_HANDLE_VALUE, which ctypes surfaces
    either as None (NULL) or as -1 depending on restype; both mean failure."""
    return handle is None or handle == -1 or handle == ctypes.c_void_p(-1).value


def open_handle(path: str, access: int, flags: int = 0):
    handle = KERNEL32.CreateFileW(path, access, SHRIVE, None, OPEN_EXISTING, flags, None)
    if bad_handle(handle):
        error = ctypes.GetLastError()
        raise OSError(error, f"CreateFileW({path}) failed: {ctypes.FormatError(error)}")
    return handle


def ioctl_read(handle, code: int, in_data: bytes = b"", out_size: int = 4096) -> bytes:
    returned = wintypes.DWORD()
    buffer = ctypes.create_string_buffer(out_size)
    input_ref = ctypes.byref(ctypes.create_string_buffer(in_data)) if in_data else None
    ok = KERNEL32.DeviceIoControl(handle, code, input_ref, len(in_data),
                                 buffer, out_size, ctypes.byref(returned), None)
    if not ok:
        error = ctypes.GetLastError()
        raise OSError(error, f"DeviceIoControl(0x{code:08x}) failed: "
                             f"{ctypes.FormatError(error)}")
    return buffer.raw[:returned.value]


def cstring_at(blob: bytes, offset: int) -> str:
    if offset <= 0 or offset >= len(blob):
        return ""
    return blob[offset:].split(b"\0")[0].decode("utf-8", "replace").strip()


def volume_paths() -> list[str]:
    """Every volume GUID path on the machine, including unlettered ones.

    FindFirstVolumeW is needed instead of walking drive letters: a card whose second
    partition has no mount point would otherwise be invisible, and that partition would
    silently drop out of the audit.
    """
    buffer = ctypes.create_unicode_buffer(261)
    found = []
    handle = KERNEL32.FindFirstVolumeW(buffer, 261)
    if bad_handle(handle):
        raise OSError(ctypes.GetLastError(), "FindFirstVolumeW failed")
    try:
        while True:
            found.append(buffer.value)
            if not KERNEL32.FindNextVolumeW(handle, buffer, 261):
                error = ctypes.GetLastError()
                if error in (18, 0):  # ERROR_NO_MORE_FILES
                    break
                raise OSError(error, f"FindNextVolumeW failed: {ctypes.FormatError(error)}")
    finally:
        KERNEL32.FindVolumeClose(handle)
    return sorted(found)


def volume_root_for(volume_path: str):
    buffer = ctypes.create_unicode_buffer(261)
    if not KERNEL32.GetVolumeNameForVolumeMountPointW(volume_path.rstrip("\\") + "\\",
                                                     buffer, 261):
        return None
    return buffer.value


def volume_information(root: str) -> dict:
    label = ctypes.create_unicode_buffer(261)
    fs_name = ctypes.create_unicode_buffer(261)
    serial = wintypes.DWORD()
    max_component = wintypes.DWORD()
    flags = wintypes.DWORD()
    if not KERNEL32.GetVolumeInformationW(root, label, 261, ctypes.byref(serial),
                                          ctypes.byref(max_component), ctypes.byref(flags),
                                          fs_name, 261):
        error = ctypes.GetLastError()
        return {"readable": False, "error": ctypes.FormatError(error)}
    free = ctypes.c_ulonglong()
    total = ctypes.c_ulonglong()
    user_free = ctypes.c_ulonglong()
    space_ok = KERNEL32.GetDiskFreeSpaceExW(root, ctypes.byref(user_free),
                                           ctypes.byref(total), ctypes.byref(free))
    return {
        "readable": True,
        "label": label.value,
        "filesystem": fs_name.value,
        "volume_serial": f"0x{serial.value:08X}",
        "max_component_length": max_component.value,
        "fs_flags": f"0x{flags.value:08X}",
        "read_only_volume": bool(flags.value & FILE_READ_ONLY_VOLUME),
        "total_bytes": total.value if space_ok else None,
        "free_bytes": user_free.value if space_ok else None,
        "cluster_free_bytes": free.value if space_ok else None,
    }


def volume_disk_extents(volume_path: str) -> list[dict]:
    """Which physical disk(s) a volume sits on, and at what byte offset."""
    handle = open_handle(volume_path, 0)
    try:
        blob = ioctl_read(handle, IOCTL_VOLUME_GET_VOLUME_DISK_EXTENTS, b"", 8192)
    finally:
        KERNEL32.CloseHandle(handle)
    count = struct.unpack_from("<I", blob, 0)[0]
    extents = []
    for index in range(count):
        disk, offset, length = struct.unpack_from("<IQq", blob, 4 + index * 24)
        extents.append({"disk_number": disk, "starting_offset": offset,
                        "extent_length": length})
    return extents


def storage_descriptor(disk_number: int) -> dict:
    """STORAGE_DEVICE_DESCRIPTOR: model, serial, bus, and the removable flag."""
    path = f"\\\\.\\PhysicalDrive{disk_number}"
    handle = open_handle(path, 0)
    try:
        query = struct.pack("<II", 0, 0) + b"\0" * 4  # DeviceProperty, StandardQuery
        blob = ioctl_read(handle, IOCTL_STORAGE_QUERY_PROPERTY, query, 4096)
    finally:
        KERNEL32.CloseHandle(handle)
    version, descriptor_size = struct.unpack_from("<II", blob, 0)
    device_type, device_modifier, removable, command_queueing = blob[8], blob[9], blob[10], blob[11]
    vendor, product, revision, serial_number, bus_type = struct.unpack_from("<IIIII", blob, 12)
    return {
        "path": path,
        "descriptor_version": version,
        "descriptor_size": descriptor_size,
        "device_type": device_type,
        "device_type_modifier": device_modifier,
        "removable_media_flag": removable,
        "command_queueing": command_queueing,
        "vendor_id": cstring_at(blob, vendor),
        "product_id": cstring_at(blob, product),
        "product_revision": cstring_at(blob, revision),
        "serial_number": cstring_at(blob, serial_number),
        "bus_type": bus_type,
        "bus_type_name": BUS_TYPES.get(bus_type, f"BusType({bus_type})"),
    }


def drive_geometry(disk_number: int) -> dict:
    path = f"\\\\.\\PhysicalDrive{disk_number}"
    handle = open_handle(path, 0)
    try:
        blob = ioctl_read(handle, IOCTL_DISK_GET_DRIVE_GEOMETRY_EX, b"", 512)
    finally:
        KERNEL32.CloseHandle(handle)
    cylinders = struct.unpack_from("<q", blob, 0)[0]
    media_type = blob[8]
    tracks, sectors_per_track, bytes_per_sector = struct.unpack_from("<IIL", blob, 12)
    disk_size = struct.unpack_from("<q", blob, 24)[0]
    alignment = struct.unpack_from("<I", blob, 32)[0] if len(blob) >= 36 else None
    return {
        "path": path,
        "disk_size_bytes": disk_size,
        "bytes_per_sector": bytes_per_sector,
        "tracks_per_cylinder": tracks,
        "sectors_per_track": sectors_per_track,
        "cylinders": cylinders,
        "media_type": MEDIA_TYPES.get(media_type, media_type),
        "partition_alignment_bytes": alignment,
    }


def is_elevated() -> bool:
    """Raw imaging needs elevation; knowing the answer up front avoids a confusing
    ACCESS_DENIED halfway through a multi-gigabyte read. IsUserAnAdmin is in shell32."""
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except OSError:
        return False


def sha256_file(path: Path, block: int = 1 << 20) -> tuple[str, int]:
    digest = hashlib.sha256()
    size = 0
    with open(path, "rb") as handle:
        while True:
            data = handle.read(block)
            if not data:
                break
            size += len(data)
            digest.update(data)
    return digest.hexdigest(), size


# ---------------------------------------------------------------------------
# partition-table parsers, run on bytes from the retained raw image
# ---------------------------------------------------------------------------

def parse_mbr(blob: bytes, sector: int = 512) -> dict:
    out = {"boot_sector_magic": f"0x{struct.unpack_from('<H', blob, 510)[0]:04x}",
           "records": []}
    if blob[510:512] != b"\x55\xaa":
        out["error"] = "no 0x55AA signature at 0x1FE: not an MBR"
        return out
    for index in range(4):
        base = 446 + index * 16
        boot, type_code = blob[base], blob[base + 4]
        start, sectors = struct.unpack_from("<II", blob, base + 8)
        if type_code == 0 and start == 0 and sectors == 0:
            continue
        out["records"].append({
            "partition": index + 1, "bootable": boot, "type_code": f"0x{type_code:02x}",
            "type_name": MBR_TYPE_NAMES.get(type_code, "unknown"),
            "first_sector": start, "sector_count": sectors,
            "first_byte": start * sector, "bytes": sectors * sector,
        })
    return out


def parse_gpt(blob: bytes, sector: int = 512) -> dict:
    header = blob[sector:sector + 92]
    if header[:8] != b"EFI PART":
        return {"present": False}
    (my_lba,) = struct.unpack_from("<Q", header, 24)
    first_usable, last_usable = struct.unpack_from("<QQ", header, 40)
    entry_lba, entry_count, entry_size = struct.unpack_from("<QII", header, 72)
    table = blob[entry_lba * sector: entry_lba * sector + entry_count * entry_size]
    entries = []
    for index in range(entry_count):
        row = table[index * entry_size:(index + 1) * entry_size]
        if not row or row[:16] == b"\0" * 16:
            continue
        first_lba, last_lba = struct.unpack_from("<QQ", row, 32)
        name = row[56:56 + 72].decode("utf-16-le", "replace").split("\0")[0]
        type_guid = row[:16].hex()
        entries.append({
            "partition": index + 1,
            "type_guid": f"{type_guid[:8]}-{type_guid[8:12]}-{type_guid[12:16]}"
                         f"-{type_guid[16:20]}-{type_guid[20:]}",
            "type_name": GPT_PARTITION_TYPE_NAMES.get(type_guid[:8], "unknown GUID"),
            "name": name,
            "first_lba": first_lba, "last_lba": last_lba,
            "first_byte": first_lba * sector,
            "bytes": (last_lba - first_lba + 1) * sector,
        })
    return {"present": True, "my_lba": my_lba, "first_usable_lba": first_usable,
            "last_usable_lba": last_usable, "bytes_per_sector_header": sector,
            "entry_count": entry_count, "entry_size": entry_size, "entries": entries}


def parse_boot_sector(blob: bytes) -> dict:
    """Identify the filesystem at the start of a partition and read its size."""
    if len(blob) < 512:
        return {"error": "short read"}
    if blob[510:512] != b"\x55\xaa":
        return {"filesystem": "no boot sector signature", "raw_first16": blob[:16].hex()}
    byts_per_sec, sec_per_clust = struct.unpack_from("<HB", blob, 11)
    reserved, fats, root_entries, total16, media, fat16_size = struct.unpack_from(
        "<HBBHBH", blob, 14)
    hidden, total32 = struct.unpack_from("<II", blob, 28)
    oem = blob[3:11].decode("latin-1").strip()
    system_id = blob[82:90].decode("latin-1").strip() if len(blob) >= 90 else ""
    label_field = blob[43:54].decode("latin-1").strip()
    fat_size32 = struct.unpack_from("<I", blob, 36)[0]
    total_sectors = total32 or total16
    out = {"oem_name": oem, "bytes_per_sector": byts_per_sec,
           "sectors_per_cluster": sec_per_clust, "reserved_sectors": reserved,
           "num_fats": fats, "hidden_sectors": hidden, "total_sectors": total_sectors,
           "volume_bytes": total_sectors * byts_per_sec if byts_per_sec else None,
           "file_system_type_field": system_id, "label_in_boot_sector": label_field}
    if blob[:8] == b"EXFAT   ":
        start_lba, length_sectors = struct.unpack_from("<II", blob, 72)
        out["filesystem"] = "exFAT"
        out["partition_start_lba"] = start_lba
        out["partition_length_sectors"] = length_sectors
    elif blob[3:11] == b"NTFS    " or blob[0:3] == b"\xeb\x52\x52":
        out["filesystem"] = "NTFS"
        out["total_sectors64"] = struct.unpack_from("<Q", blob, 40)[0]
        out["volume_bytes"] = out["total_sectors64"] * byts_per_sec
    elif fat_size32:
        # The formal FAT12/16/32 boundary is cluster count, not sector count. Windows
        # additionally writes RootEntCnt=0 and FATSz32>0 for FAT32, so both are reported
        # instead of one being silently assumed.
        clusters = None
        if sec_per_clust:
            data_sectors = (total_sectors - reserved - fats * fat_size32)
            clusters = data_sectors // sec_per_clust
        out["filesystem"] = ("FAT32" if root_entries == 0 else
                             f"root-entries FS, cluster class {fs_class(clusters)}")
        out["root_entries"] = root_entries
        out["total_clusters"] = clusters
        out["cluster_count_class"] = fs_class(clusters)
        out["fat_size_sectors"] = fat_size32
        out["root_cluster"] = struct.unpack_from("<I", blob, 44)[0]
        out["fsinfo_sector"] = struct.unpack_from("<H", blob, 48)[0]
        out["backup_boot_sector"] = struct.unpack_from("<H", blob, 50)[0]
    else:
        clusters = None
        if sec_per_clust and fat16_size:
            data_sectors = total_sectors - reserved - fats * fat16_size
            clusters = data_sectors // sec_per_clust
        out["filesystem"] = fs_class(clusters)
        out["total_clusters"] = clusters
        out["fat_size_sectors_16"] = fat16_size
        out["media_descriptor"] = f"0x{media:02x}"
    return out


def fs_class(clusters) -> str:
    if clusters is None:
        return "FAT(unknown cluster count)"
    if clusters < 4085:
        return "FAT12"
    if clusters < 65525:
        return "FAT16"
    return "FAT32"


MBR_TYPE_NAMES = {0x00: "empty", 0x01: "FAT12", 0x04: "FAT16 <32M", 0x05: "extended",
                  0x06: "FAT16", 0x07: "NTFS/exFAT/IFS", 0x0B: "FAT32 CHS",
                  0x0C: "FAT32 LBA", 0x0E: "FAT16 LBA", 0x0F: "extended LBA",
                  0x82: "Linux swap", 0x83: "Linux", 0x8E: "Linux LVM",
                  0xEE: "GPT protective", 0xEF: "EFI/BeOS", 0xFF: "OEM"}
