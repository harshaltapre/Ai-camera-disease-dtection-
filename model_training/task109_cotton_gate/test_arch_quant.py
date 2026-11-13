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
train_rows = list(csv.DictReader(open(f"{BASE}\\manifests\\train_manifest.csv")))
calib_rows = (
    [r for r in train_rows if r["three_class_label"] == "Cotton_Leaf"][:16]
    + [r for r in train_rows if r["three_class_label"] == "Non_Cotton_Leaf"][:16]
    + [r for r in train_rows if r["three_class_label"] == "Non_Leaf_Object"][:16]
)
calib = [eval_tf(Image.open(r["path"]).convert("RGB")).unsqueeze(0) for r in calib_rows]

for name, builder in [
    ("mobilenet_v2", lambda: models.mobilenet_v2(weights=models.MobileNet_V2_Weights.IMAGENET1K_V1)),
    ("shufflenet_v2_x0_5", lambda: models.shufflenet_v2_x0_5(weights=models.ShuffleNet_V2_X0_5_Weights.IMAGENET1K_V1)),
]:
    print(f"\n=== Testing {name} ===")
    m = builder().eval()
    onnx_p = f"{BASE}\\models\\test_{name}.onnx"
    espdl_p = f"{BASE}\\models\\test_{name}.espdl"
    torch.onnx.export(m, torch.randn(1, 3, 224, 224), onnx_p, opset_version=13, dynamo=False)
    qs = QuantizationSettingFactory.espdl_setting()
    qs.quantize_activation_setting.calib_algorithm = "kl"
    qs.equalization = True
    graph = espdl_quantize_onnx(
        onnx_import_file=onnx_p,
        espdl_export_file=espdl_p,
        calib_dataloader=calib,
        calib_steps=len(calib),
        input_shape=[1, 3, 224, 224],
        target="esp32s3",
        num_of_bits=8,
        setting=qs,
        collate_fn=lambda x: x,
        device="cpu",
        error_report=False,
        skip_export=False,
        export_test_values=False,
    )
    ex = TorchExecutor(graph=graph, device="cpu")
    with torch.no_grad():
        fp = m(calib[0]).numpy()[0][:5]
    q = ex.forward(calib[0])[0].detach().numpy()[0][:5]
    print(f"{name} FP32[:5]={fp} | INT8[:5]={q}")
