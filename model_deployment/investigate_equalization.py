"""
Isolate which optimization shrinks the final logits and whether excluding the
classifier head from equalization preserves the output range.

Variants (all KL):
  D: equalization only
  E: equalization + TQT (same as the deployed optimized recipe)
  F: equalization (excluding classifier head) + TQT
"""

import os
import sys
import numpy as np
import torch
from PIL import Image
from torch.utils.data import Dataset, DataLoader
from esp_ppq.api import espdl_quantize_onnx, load_onnx_graph
from esp_ppq.executor import TorchExecutor
from esp_ppq import QuantizationSettingFactory

if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

ONNX_PATH = "mobilenet_v3_small.onnx"
TMP_DIR = "model_deployment/investigation_tmp"
DATASET = "datasets/processed/test"
MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)
CLASSES = sorted(d for d in os.listdir(DATASET) if os.path.isdir(os.path.join(DATASET, d)))


def load_image(path):
    img = Image.open(path).convert('RGB').resize((224, 224))
    a = (np.array(img, dtype=np.float32) / 255.0 - MEAN) / STD
    return torch.from_numpy(np.expand_dims(a.transpose(2, 0, 1), 0))


class ListDataset(Dataset):
    def __init__(self, items):
        self.items = items

    def __len__(self):
        return len(self.items)

    def __getitem__(self, idx):
        return load_image(self.items[idx][0])


calib_items = []
for ci, cls in enumerate(CLASSES):
    cp = os.path.join(DATASET, cls)
    files = sorted(f for f in os.listdir(cp) if f.lower().endswith(('.jpg', '.jpeg', '.png')))
    for f in files[:20]:
        calib_items.append((os.path.join(cp, f), ci))
eval_items = []
for ci, cls in enumerate(CLASSES):
    cp = os.path.join(DATASET, cls)
    files = sorted(f for f in os.listdir(cp) if f.lower().endswith(('.jpg', '.jpeg', '.png')))
    for f in files[-10:]:
        eval_items.append((os.path.join(cp, f), ci))

onnx_names = [op.name for op in load_onnx_graph(onnx_import_file=ONNX_PATH).operations.values()]
head = {'node_linear', 'node_linear_1'}
backbone_names = [n for n in onnx_names if n not in head]
print(f"ops={len(onnx_names)} backbone_for_eq={len(backbone_names)}", flush=True)


def build_setting(eq, tqt, exclude_head=False):
    s = QuantizationSettingFactory.espdl_setting()
    s.quantize_activation_setting.calib_algorithm = 'kl'
    s.equalization = eq
    if eq:
        s.equalization_setting.iterations = 4
        s.equalization_setting.value_threshold = 0.1
        s.equalization_setting.opt_level = 2
        s.equalization_setting.interested_layers = backbone_names if exclude_head else None
    s.tqt_optimization = tqt
    if tqt:
        t = s.tqt_optimization_setting
        t.lr = 5e-5
        t.steps = 800
        t.block_size = 4
        t.is_scale_trainable = True
        t.gamma = 0.0
        t.int_lambda = 0.0
        t.collecting_device = 'cpu'
    return s


def evaluate(graph, label):
    out_cfg = graph.operations['node_linear_1'].config.output_quantization_config[0]
    scale = out_cfg.scale
    exec_ = TorchExecutor(graph=graph, device='cpu')
    correct = 0
    preds = []
    logits = []
    for path, label_idx in eval_items:
        y = exec_.forward(load_image(path), output_names=['output'])[0].numpy()[0]
        logits.append(y)
        preds.append(int(np.argmax(y)))
        correct += int(np.argmax(y) == label_idx)
    logits = np.array(logits)
    acc = correct / len(eval_items)
    print(f"\n=== {label} ===", flush=True)
    print(f"  output_scale={scale}  range=[{-128*scale:.3f},{127*scale:.3f}]", flush=True)
    print(f"  accuracy={acc*100:.1f}%  logit[min,max]=[{logits.min():.3f},{logits.max():.3f}]  "
          f"mean_abs_max={np.abs(logits).max(axis=1).mean():.3f}", flush=True)
    print(f"  pred_distribution={np.bincount(preds, minlength=5)}", flush=True)
    for ci in range(5):
        idx = [i for i, (_, l) in enumerate(eval_items) if l == ci]
        acc_c = np.mean([preds[i] == ci for i in idx])
        print(f"    class {ci} ({CLASSES[ci]}): {acc_c*100:.0f}%", flush=True)


def run(name, eq, tqt, exclude_head=False):
    print(f"\n===== {name} (eq={eq}, tqt={tqt}, exclude_head={exclude_head}) =====", flush=True)
    g = espdl_quantize_onnx(
        onnx_import_file=ONNX_PATH,
        espdl_export_file=f"{TMP_DIR}/recipe_{name}.espdl",
        calib_dataloader=DataLoader(ListDataset(calib_items), batch_size=None, shuffle=False),
        calib_steps=100,
        input_shape=[1, 3, 224, 224],
        target="esp32s3",
        quant_type="w8a8",
        setting=build_setting(eq, tqt, exclude_head),
        device='cpu',
        error_report=False,
        export_test_values=False,
        verbose=0,
    )
    evaluate(g, name)


run('D_eq_only', eq=True, tqt=False)
run('E_eq_tqt', eq=True, tqt=True)
run('F_eq_backbone_tqt', eq=True, tqt=True, exclude_head=True)
