# Phase 7C Task 2 — TFLite Operator Compatibility Report (measured against the intended TFLM runtime)

**Scope:** audit every operator in the delivered TFLite INT8 graph, plus HardSwish/HardSigmoid specifically, against the TFLite Micro runtime this project targets on ESP32-S3.
**Date:** 2026-11-04
**Method:** flatbuffer parsed with the real schema module (`ai_edge_litert.schema_py_generated`), then cross-checked against the actual TFLM library installed on this machine — not against documentation.

---

## 1. Bottom line

1. **Operator support is not the current blocker.** Every operator in the INT8 graph has a kernel symbol present in the installed TFLM-for-ESP32-S3 library, including the four structural operators the repo's earlier compatibility matrix silently omitted (`SHAPE`, `STRIDED_SLICE`, `PACK`, `RESHAPE`).
2. **The earlier crash attribution is wrong.** `TFLM_CRASH_INVESTIGATION.md:61` and `TFLM_COMPATIBILITY_ISSUE.md:40` suspected a missing `SHAPE` kernel. `Register_SHAPE` **is** present in the precompiled library. The measured failure mode is arena exhaustion at `AllocateTensors()` (256 KB and 512 KB both fail with ~6 MB PSRAM free) — a sizing problem, not an operator-support problem.
3. **The graph is a clean full-integer graph:** `QUANTIZE = 0`, `DEQUANTIZE = 0`. No float island is smuggled into the INT8 file.
4. **HARD_SWISH is native, not emulated** — 19 occurrences, matching the 19 `HardSwish` nodes in the ONNX graph exactly. **HARD_SIGMOID does not appear at all** (0 occurrences): the 9 `HardSigmoid` nodes of the SE blocks were folded into `MUL`/`ADD` by the converter, so TFLM never needs a HardSigmoid kernel.
5. **Moot until re-conversion:** the file these operators belong to is input-insensitive (see `PHASE_7C_TASK_2_TFLITE_VALIDATION_EVIDENCE.md`), so operator compatibility of *this particular artifact* buys nothing.

---

## 2. Measured operator histograms

Parsed directly from the two delivered `.tflite` files.

**`cotton_disease_int8.tflite` — 114 operators, 11 unique**

| Operator | Count | Present in INT8 graph |
|---|---|---|
| `CONV_2D` | 43 | includes the 2 classifier `Gemm`s lowered to convolutions |
| `MUL` | 19 | 18 from the model + 1 extra (see §4) |
| `HARD_SWISH` | 19 | native |
| `DEPTHWISE_CONV_2D` | 11 | |
| `MEAN` | 10 | global average pooling |
| `ADD` | 7 | 6 from the model + 1 extra (see §4) |
| `SHAPE` / `STRIDED_SLICE` / `PACK` / `RESHAPE` | 1 each | flatten lowering |
| `SOFTMAX` | 1 | only in the INT8 graph — it emits probabilities |
| `LOGISTIC`, `HARD_SIGMOID`, `RELU6`, `QUANTIZE`, `DEQUANTIZE`, `FULLY_CONNECTED`, `TRANSPOSE`, `PAD` | **0** | absent |

**`cotton_disease.tflite` (FP32) — 113 operators, 9 unique**
`CONV_2D 41, HARD_SWISH 19, MUL 18, DEPTHWISE_CONV_2D 11, MEAN 10, ADD 6, PAD 5, FULLY_CONNECTED 2, TRANSPOSE 1` — no `SOFTMAX`, so it emits raw logits.

**Source ONNX graph (`mobilenet_v3_small.onnx`, opset 18, 122 nodes)**
`Conv 52, HardSwish 19, Relu 14, ReduceMean 10, HardSigmoid 9, Mul 9, Add 6, Gemm 2, Reshape 1`

