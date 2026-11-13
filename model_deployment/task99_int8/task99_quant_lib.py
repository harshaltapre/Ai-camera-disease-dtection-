import os
import sys
import csv
import json
import math
import shutil
import hashlib
from pathlib import Path

import numpy as np
from PIL import Image
import onnx
from onnx import numpy_helper
import torch
import torch.nn as nn
from torchvision import models, transforms
from torch.utils.data import Dataset, DataLoader

# ESP-PPQ Imports
import esp_ppq.lib as PFL
from esp_ppq.api import espdl_quantize_onnx
from esp_ppq.api.setting import QuantizationSettingFactory
from esp_ppq.core import QuantizationVisibility, TargetPlatform
from esp_ppq.executor import TorchExecutor
from esp_ppq.quantization.optim import PassiveParameterQuantizePass

ROOT = Path(".").resolve()
TASK99_DIR = ROOT / "model_deployment" / "task99_int8"
SOURCE_CHECKPOINT = ROOT / "model_training" / "outputs" / "task98_finetune" / "mobilenet_v3_small_task98_best.pt"
EXPECTED_CHECKPOINT_SHA = "1cc61192c4bc7b48207a41ad8c3d01dbf3132f5278f66f73faa475d62f1b1d1e"

CLASS_NAMES = [
    "Alternaria_Leaf",
    "Bacterial_Blight",
    "Fusarium_Wilt",
    "Healthy_Leaf",
    "Verticillium_Wilt"
]
NUM_CLASSES = 5

MEAN = [0.485, 0.456, 0.406]
STD = [0.229, 0.224, 0.225]

TRANSFORM = transforms.Compose([
    transforms.Resize((224, 224)),
    transforms.ToTensor(),
    transforms.Normalize(mean=MEAN, std=STD),
])

DEAD_SE = [
    ("node_conv2d_2", "node_relu_1", "node_conv2d_3"),
    ("node_conv2d_13", "node_relu_6", "node_conv2d_14")
]
ALL_SE = {f"node_conv2d_{i}" for i in (2, 3, 13, 14, 18, 19, 23, 24, 28, 29, 33, 34, 38, 39, 43, 44, 48, 49)}

def compute_sha256(path: Path) -> str:
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()

def export_task98_onnx(onnx_out_path: Path):
    """Export Task 98 PyTorch checkpoint to ONNX."""
    actual_sha = compute_sha256(SOURCE_CHECKPOINT)
    assert actual_sha.lower() == EXPECTED_CHECKPOINT_SHA.lower(), f"Checkpoint SHA mismatch: {actual_sha}"
    
    ckpt = torch.load(SOURCE_CHECKPOINT, map_location="cpu", weights_only=False)
    state_dict = ckpt['model_state_dict'] if 'model_state_dict' in ckpt else ckpt
    
    model = models.mobilenet_v3_small(weights=None)
    in_features = model.classifier[0].in_features
    model.classifier = nn.Sequential(
        nn.Linear(in_features, 1024),
        nn.Hardswish(inplace=True),
        nn.Dropout(p=0.2),
        nn.Linear(1024, NUM_CLASSES)
    )
    model.load_state_dict(state_dict, strict=True)
    model.eval()
    
    dummy_input = torch.randn(1, 3, 224, 224)
    onnx_out_path.parent.mkdir(parents=True, exist_ok=True)
    torch.onnx.export(
        model, dummy_input, str(onnx_out_path),
        export_params=True, opset_version=18,
        do_constant_folding=True,
        input_names=['input'], output_names=['output'],
        dynamic_axes={'input': {0: 'batch_size'}, 'output': {0: 'batch_size'}},
        verbose=False
    )
    m = onnx.load(str(onnx_out_path))
    onnx.checker.check_model(m)
    print(f"Exported valid ONNX to {onnx_out_path} (nodes: {len(m.graph.node)})")
    return onnx_out_path

