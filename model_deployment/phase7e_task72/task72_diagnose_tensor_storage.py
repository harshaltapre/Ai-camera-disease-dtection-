"""Task #72 diagnostic 3: what do the graph's parameter and activation tensors store?

task72_variants.py showed that flipping TensorQuantizationConfig.state to FP32 makes the
network *collapse* (17-25% accuracy) and blows the output range to +-550. Real float
weights cannot do that. The likelier explanation is that this graph's tensors carry
integer codes (ESP-DL deploy format), so "state = FP32" does not restore float precision
-- it hands the op raw integer codes. This probe settles it and decides whether the
weight-vs-activation split is measurable by ablation at all.
"""
import sys
from pathlib import Path

import numpy as np
import torch
from esp_ppq import QuantableOperation
from esp_ppq.core import QuantizationStates

sys.path.insert(0, str(Path(__file__).resolve().parent))
from task72_common import CHECKPOINT, load_graph  # noqa: E402

graph = load_graph()

print("[1] parameter tensors: are the stored values integers or floats?")
integer_like = 0
total = 0
examples = []
for op in graph.operations.values():
    if not isinstance(op, QuantableOperation):
        continue
    for i, var in enumerate(op.inputs):
        if not var.is_parameter or var.value is None:
            continue
        total += 1
        v = var.value.detach().cpu().numpy().astype(np.float64)
        is_int = bool(np.all(v == np.round(v)))
        integer_like += is_int
        if len(examples) < 6 or not is_int and len(examples) < 8:
            cfg = op.config.input_quantization_config[i]
            if cfg.scale is None:
                scale = None
            elif torch.is_tensor(cfg.scale):
                scale = float(np.asarray(cfg.scale.detach().cpu().numpy()).ravel()[0])
            else:
                scale = float(cfg.scale)
            if scale is None:
                resid, deq_note = float("nan"), "no scale"
            else:
                q = np.round(v / scale).astype(np.int64)
                deq = np.clip(q, cfg.quant_min or -128, cfg.quant_max or 127) * scale
                resid = float(np.abs(v - deq).max())
                deq_note = ""
            examples.append((var.name, str(cfg.state), is_int, float(v.min()),
                             float(v.max()), scale, resid))
for name, state, is_int, lo, hi, scale, resid in examples:
    print(f"  {name:<32} {state:<34} integer_valued={is_int} "
          f"stored[{lo:8.3f},{hi:8.3f}] scale={scale} max|stored-QD(stored)|={resid:.2e}")
print(f"  {integer_like}/{total} parameter tensors hold integer-valued numbers")

print("\n[2] do the stored parameter values match the trained checkpoint?")
sd = torch.load(CHECKPOINT, map_location="cpu", weights_only=False)["model_state_dict"]
params = {}
for op in graph.operations.values():
    if not isinstance(op, QuantableOperation):
        continue
    for var in op.inputs:
        if var.is_parameter and var.value is not None:
            params[var.name] = var.value.detach().cpu().numpy().astype(np.float64)
matched = 0
for name, arr in list(params.items())[:200]:
    if name in sd:
        ref = sd[name].detach().cpu().numpy().astype(np.float64)
        if ref.shape == arr.shape:
            matched += 1
            if matched <= 3:
                rel = np.abs(arr - ref).max() / (np.abs(ref).max() + 1e-12)
                print(f"  {name:<32} shapes match, max|stored-checkpoint|/max|ref| = "
                      f"{rel:.4f}")
print(f"  {matched}/{len(params)} graph params have a same-named checkpoint tensor "
      f"({len(sd)} in checkpoint)")

print("\n[3] what does the executor actually feed an op? (first conv, one forward)")
from esp_ppq.executor import QuantOPRuntimeHook, TorchExecutor  # noqa: E402
from task72_common import DATASET_ROOT, load_image  # noqa: E402

target = next(op for op in graph.operations.values()
              if isinstance(op, QuantableOperation) and op.type in ("Conv", "ConvInteger"))


class Probe(QuantOPRuntimeHook):
    def __init__(self, op):
        super().__init__(op)
        self.seen = []

    def pre_forward_hook(self, inputs, quant_inputs, quant_configs):
        a = np.asarray(inputs[0].detach().cpu().numpy(), dtype=np.float64).ravel()
        b = np.asarray(quant_inputs[0].detach().cpu().numpy(), dtype=np.float64).ravel()
        self.seen.append((float(np.abs(a).max()), float(np.abs(b).max()),
                          bool(np.all(a == np.round(a))), bool(np.all(b == np.round(b)))))
        return inputs


hook = Probe(target)
executor = TorchExecutor(graph=graph, device="cpu")
img = DATASET_ROOT / "val/Alternaria_Leaf/val_00082.jpg"
with torch.no_grad():
    executor.forward(load_image({"path": img}), hooks={target.name: hook})
for raw_max, q_max, raw_int, q_int in hook.seen[:1]:
    print(f"  op {target.name}: raw input max|v|={raw_max:.4f} integer_valued={raw_int}; "
          f"after executor quantization max|v|={q_max:.4f} integer_valued={q_int}")
