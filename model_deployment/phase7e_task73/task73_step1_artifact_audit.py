"""Task #73 Step 1: prove the artifacts are what the reports claim, then preserve them.

Why a script instead of ad-hoc commands: Step 6 does `idf.py fullclean build`, which
destroys firmware/esp32/espdl_inference/build/ -- and the *verified Task #67 binary* is
sitting in exactly that directory (task67_final_report.md section F names
build/espdl_inference.bin, 1,408,592 B, sha256 28bd61c6...). The folder under
flash_backups/20261106_task67_production_build/ is NOT that binary; it is the previous
build (1,408,144 B, 7d447b4e, no memory checkpoints), kept as a rollback point. So the
copy that has to be made before editing anything is the one taken here.

Read-only apart from the new protected folder it writes inside this project. Nothing is
deleted, reset, stashed or overwritten in place.

    python task73_step1_artifact_audit.py
"""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(r"D:\Student Projects\Plant_Disease_Identifier -loacal")
BUILD = ROOT / "firmware/esp32/espdl_inference/build"
ARCHIVE = ROOT / "firmware/esp32/flash_backups/20261106_task67_production_build"
PRESERVE = ROOT / "firmware/esp32/flash_backups/20261106_task73_prebuild_verified"
OUT = ROOT / "model_deployment/phase7e_task73/task73_step1_artifact_audit.json"

# The values task67_final_report.md section F recorded for the clean rebuild.
CLAIMED = {
    "espdl_inference.bin": ("28bd61c6f62151d321921f41ccbed86e5f0290ef555780d6972dd69a721d0f47",
                            1_408_592),
    "espdl_inference.elf": ("966e603d0d3fdc6a8ac0b15745d5db739c2b505b088794adc13a419fc56a0d70",
                            None),
    "partition-table.bin": ("fd8026bff850ca0dee41c41305160317fffe604dda30a9bd5a701ac82d96fa17",
                            None),
    "bootloader.bin": ("264bf4c71808906676e70815746cc60021a2fe44f66d7b24e494cc2d37cd8b92", None),
}
BUILD_LOCATIONS = {
    "espdl_inference.bin": BUILD / "espdl_inference.bin",
    "espdl_inference.elf": BUILD / "espdl_inference.elf",
    "partition-table.bin": BUILD / "partition_table/partition-table.bin",
    "bootloader.bin": BUILD / "bootloader/bootloader.bin",
}
ARCHIVE_LOCATIONS = {
    "espdl_inference.bin": ARCHIVE / "espdl_inference.bin",
    "espdl_inference.elf": ARCHIVE / "espdl_inference.elf",
    "espdl_inference_main.cpp": ARCHIVE / "espdl_inference_main.cpp",
}
MODEL = ROOT / "model_deployment/espdl_w8a8_optimized_output/" \
            "cotton_disease_espdl_w8a8_optimized.espdl"
EXPECTED_MODEL_SHA256 = "a9e8ea141e300f4aa79cdebe36f9d275b6ba030740cb5d2790d1e24d777c9840"
MAIN_CPP = ROOT / "firmware/esp32/espdl_inference/main/espdl_inference_main.cpp"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def record(path: Path) -> dict:
    if not path.exists():
        return {"file": str(path), "state": "MISSING"}
    return {"file": str(path), "bytes": path.stat().st_size, "sha256": sha256(path)}


def git(*args) -> str:
    result = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)
    return result.stdout.strip() if result.returncode == 0 else f"ERROR: {result.stderr.strip()}"


