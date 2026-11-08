# Task #68 Stage 1 — Recovery and integrity findings

Date: 2026-11-06. Device: ESP32-S3 QFN56 rev v0.2, MAC `1c:db:d4:45:96:10`, 16 MB flash
(manufacturer 0x68 / device 0x4018), eFuse quad SPI, 3.3 V, 8 MB embedded PSRAM, COM27
(CH343, `USB VID:PID=1A86:55D3 SER=5B3E133979`), ESP-IDF v5.5.6, esptool 4.12.0.

**Hardware flashing: not performed and not authorized.** Every device operation in this
stage was `read_flash`, which writes nothing to the chip. The device was returned to
normal app execution with `--after hard_reset`.

---

## 1. The backup blocker (issue C) is closed

Issue C said the previous backup cannot be assumed to represent the current device, and
Task #67 recorded "hardware backup not successfully obtained". Both statements were
correct at the time. They are now superseded by a complete, verified readback.

| Item | Value |
|---|---|
| Command | `esptool --chip esp32s3 -p COM27 -b 460800 --before default_reset --after hard_reset read_flash 0x0 0x1000000 full_flash_16MB.bin` |
| Bytes read | 16,777,216 (whole flash, not one partition) |
| SHA-256 | `4739daa6977a1ee8fed1a425e9054e144b709eb5be1f0d88150467a70002abe1` |
| Duration | 399.9 s (335.6 kbit/s) |
| Log | `firmware/esp32/flash_backups/20261106_task68_stage1_app/read_flash_full_460800_autoreset.log` |
| Analysis | `task68_stage1_analyze_flash_backup.py` → `stage1_flash_audit.json` / `.txt` |

Three attempts were needed and the first two are recorded honestly as failures:
921600 + `--before no_reset` → "Corrupt data, expected 0x1000 bytes but received 0xe40
bytes" (transient serial loss, **no file written**); 460800 + `--before no_reset` → "No
serial data received" (stub left hung by the previous failure). Only the third, which
let esptool do its own reset, completed. A partial read that writes nothing is safe; a
partial read that writes a truncated file would not have been — that is why the
`read_flash` size in the log is checked against the requested 0x1000000 before anything
else in this document was written.

Partition table read from the device:

| Label | Type | Subtype | Offset | Size |
|---|---|---|---|---|
| nvs | data | nvs (0x02) | 0x009000 | 0x6000 |
| phy_init | data | phy_init (0x01) | 0x00f000 | 0x1000 |
| factory | app | factory (0x00) | 0x010000 | 0x400000 |

The device's bytes at 0x8000 are **identical to our build's `partition-table.bin`**
(`fd8026bf…`), so the partition layout was never modified. nvs and phy_init were read,
hashed and not written: nvs region SHA-256 `7a39207fb7966753…`, phy_init
`58b59eb397fcc8b6…`.

## 2. What the device actually runs — and it is not the production firmware

The factory app slot contains a valid ESP32-S3 app image:

- 6 segments, 1,226,848 bytes, entry `0x403754dc`-class header intact
- embedded SHA-256 trailer **verifies**: stored `b686c2d47e504086b6fa96195a29be5b
  b12c2d1da462f49997fbb1ec57ced047` = computed over the image prefix
- simple checksum byte `0xd5` — esptool independently reports `Checksum: d5 (valid)`
- whole-image SHA-256 `ef3f49d571f8da3039ebccdf724b5f51bc5328e24355137d1a0cc8e7f613b160`
- `esp_app_desc_t` at image +0x20: project **`espdl_diag_61`**, version string
  `786b6e94-dirty`, compile stamp `00:45:09 / Nov  5 2026`, IDF `v5.5.6`
- embedded `app_elf_sha256` `64ced96ad21f5cc98056bc4b6708ab36d762daf7feb9c994c6d30a2e13882da8`
  = the SHA-256 of `firmware/esp32/espdl_diag_61/build/espdl_diag_61.elf` on this PC
- the device image is **byte-identical** to `firmware/esp32/espdl_diag_61/build/espdl_diag_61.bin`

`espdl_diag_61` is the **Task #61 Gate A diagnostic build**, not `espdl_inference`. Its
own embedded strings say what it does:

