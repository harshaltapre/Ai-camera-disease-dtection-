# Task 1.6 — Build Configuration and Reproducibility Audit

**Project:** ESP32-S3 N16R8 cotton-leaf inference firmware  
**Audit time:** 2026-11-08 15:28 Asia/Kolkata (09:58 UTC)  
**Repository HEAD:** `159490da8f93c4a07f8d946249bee550407fc06c` (`main`)

## Scope and Git state

I read project configuration, dependency locks, source, build metadata/artifacts, and existing logs. I did not run a build, flash command, or board communication. No secrets or contents of build `config.env` files were inspected.

Before inspection, `git status --short` was:

```text
 D firmware/esp32/espdl_test_3b/sd_staging/plant_ai/model/DO_NOT_COPY_pre_fix_E01.espdl.bak
?? reports/
?? venv_esp_ppq_requirements_backup.txt
?? venv_espdl_requirements_backup.txt
```

The requested report did not exist at that time. It has now been created at the requested path. The existing deletion and untracked status entries, HEAD, branch, and index were preserved; no Git state-changing command was used.

## Executive assessment

- The primary ESP-IDF configuration targets ESP32-S3, selects 16 MB flash, octal PSRAM at 80 MHz, and a custom partition table. Those settings align with the intended N16R8 configuration **on paper**; the physical module and wiring were not verified.
- Current configured CPU frequency is **160 MHz**, not 240 MHz. This is a configuration fact and may affect inference performance.
- The partition table is structurally consistent with 16 MB flash and provides one 4 MB factory app partition. It has no OTA app slots or flash filesystem; the model is loaded from SD.
- A previous build directory contains ELF/BIN, bootloader and partition-table binaries, metadata, and compile commands. These are historical artifacts from Nov 6, 2026. The repository HEAD commit is dated Nov 8 and the build metadata contains the IDF revision, not the repository commit. Artifact correspondence to current HEAD is **unverified**.
- The current configuration is not presently reproducible from this shell: `IDF_PATH` is unset and `idf.py` is not on PATH; the lock includes a machine-specific absolute local component path; and the working tree has pre-existing changes/untracked artifacts. No clean build was attempted.
- ESP-DL has the strongest existing build and board-integration evidence, but the production model’s known quantization/operator correctness issues remain. A future TFLM + ESP-NN experiment lacks verified current dependencies, project integration, and measured arena requirements.

## Build-system configuration

Primary project: `firmware/esp32/espdl_inference/`.

- Root `CMakeLists.txt` sets CMake minimum 3.16, includes `$ENV{IDF_PATH}/tools/cmake/project.cmake`, then declares project `espdl_inference`.
- `main/CMakeLists.txt` registers `espdl_inference_main.cpp` and requires `espressif__esp-dl`, `camera`, `storage`, and `preprocessing`.
- `main/idf_component.yml` requests IDF `>=5.3`, ESP-DL `^3.3.14`, and esp32-camera `^2.0.4`.
- `dependencies.lock` resolves IDF 5.5.6, local ESP-DL 3.3.14, `dl_fft` 0.8.0, esp32-camera 2.1.8, `esp_jpeg` 1.3.2, and `esp_new_jpeg` 1.0.2 for target `esp32s3`.
- The lock records ESP-DL source as an **absolute local path**: `D:\Student Projects\Plant_Disease_Identifier -loacal\firmware\esp32\espdl_inference\components\espressif__esp-dl`. That is not portable to another checkout path without re-resolution.
- The component CMake files register camera against esp32-camera/driver/esp_timer, storage against sdmmc/fatfs, and preprocessing against ESP-DL plus timer/hardware-support components.
- The local ESP-DL `CMakeLists.txt` specifies `-ffast-math -O3` for that component. Existing generated compile commands show `-Og` for the main application and C++ standard `gnu++2b`; camera/storage C sources use `gnu17`. The project CMake files do not explicitly pin the C/C++ language standards. `CMAKE_BUILD_TYPE` is empty in the saved CMake cache. This means the standards/flags currently come from the generated IDF build configuration/toolchain rather than an explicit project-wide standard policy.
- The saved compile commands use Espressif GCC 14.2.0 paths. `project_description.json` identifies the IDF path and IDF revision `v5.5.6`, but does not record the Git commit of this project. Linker version/output identity cannot be established from that metadata alone.

Supporting configuration:

- `espdl_test_3b/dependencies.lock` also targets ESP32-S3 and IDF 5.5.6, but resolves `dl_fft` and `esp_new_jpeg` from local managed-component paths; it is an experiment, not the primary project’s dependency set.
- `espdl_diag_61/dependencies.lock` targets ESP32-S3/IDF 5.5.6 and uses the same core managed dependencies. Its partition CSV matches the primary three-row layout.
- `camera_capture/` contains Arduino `.ino` sources but no PlatformIO project configuration was found. It is not the active ESP-IDF build definition.

## ESP32-S3 hardware and sdkconfig

Current project settings in `sdkconfig` and `sdkconfig.defaults`:

