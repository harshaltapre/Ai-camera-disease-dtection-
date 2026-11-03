from pathlib import Path
import onnx
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "phase7b_task3"))
from common import ROOT


def main():
    model = onnx.load(str(ROOT / "mobilenet_v3_small.onnx"))
    for index, node in enumerate(model.graph.node[:20]):
        print(f"{index}: name={node.name!r} op={node.op_type} inputs={list(node.input)} outputs={list(node.output)}")
    print("...")
    for index, node in enumerate(model.graph.node[-8:], start=len(model.graph.node) - 8):
        print(f"{index}: name={node.name!r} op={node.op_type} inputs={list(node.input)} outputs={list(node.output)}")


if __name__ == "__main__":
    main()
