"""Task #72 step 1-2: reach the tensor immediately before final output quantization.

Method (no model change, no config mutation):
PPQ's TorchExecutor keeps the pre-quantisation result of every quantable op
(executor/torch.py:559 `fp_outputs = outputs`) and passes both the pre-quant and the
post-quant values to a QuantOPRuntimeHook (executor/torch.py:586-588). Returning the
post-quant list leaves execution exactly as it was, so one forward delivers
  * V1 -- the deployed final output (quantised + clamped), and
  * V2 -- the same graph's pre-clamp output,
for every image.

Three checks have to pass before V1/V2 mean anything:
  a) V1 reproduces the int8 column Task #67 recorded, all 185 x 5 values;
  b) V1 == clamp(floor(V2 / scale + 0.5)), i.e. the recorded int8 is produced from V2 by
     rounding plus clamping alone -- no hidden third step;
  c) a second pass reproduces the first, so the numbers are not run-order artifacts.
"""
import json
import sys
import time
from pathlib import Path

import numpy as np
import torch
from esp_ppq.executor import TorchExecutor

sys.path.insert(0, str(Path(__file__).resolve().parent))
from task72_common import (  # noqa: E402
    OUTPUT_EXPONENT, OUTPUT_SCALE, QUANT_MAX, QUANT_MIN, WORK, graph_input_evidence,
    load_graph, load_image, load_rows, make_capture_hook, output_tensor_evidence,
    preserve_snapshot, quantize_deployed,
)

OUT = WORK / "artifacts"