Mapping ONNX → TFLite FP32 is exact and fully accounted for: `Conv 52 → CONV_2D 41 + DEPTHWISE_CONV_2D 11`; `HardSwish 19 → HARD_SWISH 19`; `ReduceMean 10 → MEAN 10`; `Gemm 2 → FULLY_CONNECTED 2`; `Relu 14` fused away (0 `RELU` ops); `HardSigmoid 9 + Mul 9 → MUL 18 + ADD 6`; `Reshape 1 → TRANSPOSE 1` and `PAD 5`.

---

## 3. Verification against the intended TFLM runtime

The runtime this project would actually build against is installed on this machine:

```
C:\Users\Acer\OneDrive\Pictures\Documents\Arduino\libraries\TFLiteMicro_ArduinoESP32S3-1.0.0
library.properties: version=1.0.0, author=j-siderius, architectures=esp32,
                    precompiled=full, "Uses optimised ESP-NN functions"
```

Two independent checks were made on it.

### 3.1 Kernel sources present under `src/tensorflow/lite/micro/kernels/`

`conv.cpp`, `depthwise_conv.cpp`, `hard_swish.cpp`, `add.cpp`, `mul.cpp`, `pooling.cpp` / `reduce.cpp` (MEAN), `softmax.cpp`, `shape.cpp`, `strided_slice.cpp`, `pack.cpp`, `reshape.cpp` — plus `logistic.cpp`, `fully_connected.cpp`, `quantize.cpp`, `dequantize.cpp`, `transpose.cpp`, `pad.cpp`, `activations.cpp` (Relu/Relu6), none of which this graph needs.

### 3.2 Registration symbols present in the precompiled archive

`src/esp32s3/libTFLiteMicro_ArduinoESP32S3.a` (28,671,262 bytes) searched for `Register_<OP>` symbols:

| Operator | Needed count | `Register_*` symbol hits in the `.a` | Status |
|---|---|---|---|
| `CONV_2D` | 43 | 4 | present |
| `DEPTHWISE_CONV_2D` | 11 | 4 | present |
| `HARD_SWISH` | 19 | 4 | present |
| `ADD` | 7 | 7 | present |
| `MUL` | 19 | 4 | present |
| `MEAN` | 10 | 4 | present |
| `SHAPE` | 1 | 4 | **present — corrects the earlier suspicion** |
| `STRIDED_SLICE` | 1 | 4 | present (omitted from the repo matrix) |
| `PACK` | 1 | 4 | present (omitted from the repo matrix) |
| `RESHAPE` | 1 | 4 | present (omitted from the repo matrix) |
| `SOFTMAX` | 1 | 4 | present |

### 3.3 Schema/op-code compatibility

`src/tensorflow/lite/schema/schema_generated.h:1150` declares `BuiltinOperator_HARD_SWISH = 117`, the same numeric opcode the delivered artifact uses (measured through the LiteRT schema module). The TFLM copy and the exported file agree on the op-code space for every operator in the graph.

---

## 4. What the operator census also reveals about the INT8 file

`MUL` is 19 in the INT8 graph but 18 in the FP32 graph, and `ADD` is 7 vs 6. The extra pair is the folded-in Keras preprocessing layer — `rescaling_4_1/Cast/x` (multiply by 1/127.5) and `rescaling_4_1/Cast_1/x` (add −1.0) — as the very first two operators of the INT8 graph.

That is the operator-level corroboration of the root cause in `PHASE_7C_TASK_2_TFLITE_VALIDATION_EVIDENCE.md` §5.3: the INT8 graph expects raw 0–255 pixels internally while declaring an ImageNet-normalized input range, which is why it collapses every input to a constant. The FP32 graph has no such pair, because it was exported from the torchvision checkpoint through ONNX.

---

## 5. Memory feasibility (separate, and the real TFLM blocker)

Measured on device (Arduino/TFLM path):

| Item | Value | Source |
|---|---|---|
| Free PSRAM after model + arena | 6.07 MB | `model_deployment/TFLM_COMPATIBILITY_ISSUE.md:17-25` |
| Arena 256 KB | crash at `AllocateTensors()` | `model_deployment/TFLM_CRASH_INVESTIGATION.md:42-46` |
| Arena 512 KB | crash at `AllocateTensors()` | same, :72-75 |
| Sketch flash use | 450,000 B (2 %) | `model_deployment/runtime_compatibility_report.md:197` |

