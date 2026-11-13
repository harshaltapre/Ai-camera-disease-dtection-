import os

gate_path = "model_training/task109_cotton_gate/models/gate_binary_robust_int8.espdl"
t99_path = "candidate_task99.espdl" if os.path.exists("candidate_task99.espdl") else None
if not t99_path:
    # search for candidate_task99.espdl
    for root, dirs, files in os.walk("."):
        if "candidate_task99.espdl" in files:
            t99_path = os.path.join(root, "candidate_task99.espdl")
            break

print(f"Gate path: {gate_path}, size: {os.path.getsize(gate_path)}")
print(f"Task99 path: {t99_path}, size: {os.path.getsize(t99_path) if t99_path else 'None'}")

# Check step3_evaluate_quantized_gates.py to see how gate model was evaluated
with open("model_training/task109_cotton_gate/step3b_evaluate_domain_robust_gate.py", "r") as f:
    text = f.read()
    for line in text.splitlines():
        if "quantize" in line or "input" in line or "transform" in line or "shape" in line or "transpose" in line or "permute" in line:
            print("EVAL LINE:", line)
