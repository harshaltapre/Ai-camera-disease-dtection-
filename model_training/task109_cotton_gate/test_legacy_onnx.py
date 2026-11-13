import csv
import torch
from PIL import Image
from torchvision import transforms, models
from esp_ppq.api import espdl_quantize_onnx
from esp_ppq import QuantizationSettingFactory
from esp_ppq.executor import TorchExecutor

BASE = r"d:\Student Projects\Plant_Disease_Identifier -loacal\model_training\task109_cotton_gate"
eval_tf = transforms.Compose([
    transforms.Resize((224, 224)),
    transforms.ToTensor(),
    transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
])

m = models.mobilenet_v3_small(weights=None)
m.classifier[3] = torch.nn.Linear(m.classifier[3].in_features, 2)
m.load_state_dict(torch.load(f"{BASE}\\models\\gate_binary_best.pt", map_location="cpu"))
m.eval()

dummy = torch.randn(1, 3, 224, 224)
onnx_legacy = f"{BASE}\\models\\gate_binary_legacy13.onnx"
torch.onnx.export(
    m, dummy, onnx_legacy,
    opset_version=13,
    input_names=["input"], output_names=["logits"],
    dynamo=False,
)
print("Exported legacy opset 13 ONNX.")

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

graph = espdl_quantize_onnx(
    onnx_import_file=onnx_legacy,
    espdl_export_file=f"{BASE}\\models\\gate_binary_legacy13_int8.espdl",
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
