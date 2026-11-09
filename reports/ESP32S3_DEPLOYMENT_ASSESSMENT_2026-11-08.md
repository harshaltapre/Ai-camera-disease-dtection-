# ESP32-S3 Cotton Classifier: Technical Assessment and Roadmap

**Date:** 2026-11-08  
**Scope:** Read-only repository, artifact and historical board-evidence review; implementation planning only. No production code changed, no files deleted, and no build, test, model conversion or flash operation was run.

## Executive recommendation

The shortest reliable route is a controlled one-image inference experiment in an isolated firmware project. Keep the current MobileNetV3-Small cotton checkpoint as the first candidate to avoid blocking the hardware milestone on retraining. Test it through **Espressif TFLite Micro + ESP-NN** as the primary experimental runtime because Espressif publishes an S3 MobileNetV3-Small INT8 benchmark and maintains an ESP-IDF TFLM component. Keep ESP-DL as a fallback because the project already has ESP-DL camera/storage/preprocessing integration, but do not declare the current W8A8 artifact production-valid until its reported Task 75/76 concerns are resolved by independent parity and held-out evaluation.

This is a runtime recommendation, not a claim that the current TFLite INT8 model works: the repository’s existing INT8 TFLite result is defective and should remain rejected. Convert a fresh full-integer model only after confirming the model’s exact input contract and representative calibration images. If ESP-DL wins on parity, memory, latency and class metrics in the same controlled experiment, retain it.

**Immediate acceptance milestone:** one fixed JPEG, one model hash, and one explicitly recorded preprocessing path produce matching PC and device input tensors and matching five raw output values (within a pre-agreed integer tolerance), with the same top-1 class. Do this before camera integration, a display, cloud features, or larger image batches.

## 1. Repository and artifact state

At this review, `main` is one commit ahead of `origin/main`. HEAD is `159490da8f93c4a07f8d946249bee550407fc06c`, “Pre-cleanup checkpoint before TASK 2 execution.” It contains the prior audit/planning artifacts and the accumulated Task 67–76 work. The working tree has one tracked deletion, `firmware/esp32/espdl_test_3b/sd_staging/plant_ai/model/DO_NOT_COPY_pre_fix_E01.espdl.bak`, and two untracked requirement-backup files. No staged changes were observed. Preserve the deletion as unresolved; its filename signals a known bad artifact, but the earlier user instruction was audit first and wait before cleanup. Do not clean/reset or infer that any untracked file is disposable.

The five expected artifact hashes all matched in the reviewed snapshot:

| Artifact | Size | SHA-256 | Review |
|---|---:|---|---|
| PyTorch checkpoint | 18,531,011 B | `af830de18e2e543e296652aab8448602b4c3abdb4bac7cc8d4343e874c899a4a` | Match |
| ONNX | 6,095,206 B | `418a30abb08d4d0b6cacb133510cc63f4b5fcbf7021a02093d1e9c747d1154f5` | Match |
| TFLite FP32 | 6,195,700 B | `00845dacee817a0a98777b290172c130135beaf72fad03ba2c6659cd191c4632` | Match |
| TFLite INT8 | 1,713,248 B | `abc0fd795b0d7e16fb6765b6512b481aa6fcf43300dc69bcecf75998dce8f0ef` | Match; output defect still disqualifies it |
| ESP-DL W8A8 | 1,788,944 B | `a9e8ea141e300f4aa79cdebe36f9d275b6ba030740cb5d2790d1e24d777c9840` | Match; validity remains unresolved |

The ONNX external-data sidecar is required. PyTorch/ONNX and processed dataset artifacts include ignored or untracked files; do not remove them as cleanup without dependency/retention review. The checked-in report claims a 1,373-image processed dataset (959 train, 207 validation, 207 test), with duplicates, cross-split leakage and contradictory labels. Treat those as findings to reproduce and remediate through a preserved manifest, not grounds to delete original images.

## 2. What exists and what remains

