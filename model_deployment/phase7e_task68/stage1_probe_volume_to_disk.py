"""Task #68 Stage 1: probe which Win32 call can map a volume to its physical disk here.

IOCTL_VOLUME_GET_VOLUME_DISK_EXTENTS on this machine failed with ERROR_PATH_NOT_FOUND
for every volume, including C:. That matters because the audit has to prove which disk is
the card, so this script tries the plausible variants (access mask, share flags including
FILE_SHARE_DELETE) and also the PowerShell Get-Partition route, which already worked
unprivileged. The winning method is recorded so the real audit uses it deliberately
instead of by luck.

Read-only: queries only, no lock, no dismount, no write.
"""

from __future__ import annotations

import ctypes
import json
import struct
import subprocess
from ctypes import wintypes
from datetime import datetime, timezone
from pathlib import Path

WORK = Path(__file__).resolve().parent / "stage1"
OUT = WORK / "volume_to_disk_method_probe.json"
KERNEL32 = ctypes.windll.kernel32
IOCTL_VOLUME_GET_VOLUME_DISK_EXTENTS = 0x00070050

GENERIC_READ = 0x80000000
FILE_SHARE_READ = 1
FILE_SHARE_WRITE = 2
FILE_SHARE_DELETE = 4
OPEN_EXISTING = 3

VOLUMES = [
    "\\\\?\\Volume{f40a1254-d63b-425e-bb2e-f1deba4c0681}\\",  # labelled "ESP"
    "\\\\?\\Volume{d38f0adc-1718-4e29-8150-49b2e40ea443}\\",  # D: (this project)
]

KERNEL32.CreateFileW.restype = wintypes.HANDLE
KERNEL32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                                 wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD,
                                 wintypes.HANDLE]
KERNEL32.DeviceIoControl.restype = wintypes.BOOL
KERNEL32.DeviceIoControl.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPVOID,
                                     wintypes.DWORD, wintypes.LPVOID, wintypes.DWORD,
                                     ctypes.POINTER(wintypes.DWORD), wintypes.LPVOID]
KERNEL32.CloseHandle.restype = wintypes.BOOL
KERNEL32.CloseHandle.argtypes = [wintypes.HANDLE]


def try_ioctl(volume_path: str, access: int, share: int, flags: int = 0):
    handle = KERNEL32.CreateFileW(volume_path, access, share, None, OPEN_EXISTING,
                                 flags, None)
    if handle in (None, -1, ctypes.c_void_p(-1).value):
        error = ctypes.GetLastError()
        return {"open": "FAILED", "winerror": error, "message": ctypes.FormatError(error)}
    try:
        returned = wintypes.DWORD()
        buffer = ctypes.create_string_buffer(8192)
        if not KERNEL32.DeviceIoControl(handle, IOCTL_VOLUME_GET_VOLUME_DISK_EXTENTS,
                                       None, 0, buffer, 8192, ctypes.byref(returned), None):
            error = ctypes.GetLastError()
            return {"open": "ok", "ioctl": "FAILED", "winerror": error,
                    "message": ctypes.FormatError(error)}
        blob = buffer.raw[:returned.value]
        count = struct.unpack_from("<I", blob, 0)[0]
        extents = []
        for index in range(count):
            disk, offset, length = struct.unpack_from("<IQq", blob, 4 + index * 24)
            extents.append({"disk_number": disk, "offset": offset, "length": length})
        return {"open": "ok", "ioctl": "ok", "extents": extents}
    finally:
        KERNEL32.CloseHandle(handle)


def powershell_partitions():
    command = ("Get-Partition | Sort-Object DiskNumber,PartitionNumber | "
               "Select-Object DiskNumber,PartitionNumber,Offset,Size,Type,IsSystem,"
               "IsBoot,AccessPaths | ConvertTo-Json -Compress")
    result = subprocess.run(["powershell.exe", "-NoProfile", "-Command", command],
                            capture_output=True, text=True, timeout=120)
    if result.returncode != 0:
        return {"ok": False, "stderr": result.stderr[:2000]}
    payload = json.loads(result.stdout)
    if isinstance(payload, dict):
        payload = [payload]
    return {"ok": True, "partitions": payload}


def main():
    methods = {}
    for label, access, share, flags in (
            ("access=0 share=READ|WRITE", 0, FILE_SHARE_READ | FILE_SHARE_WRITE, 0),
            ("access=0 share=READ|WRITE|DELETE", 0,
             FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE, 0),
            ("access=GENERIC_READ share=READ|WRITE|DELETE", GENERIC_READ,
             FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE, 0),
            ("access=0 share=R|W|D flags=SEQ_SCAN", 0,
             FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE,
             0x08000000)):
        methods[label] = {volume: try_ioctl(volume, access, share, flags)
                          for volume in VOLUMES}

    methods["powershell Get-Partition"] = powershell_partitions()

    WORK.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"task": "Task #68 Stage 1: which method maps volume->disk",
                              "generated": datetime.now(timezone.utc).isoformat(),
                              "read_only": True, "methods": methods},
                              indent=2, default=str), encoding="utf-8")

    for label, outcome in methods.items():
        if label.startswith("powershell"):
            print(f"{label}: ok={outcome.get('ok')} "
                  f"partitions={len(outcome.get('partitions', []))}")
            for row in outcome.get("partitions", []):
                print(f"    disk {row['DiskNumber']} part {row['PartitionNumber']} "
                      f"{row['Type']:<8} system={row['IsSystem']} "
                      f"offset={row['Offset']:,} size={row['Size']:,} "
                      f"paths={row.get('AccessPaths')}")
            continue
        print(label)
        for volume, result in outcome.items():
            tail = result.get("extents") or result.get("message")
            print(f"    {volume[:44]}...  open={result.get('open')} "
                  f"ioctl={result.get('ioctl', '-')}  {tail}")
    print(f"\nwrote {OUT}")


if __name__ == "__main__":
    main()
