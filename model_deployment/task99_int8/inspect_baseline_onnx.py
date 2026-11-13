import onnx
from collections import Counter

model = onnx.load("mobilenet_v3_small.onnx")
print("Baseline ONNX Graph Name:", model.graph.name)
print("IR Version:", model.ir_version)
print("Opset:", [f"{x.domain or 'ai.onnx'}:{x.version}" for x in model.opset_import])
print("Inputs:", [(inp.name, [d.dim_value or d.dim_param for d in inp.type.tensor_type.shape.dim]) for inp in model.graph.input])
print("Outputs:", [(out.name, [d.dim_value or d.dim_param for d in out.type.tensor_type.shape.dim]) for out in model.graph.output])

op_types = Counter([n.op_type for n in model.graph.node])
print("Op Type Counts:", dict(op_types))

print("\nFirst 10 nodes:")
for n in model.graph.node[:10]:
    print(f"  {n.name} ({n.op_type}) -> inputs: {n.input}, outputs: {n.output}")

print("\nLast 5 nodes:")
for n in model.graph.node[-5:]:
    print(f"  {n.name} ({n.op_type}) -> inputs: {n.input}, outputs: {n.output}")
