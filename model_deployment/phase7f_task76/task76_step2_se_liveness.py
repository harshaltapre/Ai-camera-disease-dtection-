"""Task #76 Step 2: is the SE branch genuinely dead before quantization?

Everything measured here is FLOATING-POINT PyTorch inference from the original training
checkpoint, plus an ONNXRuntime cross-check against the ONNX the production artifact was
quantized from. No ESP-DL integer kernel runs; nothing in this file is hardware evidence.

Read-only: the checkpoint, the ONNX, the production .espdl and the dataset are opened for
reading only. Outputs land in phase7f_task76/.
"""
import json
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import torch

ROOT = Path(r"D:\Student Projects\Plant_Disease_Identifier -loacal")
OUT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "model_deployment" / "phase7b_task3"))

import common  # noqa: E402
from common import CHECKPOINT, DATASET_ROOT, ONNX  # noqa: E402

EXPECTED_SHA = "a9e8ea141e300f4aa79cdebe36f9d275b6ba030740cb5d2790d1e24d777c9840"
VAL_CSV = ROOT / "model_deployment/phase7d_task67/phase1_eval/held_out_val_predictions.csv"
STEP1_JSON = OUT_DIR / "task76_step1_verify_original.json"

# relu_1 / relu_6 as named in the artifact, mapped to the torch modules that produce them.
BRANCHES = {
    "relu_1": {"module_path": "features.1.block.1", "option_a_exponent": -17,
               "weight_prefix": "features.1.block.1",
               "artifact_producer": "node_conv2d_2", "artifact_consumer": "node_conv2d_3"},
    "relu_6": {"module_path": "features.4.block.2", "option_a_exponent": -10,
               "weight_prefix": "features.4.block.2",
               "artifact_producer": "node_conv2d_13", "artifact_consumer": "node_conv2d_14"},
}
CURRENT_EXPONENT = -27
INT8_MIN, INT8_MAX = -128, 127


def describe(values):
    """Element-level statistics over one branch's float activations."""
    a = np.asarray(values, dtype=np.float64).ravel()
    return {"count": int(a.size), "min": float(a.min()), "max": float(a.max()),
            "mean": float(a.mean()), "std": float(a.std(ddof=0)),
            "mean_abs": float(np.abs(a).mean()),
            "pct_negative": float(np.mean(a < 0) * 100.0),
            "pct_zero": float(np.mean(a == 0) * 100.0),
            "pct_positive": float(np.mean(a > 0) * 100.0)}


def int8_view(values, exponent):
    """What the deployed int8 encoding of this tensor would look like at a given exponent.

    Round-half-up then clamp, which is what ESP-DL does on esp32s3 (the half-even build flag
    is only set for P4/S31 - see Task #75 Step 3). This is arithmetic on measured float
    values, not a device run.
    """
    scale = 2.0 ** exponent
    code = np.clip(np.floor(np.asarray(values, dtype=np.float64).ravel() / scale + 0.5),
                   INT8_MIN, INT8_MAX)
    return {"exponent": exponent, "scale": scale,
            "representable_max_abs": 127 * scale,
            "pct_encoding_to_zero": float(np.mean(code == 0) * 100.0),
            "pct_encoding_nonzero": float(np.mean(code != 0) * 100.0),
            "max_abs_code": int(np.abs(code).max()),
            "pct_clipped_at_rail": float(np.mean(np.abs(code) == INT8_MAX) * 100.0),
            "smallest_nonzero_float_that_survives": 0.5 * scale}


def tensor_describe(t):
    w = t.detach().cpu().numpy().astype(np.float64).ravel()
    return {"shape": list(t.shape), "count": int(w.size), "min": float(w.min()),
            "max": float(w.max()), "mean": float(w.mean()), "std": float(w.std(ddof=0)),
            "absmax": float(np.abs(w).max()), "all_zero": bool(np.all(w == 0))}


