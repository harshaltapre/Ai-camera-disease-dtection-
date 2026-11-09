# Task 1.7 — Final Project Baseline Assessment and Technical Roadmap

**Project:** Cotton Leaf Disease Identification System — ESP32-S3 N16R8  
**Assessment date:** 2026-11-08 (Asia/Kolkata)  
**Repository HEAD observed:** `159490da8f93c4a07f8d946249bee550407fc06c` on `main`

## Executive summary

The repository contains a trained five-class MobileNetV3-Small, multiple converted/quantized model artifacts, an ESP-IDF ESP-DL inference application with camera/SD/model-loading code, and historical PC/device/build evidence. This is enough to continue with controlled experiments. It is **not enough to claim a dependable standalone disease-classification product or to flash a new production firmware safely**.

The main blockers are: (1) exact duplicate images and conflicting labels cross dataset splits; (2) 100 test-split images were used to calibrate the production ESP-DL artifact, leaving no untouched final test for that candidate; (3) current TFLite INT8 predictions collapse to class 0; (4) the ESP-DL production model has reported unsupported arithmetic/degenerate squeeze-excitation outputs and saturation; and (5) no reproducible build or verified current board state is established. Confidence/uncertainty handling, image-quality rejection, and display integration are also incomplete or unverified.

**Runtime decision remains open.** ESP-DL has the strongest existing project and board-integration evidence. A separate deployment assessment recommends an isolated TFLite Micro + ESP-NN experiment based on external references. Those positions address different evidence: ESP-DL is integrated today; TFLM+ESP-NN is a plausible experiment, not an installed or proven project runtime. Neither should replace the other until the same valid model/input is compared on PC and hardware with raw tensor evidence.

### Audit-report availability limitation

Task 1.7 asks to consolidate six audit reports. In `reports/`, separate saved reports exist for Task 1.5 and Task 1.6. No separate Task 1.1–1.4 report files were found. Task 1.3 and Task 1.4 findings were delivered in the conversation and are used here as conversation evidence; their exact final responses are not separate files. The file `reports/ESP32S3_DEPLOYMENT_ASSESSMENT_2026-11-08.md` is relevant supporting architecture/deployment evidence, but it is not labelled or presented as the missing Task 1.2 audit. The Task 1.1/1.2 audit conclusions therefore cannot be independently reconstructed as six complete saved reports from the repository. This assessment identifies that gap instead of treating other reports as substitutes.

## Overall status by area

`COMPLETE` means the stated capability is implemented and supported by adequate evidence for that scope. `PARTIALLY COMPLETE` means substantive artifacts/code exist but an acceptance gate remains. `BLOCKED` means a known issue prevents a reliable claim or the next stage. `NOT STARTED` means no implementation/evidence was identified. `UNKNOWN` means evidence is insufficient to assign a state.

