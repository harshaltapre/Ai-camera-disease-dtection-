"""Diagnostic: dump the raw STORAGE_DEVICE_DESCRIPTOR bytes for one physical disk.

The field layout in stage1_sd_common.storage_descriptor() is an assumption. This script
prints the descriptor as hex plus every ASCII run found in it, so the assumed offsets can
be checked against what the driver actually returns -- on this SSD now, and on the card
reader when it is attached. Read-only, query-only.

    python stage1_sd_probe_descriptor.py [--disk 0]
"""

from __future__ import annotations

import argparse
import ctypes
import struct
import sys
from ctypes import wintypes
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from stage1_sd_common import (  # noqa: E402
    IOCTL_STORAGE_QUERY_PROPERTY, KERNEL32, drive_geometry, open_handle,
)

PROPERTY_QUERY = struct.pack("<II", 0, 0) + b"\0" * 4


def raw_descriptor(disk_number: int) -> bytes:
    handle = open_handle(f"\\\\.\\PhysicalDrive{disk_number}", 0)
    try:
        returned = wintypes.DWORD()
        buffer = ctypes.create_string_buffer(8192)
        ok = KERNEL32.DeviceIoControl(handle, IOCTL_STORAGE_QUERY_PROPERTY,
                                      ctypes.byref(ctypes.create_string_buffer(PROPERTY_QUERY)),
                                      len(PROPERTY_QUERY), buffer, 8192,
                                      ctypes.byref(returned), None)
        if not ok:
            error = ctypes.GetLastError()
            raise OSError(error, ctypes.FormatError(error))
        return buffer.raw[:returned.value]
    finally:
        KERNEL32.CloseHandle(handle)


def ascii_runs(blob: bytes, minimum: int = 3):
    run, start = b"", 0
    for index, byte in enumerate(blob):
        if 0x20 <= byte < 0x7F:
            if not run:
                start = index
            run += bytes([byte])
        else:
            if len(run) >= minimum:
                yield start, run.decode("ascii")
            run = b""
    if len(run) >= minimum:
        yield start, run.decode("ascii")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--disk", type=int, default=0)
    args = parser.parse_args()

    blob = raw_descriptor(args.disk)
    geometry = drive_geometry(args.disk)
    print(f"disk #{args.disk}: descriptor {len(blob)} bytes, "
          f"disk size {geometry['disk_size_bytes']:,} B, "
          f"sector {geometry['bytes_per_sector']}, media {geometry['media_type']!r}")

    print("\nfirst 64 bytes:")
    for offset in range(0, min(64, len(blob)), 16):
        words = " ".join(f"{b:02x}" for b in blob[offset:offset + 16])
        text = "".join(chr(b) if 0x20 <= b < 0x7F else "." for b in blob[offset:offset + 16])
        print(f"  +0x{offset:03x}  {words:<47}  {text}")

    print("\ndecoded as the header fields:")
    print(f"  Version              @0   = {struct.unpack_from('<I', blob, 0)[0]}")
    print(f"  Size                 @4   = {struct.unpack_from('<I', blob, 4)[0]} "
          f"(descriptor claims {struct.unpack_from('<I', blob, 4)[0]} bytes, "
          f"read {len(blob)})")
    print(f"  DeviceType           @8   = {blob[8]}")
    print(f"  DeviceTypeModifier   @9   = {blob[9]}")
    print(f"  RemovableMedia       @10  = {blob[10]}")
    print(f"  CommandQueueing      @11  = {blob[11]}")
    for name, offset in (("VendorIdOffset", 12), ("ProductIdOffset", 16),
                         ("ProductRevisionOffset", 20), ("SerialNumberOffset", 24),
                         ("BusType", 28), ("RawPropertiesLength", 32)):
        value = struct.unpack_from("<I", blob, offset)[0]
        shown = ""
        if name.endswith("Offset") and 0 < value < len(blob):
            tail = blob[value:].split(b"\x00", 1)[0]
            shown = f" -> {tail.decode('latin-1')!r}"
        print(f"  {name:<20} @{offset:<3} = {value}{shown}")

    print("\nall ASCII runs in the descriptor:")
    for offset, text in ascii_runs(blob):
        print(f"  +0x{offset:04x}  {text!r}")


if __name__ == "__main__":
    main()