```
/sdcard/plant_ai/model/E01_pre_fix.espdl          <- the model it loads
/sdcard/plant_ai/test/parity_input_00.bin         <- parity tensors it reads
/sdcard/plant_ai/test/parity_input.bin
/sdcard/plant_ai/diag_61/task63_prefix_results.json      <- files it WRITES to the card
/sdcard/plant_ai/diag_61/task63_prefix_s3_raw_output.bin
expected model SHA-256 67d11c623764317510b07081400027acd852d732ab13d4328790fc288af170b5
expected tensor SHA-256 ed64f6c32dbea762103e36977081b96d37f272c0e5c5f3c7e50fb97baecb1d96
```

`cotton_disease`, `espdl_w8a8` and `E01_shift_fixed` appear **zero times** in the running
image. Consequences, which matter more than the backup itself:

1. The board cannot currently perform production camera inference. Any hardware test that
   assumes `espdl_inference` behaviour (phases 6.2/6.3A/6.4, benchmark, inspection JSON)
   cannot be run as designed — the last flash that reached the board was a diagnostic.
2. The board has no code path that touches the production model at all, so it cannot
   confirm the production model's hash on the card.
3. Getting to a state where the 13 hardware tests are meaningful requires a flash of
   `espdl_inference`. That is exactly the "controlled, recoverable operation with verified
   rollback" the instruction calls for, and the rollback artifact now exists (section 5).

One trap worth recording: the descriptor's `00:45:09 Nov 5 2026` stamp is **stale**
(`esp_app_desc.c` was not recompiled), which is the failure mode already flagged in the
project memory note. The build is actually the "task63 prefix" build:
`espdl_diag_61/task63_prefix_build_sha256.txt` records `ef3f49d5…` for the .bin and
`64ced96a…` for the .elf, and `build/espdl_diag_61.bin` has an mtime of Nov 6 00:06. A
different `espdl_diag_61` build (bin `62067c7c…`, elf `02b5f45a…`, recorded in
`build_artifacts_hashes.txt`) was the genuine 00:45:09 compile and is **not** what is on
the board. Identity was therefore established by the ELF digest and the byte-for-byte
.bin comparison, not by the compile-time string.

## 3. The two earlier backups, re-parsed with the corrected formats

Both were re-parsed with the same rules as the new readback, and each extracted image was
re-validated by esptool's own `image_info` (cross-check kept in
`esptool_image_info_crosscheck.txt`). Note that esptool cannot validate a trailer inside a
padded 4 MB partition dump — it aligns relative to end-of-file — which is why the images
were extracted to `prior_backup_images/` first.

**`20261105_gatea_app/espdl_test_3b_factory_app_0x10000_0x400000_20261105.bin` —
trustworthy.** Region SHA-256 `fabf78679b39106f…`, inner image 1,209,104 B, trailer
validates (`Validation Hash dbb8584b…` valid), project `espdl_test_3b`, built
`01:30:18 Nov 4 2026`, IDF v5.5.6. It is a genuine device readback of an *older* firmware
state, and because no PC artifact matches it byte-for-byte (that `espdl_test_3b/build/`
was later overwritten), **this file is the only surviving copy of that exact build**. Keep
it. Its own `backup_verification.txt` and `verify_flash_backup.py` remain consistent.

**`20261106_task63_preflash_app/app_0x10000_0x400000.bin` — NOT usable as a rollback
point for this device.** Region SHA-256 `6efc8eaa0be5115c…`, inner image 1,056,800 B, and
the trailer genuinely validates (`Checksum: 31 (valid)`, `Validation Hash 59a343de…`
valid), so this is a real ESP32-S3 app image — but not one this repository builds:

- project name `arduino-lib-builder`, version `8cabf2c`, IDF `v5.5.2-729-g87912cd291`,
  compiled `19:50:46 Feb 11 2026`
- built by Arduino-ESP32 package 3.3.7 for board `ESP32-S3_DEV`
  (FQBN `esp32:esp32:esp32s3:UploadSpeed=921600,…`), with
  `C:\Users\Acer\AppData\Local\Arduino15\packages\esp32\hardware\esp32\3.3.7\…` paths baked in
- its strings read `PLANT DISEASE IDENTIFICATION SYSTEM`, `Phase 2D: Camera + SD + Wi-Fi +
  Multi-Image Upload`, server `http://10.148.78.218:8000`, token `test_token_12345`
- header `chip_id` field differs from the ESP-IDF builds (`0x2f02` vs `0x4f02`)

