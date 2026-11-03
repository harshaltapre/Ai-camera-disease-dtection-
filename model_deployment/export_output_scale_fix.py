"""
Feasibility check: can the output tensor scale override survive .espdl export?

Quantizes with the deployed recipe, widens the output tensor scale to 0.25 in the
PPQ graph, then re-exports with the official PFL.Exporter. Writes only to
model_deployment/investigation_tmp/.
"""

import os
import sys
import json
import numpy as np
import torch
from PIL import Image
from torch.utils.data import Dataset, DataLoader
import esp_ppq.lib as PFL
from esp_ppq.api import espdl_quantize_onnx, load_onnx_graph
from esp_ppq.api.espdl_interface import generate_test_value
from esp_ppq.core import TargetPlatform
from esp_ppq.api.setting import QuantizationSettingFactory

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

dummy = load_image(calib_items[0][0])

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
    espdl_export_file=f"{TMP_DIR}/unused.espdl",
    calib_dataloader=DataLoader(ListDataset(calib_items), batch_size=None, shuffle=False),
    calib_steps=100,
    input_shape=[1, 3, 224, 224],
    target="esp32s3",
    quant_type="w8a8",
    setting=setting,
    device='cpu',
    error_report=False,
    export_test_values=False,
    skip_export=True,
    verbose=0,
)

out_var = list(g.outputs.values())[0]
out_op = out_var.source_op
out_cfg = out_op.config.output_quantization_config[0]
print(f"before: output scale={out_cfg.scale}", flush=True)
out_cfg.scale = torch.tensor(0.25, dtype=torch.float32, device='cpu')
print(f"after : output scale={out_cfg.scale}", flush=True)

values = generate_test_value(g, 'cpu', dummy, output_names=None)
out_path = f"{TMP_DIR}/fixed_output_scale.espdl"
PFL.Exporter(platform=TargetPlatform.ESPDL_S3_INT8).export(
    file_path=out_path,
    graph=g,
    values_for_test=values,
    export_config=True,
)
print("EXPORTED", out_path, flush=True)

with open(f"{TMP_DIR}/fixed_output_scale.json", 'r', encoding='utf-8') as f:
    cfg = json.load(f)
last = cfg['execution_graph']['subgraphs'][0]
nodes = last['nodes']
print("final nodes:", [(n['op_type'], n['name']) for n in nodes[-2:]], flush=True)
print(json.dumps(nodes[-2:], indent=2)[:4000], flush=True)

with open(f"{TMP_DIR}/export_fix_summary.json", 'w') as f:
    json.dump({"output_scale": 0.25, "exported": out_path, "size": os.path.getsize(out_path)}, f, indent=2)
