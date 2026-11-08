#!/usr/bin/env python3
"""Parse ESP-IDF partition table from flash dump."""

import struct
import sys

# ESP-IDF partition table magic
MD5_PARTITION_MAGIC = 0xEEEA
APP_PARTITION_MAGIC = 0xABCDEF02

def parse_partition_table(data):
    """Parse ESP-IDF partition table binary data."""
    entries = []

    # Partition table entry structure (32 bytes):
    # magic (2) | type (1) | subtype (1) | offset (4) | size (4) | flags (4) | label (16)
    for i in range(0, len(data), 32):
        entry_data = data[i:i+32]
        if len(entry_data) < 32:
            break

        magic = struct.unpack('<H', entry_data[0:2])[0]
        if magic == 0xFFFF or magic == 0x0000:
            # Empty entry
            continue

        if magic != 0xAAAA:  # ESP-IDF uses 0xAA 0x55 for MD5 partition entries
            # Try alternative magic
            if magic != 0x5050:
                continue

        entry = {
            'magic': hex(magic),
            'type': entry_data[2],
            'subtype': entry_data[3],
            'offset': struct.unpack('<I', entry_data[4:8])[0],
            'size': struct.unpack('<I', entry_data[8:12])[0],
            'flags': struct.unpack('<I', entry_data[12:16])[0],
            'label': entry_data[16:32].decode('utf-8', errors='ignore').rstrip('\x00')
        }
        entries.append(entry)

    return entries

def main():
    import os

    bin_path = r"D:\Student Projects\Plant_Disease_Identifier -loacal\firmware\esp32\espdl_inference\task69_partition_table.bin"

    if not os.path.exists(bin_path):
        print(f"Error: {bin_path} not found")
        sys.exit(1)

    with open(bin_path, 'rb') as f:
        data = f.read()

    print(f"Partition table size: {len(data)} bytes")
    print(f"First 32 bytes (hex): {data[:32].hex()}")
    print()

    # ESP-IDF partition table format uses specific magic values
    # Try to parse as MD5 partition table (newer format)
    # MD5 partition table starts with magic 0xEB EB followed by entries
    # Each entry is 32 bytes

    # Print raw hex dump of first few entries
    print("Raw hex dump (first 96 bytes):")
    for i in range(0, min(96, len(data)), 16):
        hex_str = data[i:i+16].hex()
        print(f"  {i:04x}: {hex_str}")
    print()

    # Simple parsing - look for common patterns
    # ESP-IDF partitions.csv factory entry should be at offset 0x10000 with size 0x400000
    # Let's search for these values

    target_offset = 0x10000
    target_size = 0x400000

    offset_bytes = struct.pack('<I', target_offset)
    size_bytes = struct.pack('<I', target_size)

    print(f"Searching for offset {hex(target_offset)} (bytes: {offset_bytes.hex()})")
    print(f"Searching for size {hex(target_size)} (bytes: {size_bytes.hex()})")
    print()

    # Search for these values in the data
    offset_positions = []
    size_positions = []

    for i in range(len(data) - 4):
        if data[i:i+4] == offset_bytes:
            offset_positions.append(i)
        if data[i:i+4] == size_bytes:
            size_positions.append(i)

    print(f"Offset {hex(target_offset)} found at positions: {[hex(p) for p in offset_positions]}")
    print(f"Size {hex(target_size)} found at positions: {[hex(p) for p in size_positions]}")
    print()

    # Try ESP-IDF partition table parsing
    # Magic for partition table entries: 0x5050 (legacy) or 0xABCD (newer)
    print("Attempting ESP-IDF partition table parsing:")
    print()

    for i in range(0, len(data), 32):
        entry = data[i:i+32]
        if len(entry) < 32:
            break

        # Check for magic
        magic = struct.unpack('<H', entry[0:2])[0]
        if magic == 0xFFFF or magic == 0x0000:
            continue

        type_val = entry[2]
        subtype = entry[3]
        offset = struct.unpack('<I', entry[4:8])[0]
        size = struct.unpack('<I', entry[8:12])[0]
        label = entry[16:32].decode('utf-8', errors='ignore').rstrip('\x00')

        if magic in [0x5050, 0xABCD, 0xAA55, 0xAAAA] or offset > 0:
            print(f"Entry {i//32}:")
            print(f"  Magic: {hex(magic)}")
            print(f"  Type: {type_val} (0x{type_val:02x})")
            print(f"  Subtype: {subtype} (0x{subtype:02x})")
            print(f"  Offset: {hex(offset)} ({offset})")
            print(f"  Size: {hex(size)} ({size})")
            try:
                print(f"  Label: '{label}'")
            except:
                print(f"  Label: <encoding error>")
            print()

if __name__ == '__main__':
    main()