Both readback logs saved beside it show **failed** attempts — `read_flash.log` is a shell
fork error (`bash: fork: retry: Resource temporarily unavailable`, the command never
started) and `read_flash_no_reset.log` ends in `Failed to connect to ESP32-S3: No serial
data received` — and no log exists for the run that produced the .bin 17 minutes later.
So a genuine ESP image of an unrelated Arduino project sits in a folder labelled as this
board's pre-flash backup. It is either a readback of a different board or a mislabelled
file. Either way it must not be counted as this device's recovery point, and the earlier
claim that this folder "protected the pre-Task-63 state" was unfounded.

## 4. Method correction, recorded so it does not silently return

My first parser got this wrong in four ways, all found by dumping bytes instead of
trusting assumptions, and all fixed in `task68_stage1_analyze_flash_backup.py`:

- partition entries were modelled as a 32-byte table header plus entries; in fact **every
  32-byte entry carries its own magic** (`AA 50` on disk), and there is no separate header
- type/subtype map was inverted: `ESP_PARTITION_TYPE_APP` is **0x00**, DATA is 0x01
  (nvs subtype 0x02, phy_init 0x01)
- the app trailer was modelled as `algo byte + 3 reserved + digest`, hashing
  `image[:pos+4]`. esptool's `bin_image.py` shows the truth: **a simple-checksum byte,
  then the 32-byte SHA-256 over every byte up to and including that checksum byte**. The
  digest position is not derivable from the segment headers because segments are not
  uniformly 16-byte aligned, so the parser searches the window between the two walks and
  accepts only an exact 32-byte digest match
- `esp_app_desc_t` field offsets were assumed; in this IDF the identity strings begin at
  descriptor +16, not +4, so strings are now found by scan and the ELF slot is confirmed
  by matching it against a real PC `.elf` rather than by a hardcoded offset

## 5. Rollback artifacts now available (not applied)

Written by the analyzer into `20261106_task68_stage1_app/`:

| Artifact | Bytes | SHA-256 | Use |
|---|---|---|---|
| `full_flash_16MB.bin` | 16,777,216 | `4739daa6…0002abe1` | whole-device recovery |
| `app_factory_0x10000_1226848B_image.bin` | 1,226,848 | `ef3f49d5…13b160` | restore the slot to exactly what runs now |
| `app_factory_0x10000_4194304B_region.bin` | 4,194,304 | `67888574…4597339a` | byte-exact slot contents incl. 0xFF tail |
| `prior_backup_images/*.bin` | — | — | the two older images, trailer-revalidable |

The restore command, for when a controlled flash is authorised, is
`esptool --chip esp32s3 -p COM27 --before default_reset --after hard_reset write_flash
0x10000 app_factory_0x10000_1226848B_image.bin`, and verification is a re-read of
0x10000..0x400000 compared against `67888574…` / `ef3f49d5…`. **This has not been run.**
Rollback is only meaningful once verified by a readback after the new flash, and by
keeping the model on the card unchanged: an `espdl_inference` build re-flashed onto a card
holding `E01_pre_fix.espdl` will still print `MISMATCH`, because the diagnostic expected
`67d11c62…` and production expects `a9e8ea14…`.

The analyzer was re-run once more after fixing its `esp_image_header_t` field offset:
`entry_addr` for the factory slot now reads `0x403754dc` (which is what `esptool
image_info` prints for the same image) instead of the earlier `0x000000ee`, which was
`wp_pin`/`spi_pin`/`spi_speed` misread as the entry address. Nothing else in the report
moved — `full_flash_16MB.bin` hashes `4739daa6…0002abe1` as before, the factory image is
still `ef3f49d5…13b160`, and the only two sections that differ from the preserved earlier
copy (`stage1_flash_audit.json.bak_pre_entry_addr_fix`) are `apps` and `prior_backups`.

## 6. SD card: what is and is not verified

**Nothing in this section is evidence about the card.** The card is inside the device; no
reader is attached to this PC (`stage1_sd_identify.py`, re-run 6 Nov, sees only Disk #0,
a Phison NVMe, and reports `candidate card disks: NONE`). Every tool the brief asks for
now exists and is tested, so the measurement is one physical step plus one command.

Expected contents were computed from the artifacts the firmware itself names, in
`model_deployment/phase7e_task68/stage1/sd_expected_manifest.json` (19 entries, 13
required — the two files named in the brief are hard requirements regardless of what the
staging folders say):