| Area | Status | Evidence and limitation |
|---|---|---|
| Hardware readiness | **PARTIALLY COMPLETE** | Project configuration targets ESP32-S3, 16 MB flash, octal 8 MB PSRAM; source documents an MB0184/OV3660 pin map. Physical board identity, wiring, power behavior, and current flashed image are not verified. A historical readback identified a diagnostic image, not the current application. |
| Camera and SD storage | **PARTIALLY COMPLETE** | ESP-IDF camera/SD components, OV3660 configuration, 1-bit SDMMC, and `/sdcard` model/image paths exist. Historical capture and SD activity is documented. Current physical wiring and sustained camera+SD+inference operation are unverified. |
| Dataset quality | **BLOCKED** | Processed corpus and audit exist, but exact duplicate leakage and label conflicts are confirmed; no source-grouped split or clean final holdout is established. |
| Model training | **PARTIALLY COMPLETE** | MobileNetV3-Small checkpoint, training code/history, aggregate test report, and class mapping exist. Report settings differ from script settings; split contamination compromises final generalization claims. |
| Model conversion | **PARTIALLY COMPLETE** | ONNX and TFLite FP32/INT8 artifacts exist. FP32 conversion has historical PC parity evidence. INT8 is defective. ONNX external sidecar exists but its hash/package relationship was not verified. |
| Quantization | **BLOCKED** | TFLite INT8 is input-insensitive in validation evidence; ESP-DL has multiple experiments but production W8A8 arithmetic/saturation concerns and test calibration contamination. |
| Runtime integration | **PARTIALLY COMPLETE** | ESP-DL is included in the active ESP-IDF project and loads `.espdl` from SD. TFLM/ESP-NN is not verified as currently installed/integrated. |
| On-device inference | **PARTIALLY COMPLETE** | Historical ESP-DL execution, memory, and timing logs exist. Model-load/self-test is not classification parity; E01 device attempt failed to find the model; no reliable production raw-output parity is established. |
| Classification reliability | **BLOCKED** | Test data is not a pristine holdout, calibration used test images, and current candidate model defects remain. No unbiased final accuracy estimate exists. |
| Image-quality validation | **NOT STARTED** | No accepted blur, focus, exposure, framing, leaf-occupancy, or glare gate was identified. |
| Confidence and uncertainty handling | **NOT STARTED** | No calibrated confidence threshold, abstention/recapture policy, or risk/coverage evaluation was established. |
| Result storage | **PARTIALLY COMPLETE** | ESP-IDF source has SD image/result paths and historical result-recording work. Durable result integrity and complete offline user flow have not been validated on the physical unit. |
| Display integration | **NOT STARTED** | The supporting deployment assessment lists a TFT as planned; display model, pin map, driver, and integration in the active IDF app are not established. |
| Offline operation | **PARTIALLY COMPLETE** | Local model path, camera, and SD operations are implemented in ESP-IDF source. Correct end-to-end local classification with Wi-Fi disabled is not established. |
| Optional cloud integration | **PARTIALLY COMPLETE** | A separate FastAPI/server and optional analysis path are present in project evidence. A verified device-to-service flow is not a prerequisite for local inference and was not established here. |
| Build reproducibility | **BLOCKED** | Historical build artifacts exist, but no clean build tied to current repository HEAD is documented; the shell lacks active IDF environment, local component path is absolute, and working tree is not clean. |
| Firmware deployment readiness | **BLOCKED** | Runtime/model correctness, current board state, reproducible build, and approved recovery procedure are unresolved. No flashing should follow from this baseline alone. |
| Current physical board state | **UNKNOWN** | No live board query was performed. Historical readback is dated and refers to a diagnostic image. |

## Consolidated evidence and conflicts

### Repository and build baseline

**Verified at the audit snapshot:** HEAD is `159490da8f93c4a07f8d946249bee550407fc06c` on `main`. Git status includes a pre-existing deleted tracked artifact at `firmware/esp32/espdl_test_3b/sd_staging/plant_ai/model/DO_NOT_COPY_pre_fix_E01.espdl.bak`, untracked `reports/`, and two requirement-backup files. Preserve these; they are not cleanup authorization.

`reports/TASK_1_5_RUNTIME_DEPENDENCY_AUDIT.md` and `reports/TASK_1_6_BUILD_CONFIGURATION_REPRODUCIBILITY_AUDIT.md` are saved. ESP-IDF 5.5.6, GCC 14.2.0, CMake 3.30.2, and Ninja 1.12.1 are present on disk. The current shell has no `IDF_PATH` and no `idf.py` on PATH. The IDF lock resolves ESP-DL 3.3.14 and target ESP32-S3, but the ESP-DL lock source is an absolute machine-specific local path. Existing build files dated Nov 6 precede the Nov 8 HEAD commit; their metadata has IDF revision, not the project Git commit. A reproducible build of current HEAD is not established.

### Hardware configuration versus verified hardware

`firmware/esp32/espdl_inference/sdkconfig` selects ESP32-S3, 16 MB flash, DIO/80 MHz flash, octal PSRAM/80 MHz, and CPU 160 MHz. The intended board name in config is Keyestudio MB0184 / ESP32-S3-WROOM-1-N16R8. The partition table has NVS and PHY data plus one 4 MiB factory app partition at `0x10000`; it has no OTA app slots or flash filesystem. The model is loaded from SD. Source maps OV3660 pins and 1-bit SDMMC to GPIO 39/38/40 with mount point `/sdcard`; camera and SD pin lists do not overlap in the code.

