"""
Compare PPQ fp32 vs quantized graph outputs on the same real image.

Also introspect how PPQ stores the output tensor scale, and print whether the
exported output scale matches the simulated quantized output range.
"""

import os
import sys
import json
import torch
import numpy as np
from PIL import Image
from torch.utils.data import Dataset, DataLoader
from esp_ppq.api import load_onnx_graph, quantize_onnx_model
from esp_ppq.executor import TorchExecutor
from esp_ppq import QuantizationSettingFactory

if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

ONNX_PATH = "mobilenet_v3_small.onnx"
TMP_DIR = "model_deployment/investigation_tmp"
MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)
DATASET = "datasets/processed/test"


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


target = os.path.join(DATASET, "Healthy_Leaf", "test_00491.jpg")
x = make_input(target)

print("=== PPQ fp32 graph ===", flush=True)
fp32_graph = load_onnx_graph(onnx_import_file=ONNX_PATH)
fp32_exec = TorchExecutor(graph=fp32_graph, device='cpu')
fp32_out = fp32_exec.forward(x, output_names=['output'])[0].numpy()
print("FP32 output:", np.round(fp32_out, 4), flush=True)

print("\n=== Quantizing with KL (same settings as optimized export) ===", flush=True)
setting = QuantizationSettingFactory.espdl_setting()
setting.quantize_activation_setting.calib_algorithm = 'kl'
from esp_ppq.api import espdl_quantize_onnx
q_graph = espdl_quantize_onnx(
    onnx_import_file=ONNX_PATH,
    espdl_export_file=f"{TMP_DIR}/ppq_sim_ref.espdl",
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

executor = TorchExecutor(graph=q_graph, device='cpu')
q_out = executor.forward(x, output_names=['output'])[0].numpy()
print("QUANTIZED simulated output:", np.round(q_out, 4), flush=True)

print("\n=== Output variable introspection ===", flush=True)
out_var = list(q_graph.outputs.values())[0] if isinstance(q_graph.outputs, dict) else q_graph.outputs[0]
print("var name:", out_var.name)
print("attributes:", [a for a in dir(out_var) if 'scale' in a.lower() or 'quant' in a.lower()])
for attr in ('_scale', 'scale', 'quant_info', '_quant_info'):
    if hasattr(out_var, attr):
        print(f"  {attr} =", getattr(out_var, attr))
