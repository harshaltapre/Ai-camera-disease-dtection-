"""Task 82 shared helpers: isolated PTQ candidate build + audit.

Never touches production artifacts. All outputs go under model_deployment/phase7h_task82/.
"""
import json
import math
import pickle
import shutil
import sys
from pathlib import Path

import numpy as np
import onnx
from onnx import numpy_helper
import torch

ROOT = Path(__file__).resolve().parents[2]
TASK_DIR = ROOT / "model_deployment" / "phase7h_task82"
sys.path.insert(0, str(ROOT / "model_deployment" / "phase7b_task3"))
import common as c  # noqa: E402

import esp_ppq.lib as PFL  # noqa: E402
from esp_ppq.api import espdl_quantize_onnx  # noqa: E402
from esp_ppq.api.setting import QuantizationSettingFactory  # noqa: E402
from esp_ppq.core import QuantizationVisibility, TargetPlatform  # noqa: E402
from esp_ppq.executor import TorchExecutor  # noqa: E402
from esp_ppq.quantization.optim import PassiveParameterQuantizePass  # noqa: E402

SOURCE_ONNX_SHA = "418a30abb08d4d0b6cacb133510cc63f4b5fcbf7021a02093d1e9c747d1154f5"
DEAD_SE = [("node_conv2d_2", "node_relu_1", "node_conv2d_3"),
           ("node_conv2d_13", "node_relu_6", "node_conv2d_14")]
ALL_SE = {f"node_conv2d_{i}" for i in (2, 3, 13, 14, 18, 19, 23, 24, 28, 29, 33, 34, 38, 39, 43, 44, 48, 49)}


# ---------------------------------------------------------------- ONNX prep
def prepare_working_onnx(out_path: Path, eq508: bool) -> dict:
    """Copy the source ONNX (hash-verified) and optionally apply an exact FP32
    channel rescale across node_Conv_508 -> ReLU -> (SE Mul / ReduceMean) ->
    node_Conv_510 / node_conv2d_2.

    Exactness: ReLU(z/s) = ReLU(z)/s for s>0; ReduceMean and the per-channel SE
    multiply are linear per channel, so scaling Conv_508 out-channel c (W,b) by 1/s
    and the input-channel c of Conv_510 and conv2d_2 by s leaves FP32 outputs
    unchanged. (The SE gate itself is computed from conv2d_2's output, which is
    unchanged because its input-channel weights absorb s.)
    """
    assert c.sha256(c.ONNX) == SOURCE_ONNX_SHA, "source ONNX hash mismatch"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(c.ONNX, out_path)
    info = {"eq508": eq508}
    if not eq508:
        return info
    model = onnx.load(str(out_path))
    nodes = {n.name: n for n in model.graph.node}
    inits = {i.name: i for i in model.graph.initializer}

    def get(name, idx):
        return numpy_helper.to_array(inits[nodes[name].input[idx]]).astype(np.float32).copy()

    def put(name, idx, arr):
        t = inits[nodes[name].input[idx]]
        t.CopyFrom(numpy_helper.from_array(arr.astype(np.float32), t.name))

    for n in ("node_Conv_508", "node_Conv_510", "node_conv2d_2"):
        if n not in nodes:
            raise KeyError(f"{n} not found in ONNX graph; available: {list(nodes)[:10]}")
    w_dw, b_dw = get("node_Conv_508", 1), get("node_Conv_508", 2)
    w_pr, w_fc1 = get("node_Conv_510", 1), get("node_conv2d_2", 1)
    C = w_dw.shape[0]
    total = np.ones(C, dtype=np.float32)
    for _ in range(5):
        up = np.maximum(np.abs(w_dw.reshape(C, -1)).max(1), 0.5 * np.abs(b_dw))
        down = np.abs(w_pr.reshape(w_pr.shape[0], C)).max(0)
        s = np.clip(np.sqrt(up / np.maximum(down, 1e-6)), 0.1, 10.0).astype(np.float32)
        w_dw /= s[:, None, None, None]
        b_dw /= s
        w_pr *= s[None, :, None, None]
        w_fc1 *= s[None, :, None, None]
        total *= s
    put("node_Conv_508", 1, w_dw); put("node_Conv_508", 2, b_dw)
    put("node_Conv_510", 1, w_pr); put("node_conv2d_2", 1, w_fc1)
    onnx.save(model, str(out_path))
    info.update({
        "conv508_wmax_after": float(np.abs(w_dw).max()),
        "conv508_maxmed_after": float(np.abs(w_dw.reshape(C, -1)).max(1).max() / np.median(np.abs(w_dw.reshape(C, -1)).max(1))),
        "conv510_wmax_after": float(np.abs(w_pr).max()),
        "scale_range": [float(total.min()), float(total.max())],
    })
    return info


