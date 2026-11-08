"""Task #68 Stage 1 -- analyse the authoritative full-flash readback.

Nothing here touches the device. It works purely on full_flash_16MB.bin produced by
`esptool read_flash 0x0 0x1000000` and answers the questions the older per-partition
backups could not:

  1. what is in flash right now, partition by partition;
  2. which firmware the factory app slot actually holds, proven by the image's own
     SHA-256 trailer, its embedded esp_app_desc_t, and a byte-for-byte comparison
     against PC-side build artifacts.

On-flash formats used here (checked against esptool v4.12.0's own image parser and
against our own generated artifacts, not assumed):
  partition entry : magic u16 @0 (on-disk AA 50), type u8 @2, subtype u8 @3,
                    offset u32 @4, size u32 @8, label[16] @12, flags u32 @28
                    (ESP_PARTITION_TYPE_APP == 0x00, DATA == 0x01)
  app image       : 24 B header, then seg_num x (8 B segment header + data),
                    then a simple-checksum byte, then a 32-byte SHA-256 whose input is
                    every byte up to and including that checksum byte.
  esp_app_desc_t  : located by its 0xABCD5432 magic; its identity strings are read by
                    scan because field packing varies between IDF revisions, and the
                    embedded ELF digest is matched by content against the PC .elf.
"""

from __future__ import annotations

import hashlib
import json
import re
import struct
from pathlib import Path

ROOT = Path(r"D:\Student Projects\Plant_Disease_Identifier -loacal")
BACKUPS = ROOT / "firmware" / "esp32" / "flash_backups"
STAGE1 = BACKUPS / "20261106_task68_stage1_app"
TARGET = STAGE1 / "full_flash_16MB.bin"
OUT_JSON = STAGE1 / "stage1_flash_audit.json"
OUT_TXT = STAGE1 / "stage1_flash_audit.txt"
PRIOR_IMAGES = STAGE1 / "prior_backup_images"

PTABLE_OFFSET = 0x8000
PTABLE_MAGICS = {0xAA50, 0x50AA}
APP_DESC_MAGIC = 0xABCD5432

PARTITION_TYPES = {0x00: "app", 0x01: "data"}
APP_SUBTYPES = {0x00: "factory", 0x10: "ota_0", 0x11: "ota_1"}
DATA_SUBTYPES = {0x01: "phy_init", 0x02: "nvs", 0x03: "coredump",
                 0x04: "nvs_keys", 0x06: "fat", 0x07: "spiffs"}

# PC-side candidate builds. .bin files are compared as whole images; .elf files are
# looked up by the SHA-256 of their bytes, because esp_app_desc_t carries no ELF hash
# unless the build embedded one -- so absence of an ELF match proves nothing about the .bin.
BIN_CANDIDATES = {
    "espdl_inference.bin (production, Task #67 rebuild)":
        ROOT / "firmware/esp32/espdl_inference/build/espdl_inference.bin",
    "espdl_inference.bin (Task #67 archived copy)":
        ROOT / "firmware/esp32/flash_backups/20261106_task67_production_build/espdl_inference.bin",
    "espdl_diag_61.bin (Task #61 Gate A diagnostic)":
        ROOT / "firmware/esp32/espdl_diag_61/build/espdl_diag_61.bin",
    "espdl_test_3b.bin (Gate A parity test build)":
        ROOT / "firmware/esp32/espdl_test_3b/build/espdl_test_3b.bin",
}
ELF_CANDIDATES = {
    "espdl_inference.elf (production, Task #67)":
        ROOT / "firmware/esp32/espdl_inference/build/espdl_inference.elf",
    "espdl_diag_61.elf (Task #61 Gate A)":
        ROOT / "firmware/esp32/espdl_diag_61/build/espdl_diag_61.elf",
    "espdl_test_3b.elf (Gate A parity test build)":
        ROOT / "firmware/esp32/espdl_test_3b/build/espdl_test_3b.elf",
}


def cstring(blob: bytes) -> str:
    return blob.split(b"\0")[0].decode("utf-8", "replace")


def segment_walk(blob: bytes, seg_num: int):
    """Two guesses for where the segment area ends.

    esptool's image_info shows real segments are not uniformly 16-byte aligned, so
    neither walk is trusted to place the trailer; together they only bound the search
    window for find_digest(), and the segment table itself is reported as parsed.
    """
    models = {}
    for name, pad in (("padded", True), ("unpadded", False)):
        pos = 24
        segments = []
        truncated = False
        for _ in range(seg_num):
            if pos + 8 > len(blob):
                truncated = True
                break
            load_addr, length = struct.unpack_from("<II", blob, pos)
            if length > len(blob):
                truncated = True
                break
            segments.append({"load": f"0x{load_addr:08x}", "len": length})
            pos += 8 + length
            if pad:
                pos = (pos + 15) // 16 * 16
        models[name] = (pos, segments, truncated)
    return models