These are **configuration facts**, not physical verification. Board revision, pin wiring, actual memory size, display wiring, power margins, SD card formatting, and current flashed binary remain unverified. The deployment assessment reports a historical flash readback of `espdl_diag_61`, not proof of current board state.

### Dataset and training evidence

`datasets/metadata/dataset_summary.json` and `split_manifest.csv` describe 1,373 images: 959 train, 207 validation, 207 test, with five classes in the required order. `model_deployment/PHASE_7C_DATASET_INTEGRITY_FINDINGS.md` reports 1,341 byte-distinct images, 32 exact-duplicate groups, 20 groups spanning splits, three conflicting-label groups, 3 train/validation overlaps, 14 validation/test overlaps, and 3 train/test overlaps. Its leak-free derived bases are 200 validation and 190 test images. Near-duplicate/source-leaf grouping is not established.

`model_deployment/phase7d_task67/phase1/calibration_manifest.json`, corroborated in Task 76 evidence, lists 100 calibration images from `datasets/processed/test` (20 per class) for the production ESP-DL candidate. This makes that test partition non-independent for this model. The evidence set does not establish a separate untouched final holdout.

Historical `model_training/outputs/TRAINING_REPORT.md` reports 95.65% best validation accuracy and 93.72% test accuracy (macro F1 0.9312). `model_training/scripts/train_mobilenet.py` differs from the report: code uses rotation 15 degrees and ReduceLROnPlateau factor 0.5, while the report says rotation 10 and factor 0.1; the report lists fixed class weights while code calculates them. `evaluate_model.py` saves an aggregate JSON and confusion-matrix image but does not persist per-image test predictions. The validation leakage recomputation uses saved per-image validation outputs; the 93.72% test result cannot be independently re-scored from a saved per-image prediction file in the reviewed evidence.

### Model/runtime results — keep scopes separate

| Candidate | Historical evidence | Interpretation / gate |
|---|---|---|
| MobileNetV3-Small FP32 (PyTorch/ONNX/TFLite) | 207-image validation: 95.65% accuracy, macro F1 0.9536; ONNX/TFLite FP32 reportedly match PyTorch top-1 on validation. | PC validation only; not device parity or clean final test. Derived leak-free validation changes little, but test set remains compromised. |
| TFLite INT8 | 207-image validation: 12.56% accuracy, macro F1 0.0446; reported constant vector/all samples class 0. | Defective as delivered; not a candidate for deployment or a meaningful TFLM readiness test. |
| Production ESP-DL W8A8 | Older report: 91.30%/0.9056 fake-quant result. Task 72 later reports 85.95%/0.8508 on 185 validation rows for its V1 setup; V2 reports 86.49%/0.8479 under a different setup. Task 75 finds negative MAC shifts, degenerate SE behavior, and saturated outputs. | These figures have different samples/procedures and are not a single trend. They are not board accuracy. Production model validity is unresolved. |
| E01 shift-fixed ESP-DL | PC validation 88.89% accuracy/0.8804 macro F1; reported PC agreement 0.9227. Device attempt reports model not found on SD. | PC fake-quant evidence only; no board inference pass. |
| E07 per-channel ESP-DL | PC validation 94.686%/0.9412. Reports say target ESP-DL S3 lacks the required per-channel s8 Conv kernel. | PC ranking does not overcome target incompatibility; not a device candidate as-is. |
| S01 W16A16 ESP-DL | Historical PC comparison reports 68.12%/0.6231. | Poor historical PC result; no deployment evidence. |
| MobileNetV2 alpha 0.35 routes | No local cotton MobileNetV2 candidate identified. External/tutorial evidence only. | A new architecture/training/conversion experiment; no claim about project accuracy or suitability. |

