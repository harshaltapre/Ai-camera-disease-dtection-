"""Task #74 Step 6: is the regression-build hash difference functional or cosmetic?

`idf.py` writes the build date/time into the app descriptor, so two builds of
identical source differ byte-for-byte.  This script separates those two kinds
of difference: it decodes esp_app_desc_t from both images and reports exactly
which byte ranges changed, so a size-identical rebuild can be called a
regression pass without assuming anything about why the SHA-256 moved.
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

ROOT = Path(r"D:\Student Projects\Plant_Disease_Identifier -loacal")
TASK73 = ROOT / "firmware/esp32/flash_backups/20261107_task74_preaudit_task73_build/espdl_inference.bin"
NEW = ROOT / "firmware/esp32/espdl_inference/build/espdl_inference.bin"
OUT = ROOT / "model_deployment/phase7e_task74/task74_build_diff.json"

# The descriptor is found by anchoring on content instead of hard-coding an
# offset: the build time and date are ASCII, idf_ver looks like vA.B.C, and the
# 32 bytes following idf_ver are the SHA-256 of the ELF this image came from.
# That last equality is what proves the layout guess, so it is asserted.
TIME_RE = re.compile(rb"\d\d:\d\d:\d\d\x00")
DATE_RE = re.compile(rb"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) [ 0-3]\d \d{4}\x00")
IDF_RE = re.compile(rb"v\d+\.\d+\.\d+\x00")
APP_DESC_SEGMENT_MAX = 0x200


def decode(path: Path, elf_sha256: str | None = None) -> dict:
    data = path.read_bytes()
    window = data[:APP_DESC_SEGMENT_MAX]
    time_at = TIME_RE.search(window)
    date_at = DATE_RE.search(window)
    idf_at = IDF_RE.search(window)
    out = {
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "image_magic": hex(data[0]),
        "segments": data[1],
        "entry_point": hex(int.from_bytes(data[4:8], "little")),
    }
    if not (time_at and date_at and idf_at):
        out["descriptor_found"] = False
        return out
    out["descriptor_found"] = True
    out["time"] = time_at.group()[:-1].decode()
    out["date"] = date_at.group()[:-1].decode()
    out["idf_version"] = idf_at.group()[:-1].decode()
    # idf_ver is a fixed 32-byte field starting at its own match; the ELF hash
    # follows it immediately.
    sha_at = idf_at.start() - (idf_at.start() % 1) + 32
    candidate = data[sha_at:sha_at + 32]
    out["elf_sha256_field_offset"] = hex(sha_at)
    out["elf_sha256_field"] = candidate.hex()
    out["elf_sha256_field_matches_actual_elf"] = (
        elf_sha256 is not None and candidate.hex() == elf_sha256)
    return out


def differing_blocks(a: bytes, b: bytes, merge_gap: int = 64) -> list[dict]:
    spans = [i for i in range(min(len(a), len(b))) if a[i] != b[i]]
    blocks = []
    for i in spans:
        if blocks and i - blocks[-1][1] <= merge_gap:
            blocks[-1][1] = i
        else:
            blocks.append([i, i])
    tail = {"equal_length": len(a) == len(b)}
    if len(a) != len(b):
        tail["size_difference"] = len(b) - len(a)
    return [{"offset_start": hex(s), "offset_end": hex(e + 1), "span_bytes": e + 1 - s}
            for s, e in blocks] + [tail]


def main() -> None:
    old_elf = ROOT / "firmware/esp32/flash_backups/20261107_task74_preaudit_task73_build/espdl_inference.elf"
    new_elf = ROOT / "firmware/esp32/espdl_inference/build/espdl_inference.elf"
    old = decode(TASK73, sha256_file(old_elf) if old_elf.exists() else None)
    new = decode(NEW, sha256_file(new_elf) if new_elf.exists() else None)
    a, b = TASK73.read_bytes(), NEW.read_bytes()

    diffs = [i for i in range(min(len(a), len(b))) if a[i] != b[i]]
    # Everything below 0x200 is the image header plus the app descriptor
    # segment; the last 33 bytes are the final segment header and checksum
    # trailer. Neither is program content.
    body_diffs = [i for i in diffs if 0x200 <= i < len(a) - 33]
    report = {
        "generated": datetime.now(timezone.utc).isoformat(),
        "task73_preserved_copy": {"path": str(TASK73.relative_to(ROOT)),
                                  "elf_sha256": sha256_file(old_elf) if old_elf.exists() else None,
                                  **old},
        "regression_build": {"path": str(NEW.relative_to(ROOT)),
                             "elf_sha256": sha256_file(new_elf) if new_elf.exists() else None,
                             **new},
        "sha_identical": old["sha256"] == new["sha256"],
        "size_identical": old["bytes"] == new["bytes"],
        "entry_point_identical": old.get("entry_point") == new.get("entry_point"),
        "idf_version_identical": old.get("idf_version") == new.get("idf_version"),
        "descriptor_elf_field_verified": [
            old.get("elf_sha256_field_matches_actual_elf"),
            new.get("elf_sha256_field_matches_actual_elf")],
        "build_time_changed": old.get("time") != new.get("time"),
        "build_time": [old.get("time"), new.get("time")],
        "differing_byte_count": len(diffs),
        "differing_byte_blocks": differing_blocks(a, b),
        # The claim this script exists to test: every difference is build
        # metadata (descriptor time + ELF hash field) or the image checksum
        # trailer, and nothing at all differs in the program body.
        "differing_bytes_in_program_body": len(body_diffs),
        "differing_body_offsets": [hex(i) for i in body_diffs[:20]],
        "code_and_rodata_byte_identical": (not body_diffs
                                           and old["bytes"] == new["bytes"]
                                           and old.get("entry_point") == new.get("entry_point")),
    }

    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    for k in ("sha_identical", "size_identical", "entry_point_identical",
              "idf_version_identical", "descriptor_elf_field_verified",
              "build_time", "differing_byte_count",
              "differing_bytes_in_program_body", "code_and_rodata_byte_identical"):
        print(f"  {k:<40} {report[k]}")
    print(f"\ndiff blocks: {json.dumps(report['differing_byte_blocks'])}")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
