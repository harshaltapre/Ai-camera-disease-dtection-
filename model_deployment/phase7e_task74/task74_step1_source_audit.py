"""Task #74 Step 1 -- independent source audit of the Task #73 implementation.

Deliberately does not import or re-run task73_verification.py.  Each of the ten
points the brief lists is answered by a separate probe against the source that
the regression build compiled, and every probe reports the line it matched.
"""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FW = ROOT / "firmware/esp32/espdl_inference"
HDR = FW / "main/prediction_record.h"
MAIN = FW / "main/espdl_inference_main.cpp"
CAM = FW / "components/camera/camera_driver.c"
OUT = Path(__file__).with_name("task74_step1_source_audit.json")


def line_of(text, pos):
    return text.count("\n", 0, pos) + 1


PHASE_ANCHORS = {
    "6.3": ("Phase 6.3: Will perform", "Phase 6.4: Inspection %d/%d"),
    "6.4": ("Phase 6.4: Inspection %d/%d", "Requested inspections"),
}


def phase_block(src, phase):
    """The loop body of one phase, anchored on banners unique to that phase."""
    lo, hi = PHASE_ANCHORS[phase]
    a = src.index(lo)
    b = src.index(hi, a + len(lo))
    return src[a:b], a


def main():
    hdr = HDR.read_text(encoding="utf-8")
    src = MAIN.read_text(encoding="utf-8")
    cam = CAM.read_text(encoding="utf-8")

    def has(path):
        return (ROOT / path).exists()

    # 1. shared summariser
    defs = hdr.count("static PredictionSummary summarize_prediction")
    uses = [line_of(src, m.start()) for m in re.finditer(r"summarize_prediction\(output_data\)", src)]
    hdr_uses = [line_of(hdr, m.start()) for m in re.finditer(r"summarize_prediction\(", hdr)]
    duplicated_summarisers = len(re.findall(
        r"(?:int|max_idx)\s*=\s*0;[\s\S]{0,400}?for\s*\([^)]*i\s*<\s*(?:kNumClasses|5);[^)]*\)\s*\{[^}]*>",
        src))
    p1 = {
        "definitions_in_header": defs,
        "definition_sites_in_header": [line_of(hdr, m.start()) for m in
                                       re.finditer(r"static PredictionSummary summarize_prediction", hdr)],
        "call_sites_in_main": uses,
        "header_reference_sites": hdr_uses,
        "no_reimplemented_scan_in_main": duplicated_summarisers == 0,
        "included_by_exactly_one_translation_unit": len(
            list(FW.glob("main/*.cpp"))) == 1 and bool(
            re.search(r'#include\s+"prediction_record\.h"', src)),
        "lowest_index_tiebreak_kept": bool(re.search(
            r"if \(outputs\[i\] > summary\.max_val\)", hdr)),
        "tie_array_cannot_overflow": bool(re.search(
            r"int tied_indices\[kNumClasses\];", hdr)) and not re.search(
            r"tied_indices\[summary\.tie_count\+\+", hdr),
    }

    # 2 + 3. tie detection in both phases
    per_phase = {}
    for phase in ("6.3", "6.4"):
        blk, off = phase_block(src, phase)
        m = re.search(r"summarize_prediction\(output_data\)", blk)
        per_phase[phase] = {
            "block_line_start": line_of(src, off),
            "block_line_end": line_of(src, off + len(blk)),
            "calls_shared_summariser": bool(m),
            "summariser_line": line_of(src, off + m.start()) if m else None,
            "status_from_tie_count": bool(re.search(
                r"prediction\.tie_count > 1 \? kStatusAmbiguous : kStatusValid", blk)),
            "ambiguous_logged": bool(re.search(r"AMBIGUOUS PREDICTION", blk)),
            "tied_indices_formatted": bool(re.search(r"format_tied_indices\(", blk)),
            "tied_names_formatted": bool(re.search(r"format_tied_names\(", blk)),
            "writes_a_json_record": bool(re.search(r"save_inspection_result\(", blk)),
            "prediction_passed_to_record": bool(
                re.search(r"save_inspection_result\([\s\S]{0,900}?&prediction\)", blk)),
            "staging_restore_before_run": bool(
                re.search(r"memcpy\(tensor_data, g_input_staging_buffer", blk)),
            "restore_hash_guard": bool(re.search(r"INPUT RESTORE FAILED", blk)),
            "all_five_raw_values_iterated": bool(
                re.search(r"for \(int i = 0; i < 5; i\+\+\)", blk)),
        }
    p23 = per_phase

    # 4. five raw outputs reach the record
    core = re.search(r'raw_outputs_int8\\": \[([^]]*)\]', hdr)
    raw_specifiers = core.group(1).count("%d") if core else 0
    raw_args = len(re.findall(r"rec\.raw_outputs\[\d\]", hdr))
    p4 = {
        "raw_array_specifiers": raw_specifiers,
        "raw_array_arguments": raw_args,
        "all_five_named_explicitly": raw_specifiers == 5 and raw_args == 5,
        "dequantized_array_has_five_floats": hdr.count("rec.dequantized_outputs[") == 5
                                             and "%.6f,%.6f,%.6f,%.6f,%.6f" in hdr,
        "int8_casts_present": hdr.count("(int)rec.raw_outputs[") == 5,
    }

    # 5. status strings
    p5 = {
        "valid_constant": re.search(r'kStatusValid\s*=\s*"([^"]+)"', hdr).group(1),
        "ambiguous_constant": re.search(r'kStatusAmbiguous\s*=\s*"([^"]+)"', hdr).group(1),
        "constants_used_not_literals": ('"VALID"' not in src and '"AMBIGUOUS"' not in src),
        "status_field_rendered": '"status\\": \\"%s\\"' in hdr.replace("\\\\", "\\"),
        "single_source_of_decision": len(re.findall(r"tie_count > 1 \?", src)) == 2,
    }

    # 6. tied indices and names
    p6 = {
        "index_formatter_defined": bool(re.search(r"static void format_tied_indices", hdr)),
        "name_formatter_defined": bool(re.search(r"static void format_tied_names", hdr)),
        "names_use_kClassNames": bool(re.search(r"kClassNames\[summary\.tied_indices\[i\]\]", hdr)),
        "indices_are_raw_ints": bool(re.search(r'"%s%d"', hdr)),
        "json_arrays_preformatted_by_helpers": bool(
            re.search(r'\\"tied_class_indices\\": \[%s\]', hdr)
            and re.search(r'\\"tied_class_names\\": \[%s\]', hdr)),
        "json_helper_buffers": dict(re.findall(r"char (tied_\w+_json)\[(\d+)\]", hdr)),
        "log_helper_buffers": dict(re.findall(r"char (tied_\w+_log)\[(\d+)\]", src)),
        "truncation_is_silent_in_helpers": bool(re.search(
            r"if \(written < 0 \|\| offset \+ \(size_t\)written >= out_len\) \{\s*\n\s*break;", hdr)),
        "helper_capacity_adequate_for_five_names": (
            sum(len(n) + 3 for n in re.findall(r'"([^"]+)"',
                re.search(r"kClassNames\[kNumClasses\]\s*=\s*\{(.*?)\};", hdr, re.S).group(1))) - 1
            < int(re.search(r"char tied_names_json\[(\d+)\]", hdr).group(1))),
    }

    # 7. generation and parsing -- delegated to the Step 2 renderer, asserted here
    p7 = {
        "builder_defined_in_header": bool(re.search(r"static bool build_inspection_json", hdr)),
        "called_from_main": bool(re.search(r"build_inspection_json\(json_buffer", src)),
        "guarded_appends": len(re.findall(r"if \(!json_append\(|!json_append\(", hdr)),
        "fail_stage_reported_for_every_append": len(
            re.findall(r'\*fail_stage = "([^"]+)"', hdr)) == 5,
        "printf_attribute_on_appender": "__attribute__((format(printf, 4, 5)))" in hdr,
        "step2_renderer_artifact": has("model_deployment/phase7e_task74/task74_step2_records.py"),
        "step2_renderer_evidence": has("model_deployment/phase7e_task74/task74_step2_records.json"),
    }

    # 8. buffer bounds
    p8 = {
        "record_buffer": re.search(r"static char json_buffer\[(\d+)\]", src).group(0),
        "buffer_is_static": "static char json_buffer" in src,
        "capacity_passed_as_sizeof": bool(re.search(
            r"build_inspection_json\(json_buffer, sizeof\(json_buffer\), &json_len", src)),
        "appender_checks_before_advancing": bool(re.search(
            r"const int written = vsnprintf\(buffer \+ \*offset, capacity - \*offset, fmt, args\);"
            r"[\s\S]{0,120}if \(written < 0 \|\| \*offset \+ \(size_t\)written >= capacity\) \{\s*\n\s*return false;",
            hdr)),
        "truncated_record_never_written": bool(re.search(
            r"if \(!build_inspection_json\(json_buffer[\s\S]{0,400}?\n        return false;", src)),
        "no_unchecked_snprintf_accumulation_in_header": not re.search(
            r"offset \+= snprintf\(", hdr),
        "unchecked_pattern_still_present_in_log_helper": bool(re.search(
            r"n \+= snprintf\(line \+ n, sizeof\(line\) - \(size_t\)n", src)),
        "unchecked_pattern_lines": [line_of(src, m.start()) for m in re.finditer(
            r"n \+= snprintf\(line \+ n, sizeof\(line\) - \(size_t\)n", src)],
    }

    # 9. timestamp units
    ts_field = re.search(r'\\"timestamp_ms\\": %(\w+)d', hdr)
    p9 = {
        "record_key": "timestamp_ms",
        "struct_field": re.search(r"long long (\w+);", hdr).group(1),
        "scaled_to_ms_at_the_call": bool(re.search(r"rec\.timestamp_us / 1000,", hdr)),
        "specifier": ts_field.group(0) if ts_field else None,
        "source_is_esp_timer_micros": bool(re.search(
            r"\(long long\)esp_timer_get_time\(\)", src)),
        "timing_fields_use_priu32": hdr.count('%" PRIu32 "') == 3,
        "no_zero_padded_bare_numbers": not re.search(r'"[a-z_]+":\s*%0\d+d', hdr),
        "padded_form_only_in_strings": bool(re.search(r"inspection_%03d\.json", src)),
    }

    # 10. error paths
    err_sites = []
    for m in re.finditer(r"save_inspection_result\(", src):
        ln = line_of(src, m.start())
        window = src[m.start():m.start() + 900]
        if "NULL" in window and re.search(r'"\w+_(failed|failure)"', window):
            status = re.search(r'"([A-Za-z_]+(?:failed|failure))"', window)
            err_sites.append({"line": ln, "status": status.group(1) if status else "?",
                              "prediction_null": ",\n                                  NULL," in window
                                                 or "NULL," in window,
                              "error_msg_supplied": bool(re.search(
                                  r"NULL,\s*(?:\"[^\"]*\"|esp_err_to_name\()", window))})
    p10 = {
        "failure_record_sites": err_sites,
        "every_failure_passes_null_prediction": all(e["prediction_null"] for e in err_sites)
                                                and len(err_sites) == 3,
        "every_failure_site_supplies_an_error_message": all(
            e["error_msg_supplied"] for e in err_sites),
        "absent_prediction_renders_null_not_zero": (
            r'max_output_int8\": null' in hdr and r'tie_count\": null' in hdr
            and r'tied_class_indices\": []' in hdr and r'tied_class_names\": []' in hdr
            and "max_output_int8\": 0" not in hdr),
        "failure_sites_pass_output_exponent_zero": bool(re.search(
            r'"unknown",[\s\S]{0,160}\(const float\[\]\)\{0,0,0,0,0\},[\s\S]{0,40}0,', src)),
        "capture_error_paths_free_the_frame": bool(
            re.search(r"heap_caps_free\(jpeg_copy\);", src)),
        "camera_component_nulls_output_on_failure": bool(re.search(
            r"\*jpeg_out = NULL;", cam)),
        "camera_component_releases_fb_on_every_exit": len(re.findall(
            r"esp_camera_fb_return\(", cam)) >= 4,
        "restore_mismatch_halts_instead_of_recording": bool(re.search(
            r"INPUT RESTORE FAILED[\s\S]{0,300}idle_forever\(\);", src)),
        "output_size_mismatch_halts": bool(re.search(
            r"if \(output_bytes != 5\)[\s\S]{0,220}idle_forever\(\);", src)),
    }

    # defects found by reading, independent of the above
    defects = {
        "stale_reference_to_nonexistent_host_selftest": {
            "claimed_in": [f"prediction_record.h:{line_of(hdr, hdr.index('task73_prediction_selftest'))}",
                           f"espdl_inference_main.cpp:"
                           f"{line_of(src, src.index('host self-test compiles the same code'))}"],
            "file_exists": has("model_deployment/phase7e_task73/task73_prediction_selftest.cpp"),
            "impact": ("The header says the record logic is compiled and exercised on the host. "
                       "No such file exists and no host C++ compiler is installed, so nothing has "
                       "ever executed this code off-device."),
        },
        "json_never_emitted_on_serial": not any(
            "ESP_LOG" in ln and "json_buffer" in ln for ln in src.splitlines()),
        "output_exponent_never_validated": not re.search(r"if \(output_exponent != ", src),
        "input_exponent_mismatch_is_warning_only": bool(re.search(
            r"if \(input_exponent != -6\) \{\s*\n\s*ESP_LOGW", src)),
        "input_zero_point_hardcoded": bool(re.search(
            r"const int32_t input_zero_point = 0;", src)),
        "model_integrity_is_fnv1a_logged_only": bool(re.search(
            r"Model FNV-1a hash: 0x%08x", src)) and not re.search(r"EXPECTED_MODEL", src),
        "edl2_magic_mismatch_is_warning_only": bool(re.search(
            r'if \(strcmp\(magic, "EDL2"\) != 0\) \{[\s\S]{0,120}ESP_LOGW', src)),
        "failure_records_claim_output_exponent_zero": len(err_sites) >= 3 and all(
            re.search(r'\{0,0,0,0,0\},[\s\S]{0,60}0,',
                      src[m.start():m.start() + 900])
            for m in re.finditer(r"save_inspection_result\(", src)
            if '"unknown"' in src[m.start():m.start() + 900]),
        "unchecked_snprintf_pattern_remains_in_log_tensor_samples": bool(re.search(
            r"n \+= snprintf\(line \+ n, sizeof\(line\) - \(size_t\)n", src)),
    }

    groups = {"1_shared_summariser": p1, "2_3_tie_detection": p23,
              "4_five_raw_outputs": p4, "5_status": p5, "6_tied_indices_names": p6,
              "7_json_generation_parsing": p7, "8_buffer_bounds": p8,
              "9_timestamp_units": p9, "10_error_paths": p10, "defects": defects}

    # booleans that must hold; defect keys are findings, not failures
    required = {
        "1_shared_summariser.definitions_in_header==1": p1["definitions_in_header"] == 1,
        "1_shared_summariser.two_call_sites": len(p1["call_sites_in_main"]) == 2,
        **{f"1_shared_summariser.{k}": v for k, v in p1.items()
           if k.startswith("no_") or k.startswith("lowest") or k.startswith("tie_array")
           or k.startswith("included")},
        **{f"2_3.{ph}.{k}": v for ph, d in p23.items() for k, v in d.items()
           if isinstance(v, bool) and k not in ("prediction_passed_to_record",
                                                "writes_a_json_record")},
        "2_3.6.4.prediction_passed_to_record": p23["6.4"]["prediction_passed_to_record"],
        "2_3.6.3.is_serial_only_by_design": p23["6.3"]["writes_a_json_record"] is False,
        **{f"4.{k}": v for k, v in p4.items() if isinstance(v, bool)},
        **{f"5.{k}": v for k, v in p5.items() if isinstance(v, bool)},
        "6.indices_formatted": p6["index_formatter_defined"] and p6["name_formatter_defined"],
        "6.names_from_class_table": p6["names_use_kClassNames"],
        "6.helper_capacity_adequate": p6["helper_capacity_adequate_for_five_names"],
        **{f"7.{k}": v for k, v in p7.items() if isinstance(v, bool)},
        "7.guarded_appends_is_five": p7["guarded_appends"] == 5,
        "8.buffer_bounds": (p8["buffer_is_static"]
                            and p8["capacity_passed_as_sizeof"]
                            and p8["appender_checks_before_advancing"]
                            and p8["truncated_record_never_written"]
                            and p8["no_unchecked_snprintf_accumulation_in_header"]),
        **{f"9.{k}": v for k, v in p9.items() if isinstance(v, bool)},
        **{f"10.{k}": v for k, v in p10.items() if isinstance(v, bool)},
    }

    out = {"groups": groups, "required": required,
           "all_required_pass": all(required.values()),
           "failing": [k for k, v in required.items() if not v],
           "defects_found": [k for k, v in defects.items() if v is True] + (
               ["stale_reference_to_nonexistent_host_selftest"]
               if defects["stale_reference_to_nonexistent_host_selftest"]["file_exists"] is False
               else [])}
    OUT.write_text(json.dumps(out, indent=2), encoding="utf-8")

    for name, g in groups.items():
        print(f"=== {name} ===")
        print(json.dumps(g, indent=2, default=str))
    print(f"\nall_required_pass={out['all_required_pass']}")
    print(f"failing={out['failing']}")
    print(f"defects_found={out['defects_found']}")
    return 0 if out["all_required_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
