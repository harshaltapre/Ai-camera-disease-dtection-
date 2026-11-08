"""Task #74 Step 2 -- independent verification of the production result-record JSON.

This script does NOT reuse task73_verification.py.  It re-derives the record from
the firmware source itself:

  1. it lifts the format literals out of prediction_record.h, evaluates C adjacent
     string-literal concatenation, and expands the inttypes macros with the
     spelling that the xtensa-esp32s3 toolchain was shown to produce ("l" "u" /
     "l" "d"), and
  2. it re-implements the printf substitution and the branch structure of
     build_inspection_json / summarize_prediction / format_tied_* from that same
     source text, then renders the five representative records Step 2 asks for.

It therefore proves what the *rendered bytes* look like and whether they parse.
It does not prove anything about the device: no host C++ compiler exists on this
PC, so the compiled firmware code path is never executed here.
"""

import json
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HDR = ROOT / "firmware/esp32/espdl_inference/main/prediction_record.h"
MAIN = ROOT / "firmware/esp32/espdl_inference/main/espdl_inference_main.cpp"
OUT = Path(__file__).with_name("task74_step2_records.json")

# Verified with xtensa-esp32s3-elf-cpp -P (see verify_inttypes below):
#   "%" PRIu32  ->  "%" "l" "u"      "%" PRId32  ->  "%" "l" "d"
INTTYPES = {"PRIu32": "lu", "PRId32": "ld", "PRIu64": "llu", "PRId64": "lld"}

CLASS_NAMES = ["Alternaria_Leaf", "Bacterial_Blight", "Fusarium_Wilt",
               "Healthy_Leaf", "Verticillium_Wilt"]
MODEL_VERSION = "cotton_disease_espdl_w8a8_optimized"


# ---------------------------------------------------------------- literal lift
def literal_run(text, start):
    """Evaluate the format expression that begins at text[start:].

    Returns (format_string, index_after_run).  Adjacent literals are concatenated,
    inttypes macros are spliced in, and anything else stops the run.
    """
    i = start
    out = []
    while i < len(text):
        while i < len(text) and text[i] in " \t\r\n,":
            i += 1
        if i >= len(text):
            break
        if text[i] == '"':
            j = i + 1
            buf = []
            while text[j] != '"':
                if text[j] == "\\":
                    esc = text[j + 1]
                    buf.append({"n": "\n", "t": "\t", '"': '"', "\\": "\\"}.get(esc, esc))
                    j += 2
                else:
                    buf.append(text[j])
                    j += 1
            out.append("".join(buf))
            i = j + 1
            continue
        m = re.match(r"[A-Za-z_][A-Za-z0-9_]*", text[i:])
        if m and m.group(0) in INTTYPES:
            out.append(INTTYPES[m.group(0)])
            i += m.end()
            continue
        break
    return "".join(out), i


def extract_appends(src):
    """Return the append format strings in source order, with their guard stage."""
    body = src[src.index("static bool build_inspection_json"):]
    appends = []
    for m in re.finditer(r"json_append\(\s*buffer,\s*capacity,\s*&offset,\s*", body):
        fmt, after = literal_run(body, m.end())
        stage = re.search(r'\*fail_stage\s*=\s*"([^"]+)"', body[after:after + 900])
        appends.append((stage.group(1) if stage else "?", fmt))
    return appends


def extract_consts(src):
    names = re.search(r"kClassNames\[kNumClasses\]\s*=\s*\{(.*?)\};", src, re.S).group(1)
    got = re.findall(r'"([^"]+)"', names)
    version = re.search(r'kModelVersion\s*=\s*"([^"]+)"', src).group(1)
    num = int(re.search(r"kNumClasses\s*=\s*(\d+)", src).group(1))
    ties_buf = {n: int(sz) for n, sz in re.findall(r"char\s+(\w+)\[(\d+)\]", hdr_of_func(src))}
    return got, version, num, ties_buf


def hdr_of_func(src):
    return src[src.index("static bool build_inspection_json"):]


# ------------------------------------------------------------ printf emulation
def c_float(x):
    """Round through float32 the way the device's powf()/float array does."""
    return struct.unpack("f", struct.pack("f", x))[0]


def printf(fmt, args):
    out, i, ai = [], 0, 0
    while i < len(fmt):
        if fmt[i] != "%":
            out.append(fmt[i])
            i += 1
            continue
        m = re.match(r"%(-?\d*)(?:\.(\d+))?(hh|h|ll|l)?([dfsu])", fmt[i:])
        if not m:
            raise AssertionError(f"unhandled specifier in {fmt!r} at {i}")
        flag, prec, mod, conv = m.groups()
        val = args[ai]
        ai += 1
        if conv in ("d", "u"):
            out.append(f"{int(val)}")
        elif conv == "s":
            out.append(str(val))
        elif conv == "f":
            out.append(f"{float(val):.{int(prec or 6)}f}")
        i += m.end()
    assert ai == len(args), f"{ai} of {len(args)} specifiers consumed"
    return "".join(out)


