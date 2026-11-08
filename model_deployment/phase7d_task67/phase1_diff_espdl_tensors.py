"""Task #67 Phase 1: tensor-level diff between the production .espdl and the reconstruction.

The full production recipe reproduced every per-tensor exponent and the exact file
size, yet 94% of the bytes differ. This splits that difference by tensor so the
finding can be stated precisely: which payloads changed, by how many quantisation
steps, and whether the embedded test vectors changed.
"""

import hashlib
import json
import struct
import sys
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(r"D:\Student Projects\Plant_Disease_Identifier -loacal\venv_espdl\Lib\site-packages")))
from esp_ppq.parser.espdl.FlatBuffers.Dl.Model import Model  # noqa: E402

PROD = Path(r"D:\Student Projects\Plant_Disease_Identifier -loacal\model_deployment\espdl_w8a8_optimized_output\cotton_disease_espdl_w8a8_optimized.espdl")
RECON = Path(r"D:\Student Projects\Plant_Disease_Identifier -loacal\model_deployment\phase7d_task67\phase1\espdl\cotton_disease_espdl_w8a8_full.espdl")
OUT = Path(r"D:\Student Projects\Plant_Disease_Identifier -loacal\model_deployment\phase7d_task67\phase1\espdl_tensor_diff.json")


def graph_tensors(path):
    data = path.read_bytes()
    assert data[:4] == b"EDL2", data[:4]
    mode, _size = struct.unpack_from("<II", data, 4)
    graph = Model.GetRootAs(data, 16).Graph()

    def collect(vector_getter, item_getter):
        table = {}
        count = vector_getter()
        for i in range(count):
            tensor = item_getter(i)
            name = tensor.Name().decode()
            dims = [tensor.Dims(d) for d in range(tensor.DimsLength())]
            raw = bytearray()
            for b in range(tensor.RawDataLength()):
                raw.extend(tensor.RawData(b).Bytes())
            table[name] = {"dims": dims, "dtype": tensor.DataType(), "bytes": bytes(raw)}
        return table

    return {
        "initializers": collect(graph.InitializerLength, graph.Initializer),
        "test_input": collect(graph.TestInputsValueLength, graph.TestInputsValue),
        "test_output": collect(graph.TestOutputsValueLength, graph.TestOutputsValue),
    }


def compare(a, b, dtype):
    """Elementwise difference between two raw payloads."""
    n = min(len(a), len(b)) // np.dtype(dtype).itemsize
    x = np.frombuffer(a[:n * np.dtype(dtype).itemsize], dtype=dtype)
    y = np.frombuffer(b[:n * np.dtype(dtype).itemsize], dtype=dtype)
    delta = (x.astype(np.int64) - y.astype(np.int64))
    nonzero = int(np.count_nonzero(delta))
    magnitude = Counter(int(v) for v in np.abs(delta[delta != 0]))
    return {
        "elements": int(x.size),
        "elements_compared": n,
        "elements_differing": nonzero,
        "max_abs_step_difference": int(np.abs(delta).max()) if delta.size else 0,
        "step_histogram": {str(k): v for k, v in sorted(magnitude.items())[:8]},
    }


def main():
    prod, recon = graph_tensors(PROD), graph_tensors(RECON)
    report = {"production": str(PROD), "reconstruction": str(RECON),
              "production_sha256": hashlib.sha256(PROD.read_bytes()).hexdigest(),
              "reconstruction_sha256": hashlib.sha256(RECON.read_bytes()).hexdigest()}

    print("=" * 78)
    print("ESP-DL TENSOR-LEVEL DIFF: production vs reconstruction")
    print("=" * 78)
    for section in ("initializers", "test_input", "test_output"):
        p, r = prod[section], recon[section]
        shared = sorted(set(p) & set(r))
        only_p = sorted(set(p) - set(r))
        only_r = sorted(set(r) - set(p))
        differing, identical, detail = [], 0, {}
        for name in shared:
            if p[name]["bytes"] == r[name]["bytes"]:
                identical += 1
                continue
            count = int(np.prod(p[name]["dims"])) if p[name]["dims"] else 0
            item = len(p[name]["bytes"]) // count if count else 1
            dtype = {1: np.int8, 4: np.int32, 8: np.int64}.get(item, np.uint8)
            differing.append(name)
            detail[name] = {"dims": p[name]["dims"],
                            "recon_dims": r[name]["dims"],
                            "dtype": str(dtype.__name__),
                            **compare(p[name]["bytes"], r[name]["bytes"], dtype)}
        print(f"\n[{section}] production={len(p)} reconstruction={len(r)} shared={len(shared)} "
              f"identical={identical} differing={len(differing)}")
        if only_p or only_r:
            print(f"  only_in_production={only_p[:6]} only_in_reconstruction={only_r[:6]}")
        for name in differing[:8]:
            d = detail[name]
            print(f"  {name:34s} dims={d['dims']} differing {d['elements_differing']}/{d['elements']} "
                  f"max|step|={d['max_abs_step_difference']} hist={d['step_histogram']}")
        report[section] = {
            "production_tensors": len(p), "reconstruction_tensors": len(r),
            "shared": len(shared), "identical": identical, "differing": len(differing),
            "only_in_production": only_p[:20], "only_in_reconstruction": only_r[:20],
            "shared_payload_bytes": sum(len(p[n]["bytes"]) for n in shared),
            "differing_bytes": sum(len(p[n]["bytes"]) for n in differing),
            "differing_detail": detail,
        }

    # test vectors, the pair the device self-test compares against
    for section in ("test_input", "test_output"):
        p = list(prod[section].values())
        r = list(recon[section].values())
        if p and r:
            gt_p = np.frombuffer(p[0]["bytes"][:5], dtype=np.int8)
            gt_r = np.frombuffer(r[0]["bytes"][:5], dtype=np.int8)
            print(f"\n[{section}] production[:5]={gt_p.tolist()}  reconstruction[:5]={gt_r.tolist()}")
            report[section + "_head"] = {"production": gt_p.tolist(), "reconstruction": gt_r.tolist()}

    all_identical = all(report[s]["identical"] == report[s]["shared"] and not report[s]["differing"]
                        for s in ("initializers",))
    report["all_shared_tensors_identical"] = all_identical
    print("\n" + "=" * 78)
    print(f"  exact graph reproduction (every shared tensor byte-identical): {all_identical}")
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"  wrote {OUT}")


if __name__ == "__main__":
    main()