def stats_by_branch(branches_seen, population_names):
    """Collapse the per-image float captures into the table the brief asks for."""
    out = {}
    for key, rec in branches_seen.items():
        pre = np.array(rec["pre_relu"], dtype=np.float64)      # (N, C)
        post = np.array(rec["post_relu"], dtype=np.float64)    # (N, C)
        gate = np.array(rec["gate"], dtype=np.float64)         # (N, C) hardsigmoid output
        fc2 = np.array(rec["fc2_out"], dtype=np.float64)       # (N, C) before hardsigmoid
        entry = {"images": int(pre.shape[0]), "channels": int(pre.shape[1]),
                 "module_path": rec["module_path"],
                 "pre_relu_source": rec["pre_relu_source"],
                 "post_relu_source": rec["post_relu_source"],
                 "pre_relu": describe(pre), "post_relu": describe(post),
                 "gate_produced_by_this_branch": {
                     "description": ("scale_activation output, i.e. the multiplier the SE "
                                     "branch actually applies to the main path"),
                     "per_channel_values_first_image": [round(float(x), 8) for x in gate[0]],
                     "per_channel_min": [round(float(x), 8) for x in gate.min(axis=0)],
                     "per_channel_max": [round(float(x), 8) for x in gate.max(axis=0)],
                     "max_across_image_std": float(gate.std(axis=0).max()),
                     "is_constant_across_the_validation_set":
                         bool(gate.std(axis=0).max() < 1e-12),
                     "gate_std": describe(gate)["std"],
                     "meaning": ("A constant gate is a fixed per-channel scaling: the branch "
                                 "conveys no input-dependent information, in float." if
                                 gate.std(axis=0).max() < 1e-12 else
                                 "the gate does vary with the input in float.")},
                 "fc2_output_before_scale_activation": describe(fc2),
                 "images_whole_branch_zero_after_relu":
                     int(np.sum(np.all(post == 0, axis=1))),
                 "images_whole_branch_negative_before_relu":
                     int(np.sum(np.all(pre < 0, axis=1))),
                 "per_channel_pct_zero_after_relu":
                     [round(float(x), 4) for x in np.mean(post == 0, axis=0) * 100.0],
                 "per_channel_max_after_relu":
                     [round(float(x), 8) for x in post.max(axis=0)],
                 "quantization_view_at_current_exponent": int8_view(post, CURRENT_EXPONENT),
                 "quantization_view_at_option_a_exponent":
                     int8_view(post, rec["option_a"]),
                 "post_relu_percentiles": {str(p): float(np.percentile(post, p))
                                           for p in (50, 90, 99, 99.9, 100)}}
        for name, mask in population_names.items():
            if mask.sum() == 0:
                continue
            sub = post[mask]
            entry.setdefault("by_population", {})[name] = {
                "images": int(sub.shape[0]),
                "post_relu": describe(sub),
                "pct_images_branch_all_zero": float(np.mean(np.all(sub == 0, axis=1)) * 100),
                "pct_encoding_nonzero_at_current_exponent":
                    int8_view(sub, CURRENT_EXPONENT)["pct_encoding_nonzero"],
                "pct_encoding_nonzero_at_option_a":
                    int8_view(sub, rec["option_a"])["pct_encoding_nonzero"]}
        out[key] = entry
    return out


