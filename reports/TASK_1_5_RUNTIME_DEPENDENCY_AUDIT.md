# Task 1.5 — Runtime and Dependency Audit

**Project:** Cotton Leaf Disease Identification System — ESP32-S3 N16R8  
**Audit time:** 2026-11-08 15:17 Asia/Kolkata (09:47 UTC)  
**Repository HEAD:** `159490da8f93c4a07f8d946249bee550407fc06c` (`main`)

## Scope and method

This was a read-only inspection of version/configuration files, dependency lockfiles, installed tool locations, source trees, and existing reports/logs. I did not invoke build, upload, flash, erase, package installation, or project scripts that generate artifacts. A few version queries were blocked by unavailable or inaccessible launchers; those are marked unknown rather than repaired.

## Git state

Before inspection, `git status --short` showed:

```text
 D firmware/esp32/espdl_test_3b/sd_staging/plant_ai/model/DO_NOT_COPY_pre_fix_E01.espdl.bak
?? reports/
?? venv_esp_ppq_requirements_backup.txt
?? venv_espdl_requirements_backup.txt
```

HEAD was `159490da8f93c4a07f8d946249bee550407fc06c` on `main`. The requested report did not exist at the start; it is now created at `reports/TASK_1_5_RUNTIME_DEPENDENCY_AUDIT.md`. The existing status entries were preserved. No index, branch, or commit operation was run.

## Executive findings

- **ESP-IDF:** Installed at `D:\Espressif\frameworks\esp-idf-v5.5.6`; source declares version 5.5.6. The active `espdl_inference` dependency lock resolves IDF 5.5.6, satisfying its ESP-DL component’s IDF `>=5.3` requirement. The shell has no `IDF_PATH`, and `idf.py` is not on PATH. The IDF Python 3.11.2 environment and compiler toolchains are present.
- **ESP-DL:** Active project uses its local component at `firmware/esp32/espdl_inference/components/espressif__esp-dl`, version 3.3.14, upstream commit recorded as `5acd1c9992af4afb0fa80c221a676982b11381b8`. The application constructs `dl::Model` from the SD-card path for the production `.espdl` model. It has the strongest *integration evidence* of the three runtime options, including prior device logs; this does not make the current production model numerically trustworthy. Existing Task 75 evidence identifies unresolved S3 arithmetic/SE degeneracy and saturation.
- **TFLite Micro:** No TFLM source tree or component was found in the active ESP-IDF project. Historical Arduino/TFLM reports identify `TFLiteMicro_ArduinoESP32S3 v1.0.0` and report interpreter allocation crashes with 256 KB and 512 KB arenas. The currently installed library/version could not be confirmed because Arduino CLI configuration access was denied. The existing cotton INT8 TFLite model is reported as input-insensitive and defective; no current TFLM board parity is established.
- **ESP-NN:** No ESP-NN source/component or integration was found in the active project tree. Historical documentation describes ESP-NN optimization, but the installed library and version, current Arduino integration, and actual accelerated kernel selection are **unknown**.
- **Arduino:** Arduino CLI binary exists, but `arduino-cli version` could not read `C:\Users\Acer\AppData\Local\Arduino15\arduino-cli.yaml`. PlatformIO launchers exist, but `pio --version` fails because its configured Microsoft Store Python executable is inaccessible. Arduino-ESP32 core, Arduino IDE, and framework versions are therefore **unknown**. Repository `.ino` files establish source presence, not a currently working Arduino toolchain.
- **Python:** IDF’s Python environment works for a version query and reports 3.11.2. Project `venv_espdl` and `venv_esp_ppq` are not usable through their configured interpreters. The first points to a missing Python 3.11 path; the second points to a WindowsApps Python path returning access denied. Package metadata on disk in `venv_espdl` lists ESP-PPQ 1.3.14, PyTorch 2.15.0, ONNX 1.19.1, ONNX Runtime 1.31.1, NumPy 2.4.6, and FlatBuffers 25.12.19; this does not prove the environment can import or run them today. No separate working model-training environment was identified.

## ESP-IDF and toolchain inventory

