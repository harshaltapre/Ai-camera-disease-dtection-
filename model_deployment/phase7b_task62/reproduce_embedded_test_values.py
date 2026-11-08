"""Task 62 (6): reproduce the test tensors embedded in E01_shift_fixed.espdl.

Model::test() failed on hardware (channel 0: ground truth 127 vs infer -2), so the
first question is whether the exporter and the PC-side emulator agree with each
other on that exact tensor. If they do, the embedded pair is a byte-exact,
preprocessing-free parity vector and the device is the only outlier.

Checks, in order:
  1. byte-exact reproduction of the embedded test input from
     fix_e01_shifts.py's own pipeline (val[0] -> PPQ quantize -> NHWC permute),
     plus the round-half-up staging convention used for the SD parity bins;
  2. PPQ fake-quant output for that input, quantized the way the exporter
     quantizes test outputs, compared to the embedded ground truth;
  3. PPQ output when fed the dequantized embedded INT8 (the same input the device
     sees), compared to the embedded ground truth and to the device S5 vector.

Writes only evidence into this folder. Reads the model; changes nothing.
"""

import hashlib
import json
import pickle
import struct
import sys
from pathlib import Path

import numpy as np
import torch

ROOT = Path(r"D:\Student Projects\Plant_Disease_Identifier -loacal")
sys.path.insert(0, str(ROOT / "model_deployment" / "phase7b_task3"))

from common import (  # noqa: E402
    load_image,
    manifest_samples,
    restore_graph_links,
    set_deterministic,
)

from esp_ppq.executor import TorchExecutor  # noqa: E402
from esp_ppq.parser.espdl.FlatBuffers.Dl.Model import Model  # noqa: E402
from esp_ppq.quantization.qfunction.linear import PPQLinearQuant_toInt  # noqa: E402

MODEL = ROOT / "model_deployment/phase7b_task3b/E01_shift_fixed/candidate.espdl"
GRAPH = ROOT / "model_deployment/phase7b_task3b/E01_shift_fixed/graph.pkl"
OUT_DIR = Path(__file__).resolve().parent

# Hardware evidence from firmware/esp32/espdl_diag_61/diag_61_run1.log (lines 189-193).
DEVICE_S5_INFER = [-2, 127, -128, -128, -3]
DEVICE_S5_GT_LOGGED = [127, -57, -128, -105, -56]


def embedded_test_tensors(path):
    data = path.read_bytes()
    assert data[:4] == b"EDL2", data[:4]
    mode, size = struct.unpack_from("<II", data, 4)
    assert mode == 0, f"encrypted model ({mode}) is not handled"
    graph = Model.GetRootAs(data, 16).Graph()
    tensors = {}
    for key, getter in (("input", graph.TestInputsValue), ("output", graph.TestOutputsValue)):
        t = getter(0)
        raw = bytearray()
        for i in range(t.RawDataLength()):
            raw.extend(t.RawData(i).Bytes())
        tensors[key] = {
            "name": t.Name().decode(),
            "dims": [t.Dims(i) for i in range(t.DimsLength())],
            "bytes": bytes(raw),
            "sha256": hashlib.sha256(bytes(raw)).hexdigest(),
        }
    return graph, tensors


def var_config(graph, var, is_input):
    """Mirror what QuantVariableToIntPattern registers: the config bound to the
    variable by its adjacent operation."""
    if is_input:
        return var.dest_ops[0].config.input_quantization_config[0]
    return var.source_op.config.output_quantization_config[0]


def quant_int(tensor, config):
    q = PPQLinearQuant_toInt(tensor, config)
    return q.detach().cpu().numpy()


