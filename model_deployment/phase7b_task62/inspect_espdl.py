"""Task 62 (6): inspect the ESP-DL artifact itself, offline.

Answers two questions that no hardware run can answer:
  * Is the input tensor embedded in E01_shift_fixed.espdl (the one Model::test()
    assigns) byte-identical to any parity_input_NN.bin we feed the device?
  * Does the output embedded alongside it agree with parity_pc_reference.json?

Reads only. Writes nothing to the model or to the SD staging tree.
"""

import hashlib
import struct
import sys
from pathlib import Path

from esp_ppq.parser.espdl.FlatBuffers.Dl.Model import Model

ROOT = Path(r"D:\Student Projects\Plant_Disease_Identifier -loacal")
MODEL = ROOT / "model_deployment/phase7b_task3b/E01_shift_fixed/candidate.espdl"
PARITY_DIR = ROOT / "firmware/esp32/espdl_test_3b/sd_staging/plant_ai/test"
REFERENCE = ROOT / "model_deployment/phase7b_task3b/parity_e01/parity_pc_reference.json"

DATA_TYPES = {0: "UNDEFINED", 1: "FLOAT", 2: "UINT8", 3: "INT8", 4: "UINT16",
              5: "INT16", 6: "INT32", 7: "INT64", 8: "STRING", 9: "BOOL",
              10: "FLOAT16", 11: "DOUBLE", 12: "UINT32", 13: "UINT64"}


def flatbuffer_from_espdl(path):
    """EDL2 header, per fbs_loader.cpp:292-324: magic[4], mode@4, size@8, payload@16.

    Every 4-byte aligned offset in the first 64 B is also parsed as a cross-check,
    so a wrong header assumption shows up as an empty graph instead of silent zeros.
    """
    data = path.read_bytes()
    magic = data[:4]
    if magic != b"EDL2":
        raise SystemExit(f"only single-model EDL2 files are supported here, got {magic!r}")
    mode, size = struct.unpack_from("<II", data, 4)
    payload_offset = 16
    print(f"{path.name}: magic={magic.decode()} encryption_mode={mode} "
          f"fbs_size={size} B payload_offset={payload_offset} file={len(data)} B")
    if mode not in (0, 1):
        raise SystemExit(f"unexpected encryption mode {mode} - header assumption is wrong")

    def graph_at(offset):
        try:
            graph = Model.GetRootAs(data, offset).Graph()
            return (graph.NodeLength(), graph.InitializerLength(),
                    graph.TestInputsValueLength(), graph.TestOutputsValueLength())
        except Exception:
            return None

    declared = graph_at(payload_offset)
    if not declared:
        raise SystemExit(f"no populated graph at payload offset {payload_offset}")
    print(f"  at {payload_offset}: nodes={declared[0]} initializers={declared[1]} "
          f"test_inputs={declared[2]} test_outputs={declared[3]}")
    others = [o for o in range(0, 64, 4)
              if o != payload_offset and graph_at(o) and graph_at(o)[0] > 0]
    if others:
        print(f"  WARNING: other offsets also parse as a graph: {others}")
    return data, payload_offset


def tensor_bytes(tensor):
    """raw_data is a vector of 16-byte AlignedBlocks; last block is padded."""
    count = tensor.RawDataLength()
    if count == 0:
        return b""
    out = bytearray()
    for i in range(count):
        block = tensor.RawData(i)
        out.extend(block.Bytes())
    return bytes(out)


def describe_tensor(tensor, label, expected_len=None):
    if tensor is None:
        print(f"{label}: ABSENT")
        return None
    name = tensor.Name().decode() if tensor.Name() else "(unnamed)"
    dims = [tensor.Dims(i) for i in range(tensor.DimsLength())]
    exps = [tensor.Exponents(i) for i in range(tensor.ExponentsLength())]
    payload = tensor_bytes(tensor)
    sha = hashlib.sha256(payload).hexdigest()
    print(f"{label}: name={name} dtype={DATA_TYPES.get(tensor.DataType())} "
          f"dims={dims} exponents={exps} raw_data={len(payload)} B sha256={sha[:16]}...")
    if expected_len is not None and len(payload) > expected_len:
        payload = payload[:expected_len]
    return {"name": name, "dims": dims, "exponents": exps, "sha256": sha, "bytes": payload}


