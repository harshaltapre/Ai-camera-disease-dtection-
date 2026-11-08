"""Task 62 (6): identify the test tensors embedded in E01_shift_fixed.espdl.

Model::test() failed on hardware against the model's own ground truth, so the
first question is what input that ground truth belongs to. This script extracts
the embedded test input/output and compares them, under several plausible
transformations, against the five parity tensors staged for the SD card.

Writes only into this folder (evidence), never into the SD staging tree.
"""

import hashlib
import struct
import sys
from pathlib import Path

import numpy as np
from esp_ppq.parser.espdl.FlatBuffers.Dl.Model import Model

ROOT = Path(r"D:\Student Projects\Plant_Disease_Identifier -loacal")
MODEL = ROOT / "model_deployment/phase7b_task3b/E01_shift_fixed/candidate.espdl"
PARITY_DIR = ROOT / "firmware/esp32/espdl_test_3b/sd_staging/plant_ai/test"
OUT_DIR = Path(__file__).resolve().parent


def load_graph(path):
    data = path.read_bytes()
    assert data[:4] == b"EDL2", data[:4]
    mode, size = struct.unpack_from("<II", data, 4)
    assert mode == 0, f"encrypted model ({mode}) is not handled"
    return Model.GetRootAs(data, 16).Graph()


def tensor_raw(tensor):
    out = bytearray()
    for i in range(tensor.RawDataLength()):
        out.extend(tensor.RawData(i).Bytes())
    return bytes(out)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def int8(values):
    return [v - 256 if v > 127 else v for v in values]


def diff_stats(a, b, label):
    xa, xb = np.frombuffer(a, dtype=np.uint8), np.frombuffer(b, dtype=np.uint8)
    if xa.size != xb.size:
        print(f"    {label:<28} size mismatch {xa.size} vs {xb.size}")
        return xa.size == xb.size and bool((xa == xb).all())
    same = int((xa == xb).sum())
    mad = float(np.abs(xa.astype(int) - xb.astype(int)).mean())
    exact = same == xa.size
    print(f"    {label:<28} identical={same}/{xa.size} ({same / xa.size * 100:5.1f}%) "
          f"mean|byte-diff|={mad:.3f}{'  <== EXACT MATCH' if exact else ''}")
    return exact


def main():
    graph = load_graph(MODEL)
    test_in = graph.TestInputsValue(0)
    test_out = graph.TestOutputsValue(0)
    in_bytes = tensor_raw(test_in)
    out_bytes = tensor_raw(test_out)

    n = int(np.prod([test_in.Dims(i) for i in range(test_in.DimsLength())]))
    print(f"embedded test_input: dims={[test_in.Dims(i) for i in range(test_in.DimsLength())]} "
          f"elements={n} raw_data={len(in_bytes)} B sha256={sha(in_bytes)[:32]}")
    print(f"embedded test_output: {len(out_bytes)} B raw, first 5 int8={int8(list(out_bytes[:5]))}")
    print(f"  full 16 B hex: {out_bytes[:16].hex(' ')}")
    (OUT_DIR / "embedded_test_input.bin").write_bytes(in_bytes[:n])
    (OUT_DIR / "embedded_test_output_raw.bin").write_bytes(out_bytes)

    parity = sorted(PARITY_DIR.glob("parity_input_0*.bin"))
    print(f"\n{len(parity)} parity tensors in {PARITY_DIR.name}/")
    for path in parity:
        payload = path.read_bytes()
        arr = np.frombuffer(payload, dtype=np.uint8)
        print(f"\n  {path.name}: {len(payload)} B sha256={sha(payload)[:32]}")
        diff_stats(in_bytes[:n], payload, "as-staged NHWC")
        chw = arr.reshape(224, 224, 3).transpose(2, 0, 1).tobytes()
        diff_stats(in_bytes[:n], chw, "NHWC->NCHW transpose")
        bgr = arr.reshape(224, 224, 3)[:, :, ::-1].tobytes()
        diff_stats(in_bytes[:n], bgr, "channel order reversed")
        rolled = np.roll(arr.reshape(224, 224, 3), 1, axis=0).tobytes()
        diff_stats(in_bytes[:n], rolled, "rows rolled by 1")

    print("\nnearest-miss summary (which staged tensor is closest to the embedded input):")
    best = []
    for path in parity:
        payload = path.read_bytes()
        xa = np.frombuffer(in_bytes[:n], dtype=np.uint8).astype(int)
        xb = np.frombuffer(payload, dtype=np.uint8).astype(int)
        best.append((int(np.abs(xa - xb).mean()), path.name))
    for mad, name in sorted(best):
        print(f"  {name}: mean|byte-diff|={mad:.4f}")


if __name__ == "__main__":
    sys.exit(main())