The metrics above distinguish validation accuracy, reported test accuracy, PC prediction agreement, model loading, runtime self-test, and board prediction agreement. They must not be combined as if they measure the same outcome. Historical estimates for TFLM arena use conflict; 256/512 KiB allocations are reported to fail, while larger figures are estimates, not measured successful allocations. FP32 arena estimates are also reported above the nominal 8 MB PSRAM budget, but are not device measurements.

### Preprocessing and parity

Training evaluation uses RGB, resize to 224×224, tensor conversion, and ImageNet normalization. ESP-DL firmware implements its own JPEG decode/RGB resize/normalization/quantization path. TFLite FP32 uses NHWC while the ONNX source path is described as NCHW; TFLite INT8 has different affine input/output parameters and a graph input-preprocessing mismatch in the validation evidence. Equal dimensions do not prove equal preprocessing. Existing Phase 6.2 evidence is a single preprocessing comparison and does not establish full model parity on the complete input path.

For reliable parity, compare the same hashed image and then separately compare: RGB tensor, resized tensor, normalized/quantized input bytes and metadata, five raw output values, dequantized logits, predicted class/confidence, and model hash. Feeding the exact same quantized tensor to both runtimes isolates inference arithmetic; independently preprocessing the same JPEG tests the complete pipeline.

### Architecture assessment and runtime decision conflict

`reports/ESP32S3_DEPLOYMENT_ASSESSMENT_2026-11-08.md` recommends a separate TFLite Micro + ESP-NN experiment, based partly on external performance/reference material. Task 1.5 concludes ESP-DL has the strongest *existing integration evidence* and finds no verified current TFLM/ESP-NN installation. These statements are not a final runtime verdict: one is an experiment recommendation, the other describes current project integration. The assessment’s external benchmark is not a measurement of this cotton model, this 160 MHz config, or camera-to-result latency.

## Model/runtime path comparison

| Path | Artifacts and evidence | Main risks | Minimum decision evidence |
|---|---|---|---|
| **A. Existing ESP-DL production W8A8** | Production `.espdl` exists at `model_deployment/espdl_w8a8_optimized_output/` and the active IDF app loads that filename from SD. Prior device logs report load/inference and memory/timing. | Task 75 arithmetic/SE/output-saturation findings; calibration used test images; PC metrics conflict by procedure; no trusted device classification parity. | Preserve/hash baseline; verify exact source/model/kernel; use independent calibration and untouched holdout; same-image PC/device raw output and full preprocessing parity; multi-image fixed evaluation. |
| **B. ESP-DL corrections/experiments** | E01/E07 shift-fixed and other quantization artifacts exist. E01 has a historical SD model-missing device failure; E07 PC result is high but per-channel S3 kernel is reported unsupported. | Experiments may use different quantization, calibration, and PC fake-quant semantics; names do not establish model equivalence. | Tie every candidate to a hash/config; select only S3-supported per-tensor candidate; verify on PC then board raw tensors, output saturation, memory, and clean data. |
| **C. TFLite Micro INT8** | Current TFLite INT8 model exists. Historical library attempts identify v1.0.0 and allocation crashes. | Model is degenerate/input-insensitive; current TFLM library installation/version unknown; arena and op registration unverified. | First create/verify a corrected INT8 graph in an isolated experiment; audit tensor contract/operators; measure arena and board parity. Existing artifact cannot satisfy the gate. |
| **D. TFLite Micro + ESP-NN** | No active local project integration. External deployment assessment cites Espressif TFLM/ESP-NN; Task 1.5 cannot confirm local installation. | No current version pin, operator-registration evidence, accelerated path measurement, or arena measurement. | Pin exact IDF/TFLM/ESP-NN versions in a separate project; build a corrected model path; verify registered operators, arena, identical inputs/raw outputs and actual-board timing. |
| **E. New architecture/conversion route** | No local MobileNetV2 cotton checkpoint found. | Requires training/conversion and fair evaluation, with dataset leakage resolved first. | Only pursue after a clean split and runtime test plan; compare against the existing MobileNetV3 checkpoint on identical data and hardware. |

