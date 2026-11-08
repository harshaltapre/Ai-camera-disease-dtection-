# =============================================================================
# PHASE 7C TASK 2 - TFLite validation (Colab, corrected version)
# =============================================================================
# Supersedes phase7c_task2_tflite_validation_colab_script.py, which could not
# have produced valid numbers against the delivered artifacts:
#   * it fed the INT8 model as uint8 raw pixels; the artifact is int8 with
#     scale 0.018658448, zero_point -14 (i.e. ImageNet-normalized inputs)
#   * it used tf.lite.FlatBufferModel / tf.lite.SchemaBuiltinCode, which do not
#     exist in TensorFlow 2.x (the flatbuffer module is
#     tensorflow.lite.python.schema_py_generated, enum BuiltinOperator)
#   * it read the (1,5) output as [0][0], collapsing the vector to a scalar so
#     every argmax became class 0
#   * it recorded no filenames, so misclassified images could not be listed
#
# HOW TO RUN
#   1. Build the bundle locally:  python model_deployment/prepare_colab_bundle.py
#   2. Upload phase7c_task2_colab_bundle.zip to Colab
#   3. Run in ONE cell (Runtime > Change runtime type > CPU is fine, GPU not needed):
#        !unzip -q -o phase7c_task2_colab_bundle.zip && \
#        python phase7c_task2_colab_validation.py
#   4. Download phase7c_task2_colab_out/ and send it back.
#
# Only the validation split is present in the bundle, so the held-out test split
# cannot be loaded even by accident. Metrics are computed here (no sklearn) and
# are numerically identical to the PC/LiteRT run.
#
# These are PC-side numbers from a desktop TFLite runtime. They are NOT ESP32-S3
# hardware results.
# =============================================================================

import csv
import hashlib
import importlib
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
import torchvision.models as models
import torchvision.transforms as transforms
from PIL import Image
import onnxruntime as ort

try:                      # preferred: LiteRT, the official TFLite successor
    from ai_edge_litert.interpreter import Interpreter as _Interpreter
    RUNTIME_NAME = "ai_edge_litert"
except ImportError:
    import tensorflow as tf
    _Interpreter = tf.lite.Interpreter
    RUNTIME_NAME = "tensorflow.lite"

ROOT = Path(".")
OUT = Path("phase7c_task2_colab_out")
NUM_CLASSES = 5
INPUT_SIZE = 224
MEAN = [0.485, 0.456, 0.406]
STD = [0.229, 0.224, 0.225]
PROBE_PER_CLASS = 3

FILES = {
    "checkpoint": "mobilenet_v3_small_best.pt",
    "onnx": "mobilenet_v3_small.onnx",
    "tflite_fp32": "cotton_disease_deployment/cotton_disease.tflite",
    "tflite_int8": "cotton_disease_deployment_int8/cotton_disease_int8.tflite",
    "class_mapping": "class_mapping.json",
    "manifest": "datasets/metadata/split_manifest.csv",
}

# Artifact identity is pinned. If any hash differs, the uploaded file is not the
# file this analysis was written about, so stop instead of reporting numbers.
EXPECTED_SHA256 = {
    "checkpoint": "af830de18e2e543e296652aab8448602b4c3abdb4bac7cc8d4343e874c899a4a",
    "onnx": "418a30abb08d4d0b6cacb133510cc63f4b5fcbf7021a02093d1e9c747d1154f5",
    "tflite_fp32": "00845dacee817a0a98777b290172c130135beaf72fad03ba2c6659cd191c4632",
    "tflite_int8": "abc0fd795b0d7e16fb6765b6512b481aafc6f43300dc69bcecf75998dce8f0ef",
    "class_mapping": "28170e52c82a767b6e81a947e187cc1144885749a5df03e474faba094b44784b",
    "manifest": "4e7575899177625829b1f41226f2b25e9519613fa8381e34f34d898a1e64812a",
}

print(f"runtime={RUNTIME_NAME} torch={torch.__version__} onnxruntime={ort.__version__} "
      f"numpy={np.__version__}")


def die(msg):
    print(f"FATAL: {msg}")
    sys.exit(1)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# ------------------------------------------------------------------ STEP 1