| Item | Finding | Evidence |
|---|---|---|
| ESP-IDF installation | 5.5.6 | `D:\Espressif\frameworks\esp-idf-v5.5.6\tools\cmake\version.cmake` |
| Project target/config | ESP32-S3; config selects 16 MB flash and octal 80 MHz PSRAM | `firmware/esp32/espdl_inference/sdkconfig`, `sdkconfig.defaults` |
| IDF dependency requirement | `idf >=5.3`; lock resolves 5.5.6 | `firmware/esp32/espdl_inference/main/idf_component.yml`, `dependencies.lock` |
| IDF Python | 3.11.2; `D:\Espressif\python_env\idf5.5_py3.11_env\Scripts\python.exe` | Version query; environment `pyvenv.cfg` |
| Xtensa compiler | `xtensa-esp32s3-elf-gcc` 14.2.0 (`esp-14.2.0_20260121`) | `D:\Espressif\tools\xtensa-esp-elf\esp-14.2.0_20260121\...` |
| RISC-V compiler | `riscv32-esp-elf-gcc` 14.2.0 (`esp-14.2.0_20260121`) | `D:\Espressif\tools\riscv32-esp-elf\esp-14.2.0_20260121\...` |
| CMake | 3.30.2 | `D:\Espressif\tools\cmake\3.30.2\bin\cmake.exe` |
| Ninja | 1.12.1 | `D:\Espressif\tools\ninja\1.12.1\ninja.exe` |
| `idf.py` | Not on current PATH; IDF tree exists | `IDF_PATH` unset; project `CMakeLists.txt` expects `$ENV{IDF_PATH}` |

**Assessment:** Installed IDF version and resolved lock version are compatible with the active project’s declared minimum. However, the current shell is not initialized for IDF and cannot invoke `idf.py` by name. This is an environment activation/tool discovery issue, not evidence that IDF itself is absent. No environment changes were made.

`firmware/esp32/espdl_inference/dependencies.lock` pins the resolution: ESP-DL 3.3.14 (local source), IDF 5.5.6, `dl_fft` 0.8.0, `esp32-camera` 2.1.8, `esp_jpeg` 1.3.2, and `esp_new_jpeg` 1.0.2. The manifest uses ranges, but the lock records exact versions and component hashes. The ESP-DL source is local, so the lock does not make it an immutable external package by itself.

## ESP-DL runtime

The active project includes the local ESP-DL component at `firmware/esp32/espdl_inference/components/espressif__esp-dl`. Its `idf_component.yml` identifies 3.3.14, upstream commit `5acd1c9992af4afb0fa80c221a676982b11381b8`, and ESP32-S3 as a supported target. Its `CMakeLists.txt` conditionally adds ESP32-S3 Xtensa/TIE728 sources. Operator and kernel selection is described in that source tree’s `spec/ops.yml`, `spec/kernels.yml`, and `spec/select/` files; support depends on the operator, quantization mode, and target kernel rather than just model format.

`firmware/esp32/espdl_inference/main/espdl_inference_main.cpp` opens `/sdcard/plant_ai/model/cotton_disease_espdl_w8a8_optimized.espdl` and creates `dl::Model(..., fbs::MODEL_LOCATION_IN_SDCARD)`. The project therefore connects the production W8A8 model to ESP-DL and SD-card loading. Existing logs record model execution and memory use, but Task 75’s later compatibility analysis flags unsupported negative MAC shifts, degenerate squeeze-excitation outputs, and saturated output values for the production model. Successful construction/loading is not proof of correct classification.

The active component folder also contains a patch file, and a separate `espdl_test_3b` experiment documents a patched ESP-DL copy. Do not assume the patch is active in `espdl_inference` just because a patch file exists. Exact source-to-built-binary identity and present board behavior were not verified in this audit.

## TFLite Micro and ESP-NN

The active project has no vendored TFLM component/source. The source file `firmware/esp32/espdl_inference/components/espressif__esp-dl` is ESP-DL, not TFLM. Repository reports historically name an Arduino library `TFLiteMicro_ArduinoESP32S3 v1.0.0`; that is a report claim and does not establish that the same library is presently installed or selected by a project configuration.

`model_deployment/TFLM_COMPATIBILITY_ISSUE.md` records repeated crashes during `AllocateTensors()`. `model_deployment/PHASE_7C_TASK_2_OPERATOR_COMPATIBILITY_REPORT.md` says 256 KB and 512 KB arena attempts failed and notes conflicting estimates from about 1.14 MB to 3.3 MB, with no measured successful arena size. `model_deployment/PHASE_7C_TFLITE_MICRO_FEASIBILITY_REPORT.md` and `PHASE_7C_TASK_2_TFLITE_VALIDATION_EVIDENCE.md` document the defective INT8 model behavior. Operator symbol presence or a generic test model does not prove this cotton model can run.

The operator report itself cautions that an application must register each needed operator and that a linked symbol is not proof of ESP-NN acceleration. Its reported five-of-eleven acceleration claim is not verified by repository measurements. I found no current ESP-NN source/component or TFLM integration in the active ESP-IDF project. Arduino library locations and CLI configuration were inaccessible, so ESP-NN/TFLM availability in a user-level Arduino installation remains unknown.

## Arduino and PlatformIO

