"""Task #67 Phase 1: can the production W8A8 PPQ graph be reconstructed?

The production model (cotton_disease_espdl_w8a8_optimized.espdl, sha256
a9e8ea14...) was exported by candidate_a_optimized_w8a8.py, which never saved the
PPQ graph itself -- only the flatbuffer plus .json/.info sidecars. This script
re-runs that recipe into an isolated directory and measures how close the result
is to the production artifact.

Safety: espdl_quantize_onnx can overwrite the ONNX it is given (espdl_interface.py
saves the simplified model back to onnx_import_file), so the source ONNX is copied
and only the copy is ever passed to the library. Production model, sidecars, ONNX
and datasets are opened read-only and re-hashed afterwards to prove nothing moved.

Modes:
  plumbing -- KL calibration only, equalization and TQT disabled. Fast; proves the
             recipe runs end-to-end and isolates how far calibration alone gets.
  full     -- the production recipe verbatim (KL + equalization + TQT 800).
"""

import hashlib
import io
import json
import os
import pickle
import platform
import re
import shutil
import sys
import time
from pathlib import Path

if sys.platform == "win32":
    # ESP-PPQ prints unicode layer names; the default cp1252 console aborts on them.
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

import numpy as np
import torch
from torch.utils.data import DataLoader, Dataset

ROOT = Path(r"D:\Student Projects\Plant_Disease_Identifier -loacal")
WORK = ROOT / "model_deployment" / "phase7d_task67" / "phase1"
ONNX_SOURCE = ROOT / "mobilenet_v3_small.onnx"
PRODUCTION_DIR = ROOT / "model_deployment" / "espdl_w8a8_optimized_output"
PRODUCTION_ESPDL = PRODUCTION_DIR / "cotton_disease_espdl_w8a8_optimized.espdl"
PRODUCTION_INFO = PRODUCTION_DIR / "cotton_disease_espdl_w8a8_optimized.info"
PRODUCTION_JSON = PRODUCTION_DIR / "cotton_disease_espdl_w8a8_optimized.json"
TEST_DATASET_PATH = ROOT / "datasets" / "processed" / "test"

TARGET = "esp32s3"
INPUT_SIZE = 224
MEAN = [0.485, 0.456, 0.406]
STD = [0.229, 0.224, 0.225]

EXPONENT_RE = re.compile(r"^\s*%([^\[,]+)\[[A-Z0-9]+, [^\]]*\], exponents: \[([^\]]*)\]")


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def snapshot():
    paths = [ONNX_SOURCE, PRODUCTION_ESPDL, PRODUCTION_INFO, PRODUCTION_JSON]
    return {str(p): (p.stat().st_size, sha256(p)) for p in paths if p.exists()}


def parse_exponents(info_path):
    """tensor name -> exponent list, from an ESP-PPQ .info dump."""
    table = {}
    with open(info_path, "r", encoding="utf-8", errors="replace") as handle:
        for line in handle:
            match = EXPONENT_RE.match(line)
            if match:
                values = [int(v.strip()) for v in match.group(2).split(",") if v.strip()]
                table[match.group(1)] = values
    return table


