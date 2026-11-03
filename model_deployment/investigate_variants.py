"""
Evaluate quantization variants on a held-out balanced subset (10 images/class).

A: KL only (baseline, expected broken)
B: KL + node_conv2d_2 / node_conv2d_13 promoted to W8A16
C: B with the final output scale manually widened to 0.25

No production files are modified; all exports go to investigation_tmp/.
"""

import os
import sys
import numpy as np
import torch
from PIL import Image
from torch.utils.data import Dataset, DataLoader
from esp_ppq.api import espdl_quantize_onnx, get_target_platform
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
print(f"calib={len(calib_items)} eval={len(eval_items)}", flush=True)


def build_setting(mixed):
    s = QuantizationSettingFactory.espdl_setting()
    s.quantize_activation_setting.calib_algorithm = 'kl'
    if mixed:
        for name in ('node_conv2d_2', 'node_conv2d_13'):
            s.dispatching_table.append(name, get_target_platform("esp32s3", quant_type="w8a16"))
        s.equalization = False
        s.tqt_optimization = False
    return s


def evaluate(graph, label, output_scale=None):
    if output_scale is not None:
        op = graph.operations['node_linear_1']
        op.config.output_quantization_config[0].scale = output_scale
    exec_ = TorchExecutor(graph=graph, device='cpu')
    correct = 0
    sat_high = 0
    vals = []
    preds = []
    for path, label_idx in eval_items:
        x = load_image(path)
        y = exec_.forward(x, output_names=['output'])[0].numpy()[0]
        vals.append(y)
        preds.append(int(np.argmax(y)))
        correct += int(np.argmax(y) == label_idx)
    vals = np.array(vals)
    acc = correct / len(eval_items)
    print(f"\n=== {label} ===", flush=True)
    print(f"  accuracy={acc*100:.1f}%  output[min,max]=[{vals.min():.3f},{vals.max():.3f}]  "
          f"values_at_+127_count={int((vals > 1.9).sum())}", flush=True)
    print(f"  pred distribution={np.bincount(preds, minlength=5)}", flush=True)
    for ci in range(5):
        idx = [i for i, (_, l) in enumerate(eval_items) if l == ci]
        acc_c = np.mean([preds[i] == ci for i in idx])
        print(f"    class {ci} ({CLASSES[ci]}): {acc_c*100:.0f}%", flush=True)
    return acc


def quantize(name, mixed):
    print(f"\n===== quantizing: {name} =====", flush=True)
    return espdl_quantize_onnx(
        onnx_import_file=ONNX_PATH,
        espdl_export_file=f"{TMP_DIR}/variant_{name}.espdl",
        calib_dataloader=DataLoader(ListDataset(calib_items), batch_size=None, shuffle=False),
        calib_steps=100,
        input_shape=[1, 3, 224, 224],
        target="esp32s3",
        quant_type="w8a8",
        setting=build_setting(mixed),
        device='cpu',
        error_report=False,
        export_test_values=False,
        verbose=0,
    )


g_a = quantize('kl_only', mixed=False)
evaluate(g_a, 'A: KL only')

g_b = quantize('mixed', mixed=True)
evaluate(g_b, 'B: KL + 2 convs W8A16')

g_c = quantize('mixed_out025', mixed=True)
evaluate(g_c, 'C: B + output scale 0.25', output_scale=0.25)
