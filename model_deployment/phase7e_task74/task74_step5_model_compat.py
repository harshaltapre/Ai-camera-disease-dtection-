"""Task #74 Step 5 -- model and class compatibility, verified from artifacts.

Reads the production .espdl (hash only -- the file is never opened for writing)
and its generated .info graph dump, then compares what the graph declares against
what the firmware source asserts.  Nothing here runs on the device.
"""

import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODEL_CANDIDATES = [
    ROOT / "model_deployment/baseline_w8a8_optimized/cotton_disease_espdl_w8a8_optimized.espdl",
    ROOT / "model_deployment/espdl_w8a8_optimized_output/cotton_disease_espdl_w8a8_optimized.espdl",
]
INFO = ROOT / "model_deployment/espdl_w8a8_optimized_output/cotton_disease_espdl_w8a8_optimized.info"
LABELS = ROOT / "model_deployment/labels.txt"
HDR = ROOT / "firmware/esp32/espdl_inference/main/prediction_record.h"
MAIN = ROOT / "firmware/esp32/espdl_inference/main/espdl_inference_main.cpp"
PREP_H = ROOT / "firmware/esp32/espdl_inference/components/preprocessing/preprocessing.h"
OUT = Path(__file__).with_name("task74_step5_model_compat.json")

PRODUCTION_SHA = "a9e8ea141e300f4aa79cdebe36f9d275b6ba030740cb5d2790d1e24d777c9840"
PRODUCTION_SIZE = 1_788_944


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    model = MODEL_CANDIDATES[0]
    info = INFO.read_text(encoding="utf-8", errors="replace")
    hdr = HDR.read_text(encoding="utf-8")
    main_src = MAIN.read_text(encoding="utf-8", errors="replace")
    prep = PREP_H.read_text(encoding="utf-8")

    hashes = {str(p.relative_to(ROOT).as_posix()): sha256(p) for p in MODEL_CANDIDATES}
    sizes = {str(p.relative_to(ROOT).as_posix()): p.stat().st_size for p in MODEL_CANDIDATES}

    # ---- graph-declared I/O tensors, straight out of the .info dump
    g_in = re.search(r"%input\[(\w+),\s*([\dx]+)\],\s*exponents:\s*\[(-?\d+)\]", info)
    g_out = re.search(r"%output\[(\w+),\s*([\dx]+)\],\s*exponents:\s*\[(-?\d+)\]", info)
    tensor_in = g_in.groups()
    tensor_out = g_out.groups()

    ti = re.search(r"%input, shape: \[([\d, ]+)\], exponents: \[(-?\d+)\]", info)
    to = re.search(r"%output, shape: \[([\d, ]+)\], exponents: \[(-?\d+)\]", info)

    # The embedded test vector is the graph's own expectation of one forward pass.
    tv = re.search(r"test outputs value:\s*%output.*?value: array\(\[(.*?)\]", info, re.S)
    tv_vals = [int(v) for v in re.findall(r"-?\d+", tv.group(1))] if tv else []
    tv_first5 = tv_vals[:5]

    final_op = re.search(r"%output\s*=\s*(\w+)\[.*?\]\(([^)]*)\)", info)
    w = re.search(r"%classifier\.3\.weight\[(\w+),\s*([\dx]+)\]", info)
    b = re.search(r"%classifier\.3\.bias\[(\w+),\s*([\dx]+)\]", info)

    # ---- firmware-side constants
    k_model_path = re.search(r'kModelPath\s*=\s*"?([^"\n]+)"?;', main_src, re.S)
    path_str = re.search(r'"(/sdcard/[^"]+\.espdl)"', main_src).group(1)
    exp_check = re.search(r"if \(input_exponent != (-?\d+)\)", main_src)
    out_bytes_check = re.search(r"if \(output_bytes != (\d+)\)", main_src)
    out_exp_checked = re.search(r"if \(output_exponent != ", main_src) is not None
    zero_point = re.search(r"const int32_t input_zero_point = (-?\d+);", main_src)
    fw_names = re.findall(r'"([^"]+)"',
                          re.search(r"kClassNames\[kNumClasses\]\s*=\s*\{(.*?)\};", hdr, re.S).group(1))
    fw_num = int(re.search(r"kNumClasses\s*=\s*(\d+)", hdr).group(1))
    version = re.search(r'kModelVersion\s*=\s*"([^"]+)"', hdr).group(1)

    pw = int(re.search(r"#define PREPROCESS_INPUT_WIDTH\s+(\d+)", prep).group(1))
    ph = int(re.search(r"#define PREPROCESS_INPUT_HEIGHT\s+(\d+)", prep).group(1))
    ch = int(re.search(r"#define PREPROCESS_INPUT_CHANNELS\s+(\d+)", prep).group(1))
    elements = pw * ph * ch

    labels = [ln.strip() for ln in LABELS.read_text(encoding="utf-8").splitlines() if ln.strip()]
    in_shape = [int(x) for x in tensor_in[1].split("x")]
    out_shape = [int(x) for x in tensor_out[1].split("x")]

    checks = {
        "model.model_file_hash_matches_production": all(
            h == PRODUCTION_SHA for h in hashes.values()),
        "model.model_file_size_matches_production": all(
            s == PRODUCTION_SIZE for s in sizes.values()),
        "model.every_copy_identical": len(set(hashes.values())) == 1,
        "path.firmware_path_basename_is_the_production_file": (
            path_str.rsplit("/", 1)[-1] == model.name),
        "path.firmware_path_is_sdcard_model_dir": path_str.startswith("/sdcard/plant_ai/model/"),
        "tensor.input_dtype_is_int8": tensor_in[0] == "INT8",
        "tensor.input_shape_is_nhwc_224x224x3": in_shape == [1, 224, 224, 3],
        "tensor.input_exponent_is_minus_6": int(tensor_in[2]) == -6,
        "tensor.firmware_asserts_minus_6": int(exp_check.group(1)) == -6,
        "tensor.input_elements_match_preprocess_constants": (
            elements == in_shape[1] * in_shape[2] * in_shape[3] * in_shape[0]),
        "tensor.output_dtype_is_int8": tensor_out[0] == "INT8",
        "tensor.output_shape_is_1x5": out_shape == [1, 5],
        "tensor.output_count_matches_kNumClasses": out_shape[-1] == fw_num,
        "tensor.firmware_checks_output_bytes_against_class_count": (
            int(out_bytes_check.group(1)) == fw_num),
        "tensor.output_exponent_is_minus_6": int(tensor_out[2]) == -6,
        "tensor.test_vector_shapes_agree_with_graph": (
            ti is not None and to is not None
            and [int(x.strip()) for x in ti.group(1).split(",")] == in_shape
            and int(ti.group(2)) == int(tensor_in[2])
            and [int(x.strip()) for x in to.group(1).split(",")] == out_shape
            and int(to.group(2)) == int(tensor_out[2])),
        "classifier.final_op_is_gemm_linear": (
            final_op is not None and final_op.group(1) == "Gemm"
            and "activation = 'Linear'" in final_op.group(0)),
        "classifier.weight_produces_five_logits": (
            w is not None and w.group(2).rsplit("x", 1)[-1] == "5"),
        "classifier.bias_has_five_entries": (
            b is not None and b.group(2) == "5"),
        "classes.firmware_names_match_labels_txt_order": fw_names == labels,
        "classes.five_classes_declared": fw_num == 5 and len(fw_names) == 5,
        "classes.model_version_string_is_the_model_stem": version == model.stem,
        "classes.output_index_order_is_untouched_by_firmware": (
            "argsort" not in main_src and "std::sort" not in main_src),
    }

    gaps = {
        "firmware_never_checks_output_exponent": not out_exp_checked,
        "firmware_input_zero_point_hardcoded": int(zero_point.group(1)),
        "zero_point_agrees_with_symmetric_int8": int(zero_point.group(1)) == 0,
        "input_exponent_mismatch_is_warning_only": bool(
            re.search(r"if \(input_exponent != -6\) \{\s*ESP_LOGW", main_src, re.S)),
        "model_hash_checked_against_known_value": bool(
            re.search(r"EXPECTED_MODEL_SHA|a9e8ea14", main_src)),
        "production_hash_of_embedded_test_vector_first5": tv_first5,
        "test_vector_hits_both_int8_rails": (
            -128 in tv_first5 or 127 in tv_first5),
        "test_vector_has_tied_maxima": tv_first5.count(max(tv_first5)) > 1 if tv_first5 else None,
        "note": ("The .info test vector is the graph's own recorded output for its "
                 "recorded test input; it is PC-side metadata, not device evidence."),
    }

    out = {
        "model_files": {**hashes, "_sizes": sizes},
        "production_reference": {"sha256": PRODUCTION_SHA, "size": PRODUCTION_SIZE},
        "graph_declared": {"input": tensor_in, "output": tensor_out,
                           "final_op": final_op.group(0) if final_op else None,
                           "classifier_weight": w.groups() if w else None,
                           "classifier_bias": b.groups() if b else None},
        "firmware_declared": {"model_path": path_str, "input_elements": elements,
                              "preprocess_whc": [pw, ph, ch],
                              "kClassNames": fw_names, "kNumClasses": fw_num,
                              "kModelVersion": version},
        "labels_txt": labels,
        "checks": checks,
        "gaps_and_notes": gaps,
        "all_checks_pass": all(checks.values()),
        "failing_checks": [k for k, v in checks.items() if not v],
    }
    OUT.write_text(json.dumps(out, indent=2), encoding="utf-8")

    print(f"model copies: {json.dumps(hashes, indent=2)}")
    print(f"graph input  : {tensor_in}   graph output : {tensor_out}")
    print(f"final op     : {final_op.group(0) if final_op else None}")
    print(f"classifier   : weight={w.groups() if w else None} bias={b.groups() if b else None}")
    print(f"labels.txt   : {labels}")
    print(f"firmware name: {fw_names}")
    print(f"test vector  : {tv_first5}")
    print("\nchecks:")
    for k, v in checks.items():
        print(f"  {k}: {'PASS' if v else 'FAIL'}")
    print("\ngaps/notes:")
    for k, v in gaps.items():
        print(f"  {k}: {v}")
    print(f"\nall_checks_pass={out['all_checks_pass']} failing={out['failing_checks']}")
    return 0 if out["all_checks_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
