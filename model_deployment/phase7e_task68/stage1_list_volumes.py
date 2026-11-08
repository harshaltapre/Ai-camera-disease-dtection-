"""Task #68 Stage 1: enumerate volumes so the SD-card read can be pointed at the right root.

Read-only: GetLogicalDrives / GetDriveTypeW / GetVolumeInformationW / disk size only.
No mount, no format, no drive-letter assignment, no writes.
"""

import ctypes
from ctypes import wintypes

KERNEL32 = ctypes.windll.kernel32
DRIVE_TYPES = {1: "NO_ROOT_DIR", 2: "REMOVABLE", 3: "FIXED", 4: "NETWORK",
               5: "CDROM", 6: "RAMDISK"}


def volume_info(letter):
    root = f"{letter}:\\"
    label = ctypes.create_unicode_buffer(261)
    serial = wintypes.DWORD()
    max_component = wintypes.DWORD()
    fs_flags = wintypes.DWORD()
    fs_name = ctypes.create_unicode_buffer(261)
    ok = KERNEL32.GetVolumeInformationW(
        root, label, 261, ctypes.byref(serial), ctypes.byref(max_component),
        ctypes.byref(fs_flags), fs_name, 261)
    if not ok:
        return None, None, None
    return label.value, fs_name.value, f"{serial.value:08X}"


def disk_free(letter):
    root = f"{letter}:\\"
    free_bytes = ctypes.c_ulonglong()
    total_bytes = ctypes.c_ulonglong()
    total_free = ctypes.c_ulonglong()
    ok = KERNEL32.GetDiskFreeSpaceExW(root, ctypes.byref(free_bytes),
                                      ctypes.byref(total_bytes), ctypes.byref(total_free))
    if not ok:
        return None, None
    return total_bytes.value, free_bytes.value


def main():
    mask = KERNEL32.GetLogicalDrives()
    print(f"{'root':6} {'type':11} {'fs':10} {'label':22} {'serial':10} "
          f"{'total':>12} {'free':>12}")
    removable = []
    for index in range(26):
        if not (mask >> index) & 1:
            continue
        letter = chr(ord("A") + index)
        kind = DRIVE_TYPES.get(KERNEL32.GetDriveTypeW(f"{letter}:\\"), "?")
        label, fs, serial = volume_info(letter)
        total, free = disk_free(letter)
        fmt = lambda v: f"{v:,}" if isinstance(v, int) else "-"
        print(f"{letter + ':':6} {kind:11} {str(fs):10} {str(label)[:22]:22} "
              f"{str(serial):10} {fmt(total):>12} {fmt(free):>12}")
        if kind == "REMOVABLE":
            removable.append(f"{letter}:")
    print(f"\nREMOVABLE volumes: {removable or 'NONE -- card not inserted / not detected'}")


if __name__ == "__main__":
    main()