def verify_fp32_equivalence(onnx_path: Path, n=20) -> float:
    import onnxruntime as ort
    a = ort.InferenceSession(str(c.ONNX)); b = ort.InferenceSession(str(onnx_path))
    name = a.get_inputs()[0].name
    worst = 0.0
    for s in c.manifest_samples("val")[:n]:
        x = c.load_image(s).numpy()
        worst = max(worst, float(np.abs(a.run(None, {name: x})[0] - b.run(None, {name: x})[0]).max()))
    return worst


# ---------------------------------------------------------------- quantize
def output_cfg_dom(op):
    cfg = op.config.output_quantization_config[0]
    return cfg.dominated_by if cfg.dominated_by is not None else cfg


def set_scale(cfg, value):
    cfg.scale = torch.tensor(float(value), dtype=torch.float32)


def enforce_invariants(graph, out_exp):
    """Pin dead-SE ReLU scale (2^-7), classifier output scale, and guarantee
    mac_shift >= 0 for every Conv/Gemm, then re-derive biases."""
    for fc1, relu, fc2 in DEAD_SE:
        for opn in (fc1, relu):
            set_scale(output_cfg_dom(graph.operations[opn]), 2.0 ** -7)
    set_scale(output_cfg_dom(graph.operations["node_linear_1"]), 2.0 ** out_exp)
    for op in graph.operations.values():
        if op.type not in ("Conv", "Gemm") or not hasattr(op, "config"):
            continue
        in_e = round(math.log2(float(op.config.input_quantization_config[0].scale)))
        w_e = round(math.log2(float(op.config.input_quantization_config[1].scale)))
        dom = output_cfg_dom(op)
        if round(math.log2(float(dom.scale))) - in_e - w_e < 0:
            set_scale(dom, 2.0 ** (in_e + w_e))
    PassiveParameterQuantizePass(
        clip_visiblity=QuantizationVisibility.EXPORT_WHEN_ACTIVE,
        pad_visiblity=QuantizationVisibility.EXPORT_WHEN_ACTIVE,
    ).optimize(graph=graph, dataloader=None, executor=None)


def build_setting(cfg):
    s = QuantizationSettingFactory.espdl_setting()
    s.quantize_activation_setting.calib_algorithm = cfg.get("calib", "kl")
    if cfg.get("equalization", True):
        s.equalization = True
        s.equalization_setting.iterations = 10
        s.equalization_setting.value_threshold = 0.5
        s.equalization_setting.opt_level = 1
        excl = ALL_SE if cfg.get("eq_exclude") == "all_se" else {"node_conv2d_2", "node_conv2d_13"}
        s.equalization_setting.interested_layers = [n for n in cfg["_conv_names"] if n not in excl]
    # sanctioned scale override hook (applied after calibration, before bias quant / TQT)
    s.quant_config_modify = True
    custom = {"node_linear_1": 2.0 ** cfg.get("out_exp", -2)}
    for fc1, relu, _ in DEAD_SE:
        custom[fc1] = 2.0 ** -7
        custom[relu] = 2.0 ** -7
    s.quant_config_modify_setting.custom_config = custom
    if cfg.get("tqt", False):
        s.tqt_optimization = True
        t = s.tqt_optimization_setting
        t.steps, t.lr, t.block_size = cfg.get("steps", 800), cfg.get("lr", 5e-5), cfg.get("block", 4)
        t.collecting_device, t.gamma = "cpu", 0.0
        t.is_scale_trainable = cfg.get("scale_trainable", True)
        t.int_lambda = 0.0
        protect = {"node_conv2d_2", "node_conv2d_3", "node_conv2d_13", "node_conv2d_14", "node_linear_1"}
        t.interested_layers = [n for n in cfg["_conv_names"] if n not in protect]
    if cfg.get("bias_correct", False):
        s.bias_correct = True
        s.bias_correct_setting.collecting_device = "cpu"
    return s