print("\n=== STEP 1  artifact verification ===")
hashes = {}
for key, rel in FILES.items():
    p = Path(rel)
    if not p.exists():
        die(f"missing {key} -> {rel} (was the bundle unzipped in this cell?)")
    hashes[key] = sha256(p)
    exp = EXPECTED_SHA256[key]
    if exp and hashes[key] != exp:
        die(f"{key} sha256 {hashes[key]} != pinned {exp} - wrong or corrupted artifact")
    print(f"  {key:14s} {p.stat().st_size:>10,} B  sha256={hashes[key][:16]} "
          f"{'pinned-OK' if exp else 'recorded'}")

mapping_raw = json.load(open(FILES["class_mapping"]))
mapping = {int(k): v for k, v in mapping_raw.items()}
classes = [mapping[i] for i in range(NUM_CLASSES)]

manifest_rows = list(csv.DictReader(open(FILES["manifest"])))
val_rows = [r for r in manifest_rows if r["split"] == "val"]
if len(val_rows) != 207:
    die(f"expected 207 val rows, got {len(val_rows)}")

# Class order comes from class_mapping.json cross-checked against the manifest
# label column - never from alphabetical folder names.
VAL_DIR = Path("datasets/processed/val")
for r in val_rows:
    if mapping[int(r["label"])] != r["class_name"]:
        die(f"manifest label {r['label']} != class_mapping '{r['class_name']}' "
            f"for {r['filename']}")
    if not (VAL_DIR / r["class_name"] / r["filename"]).exists():
        die(f"image missing on disk: {r['filename']}")
samples = [{"path": VAL_DIR / r["class_name"] / r["filename"], "filename": r["filename"],
            "label": int(r["label"]), "class_name": r["class_name"]} for r in val_rows]
print(f"  class order: {classes}")
print(f"  val images resolved: {len(samples)}")
print(f"  per-class counts: {dict(Counter(s['class_name'] for s in samples))}")
n_test = sum(1 for r in manifest_rows if r["split"] == "test")
print(f"  manifest test rows: {n_test} (test images are NOT in this bundle)")

# ------------------------------------------------------------------ STEP 2
print("\n=== STEP 2  model load + interface inspection ===")
ckpt = torch.load(FILES["checkpoint"], map_location="cpu", weights_only=False)
state = ckpt["model_state_dict"] if "model_state_dict" in ckpt else ckpt
state = {k.replace("module.", ""): v for k, v in state.items()}
torch_model = models.mobilenet_v3_small(weights=None, num_classes=NUM_CLASSES)
torch_model.load_state_dict(state, strict=True)
torch_model.eval()
print(f"  PyTorch strict load OK. checkpoint meta: epoch={ckpt.get('epoch')} "
      f"val_acc={ckpt.get('val_acc')}")

sess = ort.InferenceSession(FILES["onnx"], providers=["CPUExecutionProvider"])
onnx_in, onnx_out = sess.get_inputs()[0].name, sess.get_outputs()[0].name

fp32 = _Interpreter(model_path=FILES["tflite_fp32"])
fp32.allocate_tensors()
f_in, f_out = fp32.get_input_details()[0], fp32.get_output_details()[0]

int8 = _Interpreter(model_path=FILES["tflite_int8"])
int8.allocate_tensors()
i_in, i_out = int8.get_input_details()[0], int8.get_output_details()[0]
for nm, d in [("FP32", f_in), ("FP32-out", f_out), ("INT8", i_in), ("INT8-out", i_out)]:
    print(f"  {nm:9s} shape={d['shape'].tolist()} dtype={np.dtype(d['dtype']).name}")


def qparams(det):
    qp = det.get("quantization_parameters") or {}
    sc, zp = qp.get("scales"), qp.get("zero_points")
    if sc is not None and len(sc) and float(sc[0]) != 0.0:
        return float(sc[0]), int(zp[0])
    legacy = det.get("quantization")
    if isinstance(legacy, dict):
        return float(legacy["scale"]), int(legacy["zero_point"])
    return float(np.asarray(legacy[0]).ravel()[0]), int(np.asarray(legacy[1]).ravel()[0])


in_scale, in_zp = qparams(i_in)
out_scale, out_zp = qparams(i_out)


def preprocess_chw(s):
    """Resize(224, bilinear) -> ToTensor -> Normalize. Returns float32 (3,224,224)."""
    img = Image.open(s["path"]).convert("RGB")
    return transforms.Compose([transforms.Resize((INPUT_SIZE, INPUT_SIZE)),
                               transforms.ToTensor(),
                               transforms.Normalize(mean=MEAN, std=STD)])(img).numpy()


