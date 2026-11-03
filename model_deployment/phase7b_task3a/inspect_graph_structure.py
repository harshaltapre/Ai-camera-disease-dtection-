import pickle
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "phase7b_task3"))
from common import ROOT, output_variable, restore_graph_links


def describe(name, graph):
    print(f"\n{name}: operations={len(graph.operations)} variables={len(graph.variables)}")
    print(f"  inputs={list(graph.inputs)}")
    print(f"  outputs={list(graph.outputs)}")
    ops = list(graph.operations.values())
    for op in ops[:8]:
        print(f"  op={op.name!r} type={op.type} inputs={[v.name for v in op.inputs]} outputs={[v.name for v in op.outputs]}")
    for candidate in ["node_Conv_506", "node_conv2d_2", "node_linear", "node_linear_1"]:
        if candidate in graph.operations:
            op = graph.operations[candidate]
            config = getattr(op, "config", None)
            scales = []
            if config:
                for cfg in config.input_quantization_config + config.output_quantization_config:
                    scale = getattr(cfg, "scale", None)
                    scales.append(None if scale is None else scale.detach().cpu().numpy().ravel().shape)
            print(f"  {candidate}: inputs={[v.name for v in op.inputs]} outputs={[v.name for v in op.outputs]} scale_shapes={scales}")


def main():
    from esp_ppq.api.interface import load_onnx_graph

    fp32 = load_onnx_graph(str(ROOT / "mobilenet_v3_small.onnx"))
    describe("fp32_onnx_graph", fp32)

    for experiment in ["E01_kl_eq_tqt_100", "E03_minmax_eq_tqt_300", "E07_kl_eq_tqt_100_per_channel"]:
        path = ROOT / "model_deployment" / "phase7b_task3" / "experiments" / experiment / "graph.pkl"
        with open(path, "rb") as f:
            graph = restore_graph_links(pickle.load(f))
        describe(experiment, graph)
        print(f"  output_scale={float(output_variable(graph).source_op.config.output_quantization_config[0].scale)}")


if __name__ == "__main__":
    main()
