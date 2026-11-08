# Phase 7C Task 2 — TFLite Validation Report (measured, 207-image validation split)

**Project:** Cotton Plant Disease Identification System
**Runtime:** LiteRT (`ai_edge_litert`) 2.3.0 — the official successor runtime to TFLite; PyTorch 2.15.0+cpu; ONNX Runtime; NumPy
**Date:** 2026-11-04
**Prepared by:** model-quality owner (independent of the hardware lead; no firmware file was modified)

---

## 1. Verdict

| Question the master task asked | Answer |
|---|---|
| "TFLite INT8: PC validation accuracy still unknown" | **Now known: 12.56 % accuracy, 0.0446 macro F1** |
| Is that number a quantization-quality result? | **No.** The delivered INT8 file is input-insensitive. 12.56 % is exactly the class-0 share of the split (26/207), i.e. the model always answers "Alternaria_Leaf". |
| Is the TFLite INT8 artifact usable? | **NO-GO.** It must be re-converted from the pinned ONNX. No retraining is required or implied. |
| Are the other TFLite/ONNX conversions healthy? | **Yes.** ONNX FP32 and TFLite FP32 both reach 95.65 % with **100 % prediction agreement** with PyTorch, measured with real runtimes (previously this was only asserted by a conversion report). |

**GO/NO-GO against the stated targets (acc ≥ 0.90, macro F1 ≥ 0.88): NO-GO for TFLite INT8; the ESP-DL E01_shift_fixed candidate remains the only viable INT8 path and is still device-pending.**

---

## 2. How this was measured (so the numbers can be re-derived)