def softmax(x):
    x = np.asarray(x, np.float64)
    e = np.exp(x - x.max(axis=-1, keepdims=True))
    return e / e.sum(axis=-1, keepdims=True)


def quantize(arr_f32, scale, zp):
    """q = clip(rint(x/scale) + zp, -128, 127). arr must already be in the
    dequantized domain the tensor declares."""
    return np.clip(np.rint(np.asarray(arr_f32, np.float64) / scale) + zp,
                   -128, 127).astype(np.int8)


def denorm_pixels(hwc):
    """Normalized float -> raw 0..255 pixel bytes (the old script's assumption)."""
    d = (np.asarray(hwc, np.float64) * np.array(STD)) + np.array(MEAN)
    return np.clip(d * 255.0, 0, 255).astype(np.uint8)


# ------------------------------------------------------------------ STEP 3
# Which feeding convention reproduces PyTorch? Evidence, not assumption. The
# probe is class-stratified: the manifest is sorted by class, so a plain
# samples[:N] slice would probe a single class and let a constant-output model
# look like it agrees with PyTorch.
print("\n=== STEP 3  INT8 input-convention probe (class-stratified) ===")
print(f"  INT8 input : dtype={np.dtype(i_in['dtype']).name} shape={i_in['shape'].tolist()} "
      f"scale={in_scale:.9f} zero_point={in_zp} -> real range "
      f"[{(-128 - in_zp) * in_scale:.4f}, {(127 - in_zp) * in_scale:.4f}]")
print(f"  INT8 output: scale={out_scale:.9f} zero_point={out_zp} -> real range "
      f"[{(-128 - out_zp) * out_scale:.4f}, {(127 - out_zp) * out_scale:.4f}]")

FEEDS = {
    "normalized_float_quantized_to_int8": lambda h: quantize(h, in_scale, in_zp),
    "raw_pixel_uint8_old_script_path": lambda h: denorm_pixels(h).astype(np.int8),
}

probe_set = [s for c in range(NUM_CLASSES)
             for s in [x for x in samples if x["label"] == c][:PROBE_PER_CLASS]]
agree = {k: [] for k in FEEDS}
absdiff = {k: [] for k in FEEDS}
distinct_out = set()
for s in probe_set:
    chw = preprocess_chw(s)
    hwc = np.transpose(chw, (1, 2, 0))
    with torch.no_grad():
        ref = softmax(torch_model(torch.from_numpy(chw).unsqueeze(0)).numpy()[0])
    ref_pred = int(np.argmax(ref))
    for name, build in FEEDS.items():
        try:
            int8.set_tensor(i_in["index"],
                            build(hwc).reshape(1, INPUT_SIZE, INPUT_SIZE, 3))
            int8.invoke()
            q = int8.get_tensor(i_out["index"]).reshape(-1).astype(np.int64)
            distinct_out.add(tuple(int(x) for x in q))
            p = (q - out_zp) * out_scale
            agree[name].append(int(np.argmax(p)) == ref_pred)
            absdiff[name].append(float(np.abs(p - ref).max()))
        except Exception as e:
            agree[name].append(False)
            print(f"  {name} raised {type(e).__name__}: {e}")

rates = {k: float(np.mean(v)) if v else 0.0 for k, v in agree.items()}
print(f"  probed {len(probe_set)} images "
      f"({Counter(s['class_name'] for s in probe_set).most_common()})")
print(f"  distinct raw output vectors: {len(distinct_out)}"
      + ("   <-- INPUT-INSENSITIVE (DEGENERATE) ARTIFACT"
         if len(distinct_out) == 1 else ""))
if len(distinct_out) == 1:
    print(f"  constant raw output: {next(iter(distinct_out))}")
for k, v in rates.items():
    print(f"  {k:36s} argmax agreement={v:.3f} "
          f"mean max-abs prob diff={np.mean(absdiff[k]):.4f}")
DEGENERATE = len(distinct_out) == 1
CONVENTION = max(rates, key=rates.get)
if rates[CONVENTION] < 0.5 and not DEGENERATE:
    die("no INT8 feeding convention reproduces PyTorch - stop, do not report accuracy")
print(f"  USING: {CONVENTION}")
if DEGENERATE:
    print("  NOTE: this artifact ignores its input, so its accuracy documents a broken "
          "file, not quantization quality. Continuing to record the evidence.")

