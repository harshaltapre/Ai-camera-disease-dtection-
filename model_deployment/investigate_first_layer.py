"""
Inspect the quantized graph's input/op layout and compare the first-conv output
against the fp32 reference for several images.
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


def make_input(path):
    img = Image.open(path).convert('RGB').resize((224, 224))
    a = (np.array(img, dtype=np.float32) / 255.0 - MEAN) / STD
    return torch.from_numpy(np.expand_dims(a.transpose(2, 0, 1), 0))


class CalibDataset(Dataset):
    def __init__(self, path, per_class=20):
        self.samples = []
        for cls in sorted(d for d in os.listdir(path) if os.path.isdir(os.path.join(path, d))):
            cp = os.path.join(path, cls)
            files = sorted(f for f in os.listdir(cp) if f.lower().endswith(('.jpg', '.jpeg', '.png')))
            for f in files[:per_class]:
                self.samples.append(os.path.join(cp, f))

    def __len__(self):
        return len(self.samples)

    def __getitem__(self, idx):
        return make_input(self.samples[idx])


setting = QuantizationSettingFactory.espdl_setting()
setting.quantize_activation_setting.calib_algorithm = 'kl'
q_graph = espdl_quantize_onnx(
    onnx_import_file=ONNX_PATH,
    espdl_export_file=f"{TMP_DIR}/layout_ref.espdl",
    calib_dataloader=DataLoader(CalibDataset(DATASET), batch_size=None, shuffle=False),
    calib_steps=100,
    input_shape=[1, 3, 224, 224],
    target="esp32s3",
    quant_type="w8a8",
    setting=setting,
    device='cpu',
    error_report=False,
    export_test_values=False,
    verbose=0,
)

print("=== graph inputs ===", flush=True)
print("input vars:", [(v.name, v.shape, v.dtype) for v in q_graph.inputs.values()], flush=True)
print("\n=== first 12 operations (topological) ===", flush=True)
for i, op in enumerate(q_graph.operations.values()):
    if i >= 12:
        break
    print(f"  {op.name:<28} {op.type:<12} platform={op.platform.name:<18} "
          f"in={[t.name for t in op.inputs][:2]} out={[t.name for t in op.outputs]}", flush=True)

first_op = list(q_graph.operations.values())[0]
first_out = first_op.outputs[0].name
print(f"\n=== first op output: {first_out} ===", flush=True)

fp32_graph = load_onnx_graph(onnx_import_file=ONNX_PATH)
fp32_exec = TorchExecutor(graph=fp32_graph, device='cpu')
q_exec = TorchExecutor(graph=q_graph, device='cpu')

for path in CalibDataset(DATASET).samples[:5]:
    x = make_input(path)
    f = fp32_exec.forward(x, output_names=[first_out])[0].numpy().ravel()
    q = q_exec.forward(x, output_names=[first_out])[0].numpy().ravel()
    corr = np.corrcoef(f, q)[0, 1]
    print(f"  {os.path.basename(path):<18} fp32(mean={f.mean():.3f},std={f.std():.3f})  "
          f"quant(mean={q.mean():.3f},std={q.std():.3f})  corr={corr:.4f}", flush=True)