No final runtime is selected. ESP-DL is the control because it is integrated; TFLM+ESP-NN is a useful isolated comparator if a corrected model and dependencies can be established. Preserve all current models, experiment folders, flash backups, and evidence.

## Critical blockers before firmware modification or flashing

1. **Data validity:** No clean group-aware split and no untouched final test; exact duplicates cross splits and conflicting labels exist.
2. **Calibration contamination:** Production ESP-DL calibration selected images from the test split.
3. **Model correctness:** Delivered TFLite INT8 is defective; production ESP-DL W8A8 has unresolved arithmetic, degenerate SE, and saturation evidence.
4. **Runtime/device parity:** No defensible complete input-to-output parity result; current board state and exact flashed image are unknown.
5. **Reproducible build/deployment:** Current shell IDF setup is inactive, lock contains an absolute local source path, build artifacts predate HEAD, and no project commit hash is bound to them.
6. **Product behavior:** No calibrated uncertainty/recapture gate, image-quality validation, confirmed display integration, or verified full offline device flow.

Before any controlled build, the future plan must identify a reviewed Git checkpoint (without discarding existing changes), hash the firmware/model/config inputs, pin/verify ESP-IDF and component sources, resolve portable paths, preserve the current firmware/model and recovery artifacts, and record expected partition/flash offsets. Before any flash, separately verify exact board identity/current state, stable power and serial connection, board-compatible image/partition, full readback or otherwise validated backup, recovery procedure, and explicit deployment authorization. This report performs none of those actions.

## Prioritized next-stage roadmap

The stages are gated and sequential: a failed acceptance criterion stops progression for that route. `Flash?` means write firmware to a device; host builds alone do not require flashing. The roadmap describes future work and authorizes none of it.

### 1. Remaining software and artifact verification

| Stage / task | Objective and dependencies | Acceptance criteria | Risks | Hardware? | Source changes? | Flash? |
|---|---|---|---|---|---|---|
| **2.0 — Close baseline evidence gaps** | Locate/restore or recreate only the missing Task 1.1/1.2 audit deliverables; reconcile Task 1.3/1.4 conversation findings into traceable evidence references. Depends on the current baseline. | Each of six audits has a traceable report or is explicitly marked unavailable; all preserved Git changes/artifacts listed and protected. | Re-auditing may uncover new conflicts; do not overwrite evidence or imply missing reports existed. | No | No firmware changes; report-only work | No |
| **2.1 — Freeze artifact and build provenance** | Record hashes for candidate models, sidecars, class map, source/config/lock, saved build products, and current Git state. Verify ONNX sidecar relationship and component provenance. | Manifest ties every candidate and build input to exact paths/hashes/versions; no unverified sidecar or source hash is silently accepted. | Current ONNX sidecar unreadable in prior audit; local ESP-DL source/patch provenance may differ from built binary. | No | No firmware changes; manifest/report only | No |
| **2.2 — Define clean evaluation dataset** | Preserve the existing corpus and prepare a versioned, group-aware split plan with duplicate review, label adjudication, separate calibration/validation/final test roles. | No known source group crosses splits; label disputes recorded; final test untouched; old metrics remain labelled historical. | Leaf/source identity may be unavailable; human label review required; never overwrite original dataset. | No | Future data-prep script or new manifest may be needed | No |

### 2. Runtime and model experiments

| Stage / task | Objective and dependencies | Acceptance criteria | Risks | Hardware? | Source changes? | Flash? |
|---|---|---|---|---|---|---|
| **3.0 — Host-side parity specification** | Define fixed input images, preprocessing contract, hashes, tensor dumps, raw-logit format, and pre-agreed tolerances. Depends on 2.1 and a clean evaluation plan. | Same input produces documented tensor metadata and comparable dequantized five-class outputs; test protocol is fixed before results. | Layout/normalization/quantization mismatch can invalidate runtime comparisons. | No | Test harness/model-conversion code may change in isolated workspace | No |
| **3.1 — Corrected candidate evaluation** | Evaluate a supported per-tensor ESP-DL candidate and a corrected TFLite INT8 candidate on the host using the same clean validation set. Preserve existing binaries. | Per-class metrics, confusion matrix, raw per-image predictions, calibration provenance, artifact hashes, and conversion settings available; no candidate selected by size alone. | Conversion tools/envs currently broken; metrics must not touch final test. | No | Conversion/evaluation scripts and new model artifacts may be created | No |