def main():
    t0 = time.time()
    report = {"task": "Task #76 Step 2: SE branch liveness on the production checkpoint",
              "measurement_mode": ("floating-point PyTorch eval-mode inference from "
                                   "mobilenet_v3_small_best.pt, plus an ONNXRuntime parity "
                                   "check against the ONNX the artifact was quantized from"),
              "not_hardware_evidence": ("No ESP-DL integer kernel was executed. These numbers "
                                        "say what the float model computes, not what the S3 computes."),
              "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "torch": torch.__version__}

    # ------------------------------------------------- 0. availability gate
    availability = {"checkpoint": CHECKPOINT.exists(), "onnx": ONNX.exists(),
                    "split_manifest": common.SPLIT_MANIFEST.exists(),
                    "leak_free_185_csv": VAL_CSV.exists()}
    if not (availability["checkpoint"] and availability["onnx"]):
        report["verdict"] = "BLOCKED"
        report["blocked_reason"] = f"required input missing: {availability}"
        (OUT_DIR / "task76_step2_se_liveness.json").write_text(
            json.dumps(report, indent=2, default=str), encoding="utf-8")
        raise SystemExit("BLOCKED: " + report["blocked_reason"])

    # ------------------------------------------------- 1. architecture fidelity
    load_err = None
    try:
        model, meta = common.load_pytorch_model()   # strict=True inside
    except Exception as exc:
        load_err = f"{type(exc).__name__}: {exc}"
        raise SystemExit(f"BLOCKED: checkpoint will not strictly load: {load_err}")

    state = model.state_dict()
    step1 = json.loads(STEP1_JSON.read_text(encoding="utf-8"))
    if step1["artifact_identity"]["expected_sha256"] != EXPECTED_SHA or \
            not step1["checks"]["artifact_matches_expected_sha"]:
        raise SystemExit("BLOCKED: Step 1 did not verify the production artifact")
    reg = step1["target_tensors"]["detail"]

    # Every Conv/Gemm weight+bias initializer in the artifact must exist in the checkpoint
    # with the same shape once ONNX's HWIO layout is transposed back to torch's OIHW.
    # Names and dims come straight from the flatbuffer, not from a text dump.
    from esp_ppq.parser.espdl.FlatBuffers.Dl.Model import Model
    blob = Path(step1["container"]["analyzed_path"]).read_bytes()
    if blob[:4] != b"EDL2" or common.sha256(Path(step1["container"]["analyzed_path"])) != EXPECTED_SHA:
        raise SystemExit("BLOCKED: the artifact Step 1 analyzed is not the production model")
    fb_graph = Model.GetRootAs(blob, 16).Graph()
    DTYPES = {1: "FLOAT", 2: "UINT8", 3: "INT8", 5: "INT16", 6: "INT32", 7: "INT64", 12: "UINT32"}
    fb_shapes = {}
    for i in range(fb_graph.InitializerLength()):
        t = fb_graph.Initializer(i)
        fb_shapes[t.Name().decode().lstrip("%")] = (
            DTYPES.get(t.DataType(), t.DataType()),
            [int(t.Dims(j)) for j in range(t.DimsLength())])

    # Two links, each checked on its own terms.
    #   A. checkpoint <-> ONNX: same tensor names, same shapes, same float values.
    #      This is what proves the model built from the checkpoint IS the model that was
    #      exported, without guessing how the exporter permutes conv layouts.
    #   B. ONNX <-> artifact: every weight/bias the artifact carries exists in the ONNX with
    #      the same element count.  ESP-DL stores conv weights HWIO and fuses bias into
    #      '<weight>.weight_bias', so the layouts differ by design and only size is comparable.
    import onnx
    from onnx import numpy_helper
    onnx_inits = {init.name: numpy_helper.to_array(init) for init in
                  onnx.load(str(ONNX)).graph.initializer}
    link_a, a_checked = [], 0
    for key, tensor in state.items():
        arr = onnx_inits.get(key)
        if arr is None:
            link_a.append({"tensor": key, "reason": "absent from ONNX",
                           "checkpoint_shape": list(tensor.shape)})
            continue
        a_checked += 1
        if list(arr.shape) != list(tensor.shape):
            link_a.append({"tensor": key, "reason": "shape", "onnx_shape": list(arr.shape),
                           "checkpoint_shape": list(tensor.shape)})
        elif not np.array_equal(arr.astype(np.float32), tensor.detach().numpy()):
            link_a.append({"tensor": key, "reason": "values differ",
                           "max_abs_difference": float(np.abs(
                               arr.astype(np.float64)
                               - tensor.detach().numpy().astype(np.float64)).max())})
    link_b, b_checked, fused_bias = [], 0, 0
    for name, (dtype, dims) in sorted(fb_shapes.items()):
        n = np.prod(dims) if dims else 0
        if name.endswith(".weight_bias"):
            fused_bias += 1
            src = onnx_inits.get(name[: -len("_bias")])       # the conv's .bias tensor
            expect = None if src is None else src.size
        else:
            src = onnx_inits.get(name)
            expect = None if src is None else src.size
        if expect is None:
            link_b.append({"tensor": name, "reason": "absent from ONNX", "artifact_elements": int(n)})
            continue
        b_checked += 1
        if int(n) != int(expect):
            link_b.append({"tensor": name, "reason": "element count", "artifact_elements": int(n),
                           "onnx_elements": int(expect)})
    report["architecture_fidelity"] = {
        "checkpoint": str(CHECKPOINT), "checkpoint_sha256": common.sha256(CHECKPOINT),
        "checkpoint_meta": meta,
        "builder": "model_deployment/phase7b_task3/common.py:load_pytorch_model "
                   "(torchvision.models.mobilenet_v3_small(weights=None) + 5-class classifier, "
                   "load_state_dict(strict=True))",
        "strict_load_succeeded": load_err is None,
        "parameter_tensors": len(state), "parameter_elements": sum(p.numel() for p in model.parameters()),
        "artifact_initializer_count": len(fb_shapes),
        "weight_tensors": sum(1 for n in fb_shapes if n.endswith(".weight")),
        "bias_tensors": sum(1 for n in fb_shapes if n.endswith(".bias")),
        "fused_weight_bias_tensors": fused_bias,
        "link_a_checkpoint_vs_onnx": {
            "tensors_checked": a_checked,
            "exact_shape_and_value_matches": a_checked - len(link_a),
            "problems": link_a[:20], "problem_count": len(link_a)},
        "link_b_onnx_vs_artifact": {
            "tensors_checked": b_checked,
            "element_count_matches": b_checked - len(link_b),
            "problems": link_b[:20], "problem_count": len(link_b)},
    }

    # Numerical parity: same weights, two runtimes.
    import onnxruntime as ort
    sess = ort.InferenceSession(str(ONNX), providers=["CPUExecutionProvider"])
    onnx_input = sess.get_inputs()[0].name
    val_all = common.manifest_samples("val")
    parity_n = 24
    diffs = []
    with torch.no_grad():
        for s in val_all[:parity_n]:
            x = common.load_image(s)
            mine = model(x).numpy().ravel()
            theirs = sess.run(None, {onnx_input: x.numpy()})[0].ravel()
            diffs.append(float(np.max(np.abs(mine - theirs))))
    report["onnx_parity"] = {
        "onnx_path": str(ONNX), "onnx_sha256": common.sha256(ONNX),
        "images": parity_n, "max_abs_logit_difference": float(np.max(diffs)),
        "mean_abs_logit_difference": float(np.mean(diffs)),
        "conclusion": ("The ONNX that was quantized into the production artifact computes the "
                       "same function as the checkpoint-loaded architecture, so float "
                       "activations measured through this model describe the production graph."
                       if np.max(diffs) < 1e-4 else
                       "ONNX and the checkpoint model disagree - Step 2's premise is unsafe."),
    }

    # ------------------------------------------------- 2. activation capture
    def resolve(root, dotted):
        module = root
        for part in dotted.split("."):
            module = getattr(module, part)
        return module

    seen, handles = {}, []
    for key, spec in BRANCHES.items():
        module = resolve(model, spec["module_path"])
        rec = {"pre_relu": [], "post_relu": [], "gate": [], "fc2_out": [],
               "option_a": spec["option_a_exponent"],
               "module_path": spec["module_path"],
               "pre_relu_source": f"{spec['module_path']}.fc1 output",
               "post_relu_source": f"{spec['module_path']}.activation output",
               "relu_is_inplace": bool(getattr(module.activation, "inplace", False)),
               "fc1_module_type": type(module.fc1).__name__,
               "fc2_module_type": type(module.fc2).__name__,
               "scale_activation_module_type": type(module.scale_activation).__name__}
        if rec["relu_is_inplace"]:
            # In-place ReLU would overwrite fc1's output before the hook can read it;
            # turning it off changes no arithmetic.
            module.activation.inplace = False
            rec["inplace_disabled_for_measurement"] = True
        seen[key] = rec

        def attach(rec=rec, module=module):
            handles.append(module.fc1.register_forward_hook(
                lambda _m, _i, out: rec["pre_relu"].append(
                    out.detach().cpu().numpy().astype(np.float64).ravel())))
            handles.append(module.activation.register_forward_hook(
                lambda _m, _i, out: rec["post_relu"].append(
                    out.detach().cpu().numpy().astype(np.float64).ravel())))
            # The gate actually multiplied into the main path. With a dead ReLU this is
            # hardsigmoid(fc2.bias) - constant for every image - which is what decides
            # whether Option A can change anything at all about SE behaviour.
            handles.append(module.scale_activation.register_forward_hook(
                lambda _m, _i, out: rec["gate"].append(
                    out.detach().cpu().numpy().astype(np.float64).ravel())))
            handles.append(module.fc2.register_forward_hook(
                lambda _m, _i, out: rec.setdefault("fc2_out", []).append(
                    out.detach().cpu().numpy().astype(np.float64).ravel())))
        attach()

    predictions, labels = [], []
    with torch.no_grad():
        for s in val_all:
            out = model(common.load_image(s))
            predictions.append(int(out.argmax(1).item()))
            labels.append(s["label"])
    for h in handles:
        h.remove()

    leak_free_names = {r["filename"] for r in __import__("csv").DictReader(
        VAL_CSV.open(newline="", encoding="utf-8"))}
    # The CSV stores 'val/<Class>/<file>.jpg'; the manifest stores absolute paths.
    pop_mask = {
        "leak_free_185": np.array([any(str(s["path"]).replace("\\", "/").endswith(n)
                                       for n in leak_free_names) for s in val_all]),
        "all_207_val": np.ones(len(val_all), dtype=bool),
    }
    populations = {name: {"images": int(mask.sum()),
                          "sample_names": [str(s["path"]) for s, keep in zip(val_all, mask)
                                           if keep][:5]}
                   for name, mask in pop_mask.items()}

    report["capture"] = {
        "images_run": len(val_all),
        "images_in_order": "manifest_samples('val') order, identical for every branch",
        "branch_results": stats_by_branch(seen, pop_mask),
        "populations": populations,
    }

    # ------------------------------------------------- 3. float weights and biases
    weights = {}
    for key, spec in BRANCHES.items():
        p = spec["weight_prefix"]
        prod_inputs = (reg.get(key, {}).get("producer_node") or {}).get("inputs") or []
        weights[key] = {
            "module_path": spec["module_path"],
            "fc1_weight": tensor_describe(state[f"{p}.fc1.weight"]),
            "fc1_bias": tensor_describe(state[f"{p}.fc1.bias"]),
            "fc2_weight": tensor_describe(state[f"{p}.fc2.weight"]),
            "fc2_bias": tensor_describe(state[f"{p}.fc2.bias"]),
            "fc1_bias_all_negative": bool(np.all(state[f"{p}.fc1.bias"].numpy() < 0)),
            "artifact_fc1_weight_exponent": (prod_inputs[1][1] if len(prod_inputs) > 1 else None),
            "artifact_fc1_bias_exponent": (prod_inputs[2][1] if len(prod_inputs) > 2 else None),
        }
    report["float_weights_and_biases"] = weights

    # ------------------------------------------------- 4. float accuracy on both populations
    labels = np.array(labels)
    preds = np.array(predictions)
    acc = {}
    for name, mask in pop_mask.items():
        if not mask.sum():
            continue
        m = mask
        acc[name] = {"images": int(m.sum()),
                     "float_accuracy": float(np.mean(labels[m] == preds[m])),
                     "metrics": common.calculate_metrics(labels[m].tolist(), preds[m].tolist())}
    report["floating_point_pytorch_accuracy"] = {
        "mode": "FP32 PyTorch eval mode - NOT PPQ fake-quant, NOT ESP-DL integer inference",
        "by_population": acc}

    # ------------------------------------------------- 5. the question the step asks
    br = report["capture"]["branch_results"]
    verdict_lines = {}
    for key, rec in br.items():
        post = rec["post_relu"]
        q_now = rec["quantization_view_at_current_exponent"]
        q_a = rec["quantization_view_at_option_a_exponent"]
        verdict_lines[key] = {
            "genuinely_dead_in_float": bool(post["pct_zero"] == 100.0),
            "float_post_relu_pct_zero": post["pct_zero"],
            "float_pre_relu_pct_negative": rec["pre_relu"]["pct_negative"],
            "float_max_post_relu": post["max"],
            "lsb_at_current_exponent": 2.0 ** CURRENT_EXPONENT,
            "half_lsb_at_current_exponent": 0.5 * 2.0 ** CURRENT_EXPONENT,
            "pct_surviving_quantization_at_current_exponent": q_now["pct_encoding_nonzero"],
            "pct_surviving_quantization_at_option_a": q_a["pct_encoding_nonzero"],
            "max_abs_int8_code_at_current_exponent": q_now["max_abs_code"],
            "max_abs_int8_code_at_option_a": q_a["max_abs_code"],
            "reading": None,
        }
        v = verdict_lines[key]
        if v["genuinely_dead_in_float"]:
            v["reading"] = "the branch outputs nothing even in float; no exponent change can revive it."
        elif v["pct_surviving_quantization_at_current_exponent"] == 0.0:
            v["reading"] = ("the branch IS alive in float but every post-ReLU value is below half "
                            "an LSB at exponent -27, so the exported int8 tensor is all zeros; "
                            "the death is caused by the exponent, not by the network.")
        else:
            v["reading"] = ("some post-ReLU values already survive at -27, so the 'all-zero tensor' "
                            "premise needs re-checking.")

    # E07 isolation: name every artifact this step actually opened.
    opened = [str(CHECKPOINT), str(ONNX), str(common.SPLIT_MANIFEST), str(VAL_CSV),
              step1["container"]["analyzed_path"], str(STEP1_JSON)]
    report["provenance_hygiene"] = {
        "files_read": opened,
        "no_e07_artifact_was_read": not any("e07" in p.lower() for p in opened),
        "note": ("Every number in this step is measured from the production checkpoint, the "
                 "production ONNX or the production .espdl. No E07 artifact was opened. The only "
                 "file taken from phase7b_task3 is common.py, used as the architecture builder "
                 "and dataset loader - it contributes code, not measurements."),
    }
    fid = report["architecture_fidelity"]
    report["verdict"] = {
        "architecture_fidelity_ok": (fid["link_a_checkpoint_vs_onnx"]["problem_count"] == 0
                                     and fid["link_b_onnx_vs_artifact"]["problem_count"] == 0
                                     and load_err is None),
        "onnx_parity_ok": report["onnx_parity"]["max_abs_logit_difference"] < 1e-4,
        "branch_liveness": verdict_lines}
    report["runtime_seconds"] = round(time.time() - t0, 1)

    (OUT_DIR / "task76_step2_se_liveness.json").write_text(
        json.dumps(report, indent=2, default=str), encoding="utf-8")

    print(f"checkpoint epoch={meta['epoch']} val_acc={meta['val_acc']:.4f} "
          f"params={report['architecture_fidelity']['parameter_elements']:,}")
    print(f"architecture fidelity: checkpoint-vs-ONNX "
          f"{fid['link_a_checkpoint_vs_onnx']['exact_shape_and_value_matches']}/"
          f"{fid['link_a_checkpoint_vs_onnx']['tensors_checked']} exact (problems "
          f"{fid['link_a_checkpoint_vs_onnx']['problem_count']}), ONNX-vs-artifact "
          f"{fid['link_b_onnx_vs_artifact']['element_count_matches']}/"
          f"{fid['link_b_onnx_vs_artifact']['tensors_checked']} by size (problems "
          f"{fid['link_b_onnx_vs_artifact']['problem_count']}, of "
          f"{len(fb_shapes)} artifact initializers, "
          f"{fid['fused_weight_bias_tensors']} fused weight_bias)")
    print(f"onnx parity: max|d|={report['onnx_parity']['max_abs_logit_difference']:.3e} over {parity_n} images")
    print(f"images run: {len(val_all)} (leak-free subset: {int(pop_mask['leak_free_185'].sum())})")
    for key, rec in br.items():
        print(f"\n{key}  module={rec['module_path']}  channels={rec['channels']}")
        print(f"  pre-ReLU : min={rec['pre_relu']['min']:.6g} max={rec['pre_relu']['max']:.6g} "
              f"mean={rec['pre_relu']['mean']:.6g} std={rec['pre_relu']['std']:.6g} "
              f"zero={rec['pre_relu']['pct_zero']:.2f}% neg={rec['pre_relu']['pct_negative']:.2f}%")
        print(f"  post-ReLU: min={rec['post_relu']['min']:.6g} max={rec['post_relu']['max']:.6g} "
              f"mean={rec['post_relu']['mean']:.6g} std={rec['post_relu']['std']:.6g} "
              f"zero={rec['post_relu']['pct_zero']:.2f}%")
        q = rec["quantization_view_at_current_exponent"]
        qa = rec["quantization_view_at_option_a_exponent"]
        print(f"  at -27: {q['pct_encoding_nonzero']:.2f}% survive, max|code|={q['max_abs_code']}, "
              f"half-LSB={q['smallest_nonzero_float_that_survives']:.3e}")
        print(f"  Option A: survives={qa['pct_encoding_nonzero']:.2f}%, max|code|={qa['max_abs_code']}")
        print(f"  whole-branch-zero images: {rec['images_whole_branch_zero_after_relu']}/{rec['images']}")
        g = rec["gate_produced_by_this_branch"]
        print(f"  gate: constant across val={g['is_constant_across_the_validation_set']} "
              f"max per-channel std across images={g['max_across_image_std']:.3e} "
              f"gate std={g['gate_std']:.6g}")
    for key, v in verdict_lines.items():
        print(f"\n{key}: dead_in_float={v['genuinely_dead_in_float']}  {v['reading']}")
    print("\nFP accuracy:", {k: round(v["float_accuracy"], 4)
                             for k, v in report["floating_point_pytorch_accuracy"]["by_population"].items()})
    print(f"runtime={report['runtime_seconds']}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
