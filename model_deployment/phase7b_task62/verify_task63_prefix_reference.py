"""Task 63 Option A: PC reference for the unchanged pre-fix E01 artifact.

Runs the original graph against the already staged parity_input_00.bin. It does
not modify either model, the graph, or the input; it writes only this task's JSON.
"""

import hashlib
import json
import pickle
import struct
import sys
from pathlib import Path

import numpy as np
import torch

ROOT = Path(r"D:\Student Projects\Plant_Disease_Identifier -loacal")
sys.path.insert(0, str(ROOT / "model_deployment" / "phase7b_task3"))

from common import restore_graph_links, set_deterministic  # noqa: E402

from esp_ppq.executor import TorchExecutor  # noqa: E402
from esp_ppq.parser.espdl.FlatBuffers.Dl.Model import Model  # noqa: E402
from esp_ppq.quantization.qfunction.linear import PPQLinearQuant_toInt  # noqa: E402

PREFIX_DIR = ROOT / "model_deployment/phase7b_task3/experiments/E01_kl_eq_tqt_100"
MODEL = PREFIX_DIR / "candidate.espdl"
GRAPH = PREFIX_DIR / "graph.pkl"
INPUT = ROOT / "firmware/esp32/espdl_test_3b/sd_staging/plant_ai/test/parity_input_00.bin"
OUT = Path(__file__).resolve().parent / "task63_prefix_pc_reference.json"


def raw_of(tensor):
    data = bytearray()
    for i in range(tensor.RawDataLength()):
        data.extend(tensor.RawData(i).Bytes())
    return bytes(data)


def embedded(path):
    data = path.read_bytes()
    assert data[:4] == b"EDL2" and struct.unpack_from("<I", data, 4)[0] == 0
    graph = Model.GetRootAs(data, 16).Graph()
    result = {}
    for key, getter in (("input", graph.TestInputsValue), ("output", graph.TestOutputsValue)):
        tensor = getter(0)
        dims = [tensor.Dims(i) for i in range(tensor.DimsLength())]
        n = int(np.prod(dims))
        result[key] = {
            "name": tensor.Name().decode(),
            "dims": dims,
            "exponents": [tensor.Exponents(i) for i in range(tensor.ExponentsLength())],
            "sha256": hashlib.sha256(raw_of(tensor)[:n]).hexdigest(),
            "bytes": raw_of(tensor)[:n],
        }
    return result


def main():
    set_deterministic(0)
    model_bytes = MODEL.read_bytes()
    input_bytes = INPUT.read_bytes()
    assert len(input_bytes) == 224 * 224 * 3
    assert hashlib.sha256(input_bytes).hexdigest() == "ed64f6c32dbea762103e36977081b96d37f272c0e5c5f3c7e50fb97baecb1d96"
    embedded_tensors = embedded(MODEL)
    embedded_input = embedded_tensors["input"]
    embedded_output = embedded_tensors["output"]
    assert embedded_input["exponents"] == [-6]
    assert embedded_output["exponents"] == [-5]
    embedded_gt = np.frombuffer(embedded_output["bytes"][:5], dtype=np.int8).tolist()

    with open(GRAPH, "rb") as f:
        graph = restore_graph_links(pickle.load(f))
    x = np.frombuffer(input_bytes, dtype=np.int8).reshape(224, 224, 3).astype(np.float32) * (2.0 ** -6)
    x = torch.from_numpy(np.transpose(x, (2, 0, 1))[np.newaxis].copy())
    executor = TorchExecutor(graph=graph, device="cpu")
    logits = executor.forward(inputs=x)[0].detach().cpu().numpy().ravel()
    output_var = list(graph.outputs.values())[0]
    config = output_var.source_op.config.output_quantization_config[0]
    raw = PPQLinearQuant_toInt(torch.from_numpy(logits.astype(np.float32)), config)
    raw = np.clip(raw.detach().cpu().numpy().ravel(), -128, 127).astype(np.int8)

    report = {
        "task": "Task 63 Option A pre-fix E01 PC reference",
        "model": str(MODEL),
        "model_sha256": hashlib.sha256(model_bytes).hexdigest(),
        "model_size": len(model_bytes),
        "model_sha256_verified": hashlib.sha256(model_bytes).hexdigest() == "67d11c623764317510b07081400027acd852d732ab13d4328790fc288af170b5",
        "input": str(INPUT),
        "input_sha256": hashlib.sha256(input_bytes).hexdigest(),
        "input_exponent": -6,
        "output_exponent": -5,
        "pc_raw_int8_output": raw.tolist(),
        "pc_dequantized_output": (raw.astype(np.float32) * (2.0 ** -5)).tolist(),
        "pc_predicted_class": int(np.argmax(raw)),
        "embedded_input_sha256": embedded_input["sha256"],
        "embedded_ground_truth_int8": embedded_gt,
    }
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    print(f"report -> {OUT}")


if __name__ == "__main__":
    main()