### 3. Hardware validation

| Stage / task | Objective and dependencies | Acceptance criteria | Risks | Hardware? | Source changes? | Flash? |
|---|---|---|---|---|---|---|
| **4.0 — Board identity and wiring gate** | Verify exact N16R8 board revision, camera, SD, display (if selected), power, serial interface, and current firmware readback. Depends on a reviewed deployment plan. | Board ID/config and pin map agree; current firmware/model backups and recovery procedure are verified. | Pin/wiring or flashed image may differ from historical assumptions; backup may fail. | Yes | No firmware change required | Readback only; no new firmware flash |
| **4.1 — One-image runtime parity spike** | Feed identical quantized input bytes to host and an isolated ESP-DL/TFLM test app, then separately test same-JPEG preprocessing. Depends on a valid host candidate and Stage 4.0. | Input hashes/layout/quantization recorded; five raw outputs and dequantized logits match pre-agreed tolerance and top-1; load success is not a substitute. | Device rounding/kernel differences, RAM constraints, and artifact mix-ups. | Yes | Yes, isolated test firmware | Yes, only after separate approval and recovery gate |

### 4. Firmware implementation

| Stage / task | Objective and dependencies | Acceptance criteria | Risks | Hardware? | Source changes? | Flash? |
|---|---|---|---|---|---|---|
| **5.0 — Reproducible product build** | After runtime selection, create a reviewed build configuration tied to exact HEAD/lock/model hashes; resolve IDF environment and local component path. Depends on passing host/device candidate gates. | Clean host build, recorded compiler/linker/dependency/config/model manifest, app fits partition, no unexplained warnings, binary hash archived. | Existing dirty state and local patched component; mismatch with historical artifacts. | No for compile; board needed for final confirmation | Yes | No |
| **5.1 — Integrate capture, SD, inference and result path** | Implement the selected runtime in active product firmware, preserving camera/SD behavior and local-only operation. Depends on 5.0 and parity spike. | Camera image saved; model input and output recorded; explicit errors; no network required; memory/stack measurements included. | Camera buffers, decoding, SD, model/tensor allocations compete for memory; GPIO/hardware assumptions. | Yes for end-to-end acceptance | Yes | Yes, after approval |

### 5. Device-level testing

| Stage / task | Objective and dependencies | Acceptance criteria | Risks | Hardware? | Source changes? | Flash? |
|---|---|---|---|---|---|---|
| **6.0 — Dataset sweep and stability** | Run fixed, class-balanced clean validation images and camera captures; measure accuracy, parity, memory, timing and repeated operation. Depends on 5.1. | Per-image outputs retained; per-class metrics; cold/warm p50/p95/max latency; internal RAM/PSRAM/stack peaks; no unexplained crash or corrupt SD result. | Validation may expose wrong labels/OOD cases; environmental variability. | Yes | Test instrumentation may change | Yes |
| **6.1 — Confidence and image-quality behavior** | Add calibrated thresholds, abstention/recapture, blur/exposure/framing checks after clean calibration data is available. | Calibration/coverage-risk evidence and explicit `VALID`/`UNCERTAIN`/`RECAPTURE` outcomes meet agreed requirements. | Threshold overfit; poor field-domain coverage. | Yes for camera criteria | Yes | Yes |

### 6. Final system validation

| Stage / task | Objective and dependencies | Acceptance criteria | Risks | Hardware? | Source changes? | Flash? |
|---|---|---|---|---|---|---|
| **7.0 — Display and deployment UX** | Identify exact TFT and pins; add UI only after camera/SD/inference are stable. | Legible class/confidence/uncertainty/error state; core classification remains independent of display. | SPI/pin conflicts, power and memory effects. | Yes | Yes | Yes |
| **7.1 — Independent final evaluation and release gate** | Evaluate once on untouched grouped final test; complete offline, power, recovery, privacy, and performance checks. Optional cloud is separate and opt-in. | Final per-class metrics and uncertainty policy; exact source/model/firmware hashes; recovery and deployment artifacts; no unresolved critical risks. | Test contamination, device/domain shift, model/runtime regression. | Yes | Possible | Yes only for approved release candidate |