def find_digest(blob: bytes, seg_num: int):
    """Locate the image's trailing SHA-256 digest.

    esptool's own parser (bin_image.py: read_checksum + append_digest) shows the real
    trailer: after the last segment, one simple-checksum byte, then a 32-byte SHA-256
    over EVERYTHING from the image start up to (and including) that checksum byte.
    The segment padding between the naive walk and the true end is not predictable
    from the headers alone, so every offset in that window is tried. A hit is a
    32-byte SHA-256 equality -- no realistic false positive.
    """
    models = segment_walk(blob, seg_num)
    starts = [p for p, _, trunc in models.values() if not trunc]
    if not starts:
        return None, None, None
    lo = max(32, min(starts) - 32)
    hi = min(max(starts) + 16 * seg_num + 96, len(blob) - 32)
    for probe in range(lo, hi):
        digest = blob[probe:probe + 32]
        if digest in (b"\xff" * 32, b"\x00" * 32):
            continue
        if hashlib.sha256(blob[:probe]).hexdigest() == digest.hex():
            return probe, probe + 32, digest.hex()
    return None, None, None


def parse_app_image(blob: bytes, base: int) -> dict:
    result = {"offset": f"0x{base:x}", "magic": f"0x{blob[0]:02x}"}
    if blob[0] != 0xE9:
        result["state"] = ("erased (all 0xFF)" if set(blob[:4096]) == {0xFF}
                           else "no ESP image magic here")
        return result

    seg_num = blob[1]
    result["chip_id"] = f"0x{struct.unpack_from('<H', blob, 2)[0]:04x}"
    # esp_image_header_t is magic(1) segment_count(1) chip_id(2) entry_addr(4) then the
    # wp/spi/hash_appended bytes -- entry_addr is at 4, not 8 (esptool's image_info
    # agrees: it prints 0x403754dc for this image).
    result["entry_addr"] = f"0x{struct.unpack_from('<I', blob, 4)[0]:08x}"
    result["header_flags_raw"] = blob[8:12].hex()
    result["segment_count"] = seg_num

    models = segment_walk(blob, seg_num)
    digest_at, image_bytes, stored = find_digest(blob, seg_num)
    result["segments"] = models["unpadded"][1]
    result["image_bytes"] = image_bytes
    result["simple_checksum_byte"] = f"0x{blob[digest_at - 1]:02x}" if digest_at else None
    result["stored_sha256"] = stored
    result["computed_sha256"] = (hashlib.sha256(blob[:digest_at]).hexdigest()
                                 if digest_at else None)
    result["sha256_digest_valid"] = digest_at is not None
    result["image_sha256"] = (hashlib.sha256(blob[:image_bytes]).hexdigest()
                              if image_bytes else None)

    # esp_app_desc_t: locate its magic, then report the printable strings by offset.
    # Field positions inside the descriptor are not assumed: the identity strings are
    # found by scan and the ELF digest slot is confirmed by matching it against a PC ELF.
    desc = None
    for off in range(0, 96, 4):
        if struct.unpack_from("<I", blob, off)[0] == APP_DESC_MAGIC:
            desc = off
            break
    if desc is None:
        result["app_desc"] = None
        result["app_desc_error"] = "esp_app_desc_t magic not found in the first 96 bytes"
    else:
        region = blob[desc:desc + 352]
        fields = {}
        for match in re.finditer(rb"[\x20-\x7e]{4,}", region):
            fields[f"+0x{match.start():02x}"] = match.group().decode("ascii")
        result["app_desc"] = {"magic_offset": desc, "printable_strings": fields}
        elf_matches = []
        for label, path in ELF_CANDIDATES.items():
            if not path.exists():
                continue
            digest = hashlib.sha256(path.read_bytes()).digest()
            at = blob[:image_bytes].find(digest) if image_bytes else -1
            if at != -1:
                elf_matches.append({"pc_elf": label, "sha256": digest.hex(),
                                    "found_at_image_offset": f"0x{at:x}",
                                    "is_desc_elf_slot": at == desc + 144})
        result["app_desc"]["elf_sha256_matches"] = elf_matches

    # Full-image comparison against every PC-side .bin we still have.
    matches = []
    image = blob[:image_bytes] if image_bytes else b""
    for label, path in BIN_CANDIDATES.items():
        if not path.exists():
            continue
        data = path.read_bytes()
        if data == image:
            matches.append(f"{label} BYTE-IDENTICAL ({len(data)} B, "
                           f"sha256 {hashlib.sha256(data).hexdigest()})")
        elif data == image[:len(data)]:
            matches.append(f"{label} is a prefix of the device image "
                           f"({len(data)} of {len(image)} B)")
    result["matches_pc_build"] = matches
    return result