| Setting | Configured value | Evidence / qualification |
|---|---|---|
| Target | ESP32-S3 | `CONFIG_IDF_TARGET="esp32s3"`; also recorded in build metadata |
| Flash size | 16 MB | `CONFIG_ESPTOOLPY_FLASHSIZE="16MB"` |
| Flash mode/frequency | DIO / 80 MHz | sdkconfig and generated `flasher_args.json` |
| PSRAM | Enabled; octal mode; auto type; 80 MHz | `CONFIG_SPIRAM=y`, `CONFIG_SPIRAM_MODE_OCT=y`, `CONFIG_SPIRAM_SPEED=80`; boot HW/software init enabled |
| CPU frequency | 160 MHz | `CONFIG_ESP_DEFAULT_CPU_FREQ_MHZ=160` |
| Main task stack | 8,192 bytes | `CONFIG_ESP_MAIN_TASK_STACK_SIZE=8192`; inference executes in main task per source comments |
| Camera task stack | 4,096 bytes | `CONFIG_CAMERA_TASK_STACK_SIZE=4096` |
| Camera DMA buffer max | 32,768 bytes | `CONFIG_CAMERA_DMA_BUFFER_SIZE_MAX=32768` |
| PSRAM allocation policy | malloc from PSRAM; allocations ≤16,384 bytes prefer internal; 32,768-byte internal reserve | sdkconfig `SPIRAM_USE_MALLOC`, `MALLOC_ALWAYSINTERNAL`, `MALLOC_RESERVE_INTERNAL` |
| PSRAM DMA | Camera PSRAM-DMA option not enabled in saved sdkconfig | `CONFIG_CAMERA_PSRAM_DMA` is commented out |

These are **configured values**, not physical measurements. N16R8 chip marking, flash capacity, PSRAM capacity/mode, board pin wiring, and actual clock stability were not verified on hardware in this audit.

The saved sdkconfig selects debug-oriented `-Og` for the application, debug assertions, and an 8 KiB main stack. ESP-DL itself specifies `-O3 -ffast-math`. This mixed component optimization profile may be intentional, but performance results should be associated with the exact build configuration. No run-time stack high-water measurements were collected here.

## Partition and flash layout

`partitions.csv` is selected by `CONFIG_PARTITION_TABLE_CUSTOM=y`, filename `partitions.csv`, offset `0x8000`; the saved flash arguments use the same offsets. Rows are:

| Name | Type | Offset | Size | Notes |
|---|---|---:|---:|---|
| `nvs` | data/nvs | `0x9000` | `0x6000` (24 KiB) | Nonvolatile storage |
| `phy_init` | data/phy | `0xF000` | `0x1000` (4 KiB) | PHY calibration data |
| `factory` | app/factory | `0x10000` | `0x400000` (4 MiB) | Single application slot |

Offsets are aligned and the table’s occupied range is within the configured 16 MB device. The existing `build/flasher_args.json` maps bootloader to `0x0`, partition table to `0x8000`, and app to `0x10000`, with DIO/80 MHz/16 MB. It marks encryption false in the generated metadata.

There is no OTA app partition and no flash filesystem/data partition. This is consistent with the code loading the model and test images from `/sdcard`; it means OTA and internal-flash model storage are not provided by this layout. The generated app BIN is about 1.41 MB, below the 4 MiB factory partition, but this is only a size comparison of the historical artifact.

## Camera, SD and pin allocation

The active camera driver in `components/camera/camera_driver.c` configures OV3660, XCLK 20 MHz, SVGA 800×600 JPEG quality 10, one latest-frame framebuffer in PSRAM, and a 256 KiB JPEG buffer. Its camera pins are: XCLK 15; SIOD/SIOC 4/5; D0–D7 11, 9, 8, 10, 12, 18, 17, 16; VSYNC/HREF/PCLK 6/7/13; PWDN/RESET unused (`-1`).

The active storage manager uses 1-bit SDMMC on CLK 39, CMD 38, D0 40 and mounts FAT at `/sdcard`, with `format_if_mount_failed=false`. The app reads the production model from `/sdcard/plant_ai/model/cotton_disease_espdl_w8a8_optimized.espdl`. The camera and SD GPIO lists do not overlap in source configuration. This does not verify board wiring or rule out other board peripherals sharing pins.

`main/camera_test.c` is not listed in the active `main/CMakeLists.txt` source list. Its two-frame-buffer test configuration differs from the active camera driver’s one-frame-buffer configuration and should not be treated as the current app setting.

The current source includes camera capture, SD storage, and ESP-DL model loading. It is configured for all three functions, but this audit does not establish sustained simultaneous operation or physical wiring. Existing logs are historical only.

## Memory allocation and risks