| Area | Present evidence | Gap / implication |
|---|---|---|
| Training | MobileNetV3-Small, five classes, 224×224, ImageNet normalization, PyTorch checkpoint and reports. | Existing split integrity is questionable; the reported test score is not a clean final estimate if duplicates leak across splits. |
| Preprocessing | ESP-DL firmware decodes JPEG to RGB888, resizes to 224×224 with a Pillow-compatible separable antialiased bilinear resampler, then applies ImageNet means/stds. Training evaluation uses torchvision `Resize((224,224))`, `ToTensor`, and the same normalization. | This alignment is promising, but exact decoded RGB and quantized tensor parity must be proven with the same JPEG. Camera JPEG decoder/color behavior also needs inclusion in end-to-end checks. |
| ESP-DL firmware | IDF project, SD/model loading, camera capture, preprocessing, diagnostics, model hash logging, raw and dequantized logits, status/tie handling, and repeated image result records. | Existing W8A8 model correctness is unsettled. No calibrated confidence or image-quality rejection policy exists. Startup diagnostics are not yet a polished user flow. |
| TFLite | FP32 parity with PyTorch was previously reported; existing INT8 is rejected for defective output. | Fresh conversion and operator/tensor-arena validation are needed. FP32 parity does not validate INT8. |
| Camera capture | Separate Arduino camera/SD/upload sketch; ESP-DL IDF project also has its own camera integration. | Arduino path is server-dependent for diagnosis. Do not conflate it with standalone local classification. Validate exact MB0184 wiring and the selected firmware’s capture path. |
| Display | Planned SPI TFT; no confirmed display pin map or integrated driver in the current IDF inference project. | Identify exact panel/module, electrical interface, pins and SD/SPI bus sharing before UI implementation. Use serial output first. |
| Backend/Gemini | FastAPI upload/inference routes, local PyTorch model path and optional Gemini analysis. | This is an optional network service, not the device classifier. Keep credentials server-side and do not put API keys in firmware or URLs/logs. |

### Hardware/configuration findings

The documented target is ESP32-S3-WROOM-1-N16R8, MB0184, OV3660, 16 MB flash and 8 MB PSRAM. The IDF `espdl_inference` configuration observed uses 16 MB flash, Octal PSRAM at 80 MHz, and a **160 MHz CPU**. This differs from Espressif’s published 240 MHz model benchmark and means benchmark numbers cannot be copied directly. The camera pin map and one-bit SDMMC assignments are documented in project source; display pins remain TBD. Confirm the actual board revision and all wiring against the board schematic before changing pin assignments.

The most recent flash-readback report is dated 2026-11-06 and says the captured board image ran `espdl_diag_61`, not `espdl_inference`. This is historical evidence only, not a live device query. Establish the actual current board state by reading it again before any flash operation.

## 3. Runtime and architecture comparison

### TFLite Micro + ESP-NN