| Card path | Bytes | SHA-256 | Role |
|---|---|---|---|
| `plant_ai/model/cotton_disease_espdl_w8a8_optimized.espdl` | 1,788,944 | `a9e8ea14…c9840` | the model production loads; magic `EDL2` |
| `plant_ai/test/ov3660_800x600.jpg` | 56,072 | `4a24683e…` | fixed reference JPEG (`espdl_inference_main.cpp:28`) |
| `plant_ai/test/t67_{0_0,0_1,1_0,1_1,2_0,2_1,3_0,3_1,4_0,4_1}.jpg` | 62,390–102,457 | per slot | the 10 Task #67 held-out test images |
| `plant_ai/model/E01_pre_fix.espdl` | 1,787,920 | `67d11c62…` | what the **currently flashed** diagnostic loads |
| `plant_ai/test/parity_input{,_00.._04}.bin` | 150,528 each | recorded | Gate A tensors, diagnostic only |

PC-side facts established:

- the production model exists in **two** PC copies, both `a9e8ea141e300f4aa79cdebe36f9d275
  b6ba030740cb5d2790d1e24d777c9840`, 1,788,944 B — exactly the hash issue D expects
- all ten staged test JPEGs are byte-identical to their dataset sources: **no silent
  re-encode** in the staging step
- `model_deployment/SD_CARD_FILES/plant_ai/model/` still contains only the stale
  tflite-era `README.txt`. There is no single authoritative "card image" folder on this
  PC; the correct layout had to be reconstructed from three unrelated places, which is
  itself part of issue D
- a defect in the Task #67 dataset: `sd_card_target_path_on_device` is
  `/sdcard/plant_ai/test/ov3660_800x600.jpg` for **all ten** slots
  (`phase2_build_hw_dataset.py:176`), because the firmware only ever reads that one fixed
  file. Ten images cannot occupy one path, so either the card is re-copied between boots
  or the SD-JPEG loop from Stage 3 is needed. The manifest uses per-slot
  `plant_ai/test/t67_x_y.jpg`, which is what a usable layout looks like
- `parity_input.bin` and `parity_input_00.bin` are the same bytes
  (`ed64f6c3…`), so the diagnostic's primary/fallback distinction is inert

### 6a. The tools now built for this, and what each one is for

All in `model_deployment/phase7e_task68/`. Nothing in them writes to a card.

| Script | Brief item | What it does |
|---|---|---|
| `stage1_sd_identify.py` | 2 | enumerates every disk/partition/volume unprivileged (`Get-Disk`, `Get-Partition`, `Win32_DiskDrive`, `Win32_Volume`, `GetVolumeInformationW`) and excludes anything that hosts `C:`/`D:`, is `IsBoot`/`IsSystem`, carries a Windows System volume, sits on an internal bus or reports fixed media → `stage1/sd_card_identity.json` |
| `stage1_sd_image.py` | 3 | raw sector image of a disk with `FILE_FLAG_NO_BUFFERING` + streaming SHA-256, after pure fail-closed gates; `--verify <image>` re-hashes and re-parses a retained image with no card present |
| `stage1_sd_card_audit.py` | 3, 4, 5 | walks the mounted card, **hashes every file** (no size cap), compares against the manifest and against the brief's own two expected hashes, classifies the rest as device-written / filesystem-metadata / unaccounted, and writes `sd_card_audit_report.json` + `sd_card_file_inventory.csv` |
| `stage1_sd_common.py` | — | the read-only Win32 plumbing and the MBR/GPT/FAT boot-sector parsers both tools above share |
| `stage1_sd_selftest.py` | — | 33 checks, all passing (`stage1/stage1_sd_tool_selftest.json`): the gates refuse this PC's own disk for 3 independent reasons and accept a card-like disk, a card mounted over `D:` is refused, destinations outside the project / on the card / too small are refused, synthetic MBR+GPT+FAT32 images parse, and the auditor over a scratch card tree catches a corrupted model byte, a size-only mismatch, a missing slot, an unaccounted file, drift, and both brief outcomes |

Three things the auditor now measures rather than promises:

- **Root guard.** `--root D:\` is refused with both "hosts Windows or this project" and
  the recorded exclusion reasons for the disk behind it (`stage1/sd_card_audit_refused.json`).
  The earlier `task68_mount_esp.txt` / `task68_assign_drive.txt` scripts assumed the
  FAT32 volume labelled `ESP` was the card; measured, that volume is **Disk 0 Partition 1,
  `Type=System`, `IsSystem=True`, `SystemVolume=True`, 268,435,456 B** — this PC's UEFI
  System Partition. Any past statement about "SD card contents" observed through that
  mount is void, and staging to it would have written into the boot partition.
- **No-modification attestation.** `stat_snapshot()` (size + `mtime_ns` of every file) is
  taken before and after the walk; any difference is reported as
  `drift_observed_during_audit`, so `contents_unchanged_during_audit: true` is a
  measurement. Combined with opening everything `'rb'` and writing only inside the
  project, that is what the brief's "Confirmation that no card contents were modified"
  will rest on.
- **Completeness.** If the card has a partition Windows cannot mount, or unallocated
  space, the file walk can only be `PARTIAL`; the report says which partition is
  invisible and points at `stage1_sd_image.py`, which reads sectors and needs no driver.

Feasibility of item 3's first choice is settled on the PC side: `D:` has 148,949,520,384 B
free, so a complete raw image of any plausible microSD card fits easily. What it does **not**
have is privilege — `is_elevated()` is False here, and opening `\\.\PhysicalDriveN`
requires an administrator shell. So imaging is: power the board off, insert the card, then
from an **elevated** terminal run `stage1_sd_identify.py` once (to get the candidate disk
number) and `stage1_sd_image.py --disk <n>`. The file-level audit needs no elevation and
covers the brief's fallback ("complete file-level inventory and hash every file").

**Remaining Stage 1 step, and it needs you.** Two options, in order of how much they close:

1. **Physical card read (closes issue D properly).** Power down the board, take the card
   out, put it in a PC reader, then run
   `"D:/Student Projects/Plant_Disease_Identifier -loacal/venv_espdl/Scripts/python.exe"
   "model_deployment/phase7e_task68/stage1_sd_card_audit.py" --root E:`
   (or no `--root`, it auto-detects a single removable volume). This gives a hash of every
   file on the card and a pass/fail against the manifest without touching the chip.
   Prefer a write-protected adapter if you have one; the auditor does not rely on it.
2. **Passive serial observation (partial, no card removal).** Power-cycling or resetting
   the board makes the *already running* diagnostic print, within ~1 s and with no camera
   needed: SD mount status, `sdmmc_card_print_info` (card name/CSD capacity),
   `model: /sdcard/plant_ai/model/E01_pre_fix.espdl (1787920 B)`, `model SHA-256: … ->
   MATCH/MISMATCH`, and the parity tensor hash. This is read-only for flash, but it cannot
   say anything about the production model (the firmware never opens it), it does not
   enumerate the card, and it **writes two diagnostic files onto the card** as a side
   effect — which contaminates the thing being audited, so it also invalidates option 1's
   attestation if done first.

I did not do option 2 unilaterally: it mutates the card and resets the running firmware,
and Stage 1's point was to avoid disturbing the working state. Option 1 is the one you
chose; it only waits on the card being in a reader.

## 7. Stage 1 status

| Item | Status |
|---|---|
| Back up current application partition | **DONE** — full 16 MB readback, plus extracted slot image and region |
| Verify backup SHA-256 | **DONE** — region, image, trailer self-verification and esptool cross-check all agree |
| Identify what the device runs | **DONE** — `espdl_diag_61`, byte-identical to the PC "task63 prefix" build |
| Prior backups assessed | **DONE** — Nov 5 genuine and worth keeping; Nov 6 "preflash" unrelated and unusable |
| Identify the card before reading it | **TOOLING DONE, MEASUREMENT PENDING** — fail-closed identification tested; the PC currently has no card attached, and the volume the old scripts called "the card" is proven to be the UEFI System Partition |
| Audit actual SD-card contents | **NOT DONE** — every-file hashing, CSV inventory, root guard and drift attestation are built and pass 33 self-test checks; waiting on the physical card read |
| Verify model/test hashes on the card | **NOT DONE** — expected values computed (13 required entries incl. both files the brief names) and tooling ready; the measurement itself is pending |
| Raw image of the card (brief item 3, preferred) | **NOT DONE** — imager ready and gated; needs an elevated shell. 148.9 GB free on `D:`, so storage is not the constraint |
| Flashing | **NOT PERFORMED** |

The production-model hash `a9e8ea14…c9840` that issue D names is confirmed on the PC but
**unconfirmed on the card**. Until that measurement exists, no claim about the card's
contents in this project should be read as verified — including any in the Task #67
report, whose blocker "hardware backup not successfully obtained" this document closes.