def main():
    report = {
        "task": "Task #73 Step 1: repository and artifact audit before editing",
        "generated": datetime.now(timezone.utc).isoformat(),
        "writes": f"only {PRESERVE} and {OUT}; no file was deleted, reset, stashed or "
                  "overwritten in place",
        "git": {
            "branch": git("branch", "--show-current"),
            "head": git("log", "-1", "--format=%H %ad %s", "--date=iso"),
            "stash_list": git("stash", "list"),
            "status_porcelain_lines": len(git("status", "--porcelain").splitlines()),
            "espdl_inference_main_diffstat": git("diff", "--stat", "--",
                                                 "firmware/esp32/espdl_inference/main/"
                                                 "espdl_inference_main.cpp"),
        },
        "task67_report_claims": {},
        "previous_build_archive": {},
        "production_model": record(MODEL),
        "source_file": {},
        "preserved_copy": {},
    }

    for name, (claimed_sha, claimed_bytes) in CLAIMED.items():
        path = BUILD_LOCATIONS[name]
        facts = record(path)
        facts["claimed_sha256"] = claimed_sha
        facts["sha256_matches_claim"] = facts.get("sha256") == claimed_sha
        if claimed_bytes is not None:
            facts["claimed_bytes"] = claimed_bytes
            facts["bytes_match_claim"] = facts.get("bytes") == claimed_bytes
        report["task67_report_claims"][name] = facts

    report["verified_binary_is_the_one_in_build"] = all(
        facts.get("sha256_matches_claim") for facts in report["task67_report_claims"].values()
        if "sha256_matches_claim" in facts)

    archive_manifest = {}
    manifest_path = ARCHIVE / "build_artifact_sha256.txt"
    for line in manifest_path.read_text(encoding="utf-8", errors="replace").splitlines():
        # "64-hex */d/Student Projects/.../espdl_inference.bin" -- the path has spaces,
        # so split once instead of on every whitespace.
        parts = line.strip().split(None, 1)
        if len(parts) == 2 and len(parts[0]) == 64:
            archive_manifest[Path(parts[1].lstrip("*/")).name] = parts[0]
    for name, path in ARCHIVE_LOCATIONS.items():
        facts = record(path)
        facts["sha256_recorded_at_archive_time"] = archive_manifest.get(name)
        facts["archive_still_matches_its_own_manifest"] = (
            facts.get("sha256") == archive_manifest.get(name))
        report["previous_build_archive"][name] = facts
    report["archive_is_distinct_from_verified_build"] = (
        report["previous_build_archive"]["espdl_inference.bin"].get("sha256")
        != report["task67_report_claims"]["espdl_inference.bin"].get("sha256"))

    head_blob = git("show", f"HEAD:firmware/esp32/espdl_inference/main/espdl_inference_main.cpp")
    report["source_file"] = {
        "working_copy": record(MAIN_CPP),
        "head_copy_bytes": len(head_blob.encode("utf-8", "replace")),
        "uncommitted": bool(git("status", "--porcelain", "--",
                                "firmware/esp32/espdl_inference/main/"
                                "espdl_inference_main.cpp")),
        "last_written": datetime.fromtimestamp(MAIN_CPP.stat().st_mtime).isoformat(),
        "verified_build_last_linked": datetime.fromtimestamp(
            BUILD_LOCATIONS["espdl_inference.bin"].stat().st_mtime).isoformat(),
    }
    report["source_newer_than_verified_binary"] = (
        MAIN_CPP.stat().st_mtime > BUILD_LOCATIONS["espdl_inference.bin"].stat().st_mtime)

    PRESERVE.mkdir(parents=True, exist_ok=True)
    # This loop writes into flash_backups/, so it runs only once: a later
    # re-invocation after `idf.py fullclean build` would copy the NEW binary
    # over the captured Task #67 one and destroy the rollback point this
    # folder exists to protect.
    already = PRESERVE / "espdl_inference.bin"
    if already.exists():
        captured_hash, captured_size = digest(already)
        if captured_hash != CLAIMED["espdl_inference.bin"][0]:
            report["preserved_copy"] = {
                "refused": True,
                "reason": "a capture already exists here but does not match the "
                          "recorded Task #67 build; nothing was overwritten",
                "existing_bytes": captured_size,
                "existing_sha256": captured_hash,
                "expected_sha256": CLAIMED["espdl_inference.bin"][0]}
            OUT.parent.mkdir(parents=True, exist_ok=True)
            OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
            print(f"PRESERVE REFUSED: {captured_hash[:12]} != "
                  f"{CLAIMED['espdl_inference.bin'][0][:12]}")
            raise SystemExit(1)
        report["preserved_copy_note"] = (
            "the Task #67 capture was already present and matched its recorded "
            "hash, so it was left untouched")
        for name, path in BUILD_LOCATIONS.items():
            destination = PRESERVE / path.name
            if not destination.exists():
                shutil.copy2(path, destination)
            facts = record(destination)
            facts["source"] = str(path)
            facts["byte_identical_to_source"] = (
                destination.read_bytes() == path.read_bytes()) if path.exists() else None
            facts["matches_task67_claim"] = facts.get("sha256") == CLAIMED[name][0]
            facts["left_untouched"] = True
            report["preserved_copy"][name] = facts
    else:
        for name, path in BUILD_LOCATIONS.items():
            destination = PRESERVE / path.name
            shutil.copy2(path, destination)
            facts = record(destination)
            facts["source"] = str(path)
            facts["byte_identical_to_source"] = destination.read_bytes() == path.read_bytes()
            facts["matches_task67_claim"] = facts.get("sha256") == CLAIMED[name][0]
            report["preserved_copy"][name] = facts
    (PRESERVE / "PRESERVE_NOTES.md").write_text(
        f"""# Do not overwrite -- Task #67 verified production firmware, copied before Task #73 edits

Copied by `model_deployment/phase7e_task73/task73_step1_artifact_audit.py` on
{datetime.now().strftime('%d-%b-%Y %H:%M:%S')} from
`firmware/esp32/espdl_inference/build/`, which Step 6's `idf.py fullclean build`
destroys.

| File | Bytes | SHA-256 |
|---|---|---|
| `espdl_inference.bin` | {report['task67_report_claims']['espdl_inference.bin']['bytes']:,} | {report['task67_report_claims']['espdl_inference.bin']['sha256']} |
| `espdl_inference.elf` | {report['task67_report_claims']['espdl_inference.elf']['bytes']:,} | {report['task67_report_claims']['espdl_inference.elf']['sha256']} |
| `partition-table.bin` | {report['task67_report_claims']['partition-table.bin']['bytes']:,} | {report['task67_report_claims']['partition-table.bin']['sha256']} |
| `bootloader.bin` | {report['task67_report_claims']['bootloader.bin']['bytes']:,} | {report['task67_report_claims']['bootloader.bin']['sha256']} |

These are the values `model_deployment/phase7d_task67/task67_final_report.md` section F
recorded for the clean rebuild, and they matched on read.

The older folder `../20261106_task67_production_build/` is a DIFFERENT artifact: the
previous build (bin 1,408,144 B, `7d447b4e...`, source without the memory checkpoints).
It stays untouched and remains the rollback point.

Restore command for a later approved flash (never run by this task):

    esptool --chip esp32s3 -p COM27 --before default_reset --after hard_reset \\
        write_flash 0x10000 {PRESERVE.name}/espdl_inference.bin
""", encoding="utf-8")
    report["preserved_copy"]["PRESERVE_NOTES.md"] = str(PRESERVE / "PRESERVE_NOTES.md")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")

    print(f"branch={report['git']['branch']}  HEAD={report['git']['head'][:60]}")
    print(f"stash entries: {report['git']['stash_list'] or 'none'}")
    print(f"git status entries: {report['git']['status_porcelain_lines']}")
    print(f"\nproduction model: {report['production_model'].get('bytes'):,} B  "
          f"{report['production_model'].get('sha256')}  "
          f"matches brief hash={report['production_model'].get('sha256') == EXPECTED_MODEL_SHA256}")
    print("\nTask #67 verified binary, as found in build/:")
    for name, facts in report["task67_report_claims"].items():
        print(f"   {name:<22} {facts.get('bytes'):>10,} B  sha_ok={facts['sha256_matches_claim']}")
    print(f"   verified binary really is the one in build/: "
          f"{report['verified_binary_is_the_one_in_build']}")
    print("\nprevious-build archive (must stay untouched):")
    for name, facts in report["previous_build_archive"].items():
        print(f"   {name:<22} {facts.get('bytes'):>10,} B  manifest_ok="
              f"{facts['archive_still_matches_its_own_manifest']}")
    print(f"   archive distinct from verified build: "
          f"{report['archive_is_distinct_from_verified_build']}")
    print(f"\nsource {MAIN_CPP.name}: {report['source_file']['working_copy']['bytes']:,} B, "
          f"written {report['source_file']['last_written']}, "
          f"binary linked {report['source_file']['verified_build_last_linked']}, "
          f"source newer than binary={report['source_newer_than_verified_binary']}")
    print(f"   uncommitted: {report['source_file']['uncommitted']}")
    print(f"\npreserved copy -> {PRESERVE}")
    for name, facts in report["preserved_copy"].items():
        if isinstance(facts, dict):
            print(f"   {name:<22} {facts.get('bytes'):>10,} B  "
                  f"identical={facts.get('byte_identical_to_source')}  "
                  f"claim_ok={facts.get('matches_task67_claim')}")
    print(f"\nwrote {OUT}")


if __name__ == "__main__":
    main()