# ------------------------------------------------------------------ STEP 4
print(f"\n=== STEP 4  evaluate {len(samples)} validation images ===")
build_feed = FEEDS[CONVENTION]
labels, rows = [], []
stack = {k: [] for k in ("pt", "on", "f3", "i8")}
int8_output_vectors = set()

for idx, s in enumerate(samples):
    chw = preprocess_chw(s)
    with torch.no_grad():
        lg = torch_model(torch.from_numpy(chw).unsqueeze(0)).numpy()[0]
    on = sess.run([onnx_out], {onnx_in: chw[None].astype(np.float32)})[0][0]

    fp32.set_tensor(f_in["index"], chw[None].astype(np.float32))
    fp32.invoke()
    f3 = fp32.get_tensor(f_out["index"]).reshape(-1).astype(np.float64)

    hwc = np.transpose(chw, (1, 2, 0))
    feed = build_feed(hwc)
    int8.set_tensor(i_in["index"], feed.reshape(1, INPUT_SIZE, INPUT_SIZE, 3))
    int8.invoke()
    q = int8.get_tensor(i_out["index"]).reshape(-1).astype(np.int64)
    int8_output_vectors.add(tuple(int(x) for x in q))
    i8_real = (q - out_zp) * out_scale

    labels.append(s["label"])
    stack["pt"].append(lg); stack["on"].append(on)
    stack["f3"].append(f3); stack["i8"].append(i8_real)
    rows.append({"filename": s["filename"], "class_name": s["class_name"],
                 "true_label": s["label"], "pytorch_pred": int(np.argmax(lg)),
                 "onnx_pred": int(np.argmax(on)), "tflite_fp32_pred": int(np.argmax(f3)),
                 "tflite_int8_pred": int(np.argmax(i8_real)),
                 "int8_input_byte_range": [int(feed.min()), int(feed.max())]})
    if (idx + 1) % 50 == 0:
        print(f"  {idx + 1}/{len(samples)}")

print(f"  distinct INT8 output vectors over all 207 images: {len(int8_output_vectors)}")


def metrics(preds):
    t = np.asarray(labels); p = np.asarray(preds)
    cm = np.zeros((NUM_CLASSES, NUM_CLASSES), int)
    for a, b in zip(t, p):
        cm[int(a), int(b)] += 1
    per, precs, recs, f1s = [], [], [], []
    for c in range(NUM_CLASSES):
        tp = int(cm[c, c]); fp = int(cm[:, c].sum()) - tp
        fn = int(cm[c, :].sum()) - tp
        pr = tp / (tp + fp) if tp + fp else 0.0
        rc = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * pr * rc / (pr + rc) if pr + rc else 0.0
        precs.append(pr); recs.append(rc); f1s.append(f1)
        per.append({"class": classes[c], "predicted": tp + fp, "support": tp + fn,
                    "precision": pr, "recall": rc, "f1": f1})
    return {"accuracy": float((t == p).mean()), "macro_precision": float(np.mean(precs)),
            "macro_recall": float(np.mean(recs)), "macro_f1": float(np.mean(f1s)),
            "confusion_matrix": cm.tolist(), "per_class": per}


pt_p = [r["pytorch_pred"] for r in rows]; on_p = [r["onnx_pred"] for r in rows]
f3_p = [r["tflite_fp32_pred"] for r in rows]; i8_p = [r["tflite_int8_pred"] for r in rows]
M = {k: metrics(v) for k, v in
     [("pytorch", pt_p), ("onnx", on_p), ("tflite_fp32", f3_p), ("tflite_int8", i8_p)]}

# ------------------------------------------------------------------ STEP 5
# Operator audit against the actual flatbuffer, with an import/accessor fallback
# because the schema module moved between TensorFlow and LiteRT.
print("\n=== STEP 5  operator + tensor integrity audit ===")
import importlib

schema = None
for mod in ("ai_edge_litert.schema_py_generated",
            "ai_edge_litert.python.schema_py_generated",
            "tensorflow.lite.python.schema_py_generated",
            "tflite.schema_py_generated"):
    try:
        schema = importlib.import_module(mod)
        print(f"  schema module: {mod}")
        break
    except Exception:
        continue
if schema is None:
    die("could not import a TFLite/LiteRT flatbuffer schema module")


def root_of(buf):
    if hasattr(schema.Model, "GetRootAsModel"):
        return schema.Model.GetRootAsModel(buf, 0)
    return schema.Model.GetRootAsBuffer(buf, 0)


