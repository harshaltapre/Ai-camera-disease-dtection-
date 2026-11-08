"""
Phase 7C Task 2 - PC-side TFLite validation (real inference, local runtime).

Evaluates the complete 207-image VALIDATION split with PyTorch FP32, ONNX FP32,
TFLite FP32 and TFLite INT8. TFLite runs on the real LiteRT (TFLite) runtime, so
these are genuine TFLite numbers - but they are PC numbers, not ESP32-S3 numbers.

Also resolves the open preprocessing question empirically: the delivered INT8
artifact declares int8 input (scale 0.01866, zero_point -14), which contradicts
the uint8 raw-pixel assumption in colab_convert_int8_tflite.py. Both feeding
conventions are probed and compared against PyTorch before the full run.

Never touches the held-out test split.
"""

import csv
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import onnx
import onnxruntime as ort
import torch
import torch.nn as nn
import torchvision.models as models
import torchvision.transforms as transforms
from PIL import Image
from ai_edge_litert import interpreter as tflite_interp

ROOT = Path(__file__).resolve().parents[1]
DEPLOY = ROOT / "model_deployment"

ARTIFACTS = {
    "checkpoint": ROOT / "mobilenet_v3_small_best.pt",
    "onnx": ROOT / "mobilenet_v3_small.onnx",
    "tflite_fp32": DEPLOY / "cotton_disease_deployment/cotton_disease.tflite",
    "tflite_int8": DEPLOY / "cotton_disease_deployment_int8/cotton_disease_int8.tflite",
    "class_mapping": ROOT / "class_mapping.json",
    "manifest": ROOT / "datasets/metadata/split_manifest.csv",
}
DATASET_ROOT = ROOT / "datasets/processed"
OUT_DIR = DEPLOY / "phase7c_task2_results"

NUM_CLASSES = 5
INPUT_SIZE = 224
MEAN = [0.485, 0.456, 0.406]
STD = [0.229, 0.224, 0.225]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def die(msg):
    print(f"FATAL: {msg}")
    sys.exit(1)


# ---------------------------------------------------------------- artifacts
def check_artifacts():
    print("=" * 70)
    print("STEP 1  ARTIFACT VERIFICATION")
    print("=" * 70)
    hashes = {}
    for key, path in ARTIFACTS.items():
        if not path.exists():
            die(f"missing artifact: {key} -> {path}")
        hashes[key] = sha256(path)
        print(f"  {key:14s} {path.stat().st_size:>10,} B  sha256={hashes[key][:16]}")
    return hashes


