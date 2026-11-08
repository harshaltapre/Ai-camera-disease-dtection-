# Task #63 Evidence Report — Original Pre-fix E01, Option A

**Date:** 2026-11-06  
**Status:** **BUILD READY — NOT FLASHED**  
**Overall hardware result:** **NOT VERIFIED**

## Scope

Test the original, bias-consistent pre-fix E01 model on the same ESP32-S3 diagnostic firmware used for Task #61, without changing either model, quantization parameters, exponents, weights, or input data. The diagnostic firmware changes are limited to selecting the original model, requiring its SHA-256, and writing separate Task #63 result files.

No Option B work, model modification, camera integration, or touchscreen integration has been performed.

## Artifact identity

| Artifact | Size | SHA-256 | Classification |
|---|---:|---|---|
| Original pre-fix E01 (`model_deployment/phase7b_task3/experiments/E01_kl_eq_tqt_100/candidate.espdl`) | 1,787,920 bytes | `67d11c623764317510b07081400027acd852d732ab13d4328790fc288af170b5` | **PASS** — identity verified offline |
| Additive SD staging copy (`sd_staging/plant_ai/model/E01_pre_fix.espdl`) | 1,787,920 bytes | `67d11c623764317510b07081400027acd852d732ab13d4328790fc288af170b5` | **PASS** — byte-identical to original |
| Unchanged staged parity input (`sd_staging/plant_ai/test/parity_input_00.bin`) | 150,528 bytes | `ed64f6c32dbea762103e36977081b96d37f272c0e5c5f3c7e50fb97baecb1d96` | **PASS** — unchanged input verified |
| Diagnostic application (`build/espdl_diag_61.bin`) | 1,226,848 bytes (`0x12b860`) | `ef3f49d571f8da3039ebccdf724b5f51bc5328e24355137d1a0cc8e7f613b160` | **PASS** — built and hashed; not flashed |
| Diagnostic ELF (`build/espdl_diag_61.elf`) | — | `64ced96ad21f5cc98056bc4b6708ab36d762daf7feb9c994c6d30a2e13882da8` | **PASS** — built and hashed; not flashed |
| Preserved Gate A app-partition backup | 4,194,304 bytes | `fabf78679b39106f2f3677c6c36808397a5c809754b319152972e3b75bd64d1b` | **PASS** — file and recorded hash reverified on 2026-11-06 |

The preserved backup is `firmware/esp32/flash_backups/20261105_gatea_app/espdl_test_3b_factory_app_0x10000_0x400000_20261105.bin`.

## Offline reference — not hardware evidence

**PASS (PC only):** The original pre-fix E01 model was executed on the unchanged staged input without modifying the model or input.

- Input exponent: `-6`
- Output exponent: `-5`
- PC raw int8 output: `[127, -5, -128, -128, 60]`
- PC dequantized output: `[3.96875, -0.15625, -4.0, -4.0, 1.875]`
- PC predicted class: `0`
- Embedded self-test input SHA-256: `0052773a020d12d71fe96768b228799850ce667130ed27478eb0529372b55928`
- Embedded self-test ground truth: `[127, -50, -128, -110, -75]`

These values are reference expectations only. They do not demonstrate ESP32-S3 behavior.

## Preparation checklist

| Check | Classification | Evidence / limitation |
|---|---|---|
| Original model identity verified | **PASS** | Offline SHA-256 verification matches the original pre-fix artifact. |
| SD staging copy is byte-identical | **PASS** | Staged copy SHA-256 exactly matches the original. |
| Quantization, exponents, weights, and input data unchanged | **PASS** | No model or input transformation was performed; artifact hashes match their recorded identities. |
| Diagnostic requires the expected model SHA-256 before inference | **PASS (static)** | Firmware contains the expected hash and abort path. Runtime enforcement remains **NOT VERIFIED** until the device runs. |
| Correct model path and separate Task #63 result paths embedded | **PASS (static)** | Binary inspection found `E01_pre_fix.espdl` and `task63_prefix_results.json`; the old fixed-model hash is absent. |
| Diagnostic build completed | **PASS** | ESP-IDF build succeeded without flashing. |
| Build identity recorded | **PASS** | Application and ELF hashes are recorded in `task63_prefix_build_sha256.txt` and were reverified. |
| Production/Gate A backup preserved | **PASS** | Backup exists and its SHA-256 matches the preserved record. |
| App-only flash procedure prepared | **PASS (preparation only)** | Script targets COM27 and writes only the application at `0x10000`; no erase-all or bootloader, partition-table, NVS, or PHY writes. |
| Task #63 flash performed | **NOT VERIFIED** | No flash command was executed. |

## Hardware evidence checklist

| Required measurement | Classification |
|---|---|
| Complete Task #63 serial log | **NOT VERIFIED — not captured** |
| Device model loading | **NOT VERIFIED — device not run** |
| On-device model SHA-256 match and pre-inference gate | **NOT VERIFIED — device not run** |
| Embedded `model->test()` self-test | **NOT VERIFIED — device not run** |
| Inference on unchanged staged input | **NOT VERIFIED — device not run** |
| Device raw output versus PC `[127, -5, -128, -128, 60]` | **NOT VERIFIED — no device output** |
| Repeated-inference determinism and input-buffer behavior | **NOT VERIFIED — device not run** |
| Inference latency | **NOT VERIFIED — not measured** |
| Memory usage | **NOT VERIFIED — not measured** |
| Pre-fix E01 versus Task #61 `E01_shift_fixed` hardware comparison | **NOT VERIFIED — pre-fix device run pending** |
| Gate A remediation decision | **NOT VERIFIED — hardware comparison incomplete** |

## FAIL classification

No Task #63 pre-flash preparation check failed. This does **not** change the earlier Task #61 Gate A failure for `E01_shift_fixed`, and it does not resolve the separate input-buffer lifetime defect. No Task #63 hardware PASS or FAIL can be assigned before the device run.

## Required next step after separate flash approval

1. Add `E01_pre_fix.espdl` to the SD card without replacing or deleting existing model/reference files.
2. Preserve the currently flashed investigation app with a fresh read-only app-partition backup if it is not already covered by a verified backup.
3. Flash only `build/espdl_diag_61.bin` at `0x10000` on COM27; do not erase all flash or write bootloader, partition table, NVS, or PHY data.
4. Capture the complete serial log from reset through all diagnostic stages.
5. Retrieve `task63_prefix_results.json` and `task63_prefix_s3_raw_output.bin`, if written.
6. Report model loading, on-device hash verification, self-test, inference outputs, latency, memory, and the Task #61 hardware A/B comparison.

**Task #63 remains stopped before flashing. Separate approval is required for the app-only flash and subsequent serial capture.**