* Scripts: [`model_deployment/phase7c_task2_validate_local.py`](file:///D:/Student%20Projects/Plant_Disease_Identifier%20-loacal/model_deployment/phase7c_task2_validate_local.py) (PC) and [`model_deployment/phase7c_task2_colab_validation.py`](file:///D:/Student%20Projects/Plant_Disease_Identifier%20-loacal/model_deployment/phase7c_task2_colab_validation.py) (Colab).
* Run log: [`model_deployment/phase7c_task2_run.log`](file:///D:/Student%20Projects/Plant_Disease_Identifier%20-loacal/model_deployment/phase7c_task2_run.log)
* Machine-readable evidence: [`phase7c_task2_results/phase7c_task2_validation_report.json`](file:///D:/Student%20Projects/Plant_Disease_Identifier%20-loacal/model_deployment/phase7c_task2_results/phase7c_task2_validation_report.json) and [`phase7c_task2_per_image_results.csv`](file:///D:/Student%20Projects/Plant_Disease_Identifier%20-loacal/model_deployment/phase7c_task2_results/phase7c_task2_per_image_results.csv)
* **Artifact identity pinned by SHA-256 before any inference** (a mismatch aborts the run):

| Artifact | Bytes | SHA-256 (prefix) |
|---|---|---|
| `mobilenet_v3_small_best.pt` | 18,531,011 | `af830de18e2e543e` |
| `mobilenet_v3_small.onnx` | 6,095,206 | `418a30abb08d4d0b` |
| `cotton_disease.tflite` (FP32) | 6,195,700 | `00845dacee817a0a` |
| `cotton_disease_int8.tflite` (INT8) | 1,713,248 | `abc0fd795b0d7e16` |
| `class_mapping.json` | 136 | `28170e52c82a767b` |
| `split_manifest.csv` | 60,014 | `4e75758991776258` |

* **Class ordering** comes from `class_mapping.json` cross-checked against the `label` column of `split_manifest.csv` for all 207 rows; the run aborts on any disagreement. Alphabetical folder order was never used. Order: `0 Alternaria_Leaf, 1 Bacterial_Blight, 2 Fusarium_Wilt, 3 Healthy_Leaf, 4 Verticillium_Wilt`.
* **Held-out test split: never loaded.** The Colab bundle physically contains only `datasets/processed/val/`, so test data cannot leak even by accident.
* **The INT8 feeding convention was probed, not assumed** (see §5). The probe is class-stratified (3 images per class) — the manifest is sorted by class, so a plain `samples[:N]` slice probes one class only and lets a constant-output model look like it agrees with PyTorch. That mistake was made and corrected during this task; it is why the degeneracy guard now exists.
* Preprocessing for every model: `PIL Resize((224,224), bilinear) → ToTensor → Normalize(mean=[0.485,0.456,0.406], std=[0.229,0.224,0.225])`.
* Metrics computed in NumPy (accuracy, macro P/R/F1 with zero-division → 0, 5×5 confusion with rows = true class), so they are not dependent on a sklearn version.

---

## 3. Results on the 207-image validation split

| Model | Accuracy | Macro P | Macro R | Macro F1 | Agreement vs PyTorch |
|---|---|---|---|---|---|
| PyTorch FP32 | 0.9565 | 0.9543 | 0.9535 | 0.9536 | — |
| ONNX FP32 | 0.9565 | 0.9543 | 0.9535 | 0.9536 | 1.0000 |
| TFLite FP32 | 0.9565 | 0.9543 | 0.9535 | 0.9536 | 1.0000 |
| **TFLite INT8** | **0.1256** | 0.0251 | 0.2000 | 0.0446 | 0.1304 |

The checkpoint's own recorded `val_acc` is 95.652173913 (epoch 23) and `load_state_dict(..., strict=True)` succeeded, so the reproduced 95.65 % is the same model, not a look-alike.

### Per-class (PyTorch → TFLite INT8)

| Class | Support | PyTorch P / R / F1 | INT8 P / R / F1 |
|---|---|---|---|
| Alternaria_Leaf | 26 | 0.926 / 0.962 / 0.943 | 0.126 / 1.000 / 0.223 |
| Bacterial_Blight | 33 | 0.968 / 0.909 / 0.937 | 0.000 / 0.000 / 0.000 |
| Fusarium_Wilt | 51 | 0.980 / 0.961 / 0.970 | 0.000 / 0.000 / 0.000 |
| Healthy_Leaf | 50 | 1.000 / 1.000 / 1.000 | 0.000 / 0.000 / 0.000 |
| Verticillium_Wilt | 47 | 0.898 / 0.936 / 0.917 | 0.000 / 0.000 / 0.000 |

INT8 confusion matrix (rows = true, columns = predicted) — every image lands in column 0:

```
[[26, 0, 0, 0, 0],
 [33, 0, 0, 0, 0],
 [51, 0, 0, 0, 0],
 [50, 0, 0, 0, 0],
 [47, 0, 0, 0, 0]]
```

### Misclassified filenames

* **PyTorch / ONNX / TFLite FP32 (identical, 9 images):** `val_00090.jpg`, `val_00266.jpg`, `val_00230.jpg`, `val_00413.jpg`, `val_00942.jpg`, `val_01028.jpg`, `val_01266.jpg`, `val_01228.jpg`, `val_01273.jpg`
* **TFLite INT8:** 181 images (all images whose true class is not Alternaria_Leaf, plus the 2 misclassified Alternaria images) — full list in the JSON under `misclassified.tflite_int8`.

---

## 4. Quantization parameters and error analysis

**INT8 input tensor:** `int8`, shape `[1, 224, 224, 3]` (NHWC), scale `0.01865844801068306`, zero point `−14`
→ representable real range **[−2.1271, 2.6308]**, i.e. the artifact declares that it expects **ImageNet-normalized** values, not raw 0–255 pixels.

**INT8 output tensor:** `int8`, shape `[1, 5]`, scale `0.00390625`, zero point `−128`
→ representable range **[0.0000, 0.9961]** and the dequantized vector sums to 0.9961 for every image — the INT8 graph emits **softmax probabilities**, whereas the FP32 graph emits **raw logits** (sums ≈ −0.85, 0.11, …). This is a second interface difference between the two files, and it is why the old Colab script's comparisons were meaningless.

**Input round-trip error** (20 class-stratified images, 3,010,560 samples; quantize → dequantize against the pre-quantization float):

| mean abs | p95 abs | max abs | theoretical half-step |
|---|---|---|---|
| 0.004648 | 0.008878 | 0.009326 | 0.009329 |

So the int8 *input encoding* itself is behaving exactly as its scale predicts (max error ≈ half a step). The input encoding is not the problem.

**Output errors, computed like-for-like** (comparing softmax probabilities against raw logits would report the domain mismatch as if it were quantization error — an earlier draft of this report did exactly that and has been corrected):

| Comparison | Domain | MAE | p95 | max |
|---|---|---|---|---|
| PyTorch vs TFLite FP32 | logits | 7.70e−06 | 2.29e−05 | 8.20e−05 |
| PyTorch vs TFLite FP32 | probabilities | 6.01e−08 | 1.48e−07 | 3.54e−06 |
| PyTorch vs TFLite INT8 | probabilities | 0.3124 | 0.8008 | 0.8008 |
| TFLite FP32 vs TFLite INT8 | probabilities | 0.3124 | 0.8008 | 0.8008 |

No logit-domain comparison is defined for the INT8 file because it never emits logits.

**Interpretation:** the FP32 ONNX→TFLite conversion is numerically lossless (1e−05 range). The INT8 error of 0.31 probabilities is not quantization noise — it is the distance between a uniform 0.2 distribution and a real prediction.

---

## 5. Why the INT8 artifact fails (three independent lines of evidence)

### 5.1 Behaviour: the file ignores its input

* Across the **full 207-image** run the INT8 model produced **1 distinct output vector**: raw `(-77, -77, -77, -77, -77)`, which dequantizes to `(0.1992, …)` ≈ 1/5 — a uniform distribution.
* Both feeding conventions were tried on a class-stratified probe (15 images, 3 per class):

| Feeding convention | argmax agreement vs PyTorch | mean max-abs probability diff |
|---|---|---|
| normalized float → int8 (matches declared scale) | 0.200 | 0.7932 |
| raw 0–255 pixels cast to int8 (the old script's assumption) | 0.200 | 0.7932 |

  Neither wins, and they produce byte-identical outputs — further proof of input independence.

### 5.2 Provenance: the two TFLite files come from different source models

| File | Tensor naming inside the flatbuffer | Input tensor name | Output tensor name |
|---|---|---|---|
| `cotton_disease.tflite` (FP32) | `torchvision.models.mobilenetv3.MobileNetV3/…InvertedResidual_11/…SqueezeExcitation_2/…` | `serving_default_args_0` | `serving_default_output_0_output` |
| `cotton_disease_int8.tflite` | `MobileNetV3Small_1/expanded_conv_10_squeeze_excite_conv_1_2/…` | `serving_default_keras_tensor_728:0` | `StatefulPartitionedCall_1:0` |

The FP32 file is the exported torchvision checkpoint (consistent with our ONNX). The INT8 file carries **Keras-style `MobileNetV3Small_1` names** — a different graph built through a TensorFlow/Keras path. **The delivered INT8 file is not a quantization of the checkpoint that produced the other three artifacts**, which is the single most important finding of this task.

### 5.3 Internal preprocessing contradicts the declared input range

The INT8 graph's first two operators re-implement a Keras `Rescaling` layer:

| Op | Tensor | int8 raw | scale | zero point | real value |
|---|---|---|---|---|---|
| 0 `MUL` | `rescaling_4_1/Cast/x` | 127 | 3.075740460189991e−05 | −128 | `+0.0078431` = 1/127.5 |
| 1 `ADD` | `rescaling_4_1/Cast_1/x` | −128 | 0.003921568859368563 | 127 | `−1.0` |

So the graph computes `x/127.5 − 1` — the preprocessing of a model that expects **raw 0–255 pixels**. But the graph input tensor's declared quantization range is **[−2.1271, 2.6308]** (ImageNet-normalized). Feeding any legal input therefore produces:

```
worst case:  -2.1271 / 127.5 - 1 = -1.0167
best case:    2.6308 / 127.5 - 1 = -0.9794
```

— a 0.037 spread, i.e. **every input image becomes an essentially constant tensor**, which is exactly why the logits never change. Conversely, raw 0–255 values cannot be represented in the declared range, so **the file cannot be fed correctly at all as delivered**: internal preprocessing and declared input quantization disagree.

### 5.4 A separate quantization defect is also visible in the weights

INT8 flatbuffer tensor audit (byte-level, from the schema; the FP32 file has **0** all-zero tensors):

* 51 all-zero tensors, 248,056 zero bytes total; 21 of them ≥ 500 bytes.
* **5 of the 10 Squeeze-Excitation expand convolutions are entirely zero** — `expanded_conv_4 / _5 / _8 / _9 / _10_squeeze_excite_conv_1_2/convolution` — each with a per-tensor scale of **0.3058–0.3562**, while sibling SE convolutions in the same file use **0.0031–0.0116**:

| SE expand conv | int8 nonzero / total | scale |
|---|---|---|
| `expanded_conv` (first) | 128 / 128 | 0.0031–0.0039 |
| `expanded_conv_3` | 2236 / 2304 (97 %) | 0.0116 |
| `expanded_conv_6` | 1014 / 3840 (26 %) | 0.2922 |
| `expanded_conv_7` | 106 / 5760 (1.8 %) | 0.3554 |
| `expanded_conv_4 / _5 / _8 / _9 / _10` | **0 / 15360, 0 / 15360, 0 / 20736, 0 / 82944, 0 / 82944** | 0.3061, 0.3058, 0.3558, 0.3562, 0.3562 |

A ~100× spread of quantization step across identical block roles, ending in whole weight tensors rounding to zero, is a calibration/statistics defect, not a property of INT8. **This defect is independent of §5.3 and would still degrade the model even after the input problem is fixed.**

### 5.5 The checked-in conversion script did not produce this file

`model_training/scripts/colab_convert_int8_tflite.py` requests `converter.inference_input_type = tf.uint8` with denormalized 0–255 representative data. The delivered artifact declares **int8** with a **normalized** range. The artifact therefore came from a different conversion path than the one recorded in the repository — which explains §5.3 and means the repo currently has no reproducible recipe for this file.

---

## 6. This is not an INT8-quantization failure

The same checkpoint quantized through the ESP-DL/ESP-PPQ path retains most of its accuracy on PC:

* E07_shift_fixed (per-channel int8): 94.69 % — `model_deployment/phase7b_task3b/full_verification.json`
* E01_shift_fixed (per-tensor int8): 88.89 % — `model_deployment/phase7b_task3b/E01_shift_fixed/fix_report.json`

So INT8 itself is viable for this model; the TFLite INT8 **file** is defective.

---

## 7. Claims corrected by this measurement

| Prior claim (document) | Measured now |
|---|---|
| "TFLite INT8: Reported 'Perfect / Highly Compatible' (no accuracy data available)" — `PHASE_7C_TASK_2_TFLITE_INT8_VALIDATION_REPORT.md:18` | 12.56 % accuracy; input-insensitive artifact |
| "The TFLite model expects raw pixels, not normalized inputs" — same document | Its declared input range is ImageNet-normalized `[−2.127, 2.631]`, while its own first operators assume raw pixels — internally contradictory; neither feeding works |
| TFLite FP32 "100 % agreement" known only from a conversion report | Reproduced with a real TFLite runtime: 100.00 % agreement, 207/207 images |
| Operator compatibility asserted from documentation | Replaced by a real flatbuffer histogram — see `PHASE_7C_TASK_2_OPERATOR_COMPATIBILITY_REPORT.md` |
| `phase7c_task2_tflite_validation_colab_script.py` results | That script could never have produced valid numbers (uint8 feeding vs int8 artifact; `tf.lite.FlatBufferModel` / `tf.lite.SchemaBuiltinCode` do not exist; `get_tensor(...)[0][0]` collapses the 5-vector to a scalar). Left untouched for history; superseded by `phase7c_task2_colab_validation.py` |

---

## 8. Scope limits — what these numbers do **not** show

1. **These are PC numbers.** LiteRT on a desktop CPU is not ESP32-S3 execution. No hardware performance claim is made anywhere in this report.
2. **The E01_shift_fixed device parity run has still not happened.** Its smoke boot aborted with `Model file not found: /sdcard/plant_ai/model/E01_shift_fixed.espdl`, after which the board stopped answering serial and esptool. Separately, an **E07** device run did complete and is analysed in `PHASE_7C_PC_DEVICE_PARITY_ANALYSIS.md` §4: input identity and repeatability verified, but output is `[127,127,127,127,127]` because ESP-DL 3.3.14 has no per-channel s8 conv kernel for any of the model's 54 layers — that run does not evaluate the network and is not a parity pass.
3. **No field/performance claim** for real cotton leaves; this is the curated validation split.
4. **The held-out test split was not used** for anything — not calibration, not feeding-convention selection, not tuning.
5. **No production artifact was modified**: E07 and E01 files, the production `.espdl`, and all firmware sources are untouched.
6. **Dataset-integrity caveat (found during this phase, reported in full in `PHASE_7C_DATASET_INTEGRITY_FINDINGS.md`):** the 207-row validation split contains only 203 byte-distinct images (one pair carries *contradictory* labels: `val_00090` Alternaria_Leaf ≡ `val_00297` Verticillium_Wilt), and 3 validation images also occur in the training split. Re-scoring this report's results on a deduplicated, leak-free 200-image basis changes every metric by ≤0.44 pp and changes no conclusion — including the 12.56 % INT8 verdict (0.1256 → 0.1300). No image or manifest row was deleted.

---

## 9. Recommended next actions (for approval — none executed)

1. **Quarantine, do not ship** `cotton_disease_deployment_int8/cotton_disease_int8.tflite` (`abc0fd79…`). Its successor must be written to a **new** directory so the current file is preserved.
2. **Re-convert TFLite INT8 from the pinned ONNX** (`418a30ab…`), full-integer int8, with representative data = ImageNet-normalized **validation** images only, `inference_input_type=int8`; then re-run this same validator and require ≥ 200 distinct output vectors and ≥ 0.5 feeding-convention agreement **before** trusting any accuracy number.
3. **Decide the runtime** for TFLite before more conversion work: the ESP32-S3 TFLM path has its own measured blocker (arena `AllocateTensors()` crash at 256 KB and 512 KB with ~6 MB PSRAM free) — see the operator report §5.
4. **Hardware lead:** E01_shift_fixed device parity remains the outstanding item; the PC reference vectors are already frozen in `model_deployment/phase7b_task3b/parity_e01/parity_pc_reference.json`.
5. Continue to hold the 207-image test split untouched until a single candidate is frozen.
