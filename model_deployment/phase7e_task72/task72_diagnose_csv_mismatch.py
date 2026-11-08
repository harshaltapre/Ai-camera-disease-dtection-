"""Task #72 diagnostic: why does this run's V1 differ from Task #67's recorded int8?

19 of 185 images disagree on at least one of the five output values. Two explanations are
possible and they have very different consequences:
  (i) the graph or the harness is not the one Task #67 used; or
  (ii) the difference is float accumulation noise landing on a rounding boundary, i.e. the
      pre-clamp value sits within an epsilon of x.5 bins, so +/-1 LSB is all noise allows.
If (ii) holds, every delta is exactly 1 LSB and every mismatching value sits on a boundary.
If (i) holds, deltas are larger or boundary-free.
"""
import numpy as np
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from task72_common import OUTPUT_SCALE, WORK  # noqa: E402

ART = WORK / "artifacts"
cap = np.load(ART / "preclamp_capture.npz")
pre, int8_hook, int8_rec = cap["pre_clamp"], cap["int8"], cap["int8_recorded"]

delta = int8_hook - int8_rec
mismatch = delta != 0
print(f"values differing: {mismatch.sum()}/{mismatch.size}")
print(f"images affected:  {int(np.any(mismatch, axis=1).sum())}/185")
print(f"delta histogram:  {dict(zip(*np.unique(delta[mismatch], return_counts=True)))}")

# boundary test: how close is the pre-clamp value to a half-LSB rounding boundary?
scaled = pre / OUTPUT_SCALE
frac = scaled - np.floor(scaled)
dist_to_boundary = np.abs(frac - 0.5)
print(f"\npre-clamp distance to the nearest rounding boundary (in LSB units):")
print(f"  mismatching values: min {dist_to_boundary[mismatch].min():.3e} "
      f"median {np.median(dist_to_boundary[mismatch]):.3e} "
      f"max {dist_to_boundary[mismatch].max():.3e}")
print(f"  matching values   : min {dist_to_boundary[~mismatch].min():.3e} "
      f"median {np.median(dist_to_boundary[~mismatch]):.3e} "
      f"max {dist_to_boundary[~mismatch].max():.3e}")
within = dist_to_boundary[mismatch] < 1e-4
print(f"  mismatching values within 1e-4 LSB of a boundary: {int(within.sum())}/"
      f"{int(mismatch.sum())}")

# does the recorded int8 also lose the same argmax? i.e. does this change any prediction?
pred_hook = np.argmax(int8_hook, axis=1)
pred_rec = np.argmax(int8_rec, axis=1)
labels = cap["labels"]
print(f"\nprediction changes caused by the 19-image difference: "
      f"{int((pred_hook != pred_rec).sum())}/185")
print(f"accuracy  from this run's V1: {np.mean(pred_hook == labels) * 100:.2f}%")
print(f"accuracy  from Task #67 CSV : {np.mean(pred_rec == labels) * 100:.2f}%")

# thread-count sensitivity is exercised by task72_variants.py, which fixes
# torch.set_num_threads(1) before any forward so all variants share one accumulation order.
print("\ndiagnosis so far:",
      "1 LSB everywhere" if np.all(np.abs(delta[mismatch]) == 1) else "larger deltas present")

# Is a flip of this size inside what float accumulation order can move? Compare the
# distance-to-boundary with the float32 ulp of the pre-clamp value itself.
mags = np.abs(pre[mismatch])
ulp = np.spacing(mags.astype(np.float32)).astype(np.float64)
dist_abs = dist_to_boundary[mismatch] * OUTPUT_SCALE
print(f"\nmismatching values: |v| {mags.min():.3f}..{mags.max():.3f}")
print(f"  distance to boundary: {dist_abs.min():.3e}..{dist_abs.max():.3e} absolute")
print(f"  float32 ulp at v    : {ulp.min():.3e}..{ulp.max():.3e}")
print(f"  dist/ulp: min {np.min(dist_abs / ulp):.2f} median {np.median(dist_abs / ulp):.2f} "
      f"max {np.max(dist_abs / ulp):.2f}")

# Decisive test: change only the accumulation order (BLAS thread count) and see whether
# values move by ~1e-6 and LSBs flip. If yes, the CSV divergence is ordering noise.
import torch  # noqa: E402
from task72_common import load_graph, load_image, load_rows, make_capture_hook  # noqa: E402
from esp_ppq.executor import TorchExecutor  # noqa: E402


def pass_with_threads(n_threads):
    torch.set_num_threads(n_threads)
    rows = load_rows()
    graph = load_graph()
    out_name = list(graph.outputs.keys())[0]
    op_name = graph.outputs[out_name].source_op.name
    hook = make_capture_hook(graph.operations[op_name])
    executor = TorchExecutor(graph=graph, device="cpu")
    pre_out = np.zeros((len(rows), 5), dtype=np.float64)
    post_out = np.zeros((len(rows), 5), dtype=np.float64)
    with torch.no_grad():
        for i, row in enumerate(rows):
            executor.forward(load_image({"path": row["image"]}),
                             output_names=[out_name], hooks={op_name: hook})
            pre_out[i], post_out[i] = hook.records[-1]
    return pre_out, post_out


print(f"\n[accumulation-order test] torch.get_num_threads() default = "
      f"{torch.get_num_threads()}")
pre_1t, post_1t = pass_with_threads(1)
pre_mt, post_mt = pass_with_threads(8)
int8_1t = np.array([[int(round(v / OUTPUT_SCALE)) for v in row] for row in post_1t])
int8_mt = np.array([[int(round(v / OUTPUT_SCALE)) for v in row] for row in post_mt])
print(f"  1-thread vs 8-thread: pre-clamp max abs diff "
      f"{np.abs(pre_1t - pre_mt).max():.3e}, "
      f"int8 values differing {int((int8_1t != int8_mt).sum())}/925, "
      f"images affected {int(np.any(int8_1t != int8_mt, axis=1).sum())}/185")
print(f"  1-thread vs this-run(default): differing "
      f"{int((int8_1t != int8_hook).sum())}/925")
print(f"  8-thread vs Task #67 CSV      : differing {int((int8_mt != int8_rec).sum())}/925")
print(f"  1-thread vs Task #67 CSV      : differing {int((int8_1t != int8_rec).sum())}/925")
print(f"  accuracy 1-thread {np.mean(np.argmax(int8_1t, 1) == labels) * 100:.2f}%, "
      f"8-thread {np.mean(np.argmax(int8_mt, 1) == labels) * 100:.2f}%")
