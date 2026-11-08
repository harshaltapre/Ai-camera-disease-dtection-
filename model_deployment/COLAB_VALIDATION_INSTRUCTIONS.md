# Google Colab TFLite INT8 Validation — Single-Zip Workflow

**Script:** `model_deployment/phase7c_task2_colab_validation.py`
**Bundle:** `model_deployment/phase7c_task2_colab_bundle.zip` (45,885,353 bytes = 43.8 MB, **214 files**)
**Built by:** `model_deployment/prepare_colab_bundle.py` → also writes `phase7c_task2_colab_bundle_manifest.json`
**Supersedes:** the old "upload six loose files + `phase7c_task2_tflite_validation_colab_script.py`" instructions. That script **could not have run**: it fed the INT8 model as uint8 raw pixels while the artifact is int8 with scale 0.018658448 / zero_point −14, and it called `tf.lite.FlatBufferModel` / `tf.lite.SchemaBuiltinCode`, which do not exist in TensorFlow 2.x.

---

## What this validation does

Loads four models — PyTorch FP32, ONNX FP32, TFLite FP32, TFLite INT8 — and evaluates all **207 validation images** with each. It computes accuracy, macro precision/recall/F1, confusion matrices and per-class metrics without scikit-learn, so the numbers are byte-comparable with the PC/LiteRT run. It also:

1. **verifies every artifact by SHA-256 before touching it** (six pinned hashes; any mismatch aborts);
2. **cross-checks the class order** against `class_mapping.json` + `split_manifest.csv` — class ordering is never inferred from alphabetical folder names;
3. **probes the INT8 input convention instead of assuming it** (class-stratified, 3 images per class, both candidate feedings), and flags an input-insensitive artifact when every input yields the same output vector;
4. **parses the TFLite flatbuffer** to census real operators (HARD_SWISH, MUL/ADD rescale, DEQUANTIZE, …);
5. measures the INT8 input round-trip error against the theoretical half-step.

The bundle contains **only** the validation split. Test images are physically absent, so accidental use is impossible.

---

## Step 1 — open Colab

[colab.research.google.com](https://colab.research.google.com/) → **New notebook**. No runtime-type change is needed (CPU is fine; GPU does not help this script).

## Step 2 — upload the bundle

1. Click the **📁 Files** icon in the left sidebar → **Upload to session storage**.
2. Upload **one file**: `model_deployment/phase7c_task2_colab_bundle.zip`.
3. Wait until the spinner finishes — 43.8 MB over the local uplink can take a couple of minutes. The file must land in `/content/` (top level), not inside a folder.

There is nothing else to upload: the four model files, `class_mapping.json`, `split_manifest.csv`, the 207 validation images, and the validation script itself are all inside the zip.

> **Do not use the old "Upload folder" path.** Uploading `datasets/processed/val/` by hand previously produced silently wrong runs (missing manifest, wrong split counts). The zip is hash-verified end to end.

## Step 3 — run it in ONE cell

Paste into a single code cell and run:

```python
!unzip -q -o phase7c_task2_colab_bundle.zip && python phase7c_task2_colab_validation.py
```

Expected runtime: **5–15 minutes** on CPU.

## Step 4 — watch for these milestones

The cell prints, in order:

```
PyTorch x.x | TensorFlow x.x | onnxruntime x.x | numpy x.x
=== STEP 1 artifact verification ===        <- six "MATCH" lines, val images resolved: 207
=== STEP 2 model load ===                   <- tensor shapes/dtypes for both TFLite models
=== STEP 3 INT8 input-convention probe ===  <- agreement rates + USING: <convention>
=== STEP 4 evaluate 207 validation images ===  <- 50/207, 100/207, 150/207, 207/207
=== STEP 5 operator audit (real flatbuffer parse) ===
=== SUMMARY ===
```

**A `FATAL:` line means stop and send the output back** — it aborts deliberately on a hash mismatch, a missing image, a manifest/class-mapping disagreement, a wrong val count, or an INT8 artifact that no feeding convention can reproduce. Do not work around it.

## Step 5 — download the results

Files icon → open `phase7c_task2_colab_out/` → download all three:

| File | Contents |
|------|----------|
| `phase7c_task2_colab_report.json` | hashes, runtime versions, all four models' metrics + confusion matrices, prediction agreement, quantization parameters and domain-separated error stats, operator histogram, misclassified **filenames**, GO/NO-GO block |
| `phase7c_task2_colab_per_image.csv` | one row per image: filename, class, true label, and the four predicted classes |
| `phase7c_task2_colab_summary.md` | the same in readable form |

Send the folder back (or place it under `model_deployment/phase7c_task2_results/colab/`) and the results get merged with the PC run.

## Step 6 — decision gate (as defined in the task)

| Metric | Target |
|--------|--------|
| TFLite INT8 accuracy | ≥ 0.90 |
| TFLite INT8 macro F1 | ≥ 0.88 |
| Distinct INT8 output vectors over 207 inputs | ≥ 200 (an artifact that repeats is broken, not "accurate") |

If the probe reports the artifact as **input-insensitive**, the accuracy number describes a broken file and the verdict is **NO-GO / re-convert** — regardless of how high the percentage looks.

---

## Troubleshooting

| Symptom | Cause / fix |
|---------|-------------|
| `FATAL: missing mobilenet_v3_small_best.pt` | the zip unpacked into a subfolder. Run `!ls` to check, and confirm you uploaded the zip itself, not a folder. |
| `FATAL: ... sha256 ... != expected ...` | the upload was truncated (common on flaky uplinks). Delete the zip from `/content/`, re-upload, re-run. |
| `FATAL: expected 207 val rows, got N` | a stale `datasets/` folder from a previous experiment is shadowing the bundle. `!rm -rf datasets` then re-run the unzip command. |
| `ImportError: cannot import name 'Interpreter' ...` | LiteRT is not present. The script falls back to `tf.lite.Interpreter` automatically; if both fail, run `!pip install ai-edge-litert` and re-run. |
| Runtime disconnects mid-run | Colab free-tier idle timeout. Re-run Step 3 — the script is stateless and re-verifies hashes from scratch. |
| `ValueError: Cannot get tensor ...` | do not patch the script. Report the exact traceback; it means the delivered artifact's interface differs from what was measured on PC. |

Memory: ~2 GB. No GPU required. Nothing in this workflow writes to the uploaded models; all output goes to `phase7c_task2_colab_out/`.

---

## Related documents

- Evidence + root cause of the current INT8 artifact → `PHASE_7C_TASK_2_TFLITE_VALIDATION_EVIDENCE.md`
- Operator audit → `PHASE_7C_TASK_2_OPERATOR_COMPATIBILITY_REPORT.md`
- ESP-DL vs TFLite comparison → `PHASE_7C_MODEL_COMPARISON_ESPDL_VS_TFLITE.md`
- PC/device parity state → `PHASE_7C_PC_DEVICE_PARITY_ANALYSIS.md`
- Dataset integrity caveat → `PHASE_7C_DATASET_INTEGRITY_FINDINGS.md`
- Superseded text (kept for traceability) → `PHASE_7C_TASK_2_TFLITE_INT8_VALIDATION_REPORT.md`
