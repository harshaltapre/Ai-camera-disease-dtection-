import csv
import torch
from PIL import Image
from torchvision import transforms
from esp_ppq.api import espdl_quantize_onnx, get_target_platform
from esp_ppq import QuantizationSettingFactory
from esp_ppq.executor import TorchExecutor

BASE = r"d:\Student Projects\Plant_Disease_Identifier -loacal\model_training\task109_cotton_gate"
eval_tf = transforms.Compose([
    transforms.Resize((224, 224)),
    transforms.ToTensor(),
    transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
])

train_rows = list(csv.DictReader(open(f"{BASE}\\manifests\\train_manifest.csv")))
calib_rows = (
    [r for r in train_rows if r["three_class_label"] == "Cotton_Leaf"][:42]
    + [r for r in train_rows if r["three_class_label"] == "Non_Cotton_Leaf"][:43]
    + [r for r in train_rows if r["three_class_label"] == "Non_Leaf_Object"][:43]
)
calib = [eval_tf(Image.open(r["path"]).convert("RGB")).unsqueeze(0) for r in calib_rows]

val_rows = list(csv.DictReader(open(f"{BASE}\\manifests\\val_manifest.csv")))
samples = (
    [r for r in val_rows if r["binary_label"] == "Cotton_Leaf"][:5]
    + [r for r in val_rows if r["three_class_label"] == "Non_Cotton_Leaf"][:5]
    + [r for r in val_rows if r["three_class_label"] == "Non_Leaf_Object"][:5]
)
xs = [eval_tf(Image.open(r["path"]).convert("RGB")).unsqueeze(0) for r in samples]

quant_setting = QuantizationSettingFactory.espdl_setting()
quant_setting.quantize_activation_setting.calib_algorithm = "kl"
quant_setting.equalization = True
quant_setting.equalization_setting.iterations = 4
quant_setting.equalization_setting.value_threshold = 0.1
quant_setting.equalization_setting.opt_level = 2
quant_setting.equalization_setting.interested_layers = None

quant_setting.dispatching_table.append(
    "/features/features.1/block/block.1/fc1/Conv",
    get_target_platform("esp32s3", quant_type="w8a16"),
)
quant_setting.dispatching_table.append(
    "/features/features.4/block/block.2/fc1/Conv",
    get_target_platform("esp32s3", quant_type="w8a16"),
)

graph = espdl_quantize_onnx(
    onnx_import_file=f"{BASE}\\models\\gate_binary_legacy13.onnx",
    espdl_export_file=f"{BASE}\\models\\gate_binary_legacy13_w8a16_test.espdl",
    calib_dataloader=calib,
    calib_steps=len(calib),
    input_shape=[1, 3, 224, 224],
    target="esp32s3",
    num_of_bits=8,
    setting=quant_setting,
    collate_fn=lambda x: x,
    device="cpu",
    error_report=False,
    skip_export=False,
    export_test_values=False,
)
ex = TorchExecutor(graph=graph, device="cpu")
for i, r in enumerate(samples):
    o = ex.forward(xs[i])[0].detach().numpy()[0]
    print(f"[{i:2d}] {r['three_class_label']:16s} | logits={o}")