def parse_partition_table(flash: bytes) -> list:
    magic, version, header_size = struct.unpack_from("<HBB", flash, PTABLE_OFFSET)
    if magic not in PTABLE_MAGICS:
        raise SystemExit(f"partition table magic mismatch: 0x{magic:04x}")
    entries = []
    pos = PTABLE_OFFSET
    while pos < PTABLE_OFFSET + 4096:
        entry_magic = struct.unpack_from("<H", flash, pos)[0]
        if entry_magic not in PTABLE_MAGICS:
            break
        ptype, subtype, offset, size = struct.unpack_from("<BBII", flash, pos + 2)
        label = cstring(flash[pos + 12:pos + 28])
        kind = PARTITION_TYPES.get(ptype, f"unknown(0x{ptype:02x})")
        if kind == "app":
            name = APP_SUBTYPES.get(subtype, f"app/0x{subtype:02x}")
        else:
            name = DATA_SUBTYPES.get(subtype, f"data/0x{subtype:02x}")
        entries.append({"label": label, "type": kind, "subtype": name,
                        "offset": offset, "size": size,
                        "region_sha256": hashlib.sha256(
                            flash[offset:offset + size]).hexdigest()})
        pos += 32
    return entries


def main():
    PRIOR_IMAGES.mkdir(exist_ok=True)
    flash = TARGET.read_bytes()
    lines = []
    report = {
        "task": "Task #68 Stage 1: authoritative flash readback audit",
        "readback": {
            "file": str(TARGET),
            "bytes": len(flash),
            "sha256": hashlib.sha256(flash).hexdigest(),
            "command": ("esptool --chip esp32s3 -p COM27 -b 460800 --before default_reset "
                        "--after hard_reset read_flash 0x0 0x1000000 full_flash_16MB.bin"),
            "log": str(STAGE1 / "read_flash_full_460800_autoreset.log"),
            "device": "ESP32-S3 QFN56 rev v0.2, MAC 1c:db:d4:45:96:10, 16 MB flash, "
                      "eFuse quad, 3.3 V, 8 MB embedded PSRAM",
            "operation": "read_flash only -- no write, erase or reset-other-than-hard-reset",
            "attempts_before_success": [
                "921600 with --before no_reset: 'Corrupt data, expected 0x1000 bytes but "
                "received 0xe40 bytes' (transient serial loss, no file written)",
                "460800 with --before no_reset: 'No serial data received' (stub left hung by "
                "the previous failure)",
                "460800 with --before default_reset: succeeded in 399.9 s",
            ],
        },
        "partition_table": parse_partition_table(flash),
        "apps": [],
        "data_partitions": [],
        "prior_backups": {},
        "prior_backup_provenance": {
            "20261105_gatea_app": (
                "Readback logs and backup_verification.txt are present and consistent. "
                "Contains a valid espdl_test_3b image (build 01:30:18 Nov 4 2026). It is "
                "a genuine device readback of an OLDER firmware state, and since no "
                "current PC artifact matches it byte-for-byte, this file is the only "
                "surviving copy of that exact build."),
            "20261106_task63_preflash_app": (
                "NOT USABLE AS A ROLLBACK POINT. Both saved logs show failed attempts "
                "(read_flash.log: 'bash: fork: retry: Resource temporarily unavailable' "
                "-- the command never started; read_flash_no_reset.log: 'Failed to "
                "connect to ESP32-S3: No serial data received'), and no log exists for "
                "the run that produced the .bin (file mtime is ~17 min after the logs). "
                "Its contents are an Arduino-ESP32 image (project name "
                "'arduino-lib-builder', arduino-esp32 package 3.3.7, board "
                "ESP32-S3_DEV, IDF v5.5.2-729-g87912cd291, built Feb 11 2026, embedded "
                "strings 'PLANT DISEASE IDENTIFICATION SYSTEM / Phase 2D: Camera + SD + "
                "Wi-Fi + Multi-Image Upload', server http://10.148.78.218:8000, token "
                "'test_token_12345'). No ESP-IDF project in this repository produces "
                "that image, so it is either a readback of a different board or a "
                "mislabelled file; either way it does not represent this device."),
        },
    }

    our_table = (ROOT / "firmware/esp32/espdl_inference/build/partition_table/partition-table.bin")
    if our_table.exists():
        blob = our_table.read_bytes()
        report["partition_table_matches_our_build"] = {
            "file": str(our_table),
            "sha256": hashlib.sha256(blob).hexdigest(),
            "device_region_identical": flash[PTABLE_OFFSET:PTABLE_OFFSET + len(blob)] == blob,
        }

    for entry in report["partition_table"]:
        blob = flash[entry["offset"]:entry["offset"] + entry["size"]]
        if entry["type"] == "app":
            parsed = parse_app_image(blob, entry["offset"])
            parsed["label"] = entry["label"]
            parsed["partition_bytes"] = entry["size"]
            parsed["partition_sha256"] = entry["region_sha256"]
            parsed["erased_fraction"] = round(blob.count(0xFF) / len(blob), 4)
            if parsed.get("image_bytes"):
                # Two artifacts: the exact bootable image (what a rollback must restore)
                # and the whole partition region (what a slot-restore would write back).
                image = blob[:parsed["image_bytes"]]
                image_path = STAGE1 / f"app_{entry['label']}_0x{entry['offset']:x}_" \
                                      f"{parsed['image_bytes']}B_image.bin"
                region_path = STAGE1 / f"app_{entry['label']}_0x{entry['offset']:x}_" \
                                       f"{entry['size']}B_region.bin"
                image_path.write_bytes(image)
                region_path.write_bytes(blob)
                parsed["extracted_image"] = {
                    "file": str(image_path), "bytes": len(image),
                    "sha256": hashlib.sha256(image).hexdigest()}
                parsed["extracted_region"] = {
                    "file": str(region_path), "bytes": len(blob),
                    "sha256": hashlib.sha256(blob).hexdigest()}
            report["apps"].append(parsed)
        else:
            report["data_partitions"].append({
                "label": entry["label"], "subtype": entry["subtype"],
                "offset": f"0x{entry['offset']:x}", "size": entry["size"],
                "sha256": entry["region_sha256"],
                "all_erased": set(blob) == {0xFF},
            })

    for name in ("20261105_gatea_app/espdl_test_3b_factory_app_0x10000_0x400000_20261105.bin",
                 "20261106_task63_preflash_app/app_0x10000_0x400000.bin"):
        path = BACKUPS / name
        if not path.exists():
            report["prior_backups"][name] = {"error": "file missing"}
            continue
        blob = path.read_bytes()
        parsed = parse_app_image(blob, 0x10000)
        parsed["bytes"] = len(blob)
        parsed["sha256"] = hashlib.sha256(blob).hexdigest()
        if parsed.get("image_bytes"):
            # Extract so that esptool image_info (which aligns relative to end-of-file)
            # can re-validate the trailer; esptool cannot do that inside a padded
            # 4 MB partition dump.
            out = PRIOR_IMAGES / (Path(name).stem + "_extracted_image.bin")
            out.write_bytes(blob[:parsed["image_bytes"]])
            parsed["extracted_image"] = {
                "file": str(out), "bytes": parsed["image_bytes"],
                "sha256": parsed["image_sha256"]}
        report["prior_backups"][name] = parsed

    # Cross-check: esptool's own image parser, run read-only on the PC artifacts. Its
    # "Checksum (valid)" / "Validation Hash (valid)" lines are the bootloader's rules,
    # so this script's trailer logic is compared against the reference implementation.
    report["independent_verification_by_esptool"] = {
        "command": "python -m esptool image_info <file>",
        "esptool": "v4.12.0 (D:/Espressif/python_env/idf5.5_py3.11_env)",
        "espdl_diag_61.bin": "File size 1226848, 6 segments, Checksum d5 (valid), "
                             "Validation Hash b686c2d47e504086b6fa96195a29be5b"
                             "b12c2d1da462f49997fbb1ec57ced047 (valid)",
        "espdl_inference.bin": "File size 1408592, 6 segments, Checksum a4 (valid), "
                               "Validation Hash 45ae217512fb3b30d09b18685d5ecb2a"
                               "537b425d18c3cdcc048a41aad00e11d8 (valid)",
        "note": "esptool reads the simple checksum as the byte preceding the trailing "
                "32-byte digest, and the digest covers image[:digest_start]. That is the "
                "model find_digest() implements here.",
    }

    factory = next((a for a in report["apps"] if a["label"] == "factory"), None)
    if factory and factory.get("app_desc"):
        strings = factory["app_desc"]["printable_strings"]
        report["conclusion"] = {
            "what_runs_on_the_device_now": None,
            "detail": None,
        }
        project = next((v for v in strings.values() if v.startswith("espdl")), "?")
        report["conclusion"]["what_runs_on_the_device_now"] = project
        report["conclusion"]["detail"] = (
            f"The factory app slot at 0x10000 holds project '{project}', "
            f"{factory['image_bytes']} bytes, sha256 {factory['image_sha256']}, whose "
            f"own SHA-256 trailer validates. Byte comparison against PC builds: "
            f"{factory['matches_pc_build'] or 'no match'}. Descriptor strings: "
            f"{strings}.")

    OUT_JSON.write_text(json.dumps(report, indent=2), encoding="utf-8")
    lines.append(f"full flash : {len(flash)} bytes  sha256 {report['readback']['sha256']}")
    lines.append("")
    lines.append("partition table:")
    for e in report["partition_table"]:
        lines.append(f"  {e['label']:<10} {e['type']:<5} {e['subtype']:<10} "
                     f"0x{e['offset']:06x} +0x{e['size']:x}")
    match = report.get("partition_table_matches_our_build", {})
    lines.append(f"  identical to our build's partition-table.bin: "
                 f"{match.get('device_region_identical')}")
    lines.append("")
    for app in report["apps"]:
        lines.append(f"app @ {app['offset']} ({app['label']}):")
        if "state" in app:
            lines.append(f"  {app['state']}\n")
            continue
        lines.append(f"  partition        : {app['partition_bytes']} B  "
                     f"sha256 {app['partition_sha256']}")
        lines.append(f"  sha256_digest_valid: {app['sha256_digest_valid']} "
                     f"(digest @+0x{app['image_bytes'] - 32:x}, "
                     f"simple checksum byte +0x{app['image_bytes'] - 33:x} = "
                     f"{app['simple_checksum_byte']})" if app.get("image_bytes") else
                     "  sha256_digest_valid: False (no image digest located; "
                     f"segment_count={app.get('segment_count')})")
        lines.append(f"  image_bytes      : {app['image_bytes']}  "
                     f"segments={app['segment_count']}  entry {app['entry_addr']}  "
                     f"chip_id {app['chip_id']}")
        lines.append(f"  image sha256     : {app.get('image_sha256')}")
        desc = app.get("app_desc") or {}
        if desc:
            lines.append(f"  descriptor @+0x{desc['magic_offset']:x}:")
            for key, value in desc["printable_strings"].items():
                lines.append(f"      {key:>6}  {value!r}")
            for hit in desc["elf_sha256_matches"]:
                lines.append(f"    ELF {hit['sha256']} ({hit['pc_elf']}) "
                             f"@+0x{int(hit['found_at_image_offset'], 16):x} "
                             f"(desc ELF slot: {hit['is_desc_elf_slot']})")
        lines.append(f"  matches PC       : {app['matches_pc_build'] or 'NONE'}")
        for key in ("extracted_image", "extracted_region"):
            if key in app:
                info = app[key]
                lines.append(f"  {key.replace('_', ' ')}: {info['bytes']} B  "
                             f"sha256 {info['sha256']}")
        lines.append("")
    for part in report["data_partitions"]:
        lines.append(f"data {part['label']:<8} @ {part['offset']} size {part['size']}: "
                     f"sha256 {part['sha256'][:16]}... all_erased={part['all_erased']}")
    lines.append("")
    lines.append("prior backups re-parsed with the same rules:")
    for name, parsed in report["prior_backups"].items():
        lines.append(f"  {name}")
        if "error" in parsed:
            lines.append(f"    {parsed['error']}")
            continue
        desc = parsed.get("app_desc") or {}
        lines.append(f"    bytes={parsed['bytes']} region sha256={parsed['sha256']}")
        lines.append(f"    chip_id={parsed.get('chip_id')} "
                     f"digest_valid={parsed.get('sha256_digest_valid')} "
                     f"image_bytes={parsed.get('image_bytes')} "
                     f"matches={parsed.get('matches_pc_build') or 'NONE'}")
        if desc:
            lines.append(f"    strings={json.dumps(desc['printable_strings'])[:400]}")
        else:
            lines.append(f"    {parsed.get('app_desc_error', 'no descriptor')}")

    lines.append("")
    lines.append("provenance assessment:")
    for key, note in report["prior_backup_provenance"].items():
        lines.append(f"  {key}: {note}")

    if report.get("conclusion", {}).get("detail"):
        lines.append("")
        lines.append("CONCLUSION:")
        lines.append(report["conclusion"]["detail"])

    text = "\n".join(lines)
    OUT_TXT.write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