OP_NAMES = {int(getattr(schema.BuiltinOperator, k)): k
            for k in dir(schema.BuiltinOperator) if k.isupper()}


def op_histogram(path):
    model = root_of(open(path, "rb").read())
    codes = []
    for i in range(model.OperatorCodesLength()):
        oc = model.OperatorCodes(i)
        cu = oc.CustomCode()
        if cu:
            codes.append(cu.decode() if isinstance(cu, bytes) else str(cu))
            continue
        c = oc.BuiltinCode()
        if c is None or int(c) == 0:
            c = oc.DeprecatedBuiltinCode()
        codes.append(OP_NAMES.get(int(c), f"UNKNOWN_CODE_{int(c)}"))
    sub = model.Subgraphs(0)
    ops = [codes[sub.Operators(i).OpcodeIndex()] for i in range(sub.OperatorsLength())]
    return {"total_operators": len(ops), "unique_operators": len(set(ops)),
            "histogram": dict(Counter(ops).most_common()),
            "subgraph_count": model.SubgraphsLength()}


def dead_tensor_audit(path):
    """An all-zero weight tensor is the signature of a broken quantization export."""
    buf = open(path, "rb").read()
    model = root_of(buf)
    sub = model.Subgraphs(0)
    data = []
    for i in range(model.BuffersLength()):
        try:
            a = model.Buffers(i).DataAsNumpy()
            data.append(np.asarray(a).ravel() if getattr(a, "size", 0) else None)
        except Exception:
            data.append(None)
    allzero, total_elems, total_nz = [], 0, 0
    for t in range(sub.TensorsLength()):
        te = sub.Tensors(t)
        bi = te.Buffer()
        if bi is None or bi >= len(data) or data[bi] is None:
            continue
        a = data[bi]
        nz = int(np.count_nonzero(a))
        total_elems += int(a.size); total_nz += nz
        if a.size >= 500 and nz == 0:
            allzero.append({"tensor": te.Name().decode(), "elements": int(a.size),
                            "shape": [int(x) for x in te.ShapeAsNumpy()]})
    return {"total_elements": total_elems, "nonzero_elements": total_nz,
            "nonzero_fraction": total_nz / max(total_elems, 1),
            "all_zero_tensors_ge_500_elems": len(allzero),
            "all_zero_tensors": allzero}


ops_i8 = op_histogram(FILES["tflite_int8"])
ops_f3 = op_histogram(FILES["tflite_fp32"])
integ_i8 = dead_tensor_audit(FILES["tflite_int8"])
integ_f3 = dead_tensor_audit(FILES["tflite_fp32"])
print(f"  INT8: {ops_i8['total_operators']} ops / {ops_i8['unique_operators']} unique, "
      f"nonzero-weight fraction={integ_i8['nonzero_fraction']:.4f}, "
      f"all-zero tensors>=500={integ_i8['all_zero_tensors_ge_500_elems']}")
print(f"  FP32: {ops_f3['total_operators']} ops / {ops_f3['unique_operators']} unique, "
      f"nonzero-weight fraction={integ_f3['nonzero_fraction']:.4f}")
print(f"  INT8 histogram: {ops_i8['histogram']}")
print(f"  HARD_SWISH={ops_i8['histogram'].get('HARD_SWISH', 0)} "
      f"LOGISTIC={ops_i8['histogram'].get('LOGISTIC', 0)} "
      f"FULLY_CONNECTED={ops_i8['histogram'].get('FULLY_CONNECTED', 0)} "
      f"DEQUANTIZE={ops_i8['histogram'].get('DEQUANTIZE', 0)} "
      f"QUANTIZE={ops_i8['histogram'].get('QUANTIZE', 0)}")

# ------------------------------------------------------------------ STEP 6
pt_lg = np.array(stack["pt"]); f3_raw = np.array(stack["f3"]); i8_raw = np.array(stack["i8"])
f3_is_prob = bool(abs(f3_raw.sum(axis=1).mean() - 1.0) < 0.01)
i8_is_prob = bool(abs(i8_raw.sum(axis=1).mean() - 1.0) < 0.01)
# Like-for-like domains: comparing softmax probabilities against raw logits would
# report the logit/probability offset as if it were quantization error.
pt_probs, f3_probs = softmax(pt_lg), (f3_raw if f3_is_prob else softmax(f3_raw))
i8_probs = i8_raw if i8_is_prob else softmax(i8_raw)