class CalibrationDataset(Dataset):
    """Byte-for-byte the production selector: os.listdir order, first 20 per class."""

    def __init__(self, dataset_path, samples_per_class=20):
        self.samples = []
        for class_name in sorted([d for d in os.listdir(dataset_path)
                                  if os.path.isdir(os.path.join(dataset_path, d))]):
            class_path = os.path.join(dataset_path, class_name)
            img_files = [f for f in os.listdir(class_path)
                         if f.lower().endswith((".jpg", ".jpeg", ".png"))]
            for img_file in img_files[:samples_per_class]:
                self.samples.append(os.path.join(class_path, img_file))

    def __len__(self):
        return len(self.samples)

    def __getitem__(self, idx):
        from PIL import Image
        image = Image.open(self.samples[idx]).convert("RGB")
        image = image.resize((INPUT_SIZE, INPUT_SIZE))
        array = np.array(image, dtype=np.float32) / 255.0
        array = (array - np.array(MEAN, dtype=np.float32)) / np.array(STD, dtype=np.float32)
        return torch.from_numpy(array.transpose(2, 0, 1)[np.newaxis])


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "full"
    assert mode in {"plumbing", "full"}, mode
    WORK.mkdir(parents=True, exist_ok=True)

    before = snapshot()
    report = {
        "task": "Task #67 Phase 1: W8A8 PPQ graph reconstruction",
        "mode": mode,
        "started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "environment": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "torch": torch.__version__,
            "numpy": np.__version__,
            "threads": torch.get_num_threads(),
        }
    }
    try:
        import esp_ppq
        report["environment"]["esp_ppq_location"] = str(Path(esp_ppq.__file__).parent)
    except Exception:
        pass
    import importlib.metadata as md
    for package in ("esp-ppq", "onnx", "onnxsim", "onnxruntime", "pillow", "protobuf", "flatbuffers"):
        try:
            report["environment"][package] = md.version(package)
        except Exception:
            report["environment"][package] = None

    print("=" * 78, flush=True)
    print(f"PHASE 1 RECONSTRUCTION -- mode={mode}", flush=True)
    print("=" * 78, flush=True)
    for key, (size, value) in before.items():
        print(f"  read-only baseline {size:>9} B  {value[:16]}...  {Path(key).name}", flush=True)
    report["read_only_baseline"] = {Path(k).name: {"size": s, "sha256": h} for k, (s, h) in before.items()}

    # --- isolate the ONNX: the library may rewrite the file it is handed -------
    onnx_work = WORK / "onnx" / ONNX_SOURCE.name
    onnx_work.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ONNX_SOURCE, onnx_work)
    assert sha256(onnx_work) == before[str(ONNX_SOURCE)][1], "ONNX copy mismatch"
    print(f"\n  working ONNX copy: {onnx_work}", flush=True)

    # --- calibration, recorded this time (production run recorded nothing) -----
    calib = CalibrationDataset(str(TEST_DATASET_PATH), samples_per_class=20)
    manifest = [{"path": str(Path(p).relative_to(ROOT)), "sha256": sha256(p)} for p in calib.samples]
    (WORK / "calibration_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"  calibration samples: {len(calib)} (order = os.listdir, first 20 per class)", flush=True)
    report["calibration"] = {"count": len(calib), "manifest_file": "calibration_manifest.json",
                             "first_five": [m["path"] for m in manifest[:5]]}

    from esp_ppq import QuantizationSettingFactory
    from esp_ppq.api import espdl_quantize_onnx

    setting = QuantizationSettingFactory.espdl_setting()
    setting.quantize_activation_setting.calib_algorithm = "kl"
    if mode == "full":
        setting.equalization = True
        setting.equalization_setting.iterations = 4
        setting.equalization_setting.value_threshold = 0.1
        setting.equalization_setting.opt_level = 2
        setting.equalization_setting.interested_layers = None
        setting.tqt_optimization = True
        tqt = setting.tqt_optimization_setting
        tqt.lr = 5e-5
        tqt.steps = 800
        tqt.block_size = 4
        tqt.is_scale_trainable = True
        tqt.gamma = 0.0
        tqt.int_lambda = 0.0
        tqt.collecting_device = "cpu"
    else:
        setting.equalization = False
        setting.tqt_optimization = False
    report["setting"] = {"mode": mode, "calib_algorithm": "kl",
                         "equalization": bool(mode == "full"), "tqt": bool(mode == "full")}

    export = WORK / "espdl" / f"cotton_disease_espdl_w8a8_{mode}.espdl"
    started = time.time()
    graph = espdl_quantize_onnx(
        onnx_import_file=str(onnx_work),
        espdl_export_file=str(export),
        calib_dataloader=DataLoader(calib, batch_size=None, shuffle=False),
        calib_steps=100,
        input_shape=[1, 3, 224, 224],
        target=TARGET,
        quant_type="w8a8",
        setting=setting,
        device="cpu",
        error_report=True,
        export_test_values=True,
        verbose=1,
    )
    report["quantization_wall_seconds"] = round(time.time() - started, 1)
    print(f"\n  quantization took {report['quantization_wall_seconds']} s", flush=True)

    with open(WORK / f"graph_{mode}.pkl", "wb") as handle:
        pickle.dump(graph, handle, protocol=pickle.HIGHEST_PROTOCOL)

    # --- how close is this to the production artifact? ------------------------
    info_recon = export.with_suffix(".info")
    print("\n" + "=" * 78, flush=True)
    print("COMPARISON TO PRODUCTION", flush=True)
    print("=" * 78, flush=True)
    prod_espdl_hash = before[str(PRODUCTION_ESPDL)][1]
    recon_espdl_hash = sha256(export)
    print(f"  production .espdl : {before[str(PRODUCTION_ESPDL)][0]} B  {prod_espdl_hash}", flush=True)
    print(f"  reconstruction    : {export.stat().st_size} B  {recon_espdl_hash}", flush=True)
    byte_exact = (recon_espdl_hash == prod_espdl_hash
                  and export.stat().st_size == before[str(PRODUCTION_ESPDL)][0])
    print(f"  byte-exact        : {byte_exact}", flush=True)

    prod_exp = parse_exponents(PRODUCTION_INFO)
    recon_exp = parse_exponents(info_recon)
    shared = sorted(set(prod_exp) & set(recon_exp))
    same = [name for name in shared if prod_exp[name] == recon_exp[name]]
    diff = [name for name in shared if prod_exp[name] != recon_exp[name]]
    print(f"\n  exponent tensors  : production={len(prod_exp)} reconstruction={len(recon_exp)} "
          f"shared={len(shared)}", flush=True)
    print(f"  identical exponents: {len(same)}/{len(shared)}", flush=True)
    print(f"  differing          : {len(diff)}", flush=True)
    for name in diff[:15]:
        print(f"      {name}: production={prod_exp[name]} reconstruction={recon_exp[name]}", flush=True)
    report["comparison"] = {
        "production_espdl_sha256": prod_espdl_hash,
        "production_espdl_size": before[str(PRODUCTION_ESPDL)][0],
        "reconstruction_espdl_sha256": recon_espdl_hash,
        "reconstruction_espdl_size": export.stat().st_size,
        "byte_exact": byte_exact,
        "exponent_tensors_production": len(prod_exp),
        "exponent_tensors_reconstruction": len(recon_exp),
        "exponent_tensors_shared": len(shared),
        "exponent_tensors_identical": len(same),
        "exponent_tensors_differing": len(diff),
        "only_in_production": sorted(set(prod_exp) - set(recon_exp))[:20],
        "only_in_reconstruction": sorted(set(recon_exp) - set(prod_exp))[:20],
        "differing_examples": [{"tensor": n, "production": prod_exp[n], "reconstruction": recon_exp[n]}
                               for n in diff[:40]],
    }

    # production ONNX and model must be untouched
    after = snapshot()
    unchanged = after == before
    print(f"\n  production ONNX/model/sidecars unchanged: {unchanged}", flush=True)
    if not unchanged:
        for key in before:
            if before[key] != after.get(key):
                print(f"      CHANGED: {key}", flush=True)
    report["production_artifacts_unchanged"] = unchanged
    report["onnx_source_after"] = after.get(str(ONNX_SOURCE))

    (WORK / f"reconstruction_findings_{mode}.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8")
    print(f"\n  findings: {WORK / ('reconstruction_findings_' + mode + '.json')}", flush=True)
    print(f"  graph  : {WORK / ('graph_' + mode + '.pkl')}", flush=True)


if __name__ == "__main__":
    main()
