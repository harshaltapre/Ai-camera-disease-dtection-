"""Task #74 Steps 3 and 4 -- inference execution and memory/camera lifecycle.

Static analysis only.  Every assertion below is answered by reading the source
that the regression build compiled; none of it is executed, so nothing here is
evidence of runtime stability.
"""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FW = ROOT / "firmware/esp32/espdl_inference"
MAIN = FW / "main/espdl_inference_main.cpp"
CAM = FW / "components/camera/camera_driver.c"
STO = FW / "components/storage/storage_manager.c"
PRE = FW / "components/preprocessing/preprocessing.cpp"
SDK = FW / "sdkconfig"
OUT = Path(__file__).with_name("task74_step3_4_audit.json")


def enclosing(text, pos):
    """app_main holds every production phase; everything else is a file-static helper."""
    m = re.search(r"^extern \"C\" void app_main\(void\)", text, re.M)
    if m and pos > m.start():
        return "app_main"
    ms = list(re.finditer(r"^(?:static\s+)?[A-Za-z_][\w:*&<> ]*\b(\w+)\s*\([^;]*?\)\s*\{",
                          text[:pos], re.M | re.S))
    return ms[-1].group(1) if ms else "?"


def main():
    src = MAIN.read_text(encoding="utf-8")
    cam = CAM.read_text(encoding="utf-8")
    sto = STO.read_text(encoding="utf-8")
    pre = PRE.read_text(encoding="utf-8")
    sdk = SDK.read_text(encoding="utf-8")

    def lineno(pos):
        return src.count("\n", 0, pos) + 1

    # ---------------------------------------------------------------- Step 3
    run_sites = []
    for m in re.finditer(r"model->run\(", src):
        ln = lineno(m.start())
        before = src[max(0, m.start() - 2600):m.start()]
        after = src[m.end():m.end() + 2200]
        fn = enclosing(src, m.start())
        fill_at = before.rfind("fill_deterministic_input(input);")
        copy_at = before.rfind("memcpy(tensor_data, g_input_staging_buffer")
        if max(fill_at, copy_at) < 0:
            populated = "NONE FOUND IN WINDOW"
        elif fill_at > copy_at:
            populated = "fill_deterministic_input (deterministic test vector)"
        else:
            populated = "memcpy from immutable staging buffer"
        site = {
            "line": ln,
            "function": fn,
            "path": "benchmark" if fn == "benchmark_model" else "production",
            "populated_by": populated,
            "restore_verified_by_hash": (
                copy_at >= 0 and "staging_hash" in before[copy_at:]
                and "tensor_hash" in before[copy_at:]
                and "INPUT RESTORE FAILED" in before[copy_at:]),
            "hash_guard_halts_on_mismatch": (
                copy_at >= 0 and "idle_forever();" in before[copy_at:]),
            "output_read_after_run": bool(re.search(r"output->get_element_ptr\(\)", after)),
            "output_exponent_read_after_run": bool(re.search(r"output->get_exponent\(\)", after)),
            "size_gate_before_run": ("PREPROCESS_INPUT_ELEMENTS" in before
                                     or "output_bytes != 5" in before),
        }
        run_sites.append(site)

    other_run_sites = {"vendored_library_never_instantiated": [],
                       "not_in_build_sources": []}
    built = {s.strip('" ') for s in re.findall(r"SRCS\s+\"([^\"]+)\"",
                                               (FW / "main/CMakeLists.txt").read_text(encoding="utf-8"))}
    for p in list(FW.glob("components/**/*.c*")) + list(FW.glob("main/**/*.c*")):
        if p.resolve() == MAIN.resolve():
            continue
        t = p.read_text(encoding="utf-8", errors="replace")
        if "model->run(" not in t and "->run(dl::RUNTIME" not in t:
            continue
        rel = str(p.relative_to(ROOT))
        if "espressif__esp-dl" in p.parts:
            other_run_sites["vendored_library_never_instantiated"].append(rel)
        elif p.suffix != ".cpp" or p.name.replace(".cpp", "") not in {Path(b).name for b in built}:
            other_run_sites["not_in_build_sources"].append(rel)

    lib_used = bool(re.search(r"dl_cls_base|ClsBase|dl_detect_base|dl_feat_base", src))

    staging_uses = {
        "staging_declared": bool(re.search(r"static int8_t \*g_input_staging_buffer", src)),
        "staging_size_from_model": bool(re.search(
            r"g_input_staging_size = \(size_t\)input->get_bytes\(\);", src)),
        "preprocessing_targets_staging": len(re.findall(
            r"g_input_staging_buffer,\s*//\s*Stage into staging buffer", src)),
        "preprocessing_targets_graph_input": len(re.findall(
            r"preprocessing_run\([^;]*tensor_data", src, re.S)),
        "restore_sites": [lineno(m.start()) for m in
                          re.finditer(r"memcpy\(tensor_data, g_input_staging_buffer", src)],
    }

    # ---------------------------------------------------------------- Step 4
    allocs = [{"file": "main", "line": lineno(m.start()), "text": m.group(0).strip()[:120]}
              for m in re.finditer(r"heap_caps_malloc\([^;]+|(?<![\w])malloc\([^;]+|new dl::Model\([^;]+", src)]
    frees = [{"file": "main", "line": lineno(m.start()), "text": m.group(0).strip()[:120]}
             for m in re.finditer(r"heap_caps_free\([^;]+|(?<![\w])free\([^;]+|delete model|delete\s+\w+", src)]

    lifecycle = {
        "staging_psram_then_internal_then_halt": bool(re.search(
            r"MALLOC_CAP_SPIRAM[^;]*\)\;[\s\S]{0,240}MALLOC_CAP_INTERNAL[\s\S]{0,240}"
            r"ESP_LOGE\(TAG, \"Failed to allocate input staging", src)),
        "staging_freed_at_exit": bool(re.search(
            r"heap_caps_free\(g_input_staging_buffer\)[\s\S]{0,120}g_input_staging_buffer = NULL", src)),
        "model_object_never_deleted": "delete model" not in src,
        "json_buffer_is_static_not_stack": bool(re.search(
            r"static char json_buffer\[2048\];", src)),
        "jpeg_copy_allocated_psram_only": bool(re.search(
            r"heap_caps_malloc\(len, MALLOC_CAP_SPIRAM\)", cam)),
        "jpeg_copy_has_no_internal_fallback": not re.search(
            r"heap_caps_malloc\(len, MALLOC_CAP_INTERNAL", cam),
        "camera_fb_returned_on_all_capture_paths": len(re.findall(
            r"esp_camera_fb_return\(", cam)) >= 4,
        "capture_failure_forwards_fb_get_failures": bool(re.search(
            r"\*fb_get_failures_out = failures;", cam)),
        "sd_files_closed_with_fclose": len(re.findall(r"fclose\(", sto)),
        "sd_has_no_fsync": "fsync" not in sto,
        "save_removes_previous_record_on_write_failure": bool(re.search(
            r"remove\(path\)", sto)),
        "read_file_uses_malloc_and_free_matches": ("malloc(file_size)" in sto
                                                  and "free(jpeg_data)" in src),
        "idle_forever_never_returns": bool(re.search(
            r"static void idle_forever\(\)\s*\{\s*while \(true\) \{\s*vTaskDelay", src)),
        "resize_coefficient_tables_freed_by_raii": bool(re.search(
            r"~CoeffTable\(\)", pre)),
        "preprocessing_error_paths_free_rgb": bool(re.search(
            r"if \(!resized\) \{[\s\S]{0,140}heap_caps_free\(rgb_full\);", pre)),
        "preprocessing_frees_intermediate": bool(re.search(
            r"resample_vertical\([\s\S]{0,200}heap_caps_free\(intermediate\);", pre)),
        "main_task_stack_bytes": int(re.search(
            r"CONFIG_ESP_MAIN_TASK_STACK_SIZE=(\d+)", sdk).group(1)),
        "largest_stack_array_in_main": max(
            (int(n), src.count("\n", 0, m.start()) + 1)
            for m in re.finditer(r"\b(?:uint8_t|char|int8_t|double|float) \w+\[(\d+)\]", src)
            for n in [m.group(1)] if "static" not in src[max(0, m.start() - 12):m.start()]),
        "task_wdt_enabled": "CONFIG_ESP_TASK_WDT_INIT=y" in sdk,
        "task_wdt_panics": "CONFIG_ESP_TASK_WDT_PANIC=y" in sdk,
        "task_wdt_timeout_s": int(re.search(r"CONFIG_ESP_TASK_WDT_TIMEOUT_S=(\d+)", sdk).group(1)),
    }

    # per-inspection transient footprint, from the declared buffer sizes
    pw, ph = 224, 224
    footprint = {
        "staging_bytes": pw * ph * 3,
        "decoded_rgb_at_2048x1536": 2048 * 1536 * 3,
        "resized_rgb": pw * ph * 3,
        "resize_intermediate_at_2048x1536": 224 * 1536 * 3,
        "json_buffer_static_bss": 2048,
        "note": ("Sizes are computed from the declared buffer sizes and a representative "
                 "OV3660 frame; the actual decoded frame size is only known on device."),
    }

    out = {
        "run_sites": run_sites,
        "run_site_count": len(run_sites),
        "other_files_with_run_calls": other_run_sites,
        "staging_analysis": staging_uses,
        "allocations_in_main": allocs,
        "frees_in_main": frees,
        "lifecycle_checks": lifecycle,
        "footprint_estimate": footprint,
        "disclaimer": ("Source inspection only.  No statement in this file is evidence of "
                       "runtime stability on the ESP32-S3."),
    }
    OUT.write_text(json.dumps(out, indent=2), encoding="utf-8")

    print("=== model->run() sites ===")
    for s in run_sites:
        print(f"  L{s['line']:>5} {s['function']:<22} path={s['path']:<11} "
              f"populated_by={s['populated_by']:<38} hash_verified={s['restore_verified_by_hash']} "
              f"guard_halts={s['hash_guard_halts_on_mismatch']} "
              f"size_gate={s['size_gate_before_run']} output_read={s['output_read_after_run']}")
    print(f"run_site_count={len(run_sites)} other_files={other_run_sites}")
    print("\n=== staging ===")
    print(json.dumps(staging_uses, indent=2))
    print("\n=== lifecycle ===")
    for k, v in lifecycle.items():
        print(f"  {k}: {v}")
    print("\n=== footprint ===")
    print(json.dumps(footprint, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
