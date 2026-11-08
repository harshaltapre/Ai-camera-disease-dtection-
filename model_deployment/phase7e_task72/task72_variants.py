"""Task #72 step 3: the variant matrix that separates the causes of the accuracy loss.

For each variant the hook records the raw output of the final Gemm BEFORE final output
quantisation ("head float") and the value the deployed path produces after it ("head int8").
Internals are changed by flipping TensorQuantizationConfig.state to FP32 on a freshly
loaded copy of the retained graph; the executor consults that state for every tensor it
quantises (executor/torch.py:654, core/quant.py:438 -- only ACTIVATED and PASSIVE are
applied), and no parameter in this graph is BAKED, so the switch is a real ablation rather
than a cosmetic one.

Variants
  A_deployed        nothing changed                      -> the shipped network
  B_weights_fp32    parameter configs off, activations int8 -> weight quantisation alone
  C_activations_fp32 activation configs off, weights int8  -> activation quantisation alone
  D_all_fp32        everything off except nothing          -> the graph as pure float
  F_float_torch     the PyTorch checkpoint the ONNX came from

Estimates vs measurements: A/B/C/D are the same retained graph executed under different
config states, so their differences are measured ablations. ESP-DL's integer kernels on the
device are NOT part of any number here.
"""
import json
import sys
import time
from pathlib import Path

import numpy as np
import torch
from esp_ppq import QuantableOperation
from esp_ppq.core import QuantizationStates
from esp_ppq.executor import TorchExecutor

sys.path.insert(0, str(Path(__file__).resolve().parent))
from task72_common import (  # noqa: E402
    CLASS_NAMES, NUM_CLASSES, OUTPUT_SCALE, WORK, argmax_low_first, load_graph,
    load_image, load_rows, make_capture_hook, metrics, quantize_deployed,
)

ART = WORK / "artifacts"
ROWS = 5


def final_op(graph):
    out_name = list(graph.outputs.keys())[0]
    return out_name, graph.outputs[out_name].source_op.name


def set_states(graph, weights=None, activations=None, keep_final_output=False):
    """Turn fake-quantisation off for the selected classes of configs."""
    out_name, last_op = final_op(graph)
    counts = {"weights": 0, "activations": 0, "untouched": 0}
    for op in graph.operations.values():
        if not isinstance(op, QuantableOperation):
            continue
        for i, var in enumerate(op.inputs):
            cfg = op.config.input_quantization_config[i]
            if cfg.state not in (QuantizationStates.ACTIVATED, QuantizationStates.PASSIVE):
                counts["untouched"] += 1
                continue
            if var.is_parameter:
                if weights == "fp32":
                    cfg.state = QuantizationStates.FP32
                    counts["weights"] += 1
            else:
                if activations == "fp32":
                    cfg.state = QuantizationStates.FP32
                    counts["activations"] += 1
        for j, cfg in enumerate(op.config.output_quantization_config):
            is_final = (op.name == last_op and j == 0)
            if cfg.state not in (QuantizationStates.ACTIVATED, QuantizationStates.PASSIVE):
                counts["untouched"] += 1
                continue
            if is_final and keep_final_output:
                continue
            if activations == "fp32":
                cfg.state = QuantizationStates.FP32
                counts["activations"] += 1
    return counts


def run_variant(name, rows, mutate):
    graph = load_graph()
    counts = mutate(graph) if mutate else {"weights": 0, "activations": 0, "untouched": 0}
    out_name, op_name = final_op(graph)
    hook = make_capture_hook(graph.operations[op_name])
    executor = TorchExecutor(graph=graph, device="cpu")
    pre = np.zeros((len(rows), ROWS), dtype=np.float64)
    post = np.zeros((len(rows), ROWS), dtype=np.float64)
    started = time.time()
    with torch.no_grad():
        for i, row in enumerate(rows):
            executor.forward(load_image({"path": row["image"]}),
                             output_names=[out_name], hooks={op_name: hook})
            pre[i], post[i] = hook.records[-1]
    print(f"  {name:<20} {len(rows)} imgs {time.time() - started:5.1f}s  "
          f"mutated={counts}  pre range [{pre.min():7.3f}, {pre.max():7.3f}]", flush=True)
    return pre, post


