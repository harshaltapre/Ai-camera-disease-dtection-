"""Task #76 Step 1: verify the original production model from the raw artifact.

Read-only. Nothing here writes to any artifact; the only file this step creates is
its own report inside phase7f_task76/.

Answers three questions the rest of Task #76 depends on:
  1. Is the artifact we are about to copy the production one (SHA-256, size, container)?
  2. Are relu_1 / relu_6 really the tensors Option A names, with the exponents it
     claims, and what does the raw graph actually connect them to?
  3. What do we can actually prove about the producer, export config, quantization
     settings and calibration provenance -- as opposed to what a script implies?
"""
import hashlib
import json
import re
import struct
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from esp_ppq.parser.espdl.FlatBuffers.Dl.Model import Model

ROOT = Path(r"D:\Student Projects\Plant_Disease_Identifier -loacal")
OUT_DIR = Path(__file__).resolve().parent
CAPTURE = ROOT / "firmware/esp32/flash_backups/20261107_task75_preaudit"

EXPECTED_SHA = "a9e8ea141e300f4aa79cdebe36f9d275b6ba030740cb5d2790d1e24d777c9840"
TARGETS = ("relu_1", "relu_6")
OPTION_A_EDITS = {"relu_1": (-27, -17), "relu_6": (-27, -10)}

MATMUL_OPS = {"Conv", "Gemm", "MatMul", "ConvTranspose"}
DATA_TYPES = {0: "UNDEFINED", 1: "FLOAT", 2: "UINT8", 3: "INT8", 4: "UINT16",
              5: "INT16", 6: "INT32", 7: "INT64", 8: "STRING", 9: "BOOL",
              10: "FLOAT16", 11: "DOUBLE", 12: "UINT32", 13: "UINT64"}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_graph(path):
    """EDL2 container: magic[4], encryption_mode@4, fbs_size@8, payload@16."""
    data = path.read_bytes()
    if data[:4] != b"EDL2":
        raise SystemExit(f"unexpected magic {data[:4]!r} - not the EDL2 single-model form")
    mode, size = struct.unpack_from("<II", data, 4)
    model = Model.GetRootAs(data, 16)
    graph = model.Graph()
    if graph.NodeLength() == 0:
        raise SystemExit("header assumption produced an empty graph")
    return data, {"magic": "EDL2", "encryption_mode": mode, "fbs_size_bytes": size,
                  "payload_offset": 16, "file_size": len(data)}, model, graph


def exps_of(node_or_vi):
    return [int(node_or_vi.Exponents(i)) for i in range(node_or_vi.ExponentsLength())]


def info_dump_table(path):
    """ESP-DL's own textual dump of this same artifact: '%name[DTYPE, dims], exponents: [..]'.

    The flatbuffer's ValueInfo carries a union-typed shape that these generated
    bindings only expose as a raw Table, so shapes are read from the .info file and
    cross-checked against the flatbuffer exponents.  Exponents -- the thing under
    test -- always come from the flatbuffer itself.
    """
    table = {}
    if not path.exists():
        return table
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        m = re.match(r"^%([\w.\-]+)\[(\w+),\s*([^\]]*)\],\s*exponents:\s*\[([^\]]*)\]", line)
        if not m:
            continue
        name, dtype, dims, exps = m.groups()
        table[name] = {"dtype": dtype,
                       "dims": [int(x) for x in dims.split("x") if x.strip().isdigit()],
                       "exponents": [int(x.strip()) for x in exps.split(",") if x.strip()]}
    return table


