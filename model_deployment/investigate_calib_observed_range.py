"""
Instrument PPQ calibration to see what output-tensor range the observers actually
see, and compare it with the range the exported graph produces on the same images.
Read-only: exports only to model_deployment/investigation_tmp/.
"""

import os
import sys
import numpy as np
import torch
from PIL import Image
from torch.utils.data import Dataset, DataLoader
from esp_ppq.api import espdl_quantize_onnx
from esp_ppq.api.setting import QuantizationSettingFactory
from esp_ppq.executor import TorchExecutor

if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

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
for cls in CLASSES:
    cp = os.path.join(DATASET, cls)
    files = sorted(f for f in os.listdir(cp) if f.lower().endswith(('.jpg', '.jpeg', '.png')))
    calib_items += [(os.path.join(cp, f), 0) for f in files[:20]]

observed = []
orig_forward = TorchExecutor.forward
in_quant = [False]


def wrapped(self, inputs, output_names=None, *a, **kw):
    out = orig_forward(self, inputs, output_names=output_names, *a, **kw)
    if in_quant[0] and out:
        arr = out[0].detach().cpu().numpy()
        observed.append((float(arr.min()), float(arr.max()), float(np.abs(arr).max())))
    return out


TorchExecutor.forward = wrapped

setting = QuantizationSettingFactory.espdl_setting()
setting.quantize_activation_setting.calib_algorithm = 'kl'
setting.equalization = True
setting.equalization_setting.iterations = 4
setting.equalization_setting.value_threshold = 0.1
setting.equalization_setting.opt_level = 2
setting.equalization_setting.interested_layers = None
setting.tqt_optimization = os.environ.get('TQT', '0') == '1'
if setting.tqt_optimization:
    t = setting.tqt_optimization_setting
    t.lr = 5e-5
    t.steps = 800
    t.block_size = 4
    t.is_scale_trainable = True
    t.gamma = 0.0
    t.int_lambda = 0.0
    t.collecting_device = 'cpu'
print(f"TQT enabled: {setting.tqt_optimization}", flush=True)

in_quant[0] = True
g = espdl_quantize_onnx(
    onnx_import_file=ONNX_PATH,
    espdl_export_file=f"{TMP_DIR}/observed_range.espdl",
    calib_dataloader=DataLoader(ListDataset(calib_items), batch_size=None, shuffle=False),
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
in_quant[0] = False
TorchExecutor.forward = orig_forward

print(f"\ncalibration-time forward calls observed: {len(observed)}", flush=True)
if observed:
    obs = np.array(observed)
    print(f"  global min={obs[:,0].min():.4f} max={obs[:,1].max():.4f} absmax={obs[:,2].max():.4f}", flush=True)
    print(f"  first 5: {observed[:5]}", flush=True)
    print(f"  last 5: {observed[-5:]}", flush=True)

out_op = list(g.outputs.values())[0].source_op
print(f"chosen output scale: {out_op.config.output_quantization_config[0].scale}", flush=True)

exec_ = TorchExecutor(graph=g, device='cpu')
eval_ranges = []
for path, _ in calib_items[:20]:
    y = exec_.forward(load_image(path), output_names=['output'])[0].numpy()[0]
    eval_ranges.append((float(y.min()), float(y.max())))
ev = np.array(eval_ranges)
print(f"exported graph on first 20 calib images: min={ev[:,0].min():.4f} max={ev[:,1].max():.4f}", flush=True)
print(f"  per-image: {eval_ranges[:5]}", flush=True)

out_op.config.output_quantization_config[0].scale = torch.tensor(0.25, dtype=torch.float32)
exec2 = TorchExecutor(graph=g, device='cpu')
wide = []
for path, _ in calib_items[:20]:
    y = exec2.forward(load_image(path), output_names=['output'])[0].numpy()[0]
    wide.append((float(y.min()), float(y.max())))
wd = np.array(wide)
print(f"same graph, output scale 0.25: min={wd[:,0].min():.4f} max={wd[:,1].max():.4f}", flush=True)
print(f"  per-image: {wide[:5]}", flush=True)