def float_torch(rows):
    from common import load_pytorch_model
    model, meta = load_pytorch_model()
    out = np.zeros((len(rows), ROWS), dtype=np.float64)
    with torch.no_grad():
        for i, row in enumerate(rows):
            out[i] = model(load_image({"path": row["image"]})).numpy().ravel()
    print(f"  {'F_float_torch':<20} {len(rows)} imgs   checkpoint "
          f"epoch={meta['epoch']} val_acc={meta['val_acc']:.4f}", flush=True)
    return out, meta


def head_metrics(pre, labels, tag, out):
    """Two decision points from the same pre-output-quantisation tensor."""
    float_pred = np.array([argmax_low_first(r) for r in pre])
    int8 = np.array([quantize_deployed(r) for r in pre])
    int8_pred = np.array([argmax_low_first(r) for r in int8])
    margins = np.sort(pre, axis=1)[:, -1] - np.sort(pre, axis=1)[:, -2]
    tied = np.array([np.sum(r == r.max()) > 1 for r in int8])
    clipped = ((pre < -128 * OUTPUT_SCALE) | (pre > 127 * OUTPUT_SCALE))
    entry = {
        "variant": tag,
        "float_head": metrics(labels, float_pred),
        "int8_head": metrics(labels, int8_pred),
        "top1_top2_margin_float": {
            "min": float(margins.min()), "median": float(np.median(margins)),
            "mean": float(margins.mean()), "max": float(margins.max()),
            "n_below_one_lsb": int((margins < OUTPUT_SCALE).sum()),
        },
        "values_clipped_by_output": int(clipped.sum()),
        "images_with_any_clip": int(clipped.any(axis=1).sum()),
        "tied_int8_predictions": int(tied.sum()),
        "tied_float_predictions": int(np.sum(np.array(
            [np.sum(r == r.max()) > 1 for r in pre]))),
        "float_pred": float_pred.tolist(),
        "int8_pred": int8_pred.tolist(),
        "int8_values": int8.tolist(),
        "pre_clamp": [
            [round(float(v), 6) for v in row] for row in pre
        ],
    }
    out[tag] = entry
    print(f"    {tag:<20} float-head acc {entry['float_head']['accuracy'] * 100:6.2f}%  "
          f"int8-head acc {entry['int8_head']['accuracy'] * 100:6.2f}%  "
          f"ties {entry['tied_int8_predictions']:>3}  "
          f"clipped {entry['values_clipped_by_output']:>4}/{pre.size}", flush=True)
    return entry


