"""
Trace fp32-vs-quantized correlation at every operation output to locate the
layer where the signal collapses.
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
    espdl_export_file=f"{TMP_DIR}/trace_ref.espdl",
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

fp32_graph = load_onnx_graph(onnx_import_file=ONNX_PATH)
fp32_exec = TorchExecutor(graph=fp32_graph, device='cpu')
q_exec = TorchExecutor(graph=q_graph, device='cpu')

ops = list(q_graph.operations.values())
names = []
for op in ops:
    names.append((op.name, op.outputs[0].name, op.type))
# executor returns values only for tensors that exist in both graphs
x = make_input(CalibDataset(DATASET).samples[0])
tensor_names = [n for _, n, _ in names]
f_vals = fp32_exec.forward(x, output_names=tensor_names)
q_vals = q_exec.forward(x, output_names=tensor_names)

print(f"{'op':<24}{'type':<14}{'corr':>8}{'fp32 std':>10}{'quant std':>10}", flush=True)
for (op_name, var_name, op_type), f, q in zip(names, f_vals, q_vals):
    f = np.asarray(f.detach().cpu()).ravel()
    q = np.asarray(q.detach().cpu()).ravel()
    corr = np.corrcoef(f, q)[0, 1] if f.std() > 1e-9 and q.std() > 1e-9 else float('nan')
    flag = '  <-- collapse' if (not np.isnan(corr) and corr < 0.9) else ''
    print(f"{op_name:<24}{op_type:<14}{corr:>8.4f}{f.std():>10.3f}{q.std():>10.3f}{flag}", flush=True)