def err(a, b):
    d = np.abs(np.asarray(a, np.float64) - np.asarray(b, np.float64))
    return {"mae": float(d.mean()), "max_abs": float(d.max()),
            "p95_abs": float(np.percentile(d, 95))}


rt_probe = [s for c in range(NUM_CLASSES)
            for s in [x for x in samples if x["label"] == c][:4]]
rt_all = []
for s in rt_probe:
    h = np.transpose(preprocess_chw(s), (1, 2, 0))
    q = quantize(h, in_scale, in_zp).astype(np.float64)
    rt_all.append(np.abs((q - in_zp) * in_scale - h).ravel())
rt = np.concatenate(rt_all)

quant_analysis = {
    "int8_input": {"dtype": np.dtype(i_in["dtype"]).name, "scale": in_scale,
                   "zero_point": in_zp, "layout": "NHWC 224x224x3",
                   "represented_range": [(-128 - in_zp) * in_scale, (127 - in_zp) * in_scale],
                   "selected_feeding_convention": CONVENTION},
    "int8_output": {"dtype": np.dtype(i_out["dtype"]).name, "scale": out_scale,
                    "zero_point": out_zp,
                    "represented_range": [(-128 - out_zp) * out_scale,
                                          (127 - out_zp) * out_scale],
                    "sums_to_one_mean": float(i8_raw.sum(axis=1).mean())},
    "fp32_output_is_probabilities": f3_is_prob,
    "int8_output_is_probabilities": i8_is_prob,
    "probability_domain_errors": {
        "torch_vs_tflite_fp32": err(pt_probs, f3_probs),
        "torch_vs_tflite_int8": err(pt_probs, i8_probs),
        "tflite_fp32_vs_tflite_int8": err(f3_probs, i8_probs)},
    "logit_domain_errors": {
        "torch_vs_tflite_fp32": err(pt_lg, f3_raw),
        "note": "The INT8 artifact emits softmax probabilities, so no logit-domain "
                "comparison is defined for it."},
    "int8_input_quantization_roundtrip": {
        "mean_abs": float(rt.mean()), "max_abs": float(rt.max()),
        "p95_abs": float(np.percentile(rt, 95)), "theoretical_half_step": in_scale / 2.0,
        "elements": int(rt.size), "probe_images": len(rt_probe),
        "probe_selection": "class-stratified, 4 per class"},
}
print("\n=== STEP 6  quantization errors ===")
print(f"  torch vs TFLite FP32 (logits): mae="
      f"{quant_analysis['logit_domain_errors']['torch_vs_tflite_fp32']['mae']:.2e}")
print(f"  torch vs TFLite INT8 (probs):  mae="
      f"{quant_analysis['probability_domain_errors']['torch_vs_tflite_int8']['mae']:.4f}")
print(f"  input round-trip: mean={quant_analysis['int8_input_quantization_roundtrip']['mean_abs']:.5f} "
      f"max={quant_analysis['int8_input_quantization_roundtrip']['max_abs']:.5f} "
      f"half-step={in_scale / 2:.5f}")