## Immediate recommended next task

**Task 2.0: software-only baseline evidence closure and parity protocol.** First confirm the missing Task 1.1/1.2 report limitation, hash/associate the ONNX sidecar and candidate artifacts, and define the one-image tensor/output record format and tolerances. In parallel, retain the dataset audit’s clean-split requirements for the later accuracy stage. This next task needs **no hardware**, **no firmware code change**, and **no flashing**. The first task that needs hardware is board identity/readback and later one-image device parity; flashing should be separately gated and authorized.

## Outstanding questions

1. Can the missing Task 1.1 and Task 1.2 audit reports be supplied or should they be recreated as separate read-only reports?
2. What is the exact physical board revision, current firmware, camera wiring, SD wiring, and whether a TFT is installed?
3. Which ESP-DL local component source revision/patch produced each saved binary and the current flashed firmware?
4. Can the ONNX external-data sidecar be read and its dependency verified from the original export package?
5. What independent source/leaf identifiers can be recovered for group-based dataset splits, and who will adjudicate conflicting labels?
6. What are the required performance, per-class quality, false-acceptance, offline retention, display, and power targets?
7. Is the next controlled experiment intended to compare ESP-DL and TFLM+ESP-NN on MobileNetV3-Small, or first repair the model/data evidence before selecting a runtime test?

## Evidence references

Saved audits:

- `reports/TASK_1_5_RUNTIME_DEPENDENCY_AUDIT.md`
- `reports/TASK_1_6_BUILD_CONFIGURATION_REPRODUCIBILITY_AUDIT.md`
- `reports/ESP32S3_DEPLOYMENT_ASSESSMENT_2026-11-08.md` (supporting assessment, not the missing Task 1.2 audit)

Conversation findings from Task 1.3/1.4 are summarized above; separate report files were not found. Key repository evidence:

- Dataset: `datasets/metadata/dataset_summary.json`, `datasets/metadata/split_manifest.csv`, `datasets/metadata/class_mapping.json`, `model_deployment/PHASE_7C_DATASET_INTEGRITY_FINDINGS.md`, `model_deployment/phase7c_task2_results/dataset_integrity_recompute.json`.
- Training: `model_training/scripts/train_mobilenet.py`, `model_training/scripts/evaluate_model.py`, `model_training/outputs/TRAINING_REPORT.md`, `model_training/outputs/training_history.json`, `model_training/outputs/results/test_report.json`.
- Model/runtime: `model_deployment/PHASE_7C_TASK_2_TFLITE_VALIDATION_EVIDENCE.md`, `model_deployment/PHASE_7C_TASK_2_OPERATOR_COMPATIBILITY_REPORT.md`, `model_deployment/PHASE_7C_MODEL_COMPARISON_ESPDL_VS_TFLITE.md`, `model_deployment/phase7e_task72/TASK72_REPORT.md`, `model_deployment/phase7e_task75/TASK75_FINAL_REPORT.md`, `model_deployment/phase7f_task76/task76_step1_verify_original.json`.
- Hardware/build: `firmware/esp32/espdl_inference/sdkconfig`, `sdkconfig.defaults`, `partitions.csv`, `dependencies.lock`, `main/espdl_inference_main.cpp`, `components/camera/camera_driver.c`, `components/storage/storage_manager.c`, `build/project_description.json`, `build/flasher_args.json`, and saved build logs/artifacts.

## Read-only confirmation

No firmware or application source, dataset, model artifact, or Git index was modified. No dependencies were installed. No build, compile, flash, erase, upload, or hardware communication occurred. The only file created was this requested assessment and roadmap. Existing Git changes were preserved; HEAD remains `159490da8f93c4a07f8d946249bee550407fc06c`.