def numel(dims):
    n = 1
    for d in dims:
        n *= int(d)
    return n


def main():
    data, payload_offset = flatbuffer_from_espdl(MODEL)
    model = Model.GetRootAs(data, payload_offset)
    graph = model.Graph()
    print(f"producer={model.ProducerName().decode() if model.ProducerName() else '?'} "
          f"nodes={graph.NodeLength()} initializers={graph.InitializerLength()} "
          f"value_info={graph.ValueInfoLength()}")

    print("\nmetadata_props:")
    for i in range(model.MetadataPropsLength()):
        entry = model.MetadataProps(i)
        print(f"  {entry.Key().decode()} = {entry.Value().decode()}")

    print("\ngraph inputs:")
    for i in range(graph.InputLength()):
        vi = graph.Input(i)
        exps = [vi.Exponents(j) for j in range(vi.ExponentsLength())]
        print(f"  {vi.Name().decode()} exponents={exps}")
    print("graph outputs:")
    for i in range(graph.OutputLength()):
        vi = graph.Output(i)
        exps = [vi.Exponents(j) for j in range(vi.ExponentsLength())]
        print(f"  {vi.Name().decode()} exponents={exps}")

    print("\nnodes (op_type -> output):")
    for i in range(graph.NodeLength()):
        node = graph.Node(i)
        op = node.OpType().decode() if node.OpType() else "?"
        name = node.Name().decode() if node.Name() else ""
        outs = [node.Output(j).decode() for j in range(node.OutputLength())]
        ins = [node.Input(j).decode() for j in range(node.InputLength())]
        tag = "  <== LAST NODE" if i == graph.NodeLength() - 1 else ""
        if i < 3 or i >= graph.NodeLength() - 4:
            print(f"  [{i:03d}] {op:<22} name={name:<28} in={ins} out={outs}{tag}")

    print("\nembedded test tensors:")
    tests_in = [graph.TestInputsValue(i) for i in range(graph.TestInputsValueLength())]
    tests_out = [graph.TestOutputsValue(i) for i in range(graph.TestOutputsValueLength())]
    if not tests_in or not tests_out:
        print("  ABSENT - the model was exported without test values")

    info_in = None
    for t in tests_in:
        info_in = describe_tensor(t, "  test_input", expected_len=None)
    info_out = None
    for t in tests_out:
        raw = describe_tensor(t, "  test_output", expected_len=None)
        if raw:
            n = numel(raw["dims"]) or 5
            vals = list(raw["bytes"][:n])
            vals = [v - 256 if v > 127 else v for v in vals]
            raw["int8"] = vals
            print(f"    as int8: {vals}")
            info_out = raw

    print("\ncomparison with the parity inputs staged for the SD card:")
    for bin_path in sorted(PARITY_DIR.glob("parity_input*.bin")):
        payload = bin_path.read_bytes()
        sha = hashlib.sha256(payload).hexdigest()
        hit = ""
        if info_in and sha == info_in["sha256"][:64]:
            hit = "  <== EXACTLY the embedded test input"
        print(f"  {bin_path.name}: {len(payload)} B sha256={sha[:16]}...{hit}")

    if REFERENCE.exists():
        import json
        ref = json.loads(REFERENCE.read_text(encoding="utf-8"))
        print("\nPC reference vs embedded test output:")
        for sample in ref.get("samples", []):
            print(f"  {sample['bin_file']}: pc_raw_int8_output={sample['pc_raw_int8_output']}")
        if info_out:
            print(f"  embedded test_output int8 = {info_out['int8']}")


if __name__ == "__main__":
    sys.exit(main())
