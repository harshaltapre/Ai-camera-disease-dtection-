import csv
import torch
import onnxruntime as ort
from PIL import Image
from torchvision import transforms, models
from esp_ppq.api import espdl_quantize_onnx
from esp_ppq.executor import TorchExecutor

BASE = r"d:\Student Projects\Plant_Disease_Identifier -loacal\model_training\task109_cotton_gate"
eval_tf = transforms.Compose([
    transforms.Resize((224, 224)),
    transforms.ToTensor(),
    transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
])

val_rows = list(csv.DictReader(open(f"{BASE}\\manifests\\val_manifest.csv")))
cotton = [r for r in val_rows if r["binary_label"] == "Cotton_Leaf"][:3]
non = [r for r in val_rows if r["binary_label"] != "Cotton_Leaf"][:3]
samples = cotton + non

xs = [eval_tf(Image.open(r["path"]).convert("RGB")) for r in samples]
x_batch = torch.stack(xs, dim=0)

# 1. PyTorch FP32
m = models.mobilenet_v3_small(weights=None)
m.classifier[3] = torch.nn.Linear(m.classifier[3].in_features, 2)
m.load_state_dict(torch.load(f"{BASE}\\models\\gate_binary_best.pt", map_location="cpu"))
m.eval()
with torch.no_grad():
    pt_out = m(x_batch)
print("PyTorch FP32 logits:\n", pt_out.numpy())

# 2. ONNX FP32
sess = ort.InferenceSession(f"{BASE}\\models\\gate_binary.onnx", providers=["CPUExecutionProvider"])
in_name = sess.get_inputs()[0].name
for i in range(len(samples)):
    o = sess.run(None, {in_name: x_batch[i:i+1].numpy()})[0]
    print(f"ONNX FP32 [{i}] ({samples[i]['binary_label']}):", o)

# 3. ESP-PPQ TorchExecutor
train_rows = list(csv.DictReader(open(f"{BASE}\\manifests\\train_manifest.csv")))[:64]
calib = [eval_tf(Image.open(r["path"]).convert("RGB")).unsqueeze(0) for r in train_rows]
graph = espdl_quantize_onnx(
    onnx_import_file=f"{BASE}\\models\\gate_binary.onnx",
    espdl_export_file=f"{BASE}\\models\\gate_binary_int8.espdl",
    calib_dataloader=calib,
    calib_steps=len(calib),
    input_shape=[1, 3, 224, 224],
    target="esp32s3",
    num_of_bits=8,
    collate_fn=lambda x: x,
    device="cpu",
    error_report=False,
    skip_export=True,
    export_test_values=False,
)
ex = TorchExecutor(graph=graph, device="cpu")
for i in range(len(samples)):
    o = ex.forward(x_batch[i:i+1])[0].detach().numpy()
    print(f"ESP-PPQ INT8 [{i}] ({samples[i]['binary_label']}):", o)