def quantize(cfg, workdir: Path):
    c.set_deterministic(0)
    workdir.mkdir(parents=True, exist_ok=True)
    onnx_path = workdir / "working.onnx"
    prep = prepare_working_onnx(onnx_path, cfg.get("eq508", False))
    if cfg.get("eq508", False):
        prep["fp32_max_abs_logit_diff_vs_source"] = verify_fp32_equivalence(onnx_path)
    m = onnx.load(str(onnx_path))
    cfg["_conv_names"] = [n.name for n in m.graph.node if n.op_type in ("Conv", "Gemm")]
    samples = c.calibration_samples(cfg.get("calib_n", 100))
    graph = espdl_quantize_onnx(
        onnx_import_file=str(onnx_path), espdl_export_file=str(workdir / "unused.espdl"),
        calib_dataloader=c.calibration_loader(samples), calib_steps=len(samples),
        input_shape=[1, 3, 224, 224], target="esp32s3", num_of_bits=8,
        setting=build_setting(cfg), device="cpu", error_report=False, skip_export=True,
    )
    enforce_invariants(graph, cfg.get("out_exp", -2))
    cfg.pop("_conv_names", None)
    return graph, prep


def export(graph, path: Path):
    PFL.Exporter(platform=TargetPlatform.ESPDL_S3_INT8).export(
        file_path=str(path), graph=graph, values_for_test=None, export_config=True)


# ---------------------------------------------------------------- audit
def audit(graph):
    ops, bias_v, neg, big, perch, zero = [], [], [], [], [], []
    for name, op in graph.operations.items():
        if op.type not in ("Conv", "Gemm") or not hasattr(op, "config"):
            continue
        q = op.config.input_quantization_config
        w_s = np.asarray(q[1].scale.detach().cpu()).ravel()
        if w_s.size > 1:
            perch.append(name)
        in_e = round(math.log2(float(q[0].scale)))
        w_e = round(math.log2(float(w_s[0])))
        b_e = round(math.log2(float(np.asarray(q[2].scale.detach().cpu()).ravel()[0])))
        o_e = round(math.log2(float(output_cfg_dom(op).scale)))
        sh = o_e - in_e - w_e
        w = op.inputs[1].value.detach().cpu().numpy()
        w_int = np.clip(np.rint(w / w_s[0]), -128, 127)
        b = op.inputs[2].value.detach().cpu().numpy()
        b_int = np.rint(b / 2.0 ** b_e)
        rec = dict(op=name, in_exp=in_e, w_exp=w_e, b_exp=b_e, out_exp=o_e, mac_shift=sh,
                   w_nonzero_pct=round(float(np.mean(w_int != 0) * 100), 2),
                   b_absmax_int=int(np.abs(b_int).max()),
                   b_clipped_20bit=bool(np.any(np.abs(b_int) > 524287)))
        ops.append(rec)
        if b_e != in_e + w_e:
            bias_v.append(rec)
        if sh < 0:
            neg.append(rec)
        if sh > 15:
            big.append(rec)
        if rec["w_nonzero_pct"] < 5:
            zero.append(rec)
    return dict(total=len(ops), per_channel=perch, bias_violations=bias_v, negative_shift=neg,
                shift_gt_15=big, near_zero_weight_ops=zero,
                bias_20bit_clipped=[r for r in ops if r["b_clipped_20bit"]], ops=ops)


def evaluate(graph):
    ref = c.pytorch_reference("val")
    metrics, arrays = c.evaluate_graph(graph, "val", ref)
    return metrics, arrays
