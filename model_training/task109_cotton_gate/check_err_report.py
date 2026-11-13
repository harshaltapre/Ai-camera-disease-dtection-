import csv
import torch
from PIL import Image
from torchvision import transforms
from esp_ppq.api import espdl_quantize_onnx
from esp_ppq import QuantizationSettingFactory

BASE = r"d:\Student Projects\Plant_Disease_Identifier -loacal\model_training\task109_cotton_gate"
eval_tf = transforms.Compose([
    transforms.Resize((224, 224)),
    transforms.ToTensor(),
    transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
])
train_rows = list(csv.DictReader(open(f"{BASE}\\manifests\\train_manifest.csv")))
calib_rows = (
    [r for r in train_rows if r["three_class_label"] == "Cotton_Leaf"][:16]
    + [r for r in train_rows if r["three_class_label"] == "Non_Cotton_Leaf"][:16]
    + [r for r in train_rows if r["three_class_label"] == "Non_Leaf_Object"][:16]
)
calib = [eval_tf(Image.open(r["path"]).convert("RGB")).unsqueeze(0) for r in calib_rows]

quant_setting = QuantizationSettingFactory.espdl_setting()
quant_setting.quantize_activation_setting.calib_algorithm = "kl"
quant_setting.equalization = True

espdl_quantize_onnx(
    onnx_import_file=f"{BASE}\\models\\gate_binary_legacy13.onnx",
    espdl_export_file=f"{BASE}\\models\\tmp_err.espdl",
    calib_dataloader=calib,
    calib_steps=len(calib),
    input_shape=[1, 3, 224, 224],
    target="esp32s3",
    num_of_bits=8,
    setting=quant_setting,
    collate_fn=lambda x: x,
    device="cpu",
    error_report=True,
    skip_export=True,
    export_test_values=False,
)