PC-estimated (not measured on device — do not treat as verified):

| Estimate | Value | Source |
|---|---|---|
| Arena heuristics 0.7× model | 1.14 MB | `model_deployment/memory_estimation_report.md:71-83` |
| Arena "2× model" | 3.3 MB | `model_deployment/PHASE_7C_TFLITE_MICRO_FEASIBILITY_REPORT.md:225-239` |
| Total PSRAM need | ~3.5 MB | `memory_estimation_report.md:208` |
| Internal RAM need | 350–650 KB vs 512 KB available | `memory_estimation_report.md:235-236` |
| FP32 TFLite arena | 8.9–14.8 MB > 8 MB PSRAM ⇒ infeasible | `model_deployment/ESP32_COMPATIBILITY_ASSESSMENT.md:102-105` |

The published arena numbers contradict one another by a factor of ~3 and none has been confirmed on hardware. The one solid device fact is that 256 KB and 512 KB were both insufficient.

For comparison, the ESP-DL path is measured end-to-end on this same board: loading `E07_shift_fixed` cost 41,308 B of internal RAM and 2,431,636 B of PSRAM, and `get_memory_info()` reported fbs_model 1,946,144 / parameters 1,550,480 / others 107,064 / variables 351,232 / total 2,404,440 (`firmware/esp32/espdl_test_3b/serial_capture.log:99-108`). Production `cotton_disease_espdl_w8a8_optimized` reported 35,680 B internal / 2,167,256 B PSRAM and 293.60 ms average inference over 20 runs (`firmware/esp32/espdl_inference/capture_stdout.txt:97-133`).

---

## 6. Honest limits of this report

1. **Symbol present ≠ op registered.** TFLM links only what the application adds to its `MicroMutableOpResolver`. If the firmware omits, say, `PACK`, the interpreter fails at `CreateOpResolver`/`Invoke` even though the kernel exists in the library. Any real TFLM build must register all 11 operators above.
2. **Kernel present ≠ accelerated.** The library advertises ESP-NN use, but which of these operators reach accelerated paths was not measured and is not claimed here. `runtime_compatibility_report.md:109-123` claims "5 out of 11" are ESP-NN accelerated; that number is not verified by anything in this repository.
3. **The repo's own compatibility evidence is second-hand.** `INT8_OPERATOR_VERIFICATION.md:34-126` declares everything supported and cites only external URLs (:216-221); `model_training/scripts/test_tflm_compatibility.py:12-27` hard-codes a `TFLM_SUPPORTED_OPS` allow-list labelled "from research" (source note :68 references Qualcomm Dragonwing and Arm NN documentation, not TFLM). Neither is a measurement. `PHASE_7C_TFLITE_MICRO_FEASIBILITY_REPORT.md:145-159` hedges HardSwish as "⚠ Partial / may need fallback" while `PHASE_7C_TASK_2_TFLITE_INT8_VALIDATION_REPORT.md` called the same set "Perfect / Highly Compatible" — the two documents disagree with each other.
4. **No TFLM tree is vendored inside this repository**; the library lives outside it, so this report's §3 findings depend on that installation staying at version 1.0.0.
5. **Nothing here is a hardware-performance claim.** The operator and memory statements above are static/PC analysis plus pre-existing device logs; no TFLM inference was run in this task.

---

## 7. Recommendation

* Keep TFLM operator support on the "expected OK" list, but re-verify it with a **registered-ops smoke test** on the board after re-converting the INT8 model — symbol presence is necessary, not sufficient.
* Stop treating operator compatibility as the reason the TFLite path is stuck. The two real blockers are (a) the degenerate INT8 artifact and (b) an unmeasured arena size.
* If the TFLite path is pursued, size the arena empirically (start ≥ 2 MB, increase until `AllocateTensors()` succeeds) and record the value — the current 250 KB / 1.14 MB / 3.3 MB spread in the repo is unusable for planning.