Arduino-style source exists under `firmware/esp32/camera_capture/` and `firmware/esp32/test_inference/`. No `platformio.ini` was found in the firmware tree. No in-project TFLM vendor tree was found. The Arduino CLI executable and PlatformIO launchers are present, but version queries failed for the access/interpreter reasons above. Thus the installed Arduino-ESP32 core version, IDE version, Arduino camera library version, SD implementation, and actual Arduino inference dependencies are **unknown**.

The active ESP-IDF application is separate: it resolves Espressif’s `esp32-camera` component 2.1.8 and JPEG components through the IDF lock. This is not evidence for the Arduino camera or SD library versions. A historical flash audit mentions an Arduino-ESP32 image reporting core 3.3.7, but that audit explicitly says the image may come from a different board or be mislabeled; it is not a reliable installed-core version for this project.

## Python environments and dependency pinning

| Environment | Status and on-disk evidence |
|---|---|
| `D:\Espressif\python_env\idf5.5_py3.11_env` | Interpreter version query succeeds: Python 3.11.2. This is the ESP-IDF tool environment, not a verified project ML environment. |
| `venv_espdl` | `pyvenv.cfg` targets missing `C:\Users\Acer\AppData\Local\Programs\Python\Python311\python.exe`; its `python.exe --version` reports “No Python”. Package metadata exists: ESP-PPQ 1.3.14, Torch 2.15.0, torchvision 0.29.2, ONNX 1.19.1, ONNX Runtime 1.31.1, NumPy 2.4.6, FlatBuffers 25.12.19, plus ONNX tooling. |
| `venv_esp_ppq` | `pyvenv.cfg` targets Microsoft Store Python 3.13.14 under WindowsApps; direct version query returned access denied. No matching package metadata was found in its local `site-packages` directory. |
| Model training environment | No working dedicated training interpreter identified. `model_training/requirements.txt` uses lower bounds rather than exact pins; it is not a lockfile. |

No TensorFlow/TFLite package installation was established in the inspected project environments. The TFLite artifacts and conversion scripts exist, but they are not proof that TensorFlow is currently installed. Dependency backup files in the repository are not lockfiles and retain environment-specific references.

## Runtime comparison

| Runtime | ESP32-S3 | Model format / INT8 | Operators and memory | SD/flash and integration | Assessment |
|---|---|---|---|---|---|
| **ESP-DL** | Supported by local component metadata and target-specific source | `.espdl`; project uses W8A8 int8 model | S3 kernels are selected by ESP-DL operator/kernel specs. Production model has known arithmetic/SE/saturation issues. Prior device logs report model loading/inference and around 2.17 MB PSRAM for the production artifact; exact runtime/model correctness is unresolved. | Active ESP-IDF integration; `dl::Model` loads from SD; lockfile exists. | **Strongest current integration evidence**, but the exact production graph is not yet validated as numerically correct on-device. |
| **TFLite Micro** | Historical reports describe attempted S3 use; current installation unknown | `.tflite`; current INT8 model is defective per PC validation | No verified current TFLM component. Historical `AllocateTensors()` crashes at 256/512 KB; arena requirement unknown. | Historical Arduino integration claims only; no active ESP-IDF TFLM project or current Arduino library inventory verified. | Not established as runnable for this model. |
| **TFLite Micro + ESP-NN** | ESP-NN is intended for Espressif targets, but current local installation/integration unknown | Same TFLite model constraints as TFLM | Repository acceleration claims are not measured; operator registration and arena remain issues. | No active integration or version lock found. | Theoretical route only on current evidence; cannot claim acceleration or compatibility. |

## Unresolved issues and next investigation

1. Confirm IDF activation in a future authorized build investigation; this audit did not initialize it.
2. Verify the exact ESP-DL source revision and patch state that produced the board binary, then resolve the production model’s reported arithmetic and saturation issues before treating inference as correct.
3. Obtain an accessible, project-specific Arduino/PlatformIO environment inventory. Confirm Arduino core, TFLM library and ESP-NN versions from installed source/configuration rather than historical documents.
4. If considering TFLM, use a valid INT8 model and measure `AllocateTensors()` arena use on the target; verify required ops are registered and record raw-output parity. Existing TFLite INT8 results make the current model unsuitable for that test as-is.
5. Reconcile firmware build logs and model hashes with the exact model/component source deployed. Do not infer current compatibility from a generic model smoke test or a successful model load.

## Confirmation

No source files, dependency installations, environment variables, system configuration, or firmware were intentionally changed. No build, compile, upload, flash, or erase was run. The only file created was this requested audit report. HEAD, branch, index, and the pre-existing deletion/untracked status entries were left intact; no Git state-changing command was used.
