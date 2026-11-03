"""
Isolate the effect of calibration algorithm on the exported output scale.

Read-only: quantizes the existing ONNX with fixed calibration data and
different calib_algorithm values. Exports go to investigation_tmp/.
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
TEST_DATASET_PATH = "datasets/processed/test"
TMP_DIR = "model_deployment/investigation_tmp"
INPUT_SIZE = 224
MEAN = [0.485, 0.456, 0.406]
STD = [0.229, 0.224, 0.225]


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
        img = Image.open(self.samples[idx]).convert('RGB').resize((INPUT_SIZE, INPUT_SIZE))
        a = np.array(img, dtype=np.float32) / 255.0
        a = (a - np.array(MEAN, dtype=np.float32)) / np.array(STD, dtype=np.float32)
        a = np.expand_dims(a.transpose(2, 0, 1), 0)
        return torch.from_numpy(a)


def output_scale_from_json(espdl_path):
    with open(espdl_path.replace('.espdl', '.json')) as f:
        d = json.load(f)
    for node, cfg in d['configs'].items():
        if 'output' in cfg:
            h = str(cfg['output']['hash'])
            return d['values'].get(h, {}).get('scale')
    return None


def run(name, algorithm):
    print(f"\n===== {name} (calib_algorithm={algorithm}) =====", flush=True)
    os.makedirs(TMP_DIR, exist_ok=True)
    espdl_path = f"{TMP_DIR}/{name}.espdl"
    loader = DataLoader(CalibDataset(TEST_DATASET_PATH), batch_size=None, shuffle=False)
    setting = QuantizationSettingFactory.espdl_setting()
    if algorithm is not None:
        setting.quantize_activation_setting.calib_algorithm = algorithm
    else:
        print("  espdl_setting default algorithm:",
              setting.quantize_activation_setting.calib_algorithm, flush=True)
    espdl_quantize_onnx(
        onnx_import_file=ONNX_PATH,
        espdl_export_file=espdl_path,
        calib_dataloader=loader,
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
    print(f"OUTPUT {name}: scale={scale} range=[{-128 * scale:.4f}, {127 * scale:.4f}]", flush=True)
    return scale


default_alg = QuantizationSettingFactory.espdl_setting().quantize_activation_setting.calib_algorithm
results = {'espdl_setting_default_algorithm': default_alg}
results['default'] = run('alg_default', None)
results['minmax'] = run('alg_minmax', 'minmax')
results['kl'] = run('alg_kl', 'kl')
results['percentile'] = run('alg_percentile', 'percentile')

with open(f"{TMP_DIR}/calib_algorithm_results.json", 'w') as f:
    json.dump(results, f, indent=2)
print("\nRESULTS:", json.dumps(results, indent=2))