# ---------------------------------------------------------------- dataset
def load_val_samples():
    with open(ARTIFACTS["manifest"], "r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if {"split", "label", "class_name", "filename"} - set(rows[0]):
        die("unexpected split_manifest columns")

    val = [r for r in rows if r["split"] == "val"]
    if not val:
        die("no val rows in manifest")
    if any(r["split"] == "test" for r in val):
        die("test rows leaked into selection")

    with open(ARTIFACTS["class_mapping"], "r", encoding="utf-8") as f:
        mapping = json.load(f)
    id_to_name = {int(k): v for k, v in mapping.items()}

    # Cross-check the two authoritative label sources before any inference.
    for r in val:
        if id_to_name[int(r["label"])] != r["class_name"]:
            die(f"manifest label {r['label']} != class_mapping name {r['class_name']}")
    from_manifest = {(int(r["label"]), r["class_name"]) for r in val}
    if from_manifest != {(i, n) for i, n in id_to_name.items()}:
        die("manifest and class_mapping disagree on label<->class set")

    samples = []
    for r in val:
        p = DATASET_ROOT / "val" / r["class_name"] / r["filename"]
        if not p.exists():
            die(f"image not found: {p}")
        samples.append({"path": p, "filename": r["filename"],
                        "label": int(r["label"]), "class_name": r["class_name"]})
    counts = Counter(s["class_name"] for s in samples)
    if len(samples) != 207:
        die(f"expected 207 val images, resolved {len(samples)}")

    print("=" * 70)
    print("STEP 2  VALIDATION SET")
    print("=" * 70)
    print(f"  images: {len(samples)} (val only; test split never loaded)")
    print(f"  class order (label -> name): {[id_to_name[i] for i in range(NUM_CLASSES)]}")
    for i in range(NUM_CLASSES):
        print(f"    label {i}: {id_to_name[i]:20s} {counts[id_to_name[i]]:3d} images")
    return samples, [id_to_name[i] for i in range(NUM_CLASSES)]


# ---------------------------------------------------------------- models
def load_pytorch():
    ckpt = torch.load(ARTIFACTS["checkpoint"], map_location="cpu", weights_only=False)
    if isinstance(ckpt, dict):
        ckpt_keys = set(ckpt.keys())
        if "model_state_dict" in ckpt_keys:
            state = {k.replace("module.", ""): v for k, v in ckpt["model_state_dict"].items()}
        else:
            state = {k.replace("module.", ""): v for k, v in ckpt.items()}
    else:
        die("unexpected checkpoint container")

    model = models.mobilenet_v3_small(weights=None, num_classes=NUM_CLASSES)
    model.load_state_dict(state, strict=True)
    model.eval()
    meta = {}
    if isinstance(ckpt, dict):
        for k in ("epoch", "val_acc", "class_names"):
            if k in ckpt:
                meta[k] = ckpt[k] if k != "val_acc" else float(ckpt[k])
    print(f"  PyTorch loaded (strict=True). checkpoint meta: {meta}")
    return model, meta


def softmax(x):
    x = np.asarray(x, dtype=np.float64)
    e = np.exp(x - x.max(axis=-1, keepdims=True))
    return e / e.sum(axis=-1, keepdims=True)


def to_hwc_normalized(sample):
    """Resize(224, bilinear) -> ToTensor -> Normalize. Returns float32 (3,224,224)."""
    img = Image.open(sample["path"]).convert("RGB")
    t = transforms.Compose([
        transforms.Resize((INPUT_SIZE, INPUT_SIZE)),
        transforms.ToTensor(),
        transforms.Normalize(mean=MEAN, std=STD),
    ])(img)
    return t.numpy(), img


def quantize_to_int8(arr_f32, scale, zp):
    q = np.rint(np.asarray(arr_f32) / scale) + zp
    return np.clip(q, -128, 127).astype(np.int8)


def denorm_to_uint8_pixels(arr_f32):
    d = (arr_f32 * np.array(STD)) + np.array(MEAN)
    return np.clip(d * 255.0, 0, 255).astype(np.uint8)


# ---------------------------------------------------------------- metrics
def metrics(labels, preds):
    labels = np.asarray(labels)
    preds = np.asarray(preds)
    acc = float((labels == preds).mean())
    cm = np.zeros((NUM_CLASSES, NUM_CLASSES), dtype=int)
    for t, p in zip(labels, preds):
        cm[int(t), int(p)] += 1
    per_class = []
    precs, recs, f1s = [], [], []
    for c in range(NUM_CLASSES):
        tp = int(cm[c, c])
        fp = int(cm[:, c].sum() - tp)
        fn = int(cm[c, :].sum() - tp)
        prec = tp / (tp + fp) if (tp + fp) else 0.0
        rec = tp / (tp + fn) if (tp + fn) else 0.0
        f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0
        precs.append(prec); recs.append(rec); f1s.append(f1)
        per_class.append({"predicted": tp + fp, "support": tp + fn,
                          "precision": prec, "recall": rec, "f1": f1})
    return {"accuracy": acc,
            "macro_precision": float(np.mean(precs)),
            "macro_recall": float(np.mean(recs)),
            "macro_f1": float(np.mean(f1s)),
            "confusion_matrix": cm.tolist(),
            "per_class": per_class}


def agree(a, b):
    a, b = np.asarray(a), np.asarray(b)
    return float((a == b).mean()), int(np.sum(a != b))


# ---------------------------------------------------------------- operators
def tflite_operators(path):
    from ai_edge_litert import schema_py_generated as schema
    buf = open(path, "rb").read()
    model = schema.Model.GetRootAsModel(buf, 0)
    names = {int(getattr(schema.BuiltinOperator, k)): k
             for k in dir(schema.BuiltinOperator) if k.isupper()}
    codes = []
    for i in range(model.OperatorCodesLength()):
        oc = model.OperatorCodes(i)
        custom = oc.CustomCode()
        if custom:
            codes.append(custom.decode() if isinstance(custom, bytes) else str(custom))
            continue
        code = oc.BuiltinCode()
        if code is None or int(code) == 0:
            code = oc.DeprecatedBuiltinCode()
        codes.append(names.get(int(code), f"UNKNOWN_CODE_{int(code)}"))
    sub = model.Subgraphs(0)
    ops = [codes[sub.Operators(i).OpcodeIndex()] for i in range(sub.OperatorsLength())]
    return {"total_operators": len(ops),
            "unique_operators": len(set(ops)),
            "histogram": dict(Counter(ops).most_common())}


# ---------------------------------------------------------------- probe
def quant_params(det):
    """LiteRT exposes ['quantization'] as (scale, zero_point) and the detailed dict too."""
    qp = det.get("quantization_parameters") or {}
    scales = qp.get("scales")
    zps = qp.get("zero_points")
    if scales is not None and len(scales) and float(scales[0]) != 0.0:
        return float(scales[0]), int(zps[0])
    legacy = det.get("quantization")
    if isinstance(legacy, dict):
        return float(legacy["scale"]), int(legacy["zero_point"])
    scale, zp = legacy[0], legacy[1]
    return float(np.asarray(scale).ravel()[0]), int(np.asarray(zp).ravel()[0])


def stratified(samples, per_class=3):
    """Class-balanced probe set. The manifest is sorted by class, so taking the
    first N images would probe a single class and let a constant-output model
    pass as 'agreeing with PyTorch'."""
    out = []
    for c in range(NUM_CLASSES):
        out.extend([s for s in samples if s["label"] == c][:per_class])
    return out


def dead_tensor_audit(path):
    from ai_edge_litert import schema_py_generated as schema
    buf = open(path, "rb").read()
    model = schema.Model.GetRootAsModel(buf, 0)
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


def probe_int8_input_convention(pytorch, onnx_sess, interp_int8, in_det, out_det,
                                samples, classes):
    """Which feeding convention reproduces PyTorch? Evidence, not assumption."""
    scale, zp = quant_params(in_det)
    out_scale, out_zp = quant_params(out_det)

    variants = {
        "normalized_float_quantized_to_int8": lambda n: quantize_to_int8(
            np.transpose(n, (1, 2, 0)), scale, zp),
        "raw_pixel_uint8_old_script_path": lambda n: denorm_to_uint8_pixels(
            np.transpose(n, (1, 2, 0))).astype(np.int8),
    }
    results = {k: [] for k in variants}
    distinct_outputs = set()
    probe_set = stratified(samples, per_class=3)
    n = len(probe_set)
    for s in probe_set:
        norm, _ = to_hwc_normalized(s)
        with torch.no_grad():
            ref = softmax(pytorch(torch.from_numpy(norm).unsqueeze(0)).numpy()[0])
        ref_pred = int(np.argmax(ref))
        for name, build in variants.items():
            arr = build(norm)
            try:
                interp_int8.set_tensor(in_det["index"], arr.reshape(1, INPUT_SIZE, INPUT_SIZE, 3))
                interp_int8.invoke()
                q = interp_int8.get_tensor(out_det["index"]).reshape(-1).astype(np.int64)
                probs = (q - out_zp) * out_scale
                distinct_outputs.add(tuple(int(x) for x in q))
                results[name].append((int(np.argmax(probs)) == ref_pred,
                                      float(np.abs(probs - ref).max()),
                                      q.tolist()))
            except Exception as e:
                results[name].append((False, None))
                print(f"    variant {name} raised: {type(e).__name__}: {e}")

    print("=" * 70)
    print(f"STEP 3  INT8 INPUT-CONVENTION PROBE ({n} images, vs PyTorch FP32)")
    print("=" * 70)
    print(f"  artifact input: dtype={in_det['dtype'].__name__} shape={in_det['shape'].tolist()} "
          f"scale={scale:.8f} zero_point={zp}")
    print(f"  artifact output: dtype={out_det['dtype'].__name__} scale={out_scale:.8f} "
          f"zero_point={out_zp}  -> real range "
          f"[{(-128 - out_zp) * out_scale:.4f}, {(127 - out_zp) * out_scale:.4f}]")
    winner, best = None, -1.0
    degenerate = len(distinct_outputs) == 1
    print(f"  distinct raw output vectors across {n} class-stratified inputs: "
          f"{len(distinct_outputs)}"
          + ("  <-- MODEL IS INPUT-INSENSITIVE (DEGENERATE)" if degenerate else ""))
    if degenerate:
        print(f"  constant raw output: {sorted(distinct_outputs)[0]}")
    for name, rows in results.items():
        ok = sum(1 for r in rows if r and r[0])
        rate = ok / max(len([r for r in rows if r]), 1)
        errs = [r[1] for r in rows if r and r[1] is not None]
        mean_err = float(np.mean(errs)) if errs else float("nan")
        print(f"  {name:38s} argmax agreement={rate:.3f}  mean abs prob diff={mean_err:.4f}")
        if rate > best:
            best, winner = rate, name
    if best < 0.5 and not degenerate:
        die("neither INT8 feeding convention reproduces PyTorch - do not proceed")
    print(f"  SELECTED: {winner}")
    if degenerate:
        print("  WARNING: INT8 artifact ignores its input entirely; accuracy numbers "
              "below describe a broken artifact, not a quantization quality loss.")
    return winner, scale, zp, out_scale, out_zp, degenerate


# ---------------------------------------------------------------- main eval
def main():
    hashes = check_artifacts()
    samples, classes = load_val_samples()

    print("=" * 70)
    print("STEP 4  MODEL LOAD")
    print("=" * 70)
    pytorch, ckpt_meta = load_pytorch()
    onnx_sess = ort.InferenceSession(str(ARTIFACTS["onnx"]), providers=["CPUExecutionProvider"])
    onnx_in = onnx_sess.get_inputs()[0].name
    onnx_out = onnx_sess.get_outputs()[0].name

    fp32 = tflite_interp.Interpreter(model_path=str(ARTIFACTS["tflite_fp32"]))
    fp32.allocate_tensors()
    fp32_in, fp32_out = fp32.get_input_details()[0], fp32.get_output_details()[0]

    int8 = tflite_interp.Interpreter(model_path=str(ARTIFACTS["tflite_int8"]))
    int8.allocate_tensors()
    i8_in, i8_out = int8.get_input_details()[0], int8.get_output_details()[0]
    print(f"  TFLite FP32 in {fp32_in['shape'].tolist()} {fp32_in['dtype'].__name__} -> "
          f"out {fp32_out['shape'].tolist()}")
    print(f"  TFLite INT8 in {i8_in['shape'].tolist()} {i8_in['dtype'].__name__} -> "
          f"out {i8_out['shape'].tolist()}")

    convention, in_scale, in_zp, out_scale, out_zp, int8_degenerate = probe_int8_input_convention(
        pytorch, onnx_sess, int8, i8_in, i8_out, samples, classes)

    print("=" * 70)
    print("STEP 5  FULL 207-IMAGE VALIDATION")
    print("=" * 70)
    labels, rows, pt_logits = [], [], []
    fp32_probs_all, i8_probs_all = [], []
    for idx, s in enumerate(samples):
        norm, _ = to_hwc_normalized(s)
        x = torch.from_numpy(norm).unsqueeze(0)
        with torch.no_grad():
            lg = pytorch(x).numpy()[0]
        pt_pred = int(np.argmax(lg))
        pt_probs = softmax(lg)

        onnx_pred_arr = onnx_sess.run([onnx_out], {onnx_in: norm[None].astype(np.float32)})[0][0]
        onnx_pred = int(np.argmax(onnx_pred_arr))

        fp32.set_tensor(fp32_in["index"], norm[None].astype(np.float32))
        fp32.invoke()
        fp32_raw = fp32.get_tensor(fp32_out["index"]).reshape(-1).astype(np.float64)
        fp32_pred = int(np.argmax(fp32_raw))

        hwc = np.transpose(norm, (1, 2, 0))
        feed = (quantize_to_int8(hwc, in_scale, in_zp)
                if convention.startswith("normalized")
                else denorm_to_uint8_pixels(hwc).astype(np.int8))
        int8.set_tensor(i8_in["index"], feed.reshape(1, INPUT_SIZE, INPUT_SIZE, 3))
        int8.invoke()
        q = int8.get_tensor(i8_out["index"]).reshape(-1).astype(np.int64)
        i8_real = (q - out_zp) * out_scale
        i8_pred = int(np.argmax(i8_real))

        if idx < 3:
            print(f"    DIAG {s['filename']}: torch_probs="
                  f"{np.round(softmax(lg), 3).tolist()} int8_raw_q={q.tolist()} "
                  f"int8_dequant={np.round(i8_real, 4).tolist()} (sum={i8_real.sum():.4f}) "
                  f"fp32_out={np.round(fp32_raw, 4).tolist()} (sum={fp32_raw.sum():.4f})")

        labels.append(s["label"])
        pt_logits.append(lg)
        fp32_probs_all.append(fp32_raw)
        i8_probs_all.append(i8_real)
        rows.append({"filename": s["filename"], "class_name": s["class_name"],
                     "true_label": s["label"], "pytorch_pred": pt_pred,
                     "onnx_pred": onnx_pred, "tflite_fp32_pred": fp32_pred,
                     "tflite_int8_pred": i8_pred,
                     "int8_quantized_input_values": [int(feed.min()), int(feed.max())]})
        if (idx + 1) % 50 == 0:
            print(f"    {idx + 1}/{len(samples)}")

    pt_preds = [r["pytorch_pred"] for r in rows]
    on_preds = [r["onnx_pred"] for r in rows]
    f3_preds = [r["tflite_fp32_pred"] for r in rows]
    i8_preds = [r["tflite_int8_pred"] for r in rows]

    m_pt = metrics(labels, pt_preds)
    m_on = metrics(labels, on_preds)
    m_f3 = metrics(labels, f3_preds)
    m_i8 = metrics(labels, i8_preds)

    a_on, d_on = agree(pt_preds, on_preds)
    a_f3, d_f3 = agree(pt_preds, f3_preds)
    a_i8, d_i8 = agree(pt_preds, i8_preds)
    a_i8_f3, d_i8_f3 = agree(f3_preds, i8_preds)

    pt_lg = np.array(pt_logits)
    f3_raw = np.array(fp32_probs_all)
    i8_raw = np.array(i8_probs_all)
    is_f3_probs = bool(abs(f3_raw.sum(axis=1).mean() - 1.0) < 0.01)
    is_i8_probs = bool(abs(i8_raw.sum(axis=1).mean() - 1.0) < 0.01)

    # Compare like with like. Probability-domain stats use softmax on the logit
    # producers; the logit-domain stat is only available for the two models that
    # actually emit logits. Mixing the domains would report the softmax/clipping
    # offset as if it were quantization error.
    pt_probs = softmax(pt_lg)
    f3_probs = f3_raw if is_f3_probs else softmax(f3_raw)
    i8_probs = i8_raw if is_i8_probs else softmax(i8_raw)

    def err_stats(a, b):
        d = np.abs(np.asarray(a, dtype=np.float64) - np.asarray(b, dtype=np.float64))
        return {"mae": float(d.mean()), "max_abs": float(d.max()),
                "p95_abs": float(np.percentile(d, 95))}

    # Input quantization round-trip error (how much the int8 input itself distorts pixels).
    rt_all = []
    rt_probe = stratified(samples, per_class=4)
    for s in rt_probe:
        n = np.transpose(to_hwc_normalized(s)[0], (1, 2, 0))
        q = quantize_to_int8(n, in_scale, in_zp).astype(np.float64)
        rt_all.append(np.abs((q - in_zp) * in_scale - n).ravel())
    rt = np.concatenate(rt_all)
    input_roundtrip = {"mean_abs": float(rt.mean()), "max_abs": float(rt.max()),
                       "p95_abs": float(np.percentile(rt, 95)),
                       "theoretical_half_step": in_scale / 2.0,
                       "elements": int(rt.size), "probe_images": len(rt_probe),
                       "probe_selection": "class-stratified, 4 per class"}

    quant_analysis = {
        "int8_input": {"dtype": "int8", "scale": in_scale, "zero_point": in_zp,
                       "represented_range": [(-128 - in_zp) * in_scale, (127 - in_zp) * in_scale],
                       "layout": "NHWC 224x224x3",
                       "selected_feeding_convention": convention},
        "int8_output": {"dtype": "int8", "scale": out_scale, "zero_point": out_zp,
                        "represented_range": [(-128 - out_zp) * out_scale, (127 - out_zp) * out_scale],
                        "sums_to_one_mean": float(i8_raw.sum(axis=1).mean())},
        "fp32_output_is_probabilities": is_f3_probs,
        "int8_output_is_probabilities": is_i8_probs,
        "probability_domain_errors": {
            "torch_vs_tflite_fp32": err_stats(pt_probs, f3_probs),
            "torch_vs_tflite_int8": err_stats(pt_probs, i8_probs),
            "tflite_fp32_vs_tflite_int8": err_stats(f3_probs, i8_probs),
        },
        "logit_domain_errors": {
            "torch_vs_tflite_fp32": err_stats(pt_lg, f3_raw),
            "note": "The INT8 artifact emits softmax probabilities, so no logit-domain "
                    "comparison is defined for it.",
        },
        "int8_input_quantization_roundtrip": input_roundtrip,
    }

    ops_int8 = tflite_operators(ARTIFACTS["tflite_int8"])
    ops_fp32 = tflite_operators(ARTIFACTS["tflite_fp32"])

    mis = {name: [r["filename"] for r, p in zip(rows, preds) if p != r["true_label"]]
           for name, preds in [("pytorch", pt_preds), ("onnx", on_preds),
                               ("tflite_fp32", f3_preds), ("tflite_int8", i8_preds)]}

    print("=" * 70)
    print("STEP 6  RESULTS")
    print("=" * 70)
    for nm, m in [("PyTorch FP32", m_pt), ("ONNX FP32", m_on),
                  ("TFLite FP32", m_f3), ("TFLite INT8", m_i8)]:
        print(f"  {nm:14s} acc={m['accuracy']:.4f} macroP={m['macro_precision']:.4f} "
              f"macroR={m['macro_recall']:.4f} macroF1={m['macro_f1']:.4f}")
    print(f"  agreement vs PyTorch: ONNX={a_on:.4f} FP32={a_f3:.4f} INT8={a_i8:.4f} "
          f"(FP32-vs-INT8={a_i8_f3:.4f})")
    print(f"  INT8 ops: {ops_int8['total_operators']} total, "
          f"{ops_int8['unique_operators']} unique")
    print(f"  HARD_SWISH={ops_int8['histogram'].get('HARD_SWISH', 0)} "
          f"LOGISTIC={ops_int8['histogram'].get('LOGISTIC', 0)} "
          f"DEQUANTIZE={ops_int8['histogram'].get('DEQUANTIZE', 0)}")

    report = {
        "task": "Phase 7C Task 2 - TFLite validation (PC, real LiteRT runtime)",
        "runtime": {"litert": __import__("ai_edge_litert").__version__,
                    "torch": torch.__version__, "onnxruntime": ort.__version__,
                    "numpy": np.__version__},
        "artifact_sha256": hashes,
        "checkpoint_meta": ckpt_meta,
        "dataset": {"split": "val", "images": len(samples), "classes": classes,
                    "class_order_source": "class_mapping.json cross-checked against split_manifest.csv"},
        "intake_probe": {"selected_feeding_convention": convention,
                         "probe_images": len(stratified(samples, 3)),
                         "probe_was_class_stratified": True,
                         "int8_input_insensitive": int8_degenerate},
        "tensor_integrity": {
            "tflite_int8": dead_tensor_audit(ARTIFACTS["tflite_int8"]),
            "tflite_fp32": dead_tensor_audit(ARTIFACTS["tflite_fp32"])},
        "results": {"pytorch": m_pt, "onnx": m_on, "tflite_fp32": m_f3, "tflite_int8": m_i8},
        "prediction_agreement": {"onnx_vs_pytorch": a_on, "disagree_onnx": d_on,
                                 "tflite_fp32_vs_pytorch": a_f3, "disagree_fp32": d_f3,
                                 "tflite_int8_vs_pytorch": a_i8, "disagree_int8": d_i8,
                                 "tflite_int8_vs_tflite_fp32": a_i8_f3, "disagree_i8_vs_f32": d_i8_f3},
        "quantization_analysis": quant_analysis,
        "operators": {"tflite_int8": ops_int8, "tflite_fp32": ops_fp32},
        "misclassified": mis,
        "scope_note": "PC validation numbers from the real TFLite/LiteRT runtime. "
                      "Not ESP32-S3 hardware results. Test split never loaded.",
    }

    OUT_DIR.mkdir(exist_ok=True)
    (OUT_DIR / "phase7c_task2_validation_report.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8")
    import csv as _csv
    with open(OUT_DIR / "phase7c_task2_per_image_results.csv", "w", newline="", encoding="utf-8") as f:
        w = _csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"\n  saved {OUT_DIR / 'phase7c_task2_validation_report.json'}")
    print(f"  saved {OUT_DIR / 'phase7c_task2_per_image_results.csv'}")
    return report


if __name__ == "__main__":
    main()
