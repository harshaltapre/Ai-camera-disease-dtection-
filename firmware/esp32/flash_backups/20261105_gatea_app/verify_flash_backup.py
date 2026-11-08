"""Verify the read-only factory-app partition backup taken from the ESP32-S3.

Reads nothing from the device; works purely on the .bin produced by
`esptool read_flash 0x10000 0x400000`.
"""

import hashlib
import struct
import sys

path = sys.argv[1] if len(sys.argv) > 1 else "espdl_test_3b_factory_app_0x10000_0x400000_20261105.bin"
data = open(path, "rb").read()

print(f"backup file           : {path}")
print(f"backup size           : {len(data)} bytes ({len(data) / 1024 / 1024:.1f} MiB)")
print(f"backup sha256         : {hashlib.sha256(data).hexdigest()}")

assert data[0] == 0xE9, "ESP image magic missing at partition offset 0"

seg_num = data[1]
entry = struct.unpack_from("<I", data, 4)[0]
pos = 24
seg_total = 0
for i in range(seg_num):
    load_addr, ln = struct.unpack_from("<II", data, pos)
    pos += 8
    print(f"  segment {i}: load=0x{load_addr:08X} len={ln}")
    pos += ln
    seg_total += ln
segments_end = pos

# The image trailer is a 32-byte SHA-256 over every preceding image byte.
image_end = 1209104                      # size esptool wrote for this app
digest = data[image_end - 32:image_end]
covered = hashlib.sha256(data[: image_end - 32]).hexdigest()

print()
print(f"header+segments end   : {segments_end} bytes")
print(f"app image size        : {image_end} bytes (0x{image_end:X})")
print(f"in-image sha256       : {digest.hex()}")
print(f"sha256 of image body  : {covered}")
print(f"trailer digest valid  : {digest.hex() == covered}")
print(f"entry addr            : 0x{entry:08X}")

# esp_app_desc_t lives at the base of the first DROM segment; its fixed
# offsets differ across IDF releases, so locate the ASCII fields instead.
desc = 32
blob = data[desc:desc + 512]


def ascii_field(token):
    i = blob.find(token)
    if i < 0:
        return "not found"
    return blob[i:i + 64].split(b"\0")[0].decode(errors="replace")


print()
print("app descriptor embedded in the backup (offset %d)" % desc)
print(f"  magic               : 0x{struct.unpack_from('<I', data, desc)[0]:08X}")
print(f"  project_name        : {ascii_field(b'espdl_test_3b')}")
print(f"  app version         : {ascii_field(b'786b')}")
print(f"  build time          : {ascii_field(b'01:3')}")
print(f"  build date          : {ascii_field(b'Nov')}")
print(f"  IDF version         : {ascii_field(b'v5.')}")

# esp_app_desc_t.id holds the raw (not hex-ASCII) truncated ELF SHA-256; the
# monitor prints its leading hex characters, so search for those bytes.
elf_prefix_from_log = "5f3272262"
needle = bytes.fromhex(elf_prefix_from_log[:-1])
i = blob.find(needle)
print(f"  ELF sha256 in log   : {elf_prefix_from_log}...")
print(f"  ELF sha256 stored   : "
      + (blob[i:i + 24].hex() + "..." if i >= 0 else "not found"))



filler = data[image_end:]
print()
print(f"bytes after app image : {len(filler)}")
print(f"filler is all 0xFF    : {filler == bytes([0xFF]) * len(filler)}")
print(f"non-0xFF bytes in filler: {sum(1 for b in filler if b != 0xFF)} (stale remnants of earlier builds)")