def main():
    rows = load_rows()
    labels = np.array([r["true_label"] for r in rows])
    results = {}

    print("[1] graph variants (retained Task #67 graph copy, config-state ablations):",
          flush=True)
    captures = {}
    for name, mutate in (
        ("A_deployed", None),
        ("B_weights_fp32", lambda g: set_states(g, weights="fp32", keep_final_output=True)),
        ("C_activations_fp32",
         lambda g: set_states(g, activations="fp32", keep_final_output=True)),
        ("D_all_fp32",
         lambda g: set_states(g, weights="fp32", activations="fp32",
                              keep_final_output=True)),
    ):
        pre, post = run_variant(name, rows, mutate)
        captures[name] = (pre, post)
        entry = head_metrics(pre, labels, name, results)
        if name == "A_deployed":
            entry["v1_equals_post_quant"] = bool(
                np.array_equal(entry["int8_values"],
                               np.array([[int(round(v / OUTPUT_SCALE)) for v in r]
                                         for r in post])))

    print("\n[2] float reference:", flush=True)
    pre_f, meta = float_torch(rows)
    f_entry = head_metrics(pre_f, labels, "F_float_torch", results)
    f_entry["note"] = ("the float checkpoint; quantize-deployed column is shown only to "
                       "make the same arithmetic comparable, it is not the shipped model")

    # A's post-quant int8 must agree with the CSV within the recorded-vs-measured tolerance
    cap = np.load(ART / "preclamp_capture.npz")
    results["A_deployed"]["matches_step1_capture"] = bool(
        np.array_equal(captures["A_deployed"][0], cap["pre_clamp"]))
    results["A_deployed"]["vs_task67_recorded_int8"] = {
        "values_differing": int((np.array(results["A_deployed"]["int8_values"])
                                 != cap["int8_recorded"]).sum()),
        "images_differing": int(np.any(np.array(results["A_deployed"]["int8_values"])
                                       != cap["int8_recorded"], axis=1).sum()),
        "predictions_changed": int((np.array(results["A_deployed"]["int8_pred"])
                                    != np.argmax(cap["int8_recorded"], axis=1)).sum()),
    }

    # classification changes between decision points
    base = np.array(results["A_deployed"]["int8_pred"])
    changes = {}
    for tag in results:
        if tag == "A_deployed":
            continue
        changes[f"{tag}_int8_head_vs_deployed"] = int(
            (np.array(results[tag]["int8_pred"]) != base).sum())
        changes[f"{tag}_float_head_vs_own_int8_head"] = int(
            (np.array(results[tag]["float_pred"])
             != np.array(results[tag]["int8_pred"])).sum())
    results["prediction_changes"] = changes
    print("\n[3] prediction changes:", flush=True)
    for k, v in changes.items():
        print(f"  {k:<45} {v}/185")

    # per-image CSV
    import csv
    with (WORK / "task72_per_image_comparison.csv").open("w", newline="",
                                                         encoding="utf-8") as handle:
        writer = csv.writer(handle)
        head = ["filename", "true_label", "true_class"]
        for tag in ["A_deployed", "B_weights_fp32", "C_activations_fp32",
                    "D_all_fp32", "F_float_torch"]:
            head += [f"{tag}_pre_clamp", f"{tag}_int8", f"{tag}_pred_floathead",
                     f"{tag}_pred_int8head", f"{tag}_margin_float", f"{tag}_n_clipped",
                     f"{tag}_int8_tied"]
        writer.writerow(head)
        for i, row in enumerate(rows):
            line = [row["filename"], row["true_label"], row["true_class"]]
            for tag in ["A_deployed", "B_weights_fp32", "C_activations_fp32",
                        "D_all_fp32", "F_float_torch"]:
                e = results[tag]
                line += [
                    " ".join(f"{v:.6f}" for v in e["pre_clamp"][i]),
                    " ".join(str(v) for v in e["int8_values"][i]),
                    CLASS_NAMES[e["float_pred"][i]], CLASS_NAMES[e["int8_pred"][i]],
                    round(float(np.sort(e["pre_clamp"][i])[-1]
                                - np.sort(e["pre_clamp"][i])[-2]), 6),
                    sum(1 for v in e["pre_clamp"][i]
                        if v < -128 * OUTPUT_SCALE or v > 127 * OUTPUT_SCALE),
                    e["int8_values"][i].count(max(e["int8_values"][i])) > 1,
                ]
            writer.writerow(line)
    print(f"\nwrote {WORK / 'task72_per_image_comparison.csv'}")

    # strip per-image arrays from the aggregate json to keep it readable
    aggregates = {k: {kk: vv for kk, vv in v.items()
                      if kk not in ("float_pred", "int8_pred", "int8_values", "pre_clamp")}
                  for k, v in results.items()}
    aggregates["_meta"] = {"checkpoint": meta, "n_images": len(rows),
                           "class_names": CLASS_NAMES,
                           "output_scale": OUTPUT_SCALE,
                           "definitions": {
                               "float_head": "argmax of the final Gemm output before "
                                             "final output quantisation (pre-clamp)",
                               "int8_head": "argmax after clamp(round-half-up(v/2^-6))"}}
    (ART / "variant_metrics.json").write_text(json.dumps(aggregates, indent=2),
                                              encoding="utf-8")
    (ART / "variant_per_image.json").write_text(json.dumps(
        {k: {kk: vv for kk, vv in v.items() if kk in
             ("float_pred", "int8_pred", "int8_values", "pre_clamp")}
         for k, v in results.items()}, indent=2), encoding="utf-8")
    print(f"wrote {ART / 'variant_metrics.json'}")


if __name__ == "__main__":
    sys.exit(main())