def main():
    set_deterministic(0)
    report = {"task": "Phase7B Task 62 (6): embedded test-value reproduction",
              "model": str(MODEL), "model_sha256": hashlib.sha256(MODEL.read_bytes()).hexdigest()}

    fbs_graph, emb = embedded_test_tensors(MODEL)
    n_elem = int(np.prod(emb["input"]["dims"]))
    emb_in = np.frombuffer(emb["input"]["bytes"][:n_elem], dtype=np.int8)
    emb_out_raw = np.frombuffer(emb["output"]["bytes"][:5], dtype=np.int8)
    print("=" * 78)
    print("EMBEDDED TEST TENSORS")
    print("=" * 78)
    for key, value in emb.items():
        print(f"  {key:6s} name={value['name']!r} dims={value['dims']} "
              f"raw={len(value['bytes'])} B sha256={value['sha256'][:16]}...")
    print(f"  embedded output int8[:5] = {emb_out_raw.tolist()}")
    print(f"  logged device GT          = {DEVICE_S5_GT_LOGGED}")
    print(f"  logged device S5 infer    = {DEVICE_S5_INFER}")
    report["embedded"] = {
        "input_name": emb["input"]["name"], "input_dims": emb["input"]["dims"],
        "input_sha256": emb["input"]["sha256"], "input_bytes": len(emb["input"]["bytes"]),
        "output_int8": emb_out_raw.tolist(),
        "output_matches_logged_gt": emb_out_raw.tolist() == DEVICE_S5_GT_LOGGED,
    }

    with open(GRAPH, "rb") as f:
        graph = restore_graph_links(pickle.load(f))
    in_var = list(graph.inputs.values())[0]
    out_var = list(graph.outputs.values())[0]
    in_cfg = var_config(graph, in_var, True)
    out_cfg = var_config(graph, out_var, False)
    in_scale = float(np.asarray(in_cfg.scale.detach().cpu()).ravel()[0])
    out_scale = float(np.asarray(out_cfg.scale.detach().cpu()).ravel()[0])
    print(f"\n  graph input '{in_var.name}' scale={in_scale} exp={int(round(np.log2(in_scale)))}")
    print(f"  graph output '{out_var.name}' scale={out_scale} exp={int(round(np.log2(out_scale)))}")
    report["graph"] = {"input_name": in_var.name, "input_scale": in_scale,
                       "output_name": out_var.name, "output_scale": out_scale,
                       "n_nodes": len(graph.operations)}

    # ---- 1. which image is the embedded input? --------------------------------
    print("\n" + "=" * 78)
    print("[1] IDENTITY OF THE EMBEDDED TEST INPUT")
    print("=" * 78)
    val = manifest_samples("val")
    print(f"  fix_e01_shifts.py used manifest_samples('val')[0] = {val[0]['filename']}")
    identity = None
    for idx, sample in enumerate(val):
        x = load_image(sample)
        q_ppq = quant_int(x, in_cfg)                       # NCHW int8, PPQ rounding
        nhwc_ppq = np.transpose(q_ppq[0], (1, 2, 0)).astype(np.int8)
        q_up = np.floor(x.numpy() * (1.0 / in_scale) + 0.5).clip(-128, 127).astype(np.int8)
        nhwc_up = np.transpose(q_up[0], (1, 2, 0)).astype(np.int8)
        eq_ppq = bool((nhwc_ppq.reshape(-1) == emb_in).all())
        eq_up = bool((nhwc_up.reshape(-1) == emb_in).all())
        if eq_ppq or eq_up or idx == 0:
            same = int((nhwc_ppq.reshape(-1) == emb_in).sum())
            print(f"  val[{idx}] {sample['filename']}: PPQ-round byte-exact={eq_ppq} "
                  f"half-up byte-exact={eq_up} (PPQ identical bytes {same}/{n_elem})")
        if eq_ppq or eq_up:
            identity = {"index": idx, "filename": sample["filename"], "class_name": sample["class_name"],
                        "true_label": sample["label"], "convention": "ppq_half_even" if eq_ppq else "half_up"}
            break
    print(f"  -> identified as: {identity}")
    report["input_identity"] = identity
    if identity is None:
        print("  !! no val image reproduces the embedded input under either rounding convention")

    executor = TorchExecutor(graph=graph, device="cpu")

    def run_pc(x):
        with torch.no_grad():
            logits = executor.forward(x, output_names=["output"])[0].detach().cpu().numpy().ravel()
        flat = torch.from_numpy(logits.astype(np.float32))
        return logits, [int(v) for v in quant_int(flat, out_cfg).ravel()]

    # ---- 2. does PPQ reproduce the embedded ground truth? --------------------
    print("\n" + "=" * 78)
    print("[2] PPQ EMULATION vs THE EMBEDDED GROUND TRUTH (exporter self-consistency)")
    print("=" * 78)
    if identity:
        x = load_image(val[identity["index"]])
    else:
        x = torch.from_numpy(emb_in.reshape(224, 224, 3).transpose(2, 0, 1)[np.newaxis].astype(np.float32) * in_scale)
    logits_float, raw_ppq = run_pc(x)
    print(f"  PC float logits   : {[round(float(v), 4) for v in logits_float]}")
    print(f"  PC quantized int8 : {raw_ppq}")
    print(f"  embedded GT int8  : {emb_out_raw.tolist()}")
    print(f"  agreement         : {raw_ppq == emb_out_raw.tolist()}   "
          f"(max |diff| = {max(abs(a - b) for a, b in zip(raw_ppq, emb_out_raw.tolist())) if raw_ppq != emb_out_raw.tolist() else 0})")
    report["exporter_self_consistency"] = {"pc_int8": raw_ppq, "gt_int8": emb_out_raw.tolist(),
                                           "agree": raw_ppq == emb_out_raw.tolist(),
                                           "pc_logits_float": [float(v) for v in logits_float]}

    # ---- 3. PPQ fed exactly the embedded INT8 bytes ---------------------------
    print("\n" + "=" * 78)
    print("[3] PPQ ON THE EXACT EMBEDDED INT8 (the same bytes the device consumed)")
    print("=" * 78)
    deq_nhwc = emb_in.reshape(224, 224, 3).astype(np.float32) * in_scale
    x_exact = torch.from_numpy(deq_nhwc.transpose(2, 0, 1)[np.newaxis].copy())
    logits_exact, raw_exact = run_pc(x_exact)
    print(f"  input int8 range  : [{emb_in.min()}, {emb_in.max()}]  (limits [-128, 127])")
    print(f"  input saturation  : {np.count_nonzero(emb_in == -128) + np.count_nonzero(emb_in == 127)} "
          f"of {n_elem} bytes at a clamp")
    print(f"  PC float logits   : {[round(float(v), 4) for v in logits_exact]}")
    print(f"  PC quantized int8 : {raw_exact}")
    print(f"  embedded GT int8  : {emb_out_raw.tolist()}")
    print(f"  device S5 infer   : {DEVICE_S5_INFER}")
    dev_delta = [a - b for a, b in zip(DEVICE_S5_INFER, emb_out_raw.tolist())]
    pc_delta = [a - b for a, b in zip(raw_exact, emb_out_raw.tolist())]
    print(f"  PC vs GT  delta   : {pc_delta}  (argmax PC={int(np.argmax(raw_exact))}, GT={int(np.argmax(emb_out_raw.tolist()))})")
    print(f"  device vs GT delta: {dev_delta}  (argmax device={int(np.argmax(DEVICE_S5_INFER))})")
    report["device_parity_on_embedded"] = {
        "pc_int8_from_exact_bytes": raw_exact,
        "pc_logits_float": [float(v) for v in logits_exact],
        "device_s5_int8": DEVICE_S5_INFER,
        "embedded_gt_int8": emb_out_raw.tolist(),
        "pc_vs_gt_delta": pc_delta,
        "device_vs_gt_delta": dev_delta,
        "device_vs_pc_total_abs_diff": int(sum(abs(a - b) for a, b in zip(DEVICE_S5_INFER, raw_exact))),
        "input_saturated_bytes": int(np.count_nonzero(emb_in == -128) + np.count_nonzero(emb_in == 127)),
        "input_elements": n_elem,
    }

    out_path = OUT_DIR / "task62_embedded_testvalue_repro.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, default=str)
    print(f"\n  report -> {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