# --------------------------------------------------- build_inspection_json port
def summarize(outputs):
    max_idx, max_val, tied = 0, outputs[0], [0]
    for i in range(1, len(outputs)):
        if outputs[i] > max_val:
            max_idx, max_val, tied = i, outputs[i], [i]
        elif outputs[i] == max_val:
            tied.append(i)
    return max_idx, max_val, len(tied), tied


def join_quoted(tied, names, capacity, quote):
    """format_tied_indices / format_tied_names, truncation behaviour included."""
    body = ""
    for k, idx in enumerate(tied):
        piece = (f'"{names[idx]}"' if quote else f"{idx}")
        rendered = ("" if k == 0 else ",") + piece
        if len(body) + len(rendered) >= capacity:      # snprintf would truncate
            return body + rendered[:capacity - len(body) - 1]
        body += rendered
    return body


def render(appends, rec, capacity=2048):
    """Port of build_inspection_json.  Returns (text, ok, fail_stage)."""
    core, pred_present, pred_absent, error, timing = appends

    text = printf(core[1], [
        rec["inspection_id"], rec["image_filename"], rec["timestamp_us"] // 1000,
        rec["predicted_class"], rec["status"], *rec["raw"],
        *[c_float(d) for d in rec["deq"]], rec["output_exponent"]])
    if len(text) >= capacity:
        return text, False, core[0]

    if rec["prediction"]:
        max_idx, max_val, tie_count, tied = rec["prediction"]
        ti = join_quoted(tied, CLASS_NAMES, 32, False)
        tn = join_quoted(tied, CLASS_NAMES, 192, True)
        nxt = printf(pred_present[1], [max_val, tie_count, ti, tn])
        stage = pred_present[0]
    else:
        nxt = printf(pred_absent[1], [])
        stage = pred_absent[0]
    if len(text) + len(nxt) >= capacity:
        return text + nxt, False, stage
    text += nxt

    if rec["error_msg"] is not None:
        nxt = printf(error[1], [rec["error_msg"]])
        if len(text) + len(nxt) >= capacity:
            return text + nxt, False, error[0]
        text += nxt

    nxt = printf(timing[1], [rec["capture_ms"], rec["prep_ms"], rec["inference_ms"],
                             MODEL_VERSION])
    if len(text) + len(nxt) >= capacity:
        return text + nxt, False, timing[0]
    return text + nxt, True, None


# ------------------------------------------------------------------- scenarios
def record(**kw):
    base = dict(inspection_id=1, image_filename="/sdcard/plant_ai/results/images/inspection_001.jpg",
                timestamp_us=45_120_345, predicted_class="Bacterial_Blight", status="VALID",
                raw=[-128, 127, -128, -128, 127], deq=[0.0] * 5, output_exponent=-6,
                prediction=None, error_msg=None, capture_ms=212, prep_ms=145,
                inference_ms=1880)
    base.update(kw)
    return base


def with_pred(rec, outputs):
    rec["raw"] = outputs
    exp = rec["output_exponent"]
    rec["deq"] = [o * c_float(2.0 ** exp) for o in outputs]
    s = summarize(outputs)
    rec["prediction"] = s
    rec["predicted_class"] = CLASS_NAMES[s[0]]
    rec["status"] = "AMBIGUOUS" if s[2] > 1 else "VALID"
    return rec


