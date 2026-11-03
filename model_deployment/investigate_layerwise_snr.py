"""
Layer-wise SNR of the quantized graph vs its fp32 reference.

Identifies the first operations that destroy the signal, and compares the
final output against the fp32 output on real images.
"""

import os
import sys
import numpy as np
import torch
from PIL import Image
from torch.utils.data import Dataset, DataLoader
from esp_ppq.api import espdl_quantize_onnx, load_onnx_graph
from esp_ppq.executor import TorchExecutor
from esp_ppq.quantization.analyse.graphwise import graphwise_error_analyse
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
    espdl_export_file=f"{TMP_DIR}/snr_ref.espdl",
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

print("\n=== Graphwise SNR (worst 20) ===", flush=True)
snr = graphwise_error_analyse(
    graph=q_graph,
    running_device='cpu',
    dataloader=DataLoader(CalibDataset(DATASET), batch_size=None, shuffle=False),
    method='snr',
    steps=8,
    verbose=False,
)
for name, value in sorted(snr.items(), key=lambda kv: kv[1])[:20]:
    print(f"  {name:<28} SNR={value:.2f} dB", flush=True)
print(f"  ... {len(snr)} ops total", flush=True)

print("\n=== Final layer scales ===", flush=True)
for op in q_graph.operations.values():
    if op.name in ('node_linear', 'node_linear_1'):
        for tensor in op.inputs + op.outputs:
            config = None
            try:
                config = op.config.input_quantization_config[op.inputs.index(tensor)] if tensor in op.inputs else None
            except Exception:
                config = None
        print(f"  {op.name}: platform={op.platform}", flush=True)
        for name, idx in ((t.name, i) for i, t in enumerate(op.inputs)):
            cfg = op.config.input_quantization_config[idx]
            print(f"    in  {name:<22} scale={cfg.scale} zp={cfg.offset} state={cfg.state.name}", flush=True)
        for idx, t in enumerate(op.outputs):
            cfg = op.config.output_quantization_config[idx]
            print(f"    out {t.name:<22} scale={cfg.scale} zp={cfg.offset} state={cfg.state.name}", flush=True)

print("\n=== fp32 vs quantized output on real images ===", flush=True)
fp32_graph = load_onnx_graph(onnx_import_file=ONNX_PATH)
fp32_exec = TorchExecutor(graph=fp32_graph, device='cpu')
q_exec = TorchExecutor(graph=q_graph, device='cpu')
samples = CalibDataset(DATASET).samples[:5]
for path in samples:
    x = make_input(path)
    f = fp32_exec.forward(x, output_names=['output'])[0].numpy()[0]
    q = q_exec.forward(x, output_names=['output'])[0].numpy()[0]
    print(f"  {os.path.basename(path):<18} fp32={np.round(f, 2)}  quant={np.round(q, 2)}  "
          f"argmax {int(f.argmax())}->{int(q.argmax())}", flush=True)