def main():
    report = {"task": "Task #76 Step 1: verify the original production model",
              "mode": "read-only; no artifact written",
              "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "python": sys.version.split()[0]}

    # ---------------------------------------------------------------- 1. identity
    copies = sorted(ROOT.rglob("cotton_disease_espdl_w8a8_optimized.espdl"))
    copies = [c for c in copies if "venv" not in c.parts]
    ident = []
    for c in copies:
        h = sha(c)
        ident.append({"path": str(c), "sha256": h, "size_bytes": c.stat().st_size,
                      "matches_expected": h == EXPECTED_SHA,
                      "mtime_utc": datetime.fromtimestamp(
                          c.stat().st_mtime, timezone.utc).isoformat(timespec="seconds")})
    report["artifact_identity"] = {
        "expected_sha256": EXPECTED_SHA,
        "copies_found": len(ident),
        "copies_matching_expected": sum(1 for x in ident if x["matches_expected"]),
        "all_copies_identical": len({x["sha256"] for x in ident}) == 1,
        "detail": ident,
    }
    MODEL_PATH = (CAPTURE / "production_model/cotton_disease_espdl_w8a8_optimized.espdl")
    INFO = MODEL_PATH.with_suffix(".info")
    PPQ_JSON = MODEL_PATH.with_suffix(".json")
    if sha(MODEL_PATH) != EXPECTED_SHA:
        raise SystemExit("ABORT: the copy under analysis is not the production model")
    data, header, model, graph = load_graph(MODEL_PATH)
    report["container"] = {**header,
                           "accounted_for": header["fbs_size_bytes"] + header["payload_offset"]
                                            == header["file_size"],
                           "analyzed_path": str(MODEL_PATH)}

    # ---------------------------------------------------------------- registry
    info_table = info_dump_table(INFO)
    reg = {}
    for kind, getter, count in (("graph_input", graph.Input, graph.InputLength),
                                ("graph_output", graph.Output, graph.OutputLength),
                                ("value_info", graph.ValueInfo, graph.ValueInfoLength)):
        for i in range(count()):
            name = getter(i).Name().decode()
            reg[name] = {"kind": kind, "exponents": exps_of(getter(i)),
                         "dims": (info_table.get(name) or {}).get("dims"),
                         "dtype": (info_table.get(name) or {}).get("dtype")}
    for i in range(graph.InitializerLength()):
        t = graph.Initializer(i)
        reg[t.Name().decode()] = {"kind": "initializer", "exponents": exps_of(t),
                                  "dtype": DATA_TYPES.get(t.DataType()),
                                  "dims": [int(t.Dims(j)) for j in range(t.DimsLength())]}

    nodes = []
    for i in range(graph.NodeLength()):
        node = graph.Node(i)
        attrs = {}
        for a in range(node.AttributeLength()):
            at = node.Attribute(a)
            kind = at.AttrType()
            if kind == 1:
                val = at.F().F()
            elif kind == 2:
                val = at.I().I()
            elif kind == 3:
                val = bytes(at.S(j) for j in range(at.SLength())).decode(errors="replace")
            elif kind == 6:
                val = [at.Floats(j) for j in range(at.FloatsLength())]
            elif kind == 7:
                val = [at.Ints(j) for j in range(at.IntsLength())]
            else:
                val = f"<attr_type {kind} not decoded>"
            attrs[at.Name().decode()] = val
        nodes.append({"index": i, "op": node.OpType().decode(),
                      "name": node.Name().decode() if node.Name() else "",
                      "inputs": [node.Input(j).decode() for j in range(node.InputLength())],
                      "outputs": [node.Output(j).decode() for j in range(node.OutputLength())],
                      "attributes": attrs})
    producers = {o: n["index"] for n in nodes for o in n["outputs"]}
    consumers = defaultdict(list)
    for n in nodes:
        for src in n["inputs"]:
            if src in producers:
                consumers[src].append(n["index"])

    def brief(idx):
        n = nodes[idx]
        return {"index": idx, "op": n["op"], "name": n["name"],
                "inputs": [(i, reg.get(i, {}).get("exponents"), reg.get(i, {}).get("dims"),
                            reg.get(i, {}).get("dtype")) for i in n["inputs"]],
                "outputs": [(o, reg.get(o, {}).get("exponents"), reg.get(o, {}).get("dims"),
                             reg.get(o, {}).get("kind")) for o in n["outputs"]],
                "fused_activation": n["attributes"].get("activation"),
                "quant_type": n["attributes"].get("quant_type"),
                "kernel_shape": n["attributes"].get("kernel_shape"),
                "group": n["attributes"].get("group"),
                "strides": n["attributes"].get("strides"),
                "pads": n["attributes"].get("pads")}

    # ------------------------------------------------- 2. the two target tensors
    target_detail = {}
    for name in TARGETS:
        rec = reg.get(name)
        if rec is None:
            target_detail[name] = {"present_in_raw_artifact": False}
            continue
        p_idx = producers.get(name)
        exp = OPTION_A_EDITS[name]
        row = {"present_in_raw_artifact": True, "kind": rec["kind"],
               "exponents": rec["exponents"], "dims": rec["dims"],
               "claimed_current_exponent": exp[0],
               "claimed_new_exponent": exp[1],
               "current_exponent_matches_claim": rec["exponents"] == [exp[0]],
               "producer_node": (brief(p_idx) if p_idx is not None else None),
               "consumer_nodes": [brief(c) for c in consumers.get(name, [])]}
        if p_idx is not None:
            prod = nodes[p_idx]
            d_exp = (reg.get(prod["inputs"][0], {}).get("exponents") or [None])[0]
            f_exp = (reg.get(prod["inputs"][1], {}).get("exponents") or [None])[0]
            b_exp = (reg.get(prod["inputs"][2], {}).get("exponents") or [None])[0] \
                if len(prod["inputs"]) > 2 else None
            o_exp = rec["exponents"][0] if rec["exponents"] else None
            row["producer_mac_shift_now"] = (o_exp - f_exp - d_exp
                                            if None not in (o_exp, f_exp, d_exp) else None)
            row["producer_mac_shift_after_option_a"] = (exp[1] - f_exp - d_exp
                                                        if None not in (f_exp, d_exp) else None)
            row["producer_bias_exp"] = b_exp
            row["producer_data_exp"] = d_exp
            row["producer_filter_exp"] = f_exp
            row["bias_rule_holds_after_option_a"] = (b_exp == d_exp + f_exp
                                                     if None not in (b_exp, d_exp, f_exp) else None)
            # consumers see this tensor as their DATA input -> their mac_shift moves too
            row["consumer_mac_shift_impact"] = []
            for c_idx in consumers.get(name, []):
                cnode = nodes[c_idx]
                if cnode["op"] not in MATMUL_OPS:
                    continue
                cd = reg.get(cnode["inputs"][0], {}).get("exponents", [None])[0]
                cf = reg.get(cnode["inputs"][1], {}).get("exponents", [None])[0] \
                    if len(cnode["inputs"]) > 1 else None
                co = reg.get(cnode["outputs"][0], {}).get("exponents", [None])[0]
                if None in (cd, cf, co):
                    continue
                row["consumer_mac_shift_impact"].append(
                    {"node": c_idx, "name": cnode["name"], "data_exp": cd, "filter_exp": cf,
                     "out_exp": co, "mac_shift_now": co - cf - cd,
                     "mac_shift_after_option_a": co - cf - exp[1]})
        target_detail[name] = row

    exp_by_tensor = {n: v["exponents"] for n, v in reg.items() if v.get("exponents")}
    hist = Counter(e for v in exp_by_tensor.values() for e in v)
    holders = {e: sorted(n for n, v in exp_by_tensor.items() if e in v)
               for e in (-27, -33, -39)}
    # -27 is not the finest exponent in the file, so the claim has to be stated
    # against the right population: int8 activations.  Bias tensors are INT32 and
    # PASSIVE - they are never requantized, so their exponent is not comparable.
    int8_exps = {n: min(v) for n, v in exp_by_tensor.items()
                 if reg[n]["kind"] != "initializer" or reg[n].get("dtype") == "INT8"}
    finest_int8 = min(int8_exps.values())
    report["target_tensors"] = {
        "claimed_by_option_a": {k: {"from": v[0], "to": v[1]} for k, v in OPTION_A_EDITS.items()},
        "detail": target_detail,
        "exponent_minus_27_holders": holders.get(-27),
        "minus_27_is_unique_to_the_two_targets": holders.get(-27) == ["relu_1", "relu_6"],
        "finer_exponents_that_also_exist": {
            str(k): [{"tensor": t, "kind": reg[t]["kind"], "dtype": reg[t].get("dtype")}
                     for t in v] for k, v in holders.items() if k != -27},
        "finest_int8_activation_exponent": finest_int8,
        "holders_of_the_finest_int8_activation_exponent":
            sorted(n for n, e in int8_exps.items() if e == finest_int8),
        "histogram_of_exponents_below_minus_20": {str(k): v for k, v in sorted(hist.items())
                                                  if k <= -20},
        "named_tensors_with_exponents": len(exp_by_tensor),
        "graph_node_count": len(nodes),
        "op_histogram": dict(sorted(Counter(n["op"] for n in nodes).items())),
        "note": ("Exponents below -27 do exist in this artifact, but they belong to INT32 bias "
                 "initializers, which ESP-DL treats as PASSIVE and never requantizes. Among the "
                 "tensors that ARE requantized, the two Option A targets hold the finest "
                 "exponent - that is the precise form of the claim, and 'the two smallest "
                 "exponents in the file' would be wrong."),
    }

    # ---------------------------------------------------------------- 3. provenance
    script = (ROOT / "model_deployment/candidate_a_optimized_w8a8.py").read_text(encoding="utf-8")
    literals = {}
    for key in ("ONNX_PATH", "TEST_DATASET_PATH", "OUTPUT_DIR", "TARGET", "INPUT_SIZE",
                "MEAN", "STD", "CLASS_ORDER"):
        m = re.search(rf"^{key}\s*=\s*(.+)$", script, re.M)
        literals[key] = m.group(1).strip() if m else None
    calls = {}
    for pat, name in ((r"calib_algorithm\s*=\s*'([^']+)'", "calib_algorithm"),
                      (r"quant_setting\.equalization\s*=\s*(\w+)", "equalization"),
                      (r"equalization_setting\.iterations\s*=\s*(\d+)", "eq_iterations"),
                      (r"equalization_setting\.value_threshold\s*=\s*([\d.]+)", "eq_threshold"),
                      (r"equalization_setting\.opt_level\s*=\s*(\d+)", "eq_opt_level"),
                      (r"quant_setting\.tqt_optimization\s*=\s*(\w+)", "tqt"),
                      (r"tqt_setting\.lr\s*=\s*(\S+)", "tqt_lr"),
                      (r"tqt_setting\.steps\s*=\s*(\d+)", "tqt_steps"),
                      (r"tqt_setting\.block_size\s*=\s*(\d+)", "tqt_block_size"),
                      (r"tqt_setting\.is_scale_trainable\s*=\s*(\w+)", "tqt_scale_trainable"),
                      (r"tqt_setting\.gamma\s*=\s*(\S+)", "tqt_gamma"),
                      (r"tqt_setting\.int_lambda\s*=\s*(\S+)", "tqt_int_lambda"),
                      (r"tqt_setting\.collecting_device\s*=\s*'([^']+)'", "tqt_device"),
                      (r"samples_per_class\s*=\s*(\d+)", "calib_samples_per_class"),
                      (r"calib_steps\s*=\s*(\d+)", "calib_steps"),
                      (r"quant_type=\"(\w+)\"", "quant_type"),
                      (r"target=\"(\w+)\"", "target"),
                      (r"input_shape=\[([^\]]+)\]", "input_shape")):
        m = re.search(pat, script)
        calls[name] = m.group(1) if m else None
    report["export_configuration"] = {
        "source_of_truth_script": "model_deployment/candidate_a_optimized_w8a8.py",
        "script_sha256": sha(ROOT / "model_deployment/candidate_a_optimized_w8a8.py"),
        "script_mtime_utc": datetime.fromtimestamp(
            (ROOT / "model_deployment/candidate_a_optimized_w8a8.py").stat().st_mtime,
            timezone.utc).isoformat(timespec="seconds"),
        "module_literals": literals,
        "settings_as_written": calls,
        "how_it_was_invoked": "espdl_quantize_onnx(...) - one call quantized AND exported",
        "caveats": [
            "The script's own mtime does not prove the artifact's build time; the artifact "
            "carries no producer stamp (see artifact_metadata below).",
            "espdl_quantize_onnx mutates the ONNX it is handed, so a byte-identical ONNX is "
            "corroboration of the architecture, not proof of being the original input.",
        ],
    }

    calib = json.loads((ROOT / "model_deployment/phase7d_task67/phase1/calibration_manifest.json")
                       .read_text(encoding="utf-8"))
    by_class = Counter(p.split("\\")[-2] for p in (c["path"] for c in calib))
    report["calibration_provenance"] = {
        "manifest": "model_deployment/phase7d_task67/phase1/calibration_manifest.json",
        "manifest_sha256": sha(ROOT / "model_deployment/phase7d_task67/phase1/calibration_manifest.json"),
        "entries": len(calib),
        "per_class": dict(sorted(by_class.items())),
        "all_paths_under_test_split": all(c["path"].replace("\\", "/").startswith("datasets/processed/test/")
                                          for c in calib),
        "declared_in_export_script": "TEST_DATASET_PATH = 'datasets/processed/test' with "
                                     "samples_per_class=20 -> 100 images",
        "consequence_for_task76": ("Production calibration images come from the split Task #76 "
                                   "forbids using for calibration. Task #76 therefore must not "
                                   "re-calibrate; the candidate is built by editing exponents on "
                                   "the preserved production graph and re-exporting."),
    }

    ppq = json.loads(PPQ_JSON.read_text(encoding="utf-8"))
    values = ppq["values"]
    scales_all, zps = [], []
    for rec in values.values():
        if isinstance(rec, dict):
            if "scale" in rec:
                scales_all.extend(float(x) for x in np.asarray(rec["scale"], dtype=np.float64).ravel())
            if "zero_point" in rec:
                zps.extend(float(x) for x in np.asarray(rec["zero_point"], dtype=np.float64).ravel())
    report["ppq_policy_dump"] = {
        "path": str(PPQ_JSON), "sha256": sha(PPQ_JSON), "size_bytes": PPQ_JSON.stat().st_size,
        "top_level_keys": sorted(ppq.keys()),
        "dispatch_formats": dict(Counter(ppq["dispatchings"].values())),
        "stored_quant_parameters": len(values),
        "all_zero_points_zero": all(z == 0.0 for z in zps),
        "scales_all_power_of_two": all(s > 0 and 2.0 ** round(np.log2(s)) == s for s in scales_all),
        "bit_widths": dict(Counter(str(v.get("bit_width")) for v in values.values()
                                   if isinstance(v, dict))),
        "quant_min_max": dict(Counter(f"{v.get('quant_min')},{v.get('quant_max')}"
                                      for v in values.values() if isinstance(v, dict))),
    }

    # What the artifact itself says about who made it.
    meta = {model.MetadataProps(i).Key().decode(): model.MetadataProps(i).Value().decode()
            for i in range(model.MetadataPropsLength())}
    report["artifact_metadata"] = {
        "producer_name": (model.ProducerName().decode() if model.ProducerName() else None),
        "producer_version": (model.ProducerVersion().decode() if model.ProducerVersion() else None),
        "metadata_props": meta,
        "espdl_runtime_pinned": "3.3.14 (firmware component; see Task #75 Step 3)",
        "conclusion": ("The artifact carries no exporter stamp, so producer and PPQ version can "
                       "only be attributed to the script above, not proven from the file."),
    }

    # Cross-check every target exponent against ESP-DL's own textual dump of the
    # same artifact, and sweep the whole graph for disagreements.
    shared = sorted(set(info_table) & {n for n, v in reg.items() if v["exponents"]})
    mismatch = [{"tensor": n, "flatbuffer": reg[n]["exponents"], "info": info_table[n]["exponents"]}
                for n in shared if sorted(reg[n]["exponents"]) != sorted(info_table[n]["exponents"])]
    info_check = {
        "info_sha256": (sha(INFO) if INFO.exists() else None),
        "info_size_bytes": (INFO.stat().st_size if INFO.exists() else None),
        "info_tensors_parsed": len(info_table),
        "tensors_compared_whole_graph": len(shared),
        "whole_graph_mismatch_count": len(mismatch),
        "whole_graph_mismatch_examples": mismatch[:20],
    }
    for name in TARGETS:
        info_check[name] = {"info_record": info_table.get(name),
                            "flatbuffer_exponents": reg.get(name, {}).get("exponents"),
                            "agree": (info_table.get(name) or {}).get("exponents")
                                     == reg.get(name, {}).get("exponents")}
    report["info_cross_check"] = info_check

    # ---------------------------------------------------------------- 4. preserve
    must_not_change = {
        "production_espdl__capture": MODEL_PATH,
        "production_espdl__output_dir": ROOT / "model_deployment/espdl_w8a8_optimized_output/cotton_disease_espdl_w8a8_optimized.espdl",
        "production_espdl__baseline_dir": ROOT / "model_deployment/baseline_w8a8_optimized/cotton_disease_espdl_w8a8_optimized.espdl",
        "production_espdl__baseline_copy": CAPTURE / "production_model_baseline_copy/cotton_disease_espdl_w8a8_optimized.espdl",
        "production_ppq_graph_pickle__task67": ROOT / "model_deployment/phase7d_task67/phase1/graph_full.pkl",
        "training_checkpoint": ROOT / "mobilenet_v3_small_best.pt",
        "export_onnx__root": ROOT / "mobilenet_v3_small.onnx",
        "export_onnx__task67_copy": ROOT / "model_deployment/phase7d_task67/phase1/onnx/mobilenet_v3_small.onnx",
        "export_script": ROOT / "model_deployment/candidate_a_optimized_w8a8.py",
        "ppq_policy_dump": PPQ_JSON,
        "espdl_info_dump": INFO,
        "calibration_manifest": ROOT / "model_deployment/phase7d_task67/phase1/calibration_manifest.json",
        "leak_free_185_val_csv": ROOT / "model_deployment/phase7d_task67/phase1_eval/held_out_val_predictions.csv",
        "task75_final_report": ROOT / "model_deployment/phase7e_task75/TASK75_FINAL_REPORT.md",
    }
    snapshot = {}
    for key, path in must_not_change.items():
        if not path.exists():
            snapshot[key] = {"path": str(path), "exists": False}
            continue
        h = sha(path)
        snapshot[key] = {"path": str(path), "exists": True, "sha256": h,
                         "size_bytes": path.stat().st_size,
                         "mtime_utc": datetime.fromtimestamp(path.stat().st_mtime,
                                                             timezone.utc).isoformat(timespec="seconds"),
                         "is_expected_production_sha": (h == EXPECTED_SHA
                                                        if "espdl" in key else None)}
    report["preservation_snapshot"] = snapshot
    report["preservation_snapshot_note"] = (
        "Recorded before any Task #76 write. Step 6 re-hashes this exact list; any entry whose "
        "sha256 or mtime moved is a violation of 'never modify the original'.")

    # The PPQ graph pickle is what Step 3 intends to edit: prove it agrees with the artifact.
    graph_pkl = ROOT / "model_deployment/phase7d_task67/phase1/graph_full.pkl"
    agree = {"performed": False, "graph_pkl": str(graph_pkl)}
    if graph_pkl.exists():
        sys.path.insert(0, str(ROOT / "model_deployment/phase7b_task3"))
        try:
            import pickle
            from common import restore_graph_links

            def tqc_exponents(tc):
                """The exponent the EXPORTER writes for a quant config.  A config in state
                OVERLAPPED borrows its parameter from a dominator, so follow that pointer the
                same way fix_e01_shifts.py does; otherwise the comparison silently disagrees
                on exactly the fused-activation variables Option A targets."""
                dom = getattr(tc, "_dominator", None)
                use = dom if dom is not None else tc
                sc = use.scale
                if sc is None:
                    return [], False
                arr = (np.asarray(sc.detach().cpu().numpy(), dtype=np.float64).ravel()
                       if hasattr(sc, "detach") else np.array([float(sc)]))
                return (sorted({int(round(float(np.log2(s)))) for s in arr if s > 0}),
                        use is not tc)

            g = restore_graph_links(pickle.load(graph_pkl.open("rb")))
            # name -> list of (op_name, role, exps).  The exporter writes ONE exponent per
            # tensor, taken from the producing op's output config; a consuming op may hold a
            # different input config for the same variable, which is a PPQ-internal detail,
            # not a fidelity failure.  Distinguishing the two needs the provenance.
            records, overlapped = defaultdict(list), 0
            for op in g.operations.values():
                if not hasattr(op, "config"):
                    continue
                cfg = op.config
                for i, var in enumerate(list(op.inputs)):
                    if i >= len(cfg.input_quantization_config):
                        continue
                    exps, was_dom = tqc_exponents(cfg.input_quantization_config[i])
                    records[var.name.lstrip("%")].append((op.name, "input", exps))
                    overlapped += int(was_dom)
                for i, var in enumerate(list(op.outputs)):
                    if i >= len(cfg.output_quantization_config):
                        continue
                    exps, was_dom = tqc_exponents(cfg.output_quantization_config[i])
                    records[var.name.lstrip("%")].append((op.name, "output", exps))
                    overlapped += int(was_dom)

            fb_exps = {n.lstrip("%"): sorted(set(v["exponents"]))
                       for n, v in reg.items() if v.get("exponents")}
            mismatches, explained_by_consumer_config, no_scale, multi = [], [], [], {}
            unmatched = sorted(n for n in fb_exps if n not in records)
            for name, fb in sorted(fb_exps.items()):
                recs = records.get(name)
                if not recs:
                    continue
                if all(not r[2] for r in recs):
                    no_scale.append(name)
                    continue
                union = sorted({e for r in recs for e in r[2]})
                distinct = {tuple(r[2]) for r in recs if r[2]}
                if len(distinct) > 1:
                    multi[name] = [{"op": o, "role": role, "exponents": e} for o, role, e in recs]
                if union == fb:
                    continue
                outs = [r[2] for r in recs if r[1] == "output" and r[2]]
                if outs and sorted(set(outs[0])) == fb and len(outs) == 1:
                    explained_by_consumer_config.append(
                        {"tensor": name, "flatbuffer": fb,
                         "producer_config": sorted(set(outs[0])),
                         "other_configs": [{"op": o, "role": role, "exponents": e}
                                           for o, role, e in recs
                                           if (role, tuple(e)) != ("output", tuple(outs[0]))]})
                else:
                    mismatches.append({"tensor": name, "flatbuffer": fb, "ppq_configs": [
                        {"op": o, "role": role, "exponents": e} for o, role, e in recs]})
            agree = {"performed": True,
                     "graph_pkl_sha256": sha(graph_pkl),
                     "graph_pkl_size_bytes": graph_pkl.stat().st_size,
                     "flatbuffer_tensors_with_exponents": len(fb_exps),
                     "ppq_variables_with_records": len(records),
                     "ppq_variables_with_no_resolvable_scale": len(no_scale),
                     "no_scale_examples": no_scale[:15],
                     "configs_read_through_a_dominator": overlapped,
                     "ppq_variables_internally_inconsistent": len(multi),
                     "internally_inconsistent_detail": [
                         {"tensor": k, "configs": v} for k, v in list(multi.items())[:10]],
                     "tensors_compared": len(fb_exps) - len(no_scale) - len(unmatched),
                     "mismatch_count": len(mismatches),
                     "mismatch_examples": mismatches[:20],
                     "flatbuffer_matches_producer_but_a_consumer_config_differs":
                         len(explained_by_consumer_config),
                     "producer_only_disagreement_examples": explained_by_consumer_config[:10],
                     "targets_in_pickle": {
                         n: {"union_exponents": sorted({e for r in records.get(n, []) for e in r[2]}),
                             "configs": [{"op": o, "role": role, "exponents": e}
                                         for o, role, e in records.get(n, [])]}
                         for n in TARGETS},
                     "flatbuffer_tensors_with_no_ppq_counterpart": len(unmatched),
                     "no_ppq_counterpart_examples": unmatched[:20]}
        except Exception as exc:
            agree = {"performed": True, "error": f"{type(exc).__name__}: {exc}"}
    report["preserved_ppq_graph_agrees_with_artifact"] = agree
    tgt_in_pkl = agree.get("targets_in_pickle") or {}
    unresolved = []
    if not agree.get("performed"):
        unresolved.append("the preserved PPQ graph could not be read")
    else:
        if agree.get("error"):
            unresolved.append(f"reading the PPQ graph raised {agree['error']}")
        if agree.get("mismatch_count"):
            unresolved.append(f"{agree['mismatch_count']} tensors whose exponent the pickle "
                              "cannot account for at all")
        for n in TARGETS:
            union = (tgt_in_pkl.get(n) or {}).get("union_exponents")
            if union != [-27]:
                unresolved.append(f"{n} is {union} in the pickle, not [-27]")
    report["step3_gate"] = {
        "requirement": ("Step 3 may edit exponent overrides on the preserved PPQ graph only if "
                        "that graph is a faithful representation of the production artifact, "
                        "including carrying -27 on both target tensors."),
        "evidence": agree,
        "interpretation": (
            "A PPQ variable can be configured twice - once as an output by the operation that "
            "produces it and once as an input by each operation that consumes it. The exporter "
            "writes the producing configuration, so a consuming-side difference is not a loss of "
            "fidelity; it is listed separately rather than counted as a mismatch."),
        "non_blocking_observations": {
            "tensors_where_only_a_consumer_config_differs":
                agree.get("flatbuffer_matches_producer_but_a_consumer_config_differs"),
            "tensors_internally_inconsistent_in_the_pickle":
                agree.get("ppq_variables_internally_inconsistent"),
            "variables_with_no_resolvable_scale":
                agree.get("ppq_variables_with_no_resolvable_scale"),
            "flatbuffer_tensors_with_no_ppq_counterpart":
                agree.get("flatbuffer_tensors_with_no_ppq_counterpart"),
        },
        "gate_satisfied": not unresolved,
        "unresolved": unresolved,
        "step5_caveat": (
            "For the tensors listed under producer_only_disagreement_examples the pickle holds "
            "two different exponents: the producer's output config equals the artifact, while a "
            "consumer's input config is one step coarser. PPQ's fake-quant executor quantizes "
            "that operand with ITS config, so at those points the simulation feeds the following "
            "operator an int8 value the exported artifact cannot contain. Step 5 therefore cannot "
            "treat PPQ agreement between baseline and candidate as evidence about the device at "
            "these three residual additions."),
    }

    report["checks"] = {
        "artifact_matches_expected_sha": all(x["matches_expected"] for x in ident) and len(ident) > 0,
        "container_bytes_fully_accounted": report["container"]["accounted_for"],
        "both_target_tensors_present": all(target_detail[n]["present_in_raw_artifact"] for n in TARGETS),
        "targets_currently_at_minus_27": all(
            target_detail[n]["current_exponent_matches_claim"] for n in TARGETS),
        "minus_27_held_by_exactly_the_two_targets": holders.get(-27) == ["relu_1", "relu_6"],
        "each_target_is_produced_by_a_relu_fused_matmul": all(
            target_detail[n]["producer_node"]
            and target_detail[n]["producer_node"]["op"] in MATMUL_OPS
            and target_detail[n]["producer_node"]["fused_activation"] == "Relu" for n in TARGETS),
        "each_target_has_exactly_one_consumer": all(
            len(target_detail[n]["consumer_nodes"]) == 1 for n in TARGETS),
        "targets_current_mac_shift_is_negative": all(
            isinstance(target_detail[n].get("producer_mac_shift_now"), int)
            and target_detail[n]["producer_mac_shift_now"] < 0 for n in TARGETS),
        "option_a_clears_the_negative_shift_at_the_producer": all(
            isinstance(target_detail[n].get("producer_mac_shift_after_option_a"), int)
            and target_detail[n]["producer_mac_shift_after_option_a"] >= 0 for n in TARGETS),
        "option_a_keeps_the_bias_rule_at_the_producer": all(
            target_detail[n]["bias_rule_holds_after_option_a"] is not False for n in TARGETS),
        "info_dump_agrees_with_flatbuffer_for_targets": all(
            info_check[n]["agree"] for n in TARGETS),
        "info_dump_agrees_with_flatbuffer_whole_graph": (
            info_check["whole_graph_mismatch_count"] == 0
            and info_check["tensors_compared_whole_graph"] > 0),
        "ppq_graph_matches_flatbuffer_exponents": (agree.get("mismatch_count") == 0
                                                   if agree.get("performed") else None),
        "step3_may_edit_the_preserved_ppq_graph": report["step3_gate"]["gate_satisfied"],
        "artifact_carries_no_producer_stamp": (report["artifact_metadata"]["producer_name"] is None
                                               and report["artifact_metadata"]["producer_version"] is None
                                               and not meta),
    }

    (OUT_DIR / "task76_step1_verify_original.json").write_text(
        json.dumps(report, indent=2, default=str), encoding="utf-8")

    print(f"copies={len(ident)} matching={report['artifact_identity']['copies_matching_expected']} "
          f"sha={sha(MODEL_PATH)[:16]}... size={header['file_size']:,}")
    print(f"container: {header['magic']} mode={header['encryption_mode']} "
          f"fbs={header['fbs_size_bytes']:,} accounted={report['container']['accounted_for']}")
    print(f"graph: nodes={len(nodes)} ops={report['target_tensors']['op_histogram']}")
    for name in TARGETS:
        d = target_detail[name]
        p = d["producer_node"]
        print(f"\n{name}: exps={d['exponents']} dims={d['dims']} claim_ok={d['current_exponent_matches_claim']}")
        print(f"  producer [{p['index']}] {p['op']} {p['name']} act={p['fused_activation']} "
              f"kernel={p['kernel_shape']} group={p['group']}")
        for i, e, dm, dt in p["inputs"]:
            print(f"    in  {i}  exp={e} dims={dm} dtype={dt}")
        print(f"    mac_shift now={d['producer_mac_shift_now']} -> after Option A={d['producer_mac_shift_after_option_a']}")
        for c in d["consumer_mac_shift_impact"]:
            print(f"    consumer [{c['node']}] {c['name']}: mac_shift {c['mac_shift_now']} -> {c['mac_shift_after_option_a']}")
    print(f"\n-27 holders: {holders.get(-27)}")
    print(f"finer exponents present: {report['target_tensors']['finer_exponents_that_also_exist']}")
    print(f"histogram <= -20: {report['target_tensors']['histogram_of_exponents_below_minus_20']}")
    print(f"\ncalibration: {report['calibration_provenance']['entries']} entries, "
          f"test-split-only={report['calibration_provenance']['all_paths_under_test_split']}")
    print(f"ppq dump: {report['ppq_policy_dump']['dispatch_formats']} "
          f"zp_all_zero={report['ppq_policy_dump']['all_zero_points_zero']} "
          f"pow2={report['ppq_policy_dump']['scales_all_power_of_two']}")
    _skip = {"mismatch_examples", "no_scale_examples", "internally_inconsistent_detail",
             "producer_only_disagreement_examples", "no_ppq_counterpart_examples",
             "targets_in_pickle", "flatbuffer_tensors_with_no_ppq_counterpart"}
    print(f"graph-vs-artifact agreement: { {k: v for k, v in agree.items() if k not in _skip} }")
    print(f"  targets in pickle: { {k: v['union_exponents'] for k, v in (agree.get('targets_in_pickle') or {}).items()} }")
    print(f"  step3 gate satisfied: {report['step3_gate']['gate_satisfied']} "
          f"unresolved: {report['step3_gate']['unresolved']}")
    print("\nchecks:")
    for k, v in report["checks"].items():
        print(f"  {k}: {v}")
    print("\npreservation snapshot entries:", len(snapshot),
          "| missing:", [k for k, v in snapshot.items() if not v["exists"]])
    return 0


if __name__ == "__main__":
    sys.exit(main())