# ------------------------------------------------------------------ STEP 7
report = {
    "task": "Phase 7C Task 2 - TFLite validation (Colab)",
    "runtime": {"tflite_runtime": RUNTIME_NAME, "pytorch": torch.__version__,
                "onnxruntime": ort.__version__, "numpy": np.__version__},
    "artifact_sha256": hashes,
    "checkpoint_meta": {"epoch": ckpt.get("epoch"), "val_acc": ckpt.get("val_acc")},
    "dataset": {"split": "val", "images": len(samples), "classes": classes,
                "class_order_source": "class_mapping.json cross-checked against "
                                      "split_manifest.csv label column"},
    "intake_probe": {"images_probed": len(probe_set), "per_class": PROBE_PER_CLASS,
                     "convention_agreement_rates": rates,
                     "distinct_output_vectors_in_probe": len(distinct_out),
                     "artifact_input_insensitive": DEGENERATE,
                     "convention_used": CONVENTION},
    "results": M,
    "full_run_int8_distinct_output_vectors": len(int8_output_vectors),
    "prediction_agreement": {
        "onnx_vs_pytorch": float((np.asarray(pt_p) == np.asarray(on_p)).mean()),
        "tflite_fp32_vs_pytorch": float((np.asarray(pt_p) == np.asarray(f3_p)).mean()),
        "tflite_int8_vs_pytorch": float((np.asarray(pt_p) == np.asarray(i8_p)).mean()),
        "tflite_int8_vs_tflite_fp32": float((np.asarray(f3_p) == np.asarray(i8_p)).mean())},
    "quantization_analysis": quant_analysis,
    "operators": {"tflite_int8": ops_i8, "tflite_fp32": ops_f3},
    "tensor_integrity": {"tflite_int8": integ_i8, "tflite_fp32": integ_f3},
    "misclassified": {k: [r["filename"] for r, p in zip(rows, v) if p != r["true_label"]]
                      for k, v in [("pytorch", pt_p), ("onnx", on_p),
                                   ("tflite_fp32", f3_p), ("tflite_int8", i8_p)]},
    "decision_criteria": {"accuracy_target": 0.90, "macro_f1_target": 0.88,
                          "int8_accuracy": M["tflite_int8"]["accuracy"],
                          "int8_macro_f1": M["tflite_int8"]["macro_f1"],
                          "meets_targets": bool(M["tflite_int8"]["accuracy"] >= 0.90
                                                and M["tflite_int8"]["macro_f1"] >= 0.88),
                          "recommendation": ("NO-GO - artifact is input-insensitive, "
                                             "re-conversion required" if DEGENERATE else
                                             ("GO" if M["tflite_int8"]["accuracy"] >= 0.90
                                              and M["tflite_int8"]["macro_f1"] >= 0.88
                                              else "NO-GO"))},
    "scope_note": "PC-side numbers from a desktop TFLite/LiteRT runtime on the "
                  "validation split. NOT ESP32-S3 hardware results. The held-out test "
                  "split was never loaded and is not present in the bundle.",
}

OUT.mkdir(exist_ok=True)
(OUT / "phase7c_task2_colab_report.json").write_text(json.dumps(report, indent=2))
with open(OUT / "phase7c_task2_colab_per_image.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader(); w.writerows(rows)

md = ["# Phase 7C Task 2 - TFLite validation (Colab run)\n",
      f"Runtime: {RUNTIME_NAME} | PyTorch {torch.__version__} | "
      f"ONNX Runtime {ort.__version__}\n",
      f"Split: val ({len(samples)} images). Test split: not present in the bundle.\n",
      "\n| model | accuracy | macro P | macro R | macro F1 | agreement vs PyTorch |",
      "|---|---|---|---|---|---|"]
for key, a in [("pytorch", None), ("onnx", report["prediction_agreement"]["onnx_vs_pytorch"]),
               ("tflite_fp32", report["prediction_agreement"]["tflite_fp32_vs_pytorch"]),
               ("tflite_int8", report["prediction_agreement"]["tflite_int8_vs_pytorch"])]:
    m = M[key]
    md.append(f"| {key} | {m['accuracy']:.4f} | {m['macro_precision']:.4f} | "
              f"{m['macro_recall']:.4f} | {m['macro_f1']:.4f} | "
              f"{'-' if a is None else f'{a:.4f}'} |")
md += ["\n## INT8 artifact integrity\n",
       f"- distinct output vectors over all {len(samples)} images: "
       f"{len(int8_output_vectors)}",
       f"- all-zero weight tensors (>=500 elements): "
       f"{integ_i8['all_zero_tensors_ge_500_elems']}",
       f"- nonzero element fraction: {integ_i8['nonzero_fraction']:.4f} "
       f"(FP32 artifact: {integ_f3['nonzero_fraction']:.4f})",
       f"- input-insensitive: {DEGENERATE}\n",
       "## Operators (INT8)\n", "```", json.dumps(ops_i8["histogram"], indent=2), "```"]
(OUT / "phase7c_task2_colab_summary.md").write_text("\n".join(md) + "\n")

print("\n=== SUMMARY ===")
for k in ("pytorch", "onnx", "tflite_fp32", "tflite_int8"):
    m = M[k]
    print(f"  {k:12s} acc={m['accuracy']:.4f} macroP={m['macro_precision']:.4f} "
          f"macroR={m['macro_recall']:.4f} macroF1={m['macro_f1']:.4f}")
print(f"  INT8: {len(int8_output_vectors)} distinct output vectors over the full run "
      f"({'INPUT-INSENSITIVE' if len(int8_output_vectors) == 1 else 'input-sensitive'})")
print(f"  decision: {report['decision_criteria']['recommendation']}")
print(f"\nDownload the {OUT}/ folder (JSON + CSV + MD) and send it back.")