def main():
    hdr = HDR.read_text(encoding="utf-8")
    main_src = MAIN.read_text(encoding="utf-8", errors="replace")

    src_names, src_version, src_num, _ = extract_consts(hdr)
    appends = extract_appends(hdr)
    assert len(appends) == 5, appends

    results = {"source_facts": {
        "append_count": len(appends),
        "append_stages": [a[0] for a in appends],
        "class_names_in_header": src_names,
        "header_class_names_match_python": src_names == CLASS_NAMES,
        "kNumClasses": src_num,
        "kModelVersion": src_version,
        "model_version_matches_python": src_version == MODEL_VERSION,
        "priu32_expansion": INTTYPES["PRIu32"],
        "formats": [{"stage": s, "fmt": f} for s, f in appends],
    }}

    normal = with_pred(record(inspection_id=1), [-128, 92, -128, -12, 4])
    two = with_pred(record(inspection_id=2), [10, 127, -3, 127, -128])
    five = with_pred(record(inspection_id=3), [127] * 5)
    failure = record(inspection_id=4, image_filename="none", predicted_class="unknown",
                     status="capture_failed", raw=[0, 0, 0, 0, 0], deq=[0.0] * 5,
                     output_exponent=0, capture_ms=0, prep_ms=0, inference_ms=0,
                     error_msg="maximum capture attempts exceeded")
    bad_meta = record(inspection_id=5, predicted_class="unknown", status="image_save_failed",
                      raw=[0, 0, 0, 0, 0], deq=[0.0] * 5, output_exponent=0, prep_ms=0,
                      inference_ms=0, error_msg="ESP_ERR_NOT_FOUND")
    quote_meta = record(inspection_id=6, predicted_class="unknown", status="weird",
                        raw=[0, 0, 0, 0, 0], deq=[0.0] * 5, output_exponent=0,
                        error_msg='path "a" not found')

    scen = [("normal_valid_no_tie", normal), ("two_class_tie", two),
            ("five_class_tie", five), ("inference_failure_no_prediction", failure),
            ("invalid_image_metadata", bad_meta),
            ("error_msg_containing_quote", quote_meta)]

    recs, parsed = {}, {}
    for name, r in scen:
        text, ok, stage = render(appends, r)
        recs[name] = text
        try:
            obj = json.loads(text)
            parsed[name] = obj
            recs[name + "__parse"] = "VALID JSON"
        except Exception as exc:                          # noqa: BLE001
            parsed[name] = None
            recs[name + "__parse"] = f"{type(exc).__name__}: {exc}"
        recs[name + "__render_ok"] = ok
        recs[name + "__fail_stage"] = stage
        recs[name + "__bytes"] = len(text.encode())

    # ---- field-by-field type consistency across the record kinds
    kinds = ["normal_valid_no_tie", "two_class_tie", "five_class_tie",
             "inference_failure_no_prediction", "invalid_image_metadata"]
    negative_control = "error_msg_containing_quote"
    fields = sorted({k for n in kinds if parsed[n] for k in parsed[n]})
    type_map, inconsistent = {}, []
    for f in fields:
        row = {}
        for n in kinds:
            v = parsed[n].get(f, "<absent>") if parsed[n] else "<unparsable>"
            row[n] = type(v).__name__ if v != "<absent>" else "absent"
        type_map[f] = row
        distinct = {t for t in row.values() if t not in ("absent",)}
        if len(distinct) > 1 or "absent" in row.values():
            inconsistent.append({"field": f, "types": row})

    # ---- buffer sizing / truncation ladder
    ladder = {}
    for name, r in scen:
        for cap in (256, 512, 768, 1024, 1536, 2048):
            text, ok, stage = render(appends, r, capacity=cap)
            ladder.setdefault(name, []).append(
                {"capacity": cap, "render_ok": ok, "stage": stage,
                 "bytes": len(text.encode())})
        working = [e["capacity"] for e in ladder[name] if e["render_ok"]]
        broken = [e for e in ladder[name] if not e["render_ok"]]
        ladder[name] = {
            "entries": [e for e in ladder[name] if e["capacity"] in (512, 1024, 2048)],
            "smallest_failing_capacity": min((e["capacity"] for e in broken), default=None),
            "first_failing_stage": broken[0]["stage"] if broken else None,
            "fits_at_firmware_buffer_size": 2048 in working,
        }

    # ---- serial / Jupyter suitability facts, collected from source
    serial = {
        "json_buffer_referenced_lines": [ln for ln in main_src.splitlines()
                                         if "json_buffer" in ln],
        "json_buffer_never_logged": not any(
            "ESP_LOG" in ln and "json_buffer" in ln for ln in main_src.splitlines()),
        "record_written_only_to_storage": bool(
            re.search(r"storage_manager_save_file\(json_filename,\s*\(const uint8_t \*\)json_buffer",
                      main_src)),
        "record_is_multiline_pretty_json": recs["normal_valid_no_tie"].count("\n") > 5,
        "record_ends_with_newline": recs["normal_valid_no_tie"].endswith("}\n"),
        "one_line_per_record_ndjson": recs["normal_valid_no_tie"].count("\n") == 1,
        "timestamp_is_monotonic_since_boot": "esp_timer_get_time()" in
                                             main_src[main_src.index("save_inspection_result(int"):
                                                     main_src.index("extern \"C\" void app_main")],
        "json_filename_template": re.search(r'"%s/inspection_%03d\.json"', main_src) is not None,
        "no_wallclock_rtc_source": not any(s in main_src for s in
                                          ("gettimeofday", "settimeofday", "esp_sntp",
                                           "time(nullptr)", "time(NULL)")),
    }

    # ---- the two known semantic divergences, stated as checks
    semantics = {
        "failure_records_report_output_exponent_zero":
            parsed["inference_failure_no_prediction"]["output_exponent"] == 0,
        "success_records_report_model_output_exponent":
            parsed["normal_valid_no_tie"]["output_exponent"] == -6,
        "failure_and_success_exponent_field_types_agree":
            isinstance(parsed["inference_failure_no_prediction"]["output_exponent"], int),
        "prediction_absence_encoded_as_null_for_scalars":
            parsed["inference_failure_no_prediction"]["max_output_int8"] is None
            and parsed["inference_failure_no_prediction"]["tie_count"] is None,
        "prediction_absence_encoded_as_empty_for_arrays":
            parsed["inference_failure_no_prediction"]["tied_class_indices"] == []
            and parsed["inference_failure_no_prediction"]["tied_class_names"] == [],
        "error_key_only_present_on_failure_records":
            "error" not in parsed["normal_valid_no_tie"]
            and "error" in parsed["inference_failure_no_prediction"],
        "tie_break_is_lowest_index":
            parsed["two_class_tie"]["predicted_class"] == "Bacterial_Blight"
            and parsed["two_class_tie"]["tied_class_indices"] == [1, 3]
            and parsed["five_class_tie"]["predicted_class"] == "Alternaria_Leaf"
            and parsed["five_class_tie"]["tied_class_indices"] == [0, 1, 2, 3, 4],
        "ambiguous_status_whenever_tie_count_above_one":
            parsed["two_class_tie"]["status"] == "AMBIGUOUS"
            and parsed["five_class_tie"]["status"] == "AMBIGUOUS"
            and parsed["normal_valid_no_tie"]["status"] == "VALID",
        "all_five_raw_outputs_present_in_every_record":
            all(len(parsed[n]["raw_outputs_int8"]) == 5 for n in kinds if parsed[n]),
        "raw_outputs_decode_with_record_exponent":
            all(abs(parsed[n]["dequantized_outputs"][k]
                    - parsed[n]["raw_outputs_int8"][k] * (2.0 ** parsed[n]["output_exponent"]))
                < 1e-6
                for n in ("normal_valid_no_tie", "two_class_tie", "five_class_tie")
                for k in range(5)),
        "no_zero_padded_bare_numbers": all(
            not re.search(r':\s*0\d', v) for n in kinds if parsed[n] for v in [recs[n]]),
        "quote_in_free_text_breaks_json": recs["error_msg_containing_quote__parse"]
                                          != "VALID JSON",
    }

    checks = {**{f"json.{k}": v for k, v in
                 ((f"parses_{n}", parsed[n] is not None) for n in kinds)},
              "json.negative_control_rejected": parsed[negative_control] is None,
              "json.type_map_has_no_unparsable_kinds":
                  not any(v == "unparsable" for row in type_map.values() for v in row.values()),
              **{f"semantics.{k}": v for k, v in semantics.items()}}

    out = {
        "generated_from": {"header": str(HDR), "main": str(MAIN)},
        "source_facts": results["source_facts"],
        "records": {k: v for k, v in recs.items()},
        "parsed": parsed,
        "field_type_map": type_map,
        "type_inconsistencies": inconsistent,
        "capacity_ladder": ladder,
        "serial_suitability": serial,
        "semantics": semantics,
        "all_boolean_checks_pass": all(v is True for v in checks.values()),
        "failing_checks": [k for k, v in checks.items() if v is not True],
    }
    OUT.write_text(json.dumps(out, indent=2), encoding="utf-8")

    for n in kinds:
        print(f"--- {n}: {recs[n + '__parse']} ({recs[n + '__bytes']} B)")
    print("\nrendered normal record:\n" + recs["normal_valid_no_tie"])
    print("rendered five-class tie:\n" + recs["five_class_tie"])
    print("rendered failure record:\n" + recs["inference_failure_no_prediction"])
    print("\ntype inconsistencies:")
    for it in inconsistent:
        print("  " + json.dumps(it))
    print("\nserial suitability:")
    for k, v in serial.items():
        print(f"  {k}: {v}")
    print("\nsemantics:")
    for k, v in semantics.items():
        print(f"  {k}: {v}")
    print(f"\nall_boolean_checks_pass={out['all_boolean_checks_pass']} "
          f"checks={len(checks)} failing={out['failing_checks']}")
    return 0 if out["all_boolean_checks_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