def run_pass(graph_factory, rows, label):
    """Forward every image once, capturing (pre-clamp, post-quant) at the final op."""
    graph = graph_factory()
    out_name = list(graph.outputs.keys())[0]
    op_name = graph.outputs[out_name].source_op.name
    hook = make_capture_hook(graph.operations[op_name])
    executor = TorchExecutor(graph=graph, device="cpu")
    pre = np.zeros((len(rows), 5), dtype=np.float64)
    post = np.zeros((len(rows), 5), dtype=np.float64)
    started = time.time()
    with torch.no_grad():
        for i, row in enumerate(rows):
            executor.forward(load_image({"path": row["image"]}),
                             output_names=[out_name], hooks={op_name: hook})
            pre[i], post[i] = hook.records[-1]
    print(f"  {label}: {len(rows)} images in {time.time() - started:.1f}s "
          f"(hook on {op_name})", flush=True)
    return pre, post, op_name


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    snapshot = preserve_snapshot()
    print("[0] artifact snapshot (all read-only):")
    for key, info in snapshot.items():
        print(f"  {key}: {info.get('sha256', '')[:16]}... "
              f"{info.get('bytes', '')}B", flush=True)
    assert snapshot["production_model_untouched"]["sha256"] == \
        snapshot["production_model_untouched"]["expected_sha256"], "production model changed!"

    rows = load_rows()
    print(f"\n[1] {len(rows)} held-out validation images from Task #67 CSV, same order",
          flush=True)

    graph = load_graph()
    evidence = output_tensor_evidence(graph)
    evidence["graph_input"] = graph_input_evidence(graph)
    print(f"\n[2] final op = {evidence['final_op_name']} ({evidence['final_op_type']}) "
          f"on {evidence['final_op_platform']}")
    oq = evidence["output_quantization_config"]
    print(f"    output TQC: state={oq['state']} activated_by_executor="
          f"{oq['state_is_activated_by_executor']}")
    print(f"    scale={oq['scale_values']} exponent={oq['exponent']} "
          f"offset={oq['offset_zero_point']} bits={oq['num_of_bits']} "
          f"range=[{oq['quant_min']}, {oq['quant_max']}]")
    print(f"    rounding={oq['rounding']} policy={oq['policy']}")
    print(f"    final op inputs: {evidence['final_op_input_vars']}")

    pre, post, op_name = run_pass(load_graph, rows, "pass 1")

    # ---- (a) does V1 reproduce Task #67's recorded int8? ----
    int8_from_hook = np.array([[int(round(v / OUTPUT_SCALE)) for v in row] for row in post])
    int8_recorded = np.array([row["int8_recorded"] for row in rows])
    a_match = int((int8_from_hook == int8_recorded).all(axis=1).sum())
    a_values = int((int8_from_hook == int8_recorded).sum())
    print(f"\n[3a] V1 vs Task #67 recorded int8: {a_values}/{int8_recorded.size} values, "
          f"{a_match}/{len(rows)} images identical")

    # ---- (b) is V1 exactly round+clamp of V2? ----
    rederived = np.array([quantize_deployed(row) for row in pre])
    b_values = int((rederived == int8_from_hook).sum())
    print(f"[3b] clamp(floor(V2/scale+0.5)) == V1 for {b_values}/{rederived.size} values")
    overflow = int(((pre < QUANT_MIN * OUTPUT_SCALE) | (pre > QUANT_MAX * OUTPUT_SCALE)).sum())
    imgs_overflow = int(((pre < QUANT_MIN * OUTPUT_SCALE)
                         | (pre > QUANT_MAX * OUTPUT_SCALE)).any(axis=1).sum())
    print(f"     V2 values outside the [-128,127] x scale window: {overflow}/{pre.size} "
          f"in {imgs_overflow}/{len(rows)} images")

    # ---- (c) determinism ----
    pre2, post2, _ = run_pass(load_graph, rows, "pass 2 (determinism)")
    c_ok = bool(np.array_equal(pre, pre2) and np.array_equal(post, post2))
    print(f"[3c] second pass identical: {c_ok} "
          f"(max |dPre| {np.abs(pre - pre2).max():.3e}, max |dPost| "
          f"{np.abs(post - post2).max():.3e})")

    print(f"\n[4] V2 pre-clamp range: [{pre.min():.4f}, {pre.max():.4f}]  "
          f"V1 range: [{post.min():.4f}, {post.max():.4f}]")
    print(f"    V2 percentiles 1/50/99: {np.round(np.percentile(pre, [1, 50, 99]), 3).tolist()}")

    np.savez_compressed(OUT / "preclamp_capture.npz",
                        pre_clamp=pre, deployed=post, int8=int8_from_hook,
                        int8_recorded=int8_recorded,
                        labels=np.array([r["true_label"] for r in rows]))
    report = {
        "artifact_snapshot": snapshot,
        "final_output_tensor_evidence": evidence,
        "verification": {
            "a_v1_matches_task67_csv": {"values": f"{a_values}/{int8_recorded.size}",
                                        "images": f"{a_match}/{len(rows)}",
                                        "identical": a_match == len(rows)},
            "b_v1_is_round_and_clamp_of_v2": {"values": f"{b_values}/{pre.size}",
                                              "identical": b_values == pre.size},
            "c_deterministic_second_pass": c_ok,
            "d_method": ("QuantOPRuntimeHook reads executor fp_outputs (pre-quant) and "
                         "outputs (post-quant) of the final op simultaneously; the hook "
                         "returns the post-quant list so execution is unmodified"),
        },
        "pre_clamp_stats": {
            "min": float(pre.min()), "max": float(pre.max()),
            "percentiles": {str(p): float(v) for p, v in
                            zip([1, 5, 50, 95, 99], np.percentile(pre, [1, 5, 50, 95, 99]))},
            "values_outside_int8_window": overflow,
            "images_with_any_value_outside_window": imgs_overflow,
            "window": [QUANT_MIN * OUTPUT_SCALE, QUANT_MAX * OUTPUT_SCALE],
        },
        "output_exponent": OUTPUT_EXPONENT,
        "output_scale": OUTPUT_SCALE,
        "n_images": len(rows),
    }
    (OUT / "preclamp_capture.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"\nwrote {OUT / 'preclamp_capture.npz'} and .json")
    ok = (a_match == len(rows)) and (b_values == pre.size) and c_ok
    print(f"ACCEPTANCE: {'PASS' if ok else 'FAIL'} -- "
          f"a={a_match == len(rows)} b={b_values == pre.size} c={c_ok}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