- PSRAM is enabled and used for the camera frame buffer; the camera driver reserves a 256 KiB JPEG buffer. Camera component configuration permits a maximum 32 KiB DMA buffer.
- The application allocates an input staging buffer in PSRAM first and falls back to internal 8-bit-capable RAM if that fails. Model/intermediate allocation is delegated to ESP-DL.
- Configuration reserves 32 KiB internal memory and prefers internal RAM for requests up to 16 KiB. This can protect small latency-sensitive allocations, but inference/model load plus Wi-Fi/camera/SD activity can still create internal-RAM pressure.
- Historical `PHASE_7C_TASK_2_OPERATOR_COMPATIBILITY_REPORT.md` cites prior ESP-DL logs of roughly 2.17 MB PSRAM for the production model and around 35.7 KB internal RAM. These are historical measurements for a prior run, not current free-memory guarantees. A separate E07 log reports roughly 2.43 MB PSRAM. Model variants differ.
- Camera framebuffer/JPEG buffers, decoded/preprocessed image buffers, model weights, and inference tensors can coexist or overlap in lifetime. Peak usage and fragmentation under camera + SD + inference load are not established by the current static configuration. The single frame buffer reduces memory compared with the inactive camera test’s two-buffer setup.
- Main task stack is 8 KiB; camera task is 4 KiB. No static stack analysis or runtime high-water evidence was collected. The app’s debug options and task watchdog settings also affect operational behavior.

## Existing build artifacts and reproducibility

The primary `build/` directory contains `build.ninja`, `CMakeCache.txt`, `compile_commands.json`, `project_description.json`, `flasher_args.json`, map/ELF/BIN files, bootloader, and partition-table binary. Recorded artifacts include:

| Artifact | Size | Last-write time (local filesystem) |
|---|---:|---|
| `build/espdl_inference.bin` | 1,410,544 B | 2026-11-06 23:20:53 |
| `build/espdl_inference.elf` | 22,987,096 B | 2026-11-06 23:20:53 |
| `build/espdl_inference.map` | 8,327,900 B | 2026-11-06 23:20:53 |
| `build/bootloader/bootloader.bin` | 20,464 B | 2026-11-06 23:20:34 |
| `build/partition_table/partition-table.bin` | 3,072 B | 2026-11-06 23:18:17 |

Existing `task67_clean_build.log` and `task67_build_retry1.log` are dated Nov 6, 2026; other historical build/flash/serial logs exist from earlier phases. These logs and artifacts were only listed/read as evidence. No new build was run.

**Current-HEAD correspondence: UNKNOWN.** The repository HEAD commit is dated Nov 8, while the primary build outputs are dated Nov 6. `project_description.json` records IDF revision `v5.5.6`, not this repository’s commit SHA. No artifact manifest ties the ELF/BIN, sdkconfig, source tree, local ESP-DL content, and model hash together. The working tree was already dirty/untracked. Thus the artifacts establish that a prior build occurred, not a reproducible build of the current exact source state.

## Runtime-specific readiness

### Existing ESP-DL firmware

**Configured and historically built; current reproducibility not established.** The project has CMake registration, a resolved IDF lock, local ESP-DL, ESP32-S3 config, partition settings, camera/storage components, and prior ELF/BIN/logs. The present shell lacks initialized IDF environment (`IDF_PATH` unset; `idf.py` absent from PATH), and the lock’s absolute local component path is checkout-specific. Runtime model arithmetic correctness remains separate from build readiness and is an unresolved issue in Task 1.5/Task 75 evidence.

### Future TFLite Micro + ESP-NN experiment

No integration or dependency was added. A future experiment would need a pinned ESP-IDF or Arduino build path, exact TFLM and ESP-NN source revisions, component/library manifests and lock data, registered-op list matching the corrected model, explicit compiler/language settings, ESP32-S3 PSRAM-capable allocator configuration, and measured arena/internal RAM/PSRAM peak use. Existing TFLM reports record `AllocateTensors()` failure at 256 and 512 KiB; arena estimates vary and are not measurements. The current TFLite INT8 model is already reported as defective, so it cannot serve as valid runtime-readiness evidence. Camera/SD coexistence and one-image raw-logit parity would also need verification.

## Reproducibility conclusion and next investigation

A clean reproducible build is **not established**. The repository contains useful pinned IDF component resolution and previous build metadata, but the build was made before current HEAD; no project Git SHA is recorded in its metadata; the component lock has an absolute local path; the active environment is not initialized; language standards are inherited rather than explicit; and the pre-existing working tree is not clean. No build should be described as reproduced from this audit.

Recommended next investigation: after review and authorization for a build, establish an isolated, recorded ESP-IDF environment and source revision, verify/harmonize the local ESP-DL component provenance, capture a non-secret build manifest (HEAD, dirty status, sdkconfig hash, lock hash, compiler/linker versions, model hash), then perform a controlled build without flashing. Keep that separate from model correctness tests and from any TFLM/ESP-NN experiment.

## Final confirmation

No firmware build or compilation, clean/reconfigure, flash, erase, upload, or board communication occurred. No dependency, environment variable, source, sdkconfig, partition table, or other project file was intentionally changed. The only file created was this requested report. Existing Git changes were preserved; HEAD and index were unchanged.
