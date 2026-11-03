"""
Validate widening the output tensor scale on the full 207-image test set.

Uses the deployed optimized recipe (KL + equalization + TQT), then evaluates the
quantized graph with the original output scale and with 0.25 / 0.5 overrides.
No production files are modified.
"""

import os
import sys
import json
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


calib_items, eval_items = [], []
for ci, cls in enumerate(CLASSES):
    cp = os.path.join(DATASET, cls)
    files = sorted(f for f in os.listdir(cp) if f.lower().endswith(('.jpg', '.jpeg', '.png')))
    calib_items += [(os.path.join(cp, f), ci) for f in files[:20]]
    eval_items += [(os.path.join(cp, f), ci) for f in files]
print(f"calib={len(calib_items)} eval={len(eval_items)}", flush=True)

setting = QuantizationSettingFactory.espdl_setting()
setting.quantize_activation_setting.calib_algorithm = 'kl'
setting.equalization = True
setting.equalization_setting.iterations = 4
setting.equalization_setting.value_threshold = 0.1
setting.equalization_setting.opt_level = 2
setting.equalization_setting.interested_layers = None
setting.tqt_optimization = True
t = setting.tqt_optimization_setting
t.lr = 5e-5
t.steps = 800
t.block_size = 4
t.is_scale_trainable = True
t.gamma = 0.0
t.int_lambda = 0.0
t.collecting_device = 'cpu'

g = espdl_quantize_onnx(
    onnx_import_file=ONNX_PATH,
    espdl_export_file=f"{TMP_DIR}/validated_scale_candidate.espdl",
    calib_dataloader=DataLoader(ListDataset(calib_items), batch_size=None, shuffle=False),
    calib_steps=100,
    input_shape=[1, 3, 224, 224],
    target="esp32s3",
    quant_type="w8a8",
    setting=setting,
    device='cpu',
    error_report=False,
    export_test_values=True,
    verbose=0,
)

fp32_exec = TorchExecutor(graph=load_onnx_graph(onnx_import_file=ONNX_PATH), device='cpu')
out_cfg = g.operations['node_linear_1'].config.output_quantization_config[0]
print(f"original output scale={out_cfg.scale}", flush=True)


def evaluate(label):
    exec_ = TorchExecutor(graph=g, device='cpu')
    correct = 0
    preds, refs, logits = [], [], []
    for path, label_idx in eval_items:
        y = exec_.forward(load_image(path), output_names=['output'])[0].numpy()[0]
        logits.append(y)
        preds.append(int(np.argmax(y)))
        refs.append(label_idx)
        correct += int(np.argmax(y) == label_idx)
    logits = np.array(logits); preds = np.array(preds); refs = np.array(refs)
    acc = correct / len(eval_items)
    cm = np.zeros((5, 5), dtype=int)
    for a, b in zip(refs, preds):
        cm[a, b] += 1
    per_class = [float(np.mean(preds[refs == c] == c) * 100) for c in range(5)]
    print(f"\n=== {label} ===", flush=True)
    print(f"  scale={out_cfg.scale}  accuracy={acc*100:.2f}%  logit[min,max]=[{logits.min():.3f},{logits.max():.3f}]", flush=True)
    print(f"  per-class acc={['%.0f%%' % p for p in per_class]}", flush=True)
    print(f"  confusion={cm.tolist()}", flush=True)
    print(f"  images with >=2 logits at +rail: {int((logits > 0.98 * float(out_cfg.scale) * 127).sum(axis=1).__ge__(2).sum())}", flush=True)
    return acc, per_class, cm


results = {}
acc0, pc0, cm0 = evaluate('original output scale')
results['original'] = {'accuracy': acc0, 'per_class': pc0, 'confusion': cm0.tolist()}

for scale in (0.25, 0.5):
    out_cfg.scale = torch.tensor(scale, dtype=torch.float32, device='cpu')
    acc, pc, cm = evaluate(f'output scale {scale}')
    results[str(scale)] = {'accuracy': acc, 'per_class': pc, 'confusion': cm.tolist()}

with open(f"{TMP_DIR}/output_scale_validation.json", 'w') as f:
    json.dump(results, f, indent=2)
print("\nSAVED", f"{TMP_DIR}/output_scale_validation.json", flush=True)
