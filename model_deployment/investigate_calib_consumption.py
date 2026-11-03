"""
Determine whether espdl_quantize_onnx actually consumes calib_dataloader samples.

Quantizes with minmax calibration three times using very different calibration
data (zeros, one repeated real image, random noise). If the exported output
scale is identical in all three cases, the dataloader is not being used.
"""

import os
import sys
import json
import torch
import numpy as np
from PIL import Image
from torch.utils.data import Dataset, DataLoader
from esp_ppq.api import espdl_quantize_onnx
from esp_ppq import QuantizationSettingFactory

if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

ONNX_PATH = "mobilenet_v3_small.onnx"
TMP_DIR = "model_deployment/investigation_tmp"
INPUT_SIZE = 224
MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)

_sorted_classes = sorted(d for d in os.listdir("datasets/processed/test")
                         if os.path.isdir(os.path.join("datasets/processed/test", d)))
_real_path = os.path.join("datasets/processed/test", _sorted_classes[3])
_real_file = sorted(f for f in os.listdir(_real_path) if f.lower().endswith(('.jpg', '.jpeg', '.png')))[0]
REAL_IMAGE = os.path.join(_real_path, _real_file)


class FixedDataset(Dataset):
    def __init__(self, kind, count=100):
        self.kind = kind
        self.count = count

    def __len__(self):
        return self.count

    def __getitem__(self, idx):
        if self.kind == 'zeros':
            return torch.zeros(1, 3, INPUT_SIZE, INPUT_SIZE)
        if self.kind == 'noise':
            return torch.randn(1, 3, INPUT_SIZE, INPUT_SIZE)
        img = Image.open(REAL_IMAGE).convert('RGB').resize((INPUT_SIZE, INPUT_SIZE))
        a = np.array(img, dtype=np.float32) / 255.0
        a = (a - MEAN) / STD
        return torch.from_numpy(np.expand_dims(a.transpose(2, 0, 1), 0))


def output_scale_from_json(espdl_path):
    with open(espdl_path.replace('.espdl', '.json')) as f:
        d = json.load(f)
    for node, cfg in d['configs'].items():
        if 'output' in cfg:
            h = str(cfg['output']['hash'])
            return d['values'].get(h, {}).get('scale')


def run(kind):
    print(f"\n===== calibration data: {kind} =====", flush=True)
    espdl_path = f"{TMP_DIR}/calibdata_{kind}.espdl"
    setting = QuantizationSettingFactory.espdl_setting()
    setting.quantize_activation_setting.calib_algorithm = 'minmax'
    espdl_quantize_onnx(
        onnx_import_file=ONNX_PATH,
        espdl_export_file=espdl_path,
        calib_dataloader=DataLoader(FixedDataset(kind), batch_size=None, shuffle=False),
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
    scale = output_scale_from_json(espdl_path)
    print(f"OUTPUT ({kind}): scale={scale} range=[{-128 * scale:.4f}, {127 * scale:.4f}]", flush=True)
    return scale


results = {'real_image': REAL_IMAGE}
for kind in ('zeros', 'real', 'noise'):
    results[kind] = run(kind)
print("\nRESULTS:", json.dumps(results, indent=2))
