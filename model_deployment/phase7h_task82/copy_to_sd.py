import shutil
import os
import hashlib

src = r"model_deployment/phase7h_task82/artifacts/candidate_tqt_t1.espdl"
dst = r"E:/plant_ai/model/candidate_t1.espdl"

print(f"Source file: {src}")
print(f"Destination: {dst}")

shutil.copyfile(src, dst)

sz = os.path.getsize(dst)
with open(dst, "rb") as f:
    h = hashlib.sha256(f.read()).hexdigest()

expected_hash = "168b08e6f07b850f149200c867ebb30ae816dc288f5d6692f97934ef18a3e603"
expected_size = 1636464

print(f"Copied file size: {sz} bytes")
print(f"Copied file SHA-256: {h}")
print(f"Size match: {sz == expected_size}")
print(f"Hash match: {h == expected_hash}")

# Verify preserved models
e01_path = r"E:/plant_ai/model/E01.espdl"
e01_shift_path = r"E:/plant_ai/model/E01_shift_fixed.espdl"
e01_exp_path = r"E:/plant_ai/model/E01_task77_exp.espdl"

for name, path in [("E01.espdl", e01_path), ("E01_shift_fixed.espdl", e01_shift_path), ("E01_task77_exp.espdl", e01_exp_path)]:
    if os.path.exists(path):
        psz = os.path.getsize(path)
        with open(path, "rb") as f:
            ph = hashlib.sha256(f.read()).hexdigest()
        print(f"Preserved {name}: {psz} bytes | SHA-256: {ph}")
    else:
        print(f"Preserved {name}: NOT FOUND")