Advantages: official ESP-IDF component; ESP-NN acceleration; public ESP32-S3 MobileNetV3-Small INT8 benchmark; TFLite ecosystem and tooling. The official ESP-NN README reports 26,679 ms without ESP-NN, 729 ms with ESP-NN, and 690 ms with dual core for a 224×224×3, 1,000-class MobileNetV3-Small invoke at 240 MHz. The benchmark uses PSRAM and measures inference, not camera capture, JPEG decode, preprocessing, SD writes or the full product flow. Treat it as a feasibility reference, not a timing promise. [ESP-NN benchmark](https://github.com/espressif/esp-nn)

The official ESP-TFLite-Micro component integrates ESP-NN and supports ESP-IDF; the reviewed component registry release is 1.4.2. Pin a release/component version in the isolated experiment rather than tracking a moving branch. The official person-detection example demonstrates an ESP32-S3 camera/TFLM pattern, but its sample model and board list do not make it a drop-in OV3660 cotton project. [ESP-TFLite-Micro](https://github.com/espressif/esp-tflite-micro) · [Component 1.4.2](https://components.espressif.com/components/espressif/esp-tflite-micro/versions/1.4.2/versions?language=en)

Risks: operator coverage and arena size must be measured for the converted graph; the current defective INT8 file is not a usable candidate; color/preprocessing and quantization parameters must match the firmware. Benchmark at the board’s actual clock and report both inference-only and complete capture-to-result latency.

### ESP-DL

Advantages: already integrated with the project’s IDF camera, SD, JPEG decode, preprocessing and diagnostics; native `.espdl` path; official deployment guidance for MobileNet and S3. Espressif’s guidance notes that S3/non-P4 deployments use per-tensor quantization for supported operations due to ISA limits, and representative inputs must reflect the real input distribution. [ESP-DL MobileNetV2 deployment](https://docs.espressif.com/projects/esp-dl/en/latest/tutorials/how_to_deploy_mobilenetv2.html) · [ESP-DL getting started](https://docs.espressif.com/projects/esp-dl/en/latest/getting_started/readme.html)

Risks: local experiment reports include a prior ESP-DL per-channel kernel failure, E01 per-tensor degradation/clipping, and newer W8A8 model-validity concerns. A historical 91.30% W8A8 report and PC validation numbers do not establish parity or clean held-out accuracy. Keep ESP-DL viable, but require re-export, PC raw-output parity, device raw-output parity, and corrected split metrics before adoption.

### Model decision

Start with the existing **MobileNetV3-Small** cotton weights to isolate runtime and hardware questions. Compare it later against a MobileNetV2 α=0.35 candidate only on a leakage-controlled split and with the same input pipeline, quantization method, hardware and latency measurement. MobileNetV2 is an experiment, not a presumed better model. Tomato/apple TinyML models are reference implementations only; their weights and disease classes do not transfer to cotton.

## 4. Research/reference review

The 2025/2026 tomato IoT paper describes MobileNetV2 α=0.35 and an ESP32-S3 deployment, but its own latency claims differ between sections (sub-15 ms, 500 ms and 11 ms), and its platform descriptions vary. Its results are paper-reported and should not set this project’s acceptance target without reproducing the source and timing method. The repository linked by the paper is useful for context, not a verified complete reference firmware. [Paper](https://link.springer.com/article/10.1007/s43926-025-00257-8) · [Linked project](https://github.com/tim3in/TinyLeafNet-IoT)

A 2026 Zenodo record describes a 6-class tomato MobileNetV2/TFLite Micro model and reports 8.7 seconds per frame on original ESP32-CAM at 240 MHz. It is a useful warning that model/runtime/board/input choices dominate timing; it is not evidence about this cotton model or S3. The record’s downloadable material appears to be a paper PDF rather than a complete reproducible firmware/model package. [Zenodo record](https://zenodo.org/records/22154292)

The small community apple-leaf TFLite Micro project is useful to study a compact inference loop, but declares firmware uncompiled/untested on hardware and uses a different camera pinout. It is not a system architecture candidate. [Project](https://github.com/FURYBALA/plant-disease-detection-tinyml)

## 5. Gaps and risks to close

1. **Dataset validity:** reproduce duplicate and cross-split analysis; group identical/near-identical source images before splitting; adjudicate contradictory labels with a retained decision log. Preserve raw originals and map every processed file to provenance.
2. **Model validity:** separate training/validation/calibration/final test roles. Recompute per-class precision/recall/F1, confusion matrix and confidence calibration only after leakage is removed. Do not tune against final test repeatedly.
3. **Quantization:** regenerate a full-int8 candidate with representative cotton images, correct input/output scales and supported ops; compare quantized PC outputs with the float reference. Keep old artifacts immutable and hash every new candidate.
4. **Uncertainty:** a softmax maximum is not calibrated confidence. Calibrate a threshold on a dedicated calibration set; measure false acceptance/false rejection. Add top-two margin/entropy only as secondary signals. Mark low confidence, ties, OOD and poor image quality as `UNCERTAIN`/`RECAPTURE`, not as a disease class.
5. **Image quality:** define focus, exposure, leaf occupancy, blur, glare and framing checks. Validate with real camera captures across expected field conditions; dataset photos alone cannot establish this.
6. **Memory/performance:** measure model load peak, arena/activation peak, internal heap, PSRAM, stack high-water marks and SD/camera buffer contention. Report cold/warm capture-to-result percentiles on the actual 160 MHz configuration, then tune only with repeatable evidence.
7. **Board integration:** verify camera and SD pinout, card format/filesystem, panel controller and pins, power stability, brownout behavior, and SPI/SD bus conflicts for the exact assembled unit.
8. **Optional cloud path:** local classification must complete and be stored without Wi-Fi. If Gemini is enabled, use a backend-held secret, authenticated TLS API, rate limits and explicit separation of local result vs remote advice. The remote opinion must never silently overwrite the local classification.

## 6. Proposed local/offline and Gemini policy

1. Capture JPEG and save it to SD with timestamp/sequence ID and capture metadata.
2. Run quality gates. If unusable, save a `RECAPTURE` result with reason; do not send it to the classifier as though valid.
3. Run local model. Save model/version hash, preprocessing version, all raw output logits, top class, second class, margin, calibrated confidence and timing.
4. If calibrated confidence and margin meet thresholds, return the local class. Otherwise return `UNCERTAIN` and invite recapture or optional online assistance.
5. If the user explicitly enables online assistance, send the image and local result to a secure backend. Store Gemini output as a separate advisory record with timestamp/model/service metadata. Keep local result authoritative and show disagreement explicitly.
6. Offline or backend failure never blocks or erases local inference/results.

Threshold values must come from calibration data and risk review, not arbitrary constants.

## 7. Staged roadmap and acceptance gates

| Stage | Work | Acceptance gate |
|---|---|---|
| 0. Freeze evidence | Record current Git state, model hashes, board ID, firmware hash, IDF/component versions and current board readback. | Reproducible baseline; no cleanup/reset. |
| 1. Resolve data integrity | Reproduce duplicates/leakage, retain original data, adjudicate conflicting labels, produce grouped split manifest. | No source group crosses train/validation/test; all disputed labels documented. |
| 2. Establish model reference | Re-run reference inference with current PyTorch and FP32 TFLite on selected fixed images; document exact RGB/tensor pipeline. | Same top-1 and agreed logit tolerance across PC references. |
| 3. Build isolated TFLM experiment | Pin official ESP-TFLite-Micro release and IDF/ESP-NN dependencies in a separate experimental project; do not replace ESP-DL project. | Clean build, model loads, operators resolve, arena and heap reported. |
| 4. Convert candidate | Create fresh full-int8 TFLite using representative cotton images; retain conversion config and hashes. In parallel, repair/validate ESP-DL per-tensor candidate only if it can be compared fairly. | PC quantized parity/accuracy passes agreed tolerance and minimum per-class criteria. |
| 5. One-image device parity | Feed same JPEG or same preprocessed int8 tensor to PC and device; log tensor bytes/hash and five raw outputs. | Input tensor exact match when same tensor is fed; output exact or within pre-agreed ≤1 LSB per class; identical top-1. |
| 6. 50–100 image sweep | Use fixed, class-balanced images from held-out data, including difficult/poor images. Save per-image raw predictions and status. | No silent crashes; per-class metrics and latency/memory summaries reviewed; parity exceptions explained. |
| 7. Camera and SD | Integrate active OV3660 capture, preserve original JPEG to SD, then preprocess and classify locally. | Repeatable capture→save→result path with Wi-Fi disabled; files reopen and metadata links to result. |
| 8. Uncertainty/quality | Add calibrated thresholds and invalid/poor-image handling. | Calibration report and documented `VALID`/`UNCERTAIN`/`RECAPTURE` behavior. |
| 9. Display | First use serial UI; add TFT only after module/pins are confirmed. | Result, uncertainty, error and saved-image status legible; no inference path depends on display. |
| 10. Optional Gemini | Add a secure backend endpoint and opt-in request; preserve local result separately. | Wi-Fi-off path passes; online errors do not affect local results; credentials absent from device/logs. |
| 11. Full performance/stability | Measure cold/warm capture-to-result, inference-only, SD write, memory peaks, repeated cycles and power/brownout. | P95 ≤12 s target on actual board, with no unexplained crash/corruption in a long soak; otherwise record bottleneck and revise target. |

### One-image parity procedure (first implementation task)

- Select one fixed JPEG and record its SHA-256, dimensions, capture/source and expected label.
- Establish two test modes: (A) identical preprocessed int8 tensor loaded on PC and device to isolate runtime math; (B) same JPEG independently decoded/preprocessed on PC and device to test the whole front end.
- Record RGB888 224×224 tensor hash, quantized input tensor hash, input scale/zero point, all five raw output integers, dequantized logits, class order, model SHA-256 and timings.
- Agree tolerances before looking at results. Mode A should be exact for deterministic kernels or explain documented rounding; a practical initial limit is ≤1 output LSB and same top-1. Mode B first requires exact input tensor equality; if not exact, compare intermediate images and locate the pipeline difference before interpreting inference output.
- Repeat with one image per class after the first case passes. Then proceed to the 50–100 image sweep.

## 8. Timing and memory expectations

The official 729 ms S3 number is inference-only at 240 MHz. This project currently configures 160 MHz, uses a five-class head rather than 1,000 classes, and has additional JPEG decode, resize, normalization/quantization, SD and camera work. Frequency scaling is not perfectly linear; measure actual firmware. The historical ESP-DL report of roughly 493 ms preprocessing and 293 ms inference is informative but is not current live-board evidence and does not include an independently verified complete capture-to-result percentile. The 10–12 second goal is plausible enough to measure, not established.

At minimum measure: camera capture, JPEG save, JPEG decode, resize, normalization/quantization, model invoke, result serialization/display, peak internal heap, PSRAM use, stack high-water, model load peak and SD write time. Capture p50/p95/max over cold boot and warmed steady state, and define whether JPEG persistence is included in the official end-to-end number.

## 9. Test strategy (planned, not executed)

- **Artifact integrity:** hashes for source model, converted model, generated headers/assets and firmware image.
- **Numerical parity:** PyTorch↔FP32 TFLite; FP32↔quantized PC; quantized PC↔device raw output; preprocessing image/tensor parity.
- **Dataset:** grouped split leakage check, label review, per-class metrics, calibration curves/ECE or Brier score, confidence/abstention coverage-risk curve.
- **Hardware:** one-image, five-class smoke set, 50–100-image sweep, camera/SD repeated cycles, Wi-Fi disabled, card missing/full, corrupt JPEG, low-memory/operator-load failure, brownout/restart and long soak.
- **Security/privacy:** no secrets in firmware or serial logs; TLS and auth on remote endpoint; explicit opt-in and local-only behavior verification.
- **Performance:** staged and full path timing at actual board clock, cold/warm p50/p95/max; RAM/PSRAM/stack high-water and model-load peaks.

No tests were run in this assessment.

## 10. Go/no-go recommendation

**Go:** build a separate, pinned ESP-TFLite-Micro + ESP-NN one-image experiment around the existing MobileNetV3-Small cotton candidate; retain ESP-DL as an equal measured fallback.  
**No-go:** replacing the current inference firmware, accepting existing TFLite INT8, treating the current W8A8 accuracy report as final validation, training on the current split without fixing leakage/label conflicts, adding Gemini to the core classification path, or starting TFT integration before pin/module verification.  
**No destructive cleanup:** keep the current tracked deletion and untracked artifacts untouched pending a separate approved cleanup decision.

## Primary sources and reproducibility references

- [Espressif ESP-NN](https://github.com/espressif/esp-nn)
- [Espressif ESP-TFLite-Micro](https://github.com/espressif/esp-tflite-micro)
- [ESP-TFLite-Micro component 1.4.2](https://components.espressif.com/components/espressif/esp-tflite-micro/versions/1.4.2/versions?language=en)
- [ESP-DL MobileNetV2 deployment guide](https://docs.espressif.com/projects/esp-dl/en/latest/tutorials/how_to_deploy_mobilenetv2.html)
- [ESP-DL getting started](https://docs.espressif.com/projects/esp-dl/en/latest/getting_started/readme.html)
- [Tomato ESP32-S3 TinyML paper](https://link.springer.com/article/10.1007/s43926-025-00257-8)
- [Tomato ESP32-CAM TinyML Zenodo record](https://zenodo.org/records/22154292)
- [Community apple TinyML sample](https://github.com/FURYBALA/plant-disease-detection-tinyml)