def prepare_working_onnx(src_onnx: Path, out_path: Path, eq508: bool) -> dict:
    """Optionally apply exact mathematical weight equalization on Conv_508."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src_onnx, out_path)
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
        
    put("node_Conv_508", 1, w_dw)
    put("node_Conv_508", 2, b_dw)
    put("node_Conv_510", 1, w_pr)
    put("node_conv2d_2", 1, w_fc1)
    onnx.save(model, str(out_path))
    
    info.update({
        "conv508_wmax_after": float(np.abs(w_dw).max()),
        "conv508_maxmed_after": float(np.abs(w_dw.reshape(C, -1)).max(1).max() / np.median(np.abs(w_dw.reshape(C, -1)).max(1))),
        "conv510_wmax_after": float(np.abs(w_pr).max()),
        "scale_range": [float(total.min()), float(total.max())],
    })
    return info

def verify_fp32_equivalence(orig_onnx: Path, eq_onnx: Path, manifest_path: Path, n=20) -> float:
    import onnxruntime as ort
    a = ort.InferenceSession(str(orig_onnx))
    b = ort.InferenceSession(str(eq_onnx))
    name = a.get_inputs()[0].name
    
    with open(manifest_path, 'r', encoding='utf-8') as f:
        rows = list(csv.DictReader(f))[:n]
        
    worst = 0.0
    for r in rows:
        p = r.get('rel_path')
        if not p:
            p = f"datasets/processed/{r['split']}/{r['class_name']}/{r['filename']}"
        with open(p, 'rb') as img_f:
            img = Image.open(img_f).convert('RGB')
        x = TRANSFORM(img).unsqueeze(0).numpy()
        diff = np.abs(a.run(None, {name: x})[0] - b.run(None, {name: x})[0]).max()
        worst = max(worst, float(diff))
    return worst

class ManifestImageDataset(Dataset):
    def __init__(self, manifest_rows, transform=TRANSFORM, with_label=True):
        self.rows = manifest_rows
        self.transform = transform
        self.with_label = with_label

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, idx):
        row = self.rows[idx]
        with open(row['rel_path'], 'rb') as f:
            img = Image.open(f).convert('RGB')
        if self.transform:
            img = self.transform(img)
        if self.with_label:
            label = int(row['class_id'])
            return img, label
        return img

def output_cfg_dom(op):
    cfg = op.config.output_quantization_config[0]
    return cfg.dominated_by if cfg.dominated_by is not None else cfg

def set_scale(cfg, value):
    cfg.scale = torch.tensor(float(value), dtype=torch.float32)

def enforce_invariants(graph, out_exp=-2):
    """Enforce hardware invariants:
    1. Dead-SE scales pinned to 2^-7.
    2. Classifier output scale pinned to 2^out_exp (default 2^-2 = 0.25).
    3. mac_shift >= 0 for all Conv/Gemm nodes.
    4. Re-derive biases with PassiveParameterQuantizePass.
    """
    for fc1, relu, fc2 in DEAD_SE:
        for opn in (fc1, relu):
            if opn in graph.operations:
                set_scale(output_cfg_dom(graph.operations[opn]), 2.0 ** -7)
                
    if "node_linear_1" in graph.operations:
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
        
    s.quant_config_modify = True
    custom = {"node_linear_1": 2.0 ** cfg.get("out_exp", -2)}
    for fc1, relu, _ in DEAD_SE:
        custom[fc1] = 2.0 ** -7
        custom[relu] = 2.0 ** -7
    s.quant_config_modify_setting.custom_config = custom
    
    if cfg.get("tqt", False):
        s.tqt_optimization = True
        t = s.tqt_optimization_setting
        t.steps = cfg.get("steps", 800)
        t.lr = cfg.get("lr", 5e-5)
        t.block_size = cfg.get("block", 4)
        t.collecting_device, t.gamma = "cpu", 0.0
        t.is_scale_trainable = cfg.get("scale_trainable", True)
        t.int_lambda = 0.0
        protect = {"node_conv2d_2", "node_conv2d_3", "node_conv2d_13", "node_conv2d_14", "node_linear_1"}
        t.interested_layers = [n for n in cfg["_conv_names"] if n not in protect]
        
    if cfg.get("bias_correct", False):
        s.bias_correct = True
        s.bias_correct_setting.collecting_device = "cpu"
        
    return s

def quantize_espdl(cfg, workdir: Path, calib_rows: list):
    workdir.mkdir(parents=True, exist_ok=True)
    raw_onnx = workdir / "task98_raw.onnx"
    export_task98_onnx(raw_onnx)
    
    working_onnx = workdir / "task98_working.onnx"
    prep = prepare_working_onnx(raw_onnx, working_onnx, cfg.get("eq508", True))
    if cfg.get("eq508", True):
        prep["fp32_max_abs_logit_diff"] = verify_fp32_equivalence(raw_onnx, working_onnx, ROOT / "datasets" / "metadata" / "split_manifest.csv")
        print(f"FP32 Equivalence Worst Diff: {prep['fp32_max_abs_logit_diff']:.6e}")
        
    m = onnx.load(str(working_onnx))
    cfg["_conv_names"] = [n.name for n in m.graph.node if n.op_type in ("Conv", "Gemm")]
    
    calib_dataset = ManifestImageDataset(calib_rows, with_label=False)
    calib_loader = DataLoader(calib_dataset, batch_size=1, shuffle=False)
            
    print(f"\nLaunching espdl_quantize_onnx with {len(calib_rows)} calibration images...")
    graph = espdl_quantize_onnx(
        onnx_import_file=str(working_onnx),
        espdl_export_file=str(workdir / "unused.espdl"),
        calib_dataloader=calib_loader,
        calib_steps=len(calib_rows),
        input_shape=[1, 3, 224, 224],
        target="esp32s3",
        num_of_bits=8,
        setting=build_setting(cfg),
        device="cpu",
        error_report=False,
        skip_export=True,
    )
    enforce_invariants(graph, cfg.get("out_exp", -2))
    cfg.pop("_conv_names", None)
    return graph, prep

def audit_graph(graph):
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
        rec = dict(
            op=name, in_exp=in_e, w_exp=w_e, b_exp=b_e, out_exp=o_e, mac_shift=sh,
            w_nonzero_pct=round(float(np.mean(w_int != 0) * 100), 2),
            b_absmax_int=int(np.abs(b_int).max()),
            b_clipped_20bit=bool(np.any(np.abs(b_int) > 524287))
        )
        ops.append(rec)
        if b_e != in_e + w_e:
            bias_v.append(rec)
        if sh < 0:
            neg.append(rec)
        if sh > 15:
            big.append(rec)
        if rec["w_nonzero_pct"] < 5:
            zero.append(rec)
            
    return dict(
        total=len(ops),
        per_channel=perch,
        bias_violations=bias_v,
        negative_shift=neg,
        shift_gt_15=big,
        near_zero_weight_ops=zero,
        bias_20bit_clipped=[r for r in ops if r["b_clipped_20bit"]],
        ops=ops
    )

def export_espdl_artifacts(graph, export_prefix: Path):
    export_prefix.parent.mkdir(parents=True, exist_ok=True)
    PFL.Exporter(platform=TargetPlatform.ESPDL_S3_INT8).export(
        file_path=str(export_prefix),
        graph=graph,
        values_for_test=None,
        export_config=True
    )
    # Ensure .espdl extension exists for hardware compatibility
    raw_bin = Path(str(export_prefix))
    espdl_bin = Path(str(export_prefix) + ".espdl")
    if raw_bin.is_file() and not espdl_bin.is_file():
        shutil.copy(raw_bin, espdl_bin)
    print(f"Exported ESP-DL files to {espdl_bin}, {export_prefix}.info, {export_prefix}.json")

def compute_metrics(y_true, y_pred, num_classes=5):
    cm = np.zeros((num_classes, num_classes), dtype=int)
    for t, p in zip(y_true, y_pred):
        cm[t, p] += 1
        
    per_class = {}
    f1s = []
    precisions = []
    recalls = []
    
    for c in range(num_classes):
        tp = cm[c, c]
        fp = np.sum(cm[:, c]) - tp
        fn = np.sum(cm[c, :]) - tp
        support = int(np.sum(cm[c, :]))
        
        prec = float(tp / (tp + fp)) if (tp + fp) > 0 else 0.0
        rec = float(tp / (tp + fn)) if (tp + fn) > 0 else 0.0
        f1 = float(2 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0
        
        f1s.append(f1)
        precisions.append(prec)
        recalls.append(rec)
        
        per_class[CLASS_NAMES[c]] = {
            'precision': prec,
            'recall': rec,
            'f1-score': f1,
            'support': support
        }
        
    acc = float(np.mean(np.array(y_true) == np.array(y_pred)))
    macro_f1 = float(np.mean(f1s))
    macro_prec = float(np.mean(precisions))
    macro_rec = float(np.mean(recalls))
    
    per_class['accuracy'] = acc
    per_class['macro avg'] = {
        'precision': macro_prec,
        'recall': macro_rec,
        'f1-score': macro_f1,
        'support': len(y_true)
    }
    
    return acc, macro_f1, cm.tolist(), per_class

def evaluate_int8_and_compare_fp32(graph, manifest_rows, fp32_model, split_name="test"):
    executor = TorchExecutor(graph=graph, device="cpu")
    dataset = ManifestImageDataset(manifest_rows)
    loader = DataLoader(dataset, batch_size=1, shuffle=False)
    
    fp32_model.eval()
    
    int8_preds = []
    fp32_preds = []
    ground_truth = []
    
    all_int8_logits_raw = []
    all_int8_logits_dequant = []
    all_fp32_logits = []
    
    output_scale = 0.25 # 2^-2
    
    for img, label in loader:
        with torch.no_grad():
            fp32_out = fp32_model(img).cpu().numpy().ravel()
            fp32_pred = int(np.argmax(fp32_out))
            
        dequant_out = executor.forward(img, output_names=["output"])[0].numpy().ravel()
        int8_logits = np.clip(np.rint(dequant_out / output_scale), -128, 127).astype(np.int8)
        int8_pred = int(np.argmax(dequant_out))
        
        gt = int(label.item())
        
        ground_truth.append(gt)
        fp32_preds.append(fp32_pred)
        int8_preds.append(int8_pred)
        
        all_fp32_logits.append(fp32_out)
        all_int8_logits_dequant.append(dequant_out)
        all_int8_logits_raw.append(int8_logits)
        
    gt_arr = np.array(ground_truth)
    fp32_arr = np.array(fp32_preds)
    int8_arr = np.array(int8_preds)
    
    acc_fp32, macro_f1_fp32, cm_fp32, cr_fp32 = compute_metrics(gt_arr, fp32_arr, NUM_CLASSES)
    acc_int8, macro_f1_int8, cm_int8, cr_int8 = compute_metrics(gt_arr, int8_arr, NUM_CLASSES)
    
    agreement = float(np.mean(int8_arr == fp32_arr))
    
    flat_fp32 = np.array(all_fp32_logits).ravel()
    flat_int8 = np.array(all_int8_logits_dequant).ravel()
    corr = float(np.corrcoef(flat_fp32, flat_int8)[0, 1])
    
    raw_int8_all = np.array(all_int8_logits_raw).ravel()
    pos_rail = int(np.sum(raw_int8_all >= 127))
    neg_rail = int(np.sum(raw_int8_all <= -128))
    distinct_vals = len(np.unique(raw_int8_all))
    
    hl_idx = np.where(gt_arr == 3)[0]
    bb_idx = np.where(gt_arr == 1)[0]
    
    hl_stats = {}
    if len(hl_idx) > 0:
        hl_correct = int(np.sum(int8_arr[hl_idx] == 3))
        hl_recall = float(hl_correct / len(hl_idx))
        hl_false_disease = int(np.sum(int8_arr[hl_idx] != 3))
        hl_fpr = float(hl_false_disease / len(hl_idx))
        hl_stats = {
            'total': len(hl_idx),
            'correct': hl_correct,
            'recall': hl_recall,
            'false_positives': hl_false_disease,
            'fpr': hl_fpr
        }
        
    bb_stats = {}
    if len(bb_idx) > 0:
        bb_correct = int(np.sum(int8_arr[bb_idx] == 1))
        bb_recall = float(bb_correct / len(bb_idx))
        bb_stats = {
            'total': len(bb_idx),
            'correct': bb_correct,
            'recall': bb_recall
        }
        
    return {
        'split': split_name,
        'samples': len(ground_truth),
        'fp32_accuracy': acc_fp32,
        'int8_accuracy': acc_int8,
        'fp32_macro_f1': macro_f1_fp32,
        'int8_macro_f1': macro_f1_int8,
        'prediction_agreement': agreement,
        'logit_pearson_correlation': corr,
        'confusion_matrix_int8': cm_int8,
        'confusion_matrix_fp32': cm_fp32,
        'classification_report_int8': cr_int8,
        'classification_report_fp32': cr_fp32,
        'saturation_stats': {
            'output_scale': output_scale,
            'int8_min': int(raw_int8_all.min()),
            'int8_max': int(raw_int8_all.max()),
            'distinct_values': distinct_vals,
            'positive_rail_count': pos_rail,
            'negative_rail_count': neg_rail,
            'total_logits': len(raw_int8_all)
        },
        'healthy_leaf_field_stats': hl_stats,
        'bacterial_blight_field_stats': bb_stats
    }

