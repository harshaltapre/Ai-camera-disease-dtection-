"""
INT8 Operator Extraction using LiteRT Interpreter
Run this in Google Colab to extract actual operators from the INT8 model
"""

print("Installing ai_edge_litert for operator extraction...")
!pip install ai-edge-litert

import sys
sys.path.insert(0, '/usr/local/lib/python3.13/dist-packages')

from ai_edge_litert import Interpreter
import json

MODEL_PATH = "cotton_disease_deployment_int8/cotton_dint8.tflite"
OUTPUT_DIR = "verification_reports"

print(f"\nLoading model: {MODEL_PATH}")
interpreter = Interpreter(MODEL_PATH)

# Get model information
model_info = interpreter.model_info()

print(f"\nModel Info:")
print(f"  Version: {model_info.version}")
print(f"  Signature defs: {list(model_info.signature_defs.keys())}")

# Extract operators
operators = []
op_counter = {}

for signature_name, signature_def in model_info.signature_defs.items():
    print(f"\nSignature: {signature_name}")
    print(f"  Inputs: {list(signature_def.inputs.keys())}")
    print(f"  Outputs: {list(signature_def.outputs.keys())}")
    
    # Try to get subgraph information
    try:
        subgraph = interpreter.get_subgraph(signature_name)
        print(f"  Subgraph: {subgraph}")
    except:
        print(f"  Subgraph: Not available")

# Get detailed model structure
print(f"\nDetailed structure:")
print(model_info)

# Try to get operator details through metadata
try:
    metadata = interpreter.metadata()
    print(f"\nMetadata: {metadata}")
except:
    print("Metadata not available")

# Save what we can extract
report = {
    "model_info": str(model_info),
    "signature_defs": {name: str(defn) for name, defn in model_info.signature_defs.items()},
    "note": "LiteRT interpreter provides high-level model info, but low-level operator extraction may require TensorFlow 2.20"
}

with open(f"{OUTPUT_DIR}/litert_operator_report.json", 'w') as f:
    json.dump(report, f, indent=2)

print(f"\nReport saved: {OUTPUT_DIR}/litert_operator_report.json")
