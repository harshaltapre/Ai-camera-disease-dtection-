"""Task #72 diagnostic 2: reproduce Task #67's exact harness shape.

phase1_evaluate_pc.py builds TorchExecutor on the SAME graph object twice (lines 107 and
118). TorchExecutor.__init__ calls self.deploy() (executor/torch.py:298), which runs
GraphDeployCommand over the graph -- so the retained CSV may come from a graph deployed
twice, while a single-deploy run is a different numerical state.

Thread-count noise was already ruled out: 1-thread vs 8-thread gave 0/925 differing values,
bit-identical. If this script's double-deploy pass reproduces the CSV's 19 divergent
values, the divergence is explained by harness shape, not by a different model.
"""
import pickle
import sys
from pathlib import Path

import numpy as np
import torch
from esp_ppq.executor import TorchExecutor

sys.path.insert(0, str(Path(__file__).resolve().parent))
from task72_common import (  # noqa: E402
    GRAPH_COPY, OUTPUT_SCALE, SOURCE_GRAPH, WORK, load_image, load_rows,
    make_capture_hook, restore_graph_links,
)

ART = WORK / "artifacts"


def run(graph, executor, rows, hook):
    out_name = list(graph.outputs.keys())[0]
    op_name = graph.outputs[out_name].source_op.name
    post = np.zeros((len(rows), 5), dtype=np.float64)
    pre = np.zeros((len(rows), 5), dtype=np.float64)
    with torch.no_grad():
        for i, row in enumerate(rows):
            executor.forward(load_image({"path": row["image"]}),
                             output_names=[out_name], hooks={op_name: hook})
            pre[i], post[i] = hook.records[-1]
    return pre, post


def main():
    rows = load_rows()
    cap = np.load(ART / "preclamp_capture.npz")
    int8_rec = cap["int8_recorded"]
    int8_single = cap["int8"]
    labels = cap["labels"]

    # exactly how phase1_evaluate_pc.py did it: one graph object, two executors
    with open(GRAPH_COPY, "rb") as handle:
        graph = restore_graph_links(pickle.load(handle))
    out_name = list(graph.outputs.keys())[0]
    op_name = graph.outputs[out_name].source_op.name
    _first = TorchExecutor(graph=graph, device="cpu")          # deploy #1
    hook = make_capture_hook(graph.operations[op_name])
    second = TorchExecutor(graph=graph, device="cpu")          # deploy #2, the one used
    print(f"graph deployed twice (executor #2 used), op={op_name}", flush=True)
    pre2, post2 = run(graph, second, rows, hook)
    int8_double = np.array([[int(round(v / OUTPUT_SCALE)) for v in r] for r in post2])

    d = int8_double != int8_rec
    print(f"double-deploy vs Task #67 CSV : differing {int(d.sum())}/925 values, "
          f"{int(np.any(d, axis=1).sum())}/185 images")
    d2 = int8_double != int8_single
    print(f"double-deploy vs single-deploy: differing {int(d2.sum())}/925 values, "
          f"{int(np.any(d2, axis=1).sum())}/185 images")
    print(f"pre-clamp max |double - single| = {np.abs(pre2 - cap['pre_clamp']).max():.3e}")
    pred = np.argmax(int8_double, axis=1)
    print(f"accuracy double-deploy: {np.mean(pred == labels) * 100:.2f}%")

    # do the same 19 images move?
    which_rec = set(np.nonzero(np.any(int8_single != int8_rec, axis=1))[0].tolist())
    which_dbl = set(np.nonzero(np.any(d, axis=1))[0].tolist())
    print(f"images diverging from CSV under single-deploy: {len(which_rec)}, "
          f"under double-deploy: {len(which_dbl)}, overlap {len(which_rec & which_dbl)}")

    # are the parameter tensors themselves different after a second deploy?
    diffs = []
    fresh = load_fresh_graph()
    for name, op in fresh.operations.items():
        for var in op.inputs:
            if var.is_parameter and var.value is not None:
                other = graph.operations[name].inputs[op.inputs.index(var)]
                if other.value is not None:
                    diffs.append(float(np.abs(
                        var.value.detach().cpu().numpy().astype(np.float64)
                        - other.value.detach().cpu().numpy().astype(np.float64)).max()))
    diffs = np.array(diffs)
    print(f"\nparameter tensors differing after deploy x2: "
          f"{int((diffs > 0).sum())}/{len(diffs)} tensors, "
          f"max abs diff {diffs.max():.3e}, mean {diffs.mean():.3e}")
    return 0


def load_fresh_graph():
    with open(GRAPH_COPY, "rb") as handle:
        return restore_graph_links(pickle.load(handle))


if __name__ == "__main__":
    sys.exit(main())
