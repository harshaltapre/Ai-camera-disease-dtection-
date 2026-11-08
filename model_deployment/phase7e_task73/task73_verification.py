"""Task #73 Steps 2-5: verify the firmware inference-path corrections, plus the
Step 6 build evidence.

Every check records how it was established, because the levels are not
interchangeable and this project has a recorded habit of conflating them:

  source        the correction is present in the C++ that was compiled
  literal-text  the actual format literals were lifted out of
                prediction_record.h and rendered with the same conversions, so
                the JSON *text* the firmware will produce is checked.  This is
                a text check of the real strings, not an execution of the
                device code path (this PC has no host C++ compiler).
  mapping       agreement between the firmware, training and evaluation sources
  build-log     measured from this task's ESP-IDF build log
  artifact      found by byte search in this task's built .bin/.elf

Nothing here is hardware-tested: the board was not flashed and no device
produced a prediction.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(r"D:\Student Projects\Plant_Disease_Identifier -loacal")
MAIN = ROOT / "firmware/esp32/espdl_inference/main"
SRC = MAIN / "espdl_inference_main.cpp"
HDR = MAIN / "prediction_record.h"
BUILD = ROOT / "firmware/esp32/espdl_inference/build"
LOG = ROOT / "model_deployment/phase7e_task73/task73_clean_build.log"
OUT = ROOT / "model_deployment/phase7e_task73/task73_verification.json"

EXPECTED = ["Alternaria_Leaf", "Bacterial_Blight", "Fusarium_Wilt",
            "Healthy_Leaf", "Verticillium_Wilt"]
PLACEHOLDERS = {"yes", "no", "todo", "n/a", "na", "placeholder", "xxx", "-", "?"}
TASK67_APP_SHA256 = "28bd61c6f62151d321921f41ccbed86e5f0290ef555780d6972dd69a721d0f47"
TASK67_APP_BYTES = 1_408_592


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def block(text: str, start_marker: str, end_marker: str) -> str:
    i = text.index(start_marker)
    return text[i:text.index(end_marker, i)]


def split_args(call: str) -> list[str]:
    """Top-level comma split of a balanced-parenthesis call."""
    depth = 0
    current = ""
    out = []
    in_string = False
    escape = False
    for ch in call:
        if in_string:
            current += ch
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_string = False
            continue
        if ch == '"':
            in_string = True
            current += ch
            continue
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        if ch == "," and depth == 0:
            out.append(current.strip())
            current = ""
            continue
        current += ch
    if current.strip():
        out.append(current.strip())
    return out


def call_sites(text: str, name: str) -> list[str]:
    """The full text of each invocation of `name(` (balanced), skipping the
    definition."""
    sites = []
    for m in re.finditer(re.escape(name) + r"\s*\(", text):
        start = m.end() - 1
        depth = 0
        for i in range(m.end() - 1, len(text)):
            if text[i] == "(":
                depth += 1
            elif text[i] == ")":
                depth -= 1
                if depth == 0:
                    sites.append(text[m.start():i + 1])
                    break
    # the definition is `static bool save_inspection_result(...)` followed by `{`
    return [s for s in sites if not text[text.index(s) + len(s):].lstrip().startswith("{")]


def decode_literal(s: str) -> str:
    return s.encode("utf-8", "ignore").decode("unicode_escape") \
        if "\\" in s else s


# The target toolchain's own C preprocessor, used to expand PRIu32 instead of
# assuming it.  Measured on 2026-11-06: `MARKER "%" PRIu32 "END"` preprocesses
# to `MARKER "%" "l" "u" "END"`, i.e. the specifier is %lu, not %u.
PRIU32_CANDIDATE = Path(r"D:/Espressif/tools/xtensa-esp-elf/esp-14.2.0_20260121/"
                        r"xtensa-esp-elf/bin/xtensa-esp32s3-elf-cpp.exe")
PRIU32_MEASURED = "lu"


def measure_pri(cpp: Path, macro: str) -> str | None:
    if not cpp.exists():
        return None
    work = Path(tempfile.mkdtemp())
    src = work / "probe.c"
    src.write_text(f'#include <inttypes.h>\nMARKER "%" {macro} "END"\n', encoding="utf-8")
    try:
        out = subprocess.run([str(cpp), "-P", str(src)], capture_output=True,
                             text=True, timeout=120)
    except (OSError, subprocess.SubprocessError):
        return None
    for line in out.stdout.splitlines():
        if "MARKER" in line:
            fragments = re.findall(r'"([^"]*)"', line)
            if len(fragments) >= 2:
                return "".join(fragments[1:-1])
    return None


def render(fmt: str, args: tuple) -> str:
    """Apply a C format string with Python's %-operator.

    The only divergence that matters for these literals is that Python accepts
    the single C length modifiers (l, h, L) but rejects the doubled `ll`, so
    %lld/%llu are normalised to the modifier Python parses identically.
    """
    normalized = fmt.replace("%lld", "%ld").replace("%llu", "%lu")
    return normalized % args


# ---------------------------------------------------------------- Step 2 ----
def step2_tie_detection(results: dict):
    src = read(SRC)
    hdr = read(HDR)
    p63 = block(src, "Phase 6.3: Running ESP-DL inference", "Phase 6.3A")
    p64 = block(src, "Phase 6.4: Restoring input from staging buffer",
                "Phase 6.4 SUMMARY")

    results["phase63_uses_shared_summarizer"] = "summarize_prediction(output_data)" in p63
    results["phase64_uses_shared_summarizer"] = "summarize_prediction(output_data)" in p64
    results["phase63_no_inline_argmax_left"] = "int max_idx = 0;" not in p63
    results["phase64_no_inline_argmax_left"] = "int max_idx = 0;" not in p64

    for phase, text in (("phase63", p63), ("phase64", p64)):
        results[f"{phase}_logs_ambiguous_status"] = "kStatusAmbiguous" in text
        results[f"{phase}_logs_five_raw_values"] = bool(
            re.search(r"Raw output values \(int8, exponent=%d\)", text)) \
            and "kClassNames[i]" in text
        results[f"{phase}_logs_max_output_value"] = "raw value %d" in text
        results[f"{phase}_logs_tied_indices"] = "Tied class indices: [%s]" in text
        results[f"{phase}_logs_tied_names"] = "Tied class names: [%s]" in text
        results[f"{phase}_logs_tie_count"] = "tie_count=%d" in text
        results[f"{phase}_emits_ambiguous_warning"] = "AMBIGUOUS PREDICTION" in text

    # The deterministic lowest-index tie-break is kept only as an internal
    # fallback: the status beside it must say AMBIGUOUS whenever it fires.
    results["lowest_index_fallback_preserved"] = \
        "summary.max_idx = 0;" in hdr and "summary.tied_indices[0] = 0;" in hdr
    results["tie_break_is_labelled_as_fallback"] = \
        "tie-break selects lowest index" in p63 and "tie-break selects lowest index" in p64

    # The class of bug the brief calls "a placeholder log format": a conversion
    # fed a hard-coded literal.  -Wformat cannot see it, because "yes" is a
    # perfectly valid char*, so it is searched for directly.
    offenders = []
    for m in re.finditer(r'ESP_LOG[WEID]\(\s*TAG\s*,\s*((?:"(?:[^"\\]|\\.)*"\s*)+),([^;]*)\)',
                         src):
        fmt = decode_literal("".join(re.findall(r'"((?:[^"\\]|\\.)*)"', m.group(1))))
        args = split_args(m.group(2))
        specs = re.findall(r"%[-0# +]*[\d.]*(?:ll|l|h|z|t|j)?([diouxXeEfgGaAcspn])", fmt)
        for i, arg in enumerate(args):
            if i >= len(specs):
                break
            literal = re.fullmatch(r'"([^"]*)"', arg.strip())
            if literal and specs[i] in "sd" and \
                    (literal.group(1).lower() in PLACEHOLDERS or literal.group(1) == ""):
                offenders.append({"format": fmt[:100], "argument": arg.strip()})
    results["placeholder_specifiers_remaining"] = offenders
    results["no_placeholder_specifier_anywhere"] = offenders == []
    results["old_placeholder_call_is_gone"] = '"yes"' not in src

    results["prediction_logic_defined_once"] = \
        hdr.count("static PredictionSummary summarize_prediction") == 1
    return results


# ---------------------------------------------------------------- Step 3 ----
def format_string(expr: str, macros: dict) -> str:
    """The C format string a concatenated-literal expression compiles to.

    Adjacent literals are glued with no separator, exactly as the
    preprocessor does, and an integer-format macro sitting between two
    literals contributes its expansion (`%" PRIu32 "` -> `%lu`).
    """
    parts = []
    i = 0
    while i < len(expr):
        if expr[i] == '"':
            j = i + 1
            while j < len(expr) and expr[j] != '"':
                j += 2 if expr[j] == "\\" else 1
            parts.append(expr[i + 1:j])
            i = j + 1
            continue
        m = re.match(r"PRI[a-z]\w*", expr[i:])
        if m:
            parts.append(macros[m.group()])
            i += m.end()
            continue
        i += 1
    return decode_literal("".join(parts))


def json_segments(hdr: str) -> list[str]:
    """The json_append format literals of build_inspection_json, in call order.

    Order in the source is: core fields, present-prediction fields,
    absent-prediction fields, error field, timing fields.
    """
    body = hdr[hdr.index("static bool build_inspection_json"):]
    expansion = measure_pri(PRIU32_CANDIDATE, "PRIu32") or PRIU32_MEASURED
    segments = []
    for call in call_sites(body, "json_append"):
        args = split_args(call[call.index("(") + 1:call.rindex(")")])
        segments.append(format_string(args[3], {"PRIu32": expansion}))
    return segments


def step3_json_record(results: dict):
    hdr = read(HDR)
    src = read(SRC)
    p64 = block(src, "Phase 6.4: Restoring input from staging buffer", "Phase 6.4 SUMMARY")

    required = {
        "frame/image id": '"inspection_id"',
        "image filename": '"image_filename"',
        "timestamp": '"timestamp_ms"',
        "five raw int8 outputs": '"raw_outputs_int8"',
        "predicted class": '"predicted_class"',
        "status VALID or AMBIGUOUS": '"status"',
        "max output value": '"max_output_int8"',
        "tie count": '"tie_count"',
        "tied class indices": '"tied_class_indices"',
        "tied class names": '"tied_class_names"',
        "inference duration": '"inference_time_ms"',
    }
    # The keys are tested against the format strings as the preprocessor and
    # the escape decoder leave them at runtime, not against the raw header
    # text: in the source every quote inside a literal is written `\"`, so a
    # plain `"tie_count"` probe would miss a field that really is emitted (and
    # would also fail to notice one that is not).
    segments = json_segments(hdr)
    emitted = "".join(segments)
    results["json_required_fields"] = {k: (k2 in emitted) for k, k2 in required.items()}
    results["json_all_required_fields_present"] = all(results["json_required_fields"].values())
    results["json_tied_class_names_also_persisted"] = '"tied_class_names"' in emitted

    # Two numeric defects the literal check below would otherwise only catch by
    # json.loads failing: a zero-padded bare number is illegal JSON, and a
    # microsecond value published under an _ms key silently mis-scales every
    # timestamp the future Jupyter monitor would read.
    results["json_no_zero_padded_numeric_fields"] = \
        not re.search(r'"[a-z_]+":\s*%0\d+d', emitted)
    results["json_timestamp_scaled_to_milliseconds"] = "rec.timestamp_us / 1000," in hdr

    results["priu32_expansion"] = {"measured_by_target_cpp":
                                   measure_pri(PRIU32_CANDIDATE, "PRIu32"),
                                   "candidate": str(PRIU32_CANDIDATE),
                                   "used": PRIU32_MEASURED}
    results["json_append_segments_in_source"] = segments
    results["json_segment_count_as_expected"] = len(segments) == 5

    core, present, absent, error_seg, timing = segments

    cases = {
        "no_tie": {
            "raw": (-24, 12, -81, -96, -48), "class": "Bacterial_Blight",
            "status": "VALID", "max": 12, "tie_count": 1, "idx": "1",
            "names": '"Bacterial_Blight"',
        },
        "two_way_tie": {
            "raw": (-2, -2, -81, -96, -48), "class": "Alternaria_Leaf",
            "status": "AMBIGUOUS", "max": -2, "tie_count": 2, "idx": "0,1",
            "names": '"Alternaria_Leaf","Bacterial_Blight"',
        },
        "all_five_tie": {
            "raw": (-2,) * 5, "class": "Alternaria_Leaf",
            "status": "AMBIGUOUS", "max": -2, "tie_count": 5,
            "idx": "0,1,2,3,4",
            "names": ('"Alternaria_Leaf","Bacterial_Blight","Fusarium_Wilt",'
                      '"Healthy_Leaf","Verticillium_Wilt"'),
        },
    }
    rendered = {}
    for name, c in cases.items():
        text = render(core, (1, "plant_ai/images/inspection_001.jpg", 1234567890,
                             c["class"], c["status"], *c["raw"],
                             *[v * 0.015625 for v in c["raw"]], -6))
        text += render(present, (c["max"], c["tie_count"], c["idx"], c["names"]))
        text += render(timing, (120, 340, 315, "cotton_disease_espdl_w8a8_optimized"))
        parsed = json.loads(text)
        rendered[name] = parsed
        assert parsed["status"] == c["status"], name
        assert parsed["tie_count"] == c["tie_count"], name
        assert parsed["max_output_int8"] == c["max"], name
        assert parsed["tied_class_indices"] == [int(x) for x in c["idx"].split(",")], name
        assert parsed["predicted_class"] == c["class"], name
        assert len(parsed["raw_outputs_int8"]) == 5, name

    # The failure paths: no prediction, so the prediction fields must be
    # JSON null / empty rather than invented numbers.
    err_core = render(core, (7, "none", 1, "unknown", "capture_failed",
                             0, 0, 0, 0, 0, 0.0, 0.0, 0.0, 0.0, 0.0, 0))
    err_text = err_core + absent + \
        render(error_seg, ("maximum capture attempts exceeded",)) + \
        render(timing, (0, 0, 0, "cotton_disease_espdl_w8a8_optimized"))
    rendered["no_prediction_error_path"] = json.loads(err_text)
    assert rendered["no_prediction_error_path"]["max_output_int8"] is None
    assert rendered["no_prediction_error_path"]["tie_count"] is None
    assert rendered["no_prediction_error_path"]["tied_class_indices"] == []
    assert rendered["no_prediction_error_path"]["error"] == \
        "maximum capture attempts exceeded"

    results["json_rendered_cases"] = rendered
    results["json_all_cases_parse_and_match"] = True

    # Proper error handling: a record that would not fit is refused, not
    # written half-truncated.  Every json_append in the builder is guarded, so
    # the guard count has to track the append count rather than a literal.
    builder = hdr[hdr.index("static bool build_inspection_json"):]
    appends = len(call_sites(builder, "json_append"))
    refused = builder.count("return false;")
    results["json_append_calls"] = appends
    results["json_truncation_checked_at_every_append"] = refused == appends == 5
    results["json_truncation_blocks_the_storage_write"] = \
        0 < src.index("if (!build_inspection_json") < src.index("storage_manager_save_file",
                                                                 src.index("static bool "
                                                                       "save_inspection_result"))
    results["json_length_passed_to_writer"] = "json_len)" in src

    # Every call site now passes the prediction argument; the hard-coded
    # "success" status is gone.  The three failure paths must pass NULL for it
    # explicitly, which is what makes them render null instead of a number.
    calls = call_sites(src, "save_inspection_result")
    site_args = [split_args(c[c.index("(") + 1:c.rindex(")")]) for c in calls]
    results["json_call_site_argument_counts"] = [len(a) for a in site_args]
    results["json_call_site_prediction_argument"] = \
        [a[10] if len(a) > 10 else None for a in site_args]
    results["json_all_call_sites_pass_prediction"] = \
        len(calls) >= 4 and \
        all(len(a) in (11, 12) and a[10] in ("&prediction", "NULL")
            for a in site_args)
    results["json_hardcoded_success_status_removed"] = '"success"' not in src
    results["json_status_comes_from_tie_count"] = "prediction_status," in p64
    return results


# ---------------------------------------------------------------- Step 4 ----
def step4_input_staging(results: dict):
    src = read(SRC)
    p62 = block(src, "Phase 6.2: Preprocessing Validation", "Phase 6.2 COMPLETE")

    results["staging_size_from_get_bytes"] = \
        "g_input_staging_size = (size_t)input->get_bytes();" in src
    # Ordering has to be judged on the two allocation calls themselves.
    # Searching the whole file for MALLOC_CAP_INTERNAL hits the heap-telemetry
    # helper far earlier, which would report the fallback as coming first.
    psram_alloc = src.find("heap_caps_malloc(g_input_staging_size, "
                           "MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT)")
    internal_alloc = src.find("heap_caps_malloc(g_input_staging_size, "
                              "MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT)")
    results["staging_psram_attempted_first"] = \
        0 <= psram_alloc < internal_alloc and \
        "if (!g_input_staging_buffer)" in src[psram_alloc:internal_alloc]
    results["staging_internal_ram_fallback_exists"] = \
        "heap_caps_malloc(g_input_staging_size, MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT)" in src
    results["staging_allocation_failure_halts"] = \
        "Failed to allocate input staging buffer" in src
    results["staging_region_logged"] = "(%zu bytes) in %s" in src

    restores = re.findall(r"memcpy\(tensor_data, g_input_staging_buffer, "
                          r"g_input_staging_size\);", src)
    results["restore_memcpy_count"] = len(restores)
    results["both_prediction_paths_restore_before_run"] = len(restores) == 2

    results["integrity_hashed_before_every_run"] = \
        src.count("preprocessing_tensor_hash(g_input_staging_buffer, g_input_staging_size)") == 2
    results["integrity_failure_halts"] = src.count("INPUT RESTORE FAILED") == 2

    staging_writes = re.findall(r"g_input_staging_buffer,\s+// Stage into staging buffer", src)
    results["preprocessing_writes_staging_on_both_paths"] = len(staging_writes) == 2

    # Phase 6.2 deliberately writes the live tensor (it dumps that buffer for
    # the PC comparison) and takes no prediction, so it cannot be affected by
    # the mutation problem at all.
    results["phase62_runs_no_inference"] = "model->run" not in p62
    results["inference_call_sites_total"] = src.count("model->run(")

    results["memory_diagnostics_still_present"] = all(
        marker in src for marker in ('log_memory("after staging alloc")',
                                     'log_memory("after staging free")',
                                     'log_memory("after inference")',
                                     'log_memory("after model load")',
                                     "Worst-case free heap: internal=%u B, psram=%u B"))
    results["staging_buffer_freed_at_end"] = "heap_caps_free(g_input_staging_buffer)" in src
    return results


# ---------------------------------------------------------------- Step 5 ----
def step5_class_mapping(results: dict):
    hdr = read(HDR)
    found = re.search(r"static const char \*kClassNames\[kNumClasses\]\s*=\s*\{(.*?)\};",
                      hdr, re.S)
    firmware_order = re.findall(r'"([^"]+)"', found.group(1)) if found else []
    results["firmware_kClassNames"] = firmware_order
    results["firmware_matches_expected_order"] = firmware_order == EXPECTED

    sources = {}

    def from_python(path: Path, pattern: str, label: str):
        if not path.exists():
            sources[label] = {"path": str(path.relative_to(ROOT)), "exists": False}
            return
        text = read(path)
        m = re.search(pattern, text, re.S)
        order = re.findall(r"'([^']+)'|\"([^\"]+)\"", m.group(1)) if m else []
        order = [a or b for a, b in order]
        line = text[:m.start()].count("\n") + 1 if m else None
        sources[label] = {"path": str(path.relative_to(ROOT)), "exists": True,
                          "line": line, "order": order, "agrees": order == EXPECTED}

    def from_json(path: Path, label: str):
        if not path.exists():
            sources[label] = {"path": str(path.relative_to(ROOT)), "exists": False}
            return
        data = json.loads(read(path))
        if isinstance(data, dict):
            for key in ("class_mapping", "classes", "idx_to_class", "labels"):
                if key in data:
                    data = data[key]
                    break
        if isinstance(data, dict):
            order = [str(data[str(i)]).replace("_", "_") for i in range(5)] \
                if all(str(i) in data for i in range(5)) else list(data.values())
        elif isinstance(data, list):
            order = [x if isinstance(x, str) else x.get("name", "") for x in data]
        else:
            order = []
        sources[label] = {"path": str(path.relative_to(ROOT)), "exists": True,
                          "order": order, "agrees": order == EXPECTED}

    from_python(ROOT / "model_training/scripts/process_cotton_v2.py",
                r"CLASS_MAPPING\s*=\s*\{(.*?)\}", "training: process_cotton_v2.py CLASS_MAPPING")
    from_python(ROOT / "model_deployment/convert_onnx_to_espdl.py",
                r"CLASS_ORDER\s*=\s*\[(.*?)\]", "export: convert_onnx_to_espdl.py CLASS_ORDER")
    from_python(ROOT / "model_deployment/evaluate_espdl_quantized_model.py",
                r"CLASS_ORDER\s*=\s*\[(.*?)\]",
                "pc evaluation: evaluate_espdl_quantized_model.py CLASS_ORDER")

    for label, rel in (
        ("artifact: class_mapping.json (repo root)", "class_mapping.json"),
        ("artifact: datasets/metadata/class_mapping.json", "datasets/metadata/class_mapping.json"),
        ("artifact: model_training/outputs/class_mapping.json",
         "model_training/outputs/class_mapping.json"),
        ("artifact: deployment_int8/labels.txt",
         "model_deployment/cotton_disease_deployment_int8/labels.txt"),
    ):
        path = ROOT / rel
        if not path.exists():
            sources[label] = {"path": rel, "exists": False}
            continue
        if rel.endswith(".json"):
            from_json(path, label)
        else:
            order = [ln.strip() for ln in read(path).splitlines() if ln.strip()]
            sources[label] = {"path": rel, "exists": True, "order": order,
                              "agrees": order == EXPECTED}

    for split in ("train", "val", "test"):
        d = ROOT / "datasets/processed" / split
        if d.exists():
            folders = sorted(p.name for p in d.iterdir() if p.is_dir())
            sources[f"dataset folders: datasets/processed/{split}"] = {
                "path": f"datasets/processed/{split}", "exists": True,
                "order": folders, "agrees": folders == EXPECTED}
        else:
            sources[f"dataset folders: datasets/processed/{split}"] = {
                "path": f"datasets/processed/{split}", "exists": False}

    train_py = ROOT / "model_training/scripts/train_mobilenet.py"
    if train_py.exists():
        text = read(train_py)
        results["training_class_index_is_implicit_imagefolder_order"] = bool(
            re.search(r"class_to_idx\s*=\s*\w+\.class_to_idx", text))
        results["training_class_index_evidence"] = \
            [ln.strip() for ln in text.splitlines() if "class_to_idx" in ln][:6]

    results["mapping_sources"] = sources
    results["mapping_all_sources_agree"] = all(s.get("agrees", False)
                                               for s in sources.values() if s.get("exists"))
    results["mapping_missing_sources"] = [label for label, s in sources.items()
                                          if not s.get("exists")]
    results["mapping_disagreements"] = [label for label, s in sources.items()
                                        if s.get("exists") and not s.get("agrees")]
    return results


# ---------------------------------------------------------------- Step 6 ----
def step6_build_evidence(results: dict):
    if not LOG.exists():
        results["build_log_present"] = False
        return results
    log = read(LOG)
    results["build_log_present"] = True

    # The ESP_ROM_ELF_DIR/gdbinit failure is an environment condition of this
    # PC's idf.py wrapper, not a project diagnostic: it appears in the verified
    # Task #67 log too and changes no output artifact.  It is counted
    # separately instead of being silently dropped.  `OSError:` is matched by
    # text, not by the `error:` regex, whose lowercase word boundary never
    # matches it -- which would otherwise leave this list empty and the
    # comparison below vacuously true.
    all_error_lines = [ln.strip() for ln in re.findall(r"^.*\berror:.*$", log, re.M)]
    results["environment_error_lines"] = [ln.strip() for ln in log.splitlines()
                                          if "ESP_ROM_ELF_DIR" in ln]
    env_set = set(results["environment_error_lines"])
    results["compiler_errors"] = [ln for ln in all_error_lines if ln not in env_set]
    results["compiler_warnings"] = re.findall(r"^.*\bwarning:.*$", log, re.M)
    results["build_not_halted_by_ninja"] = "ninja: build stopped" not in log
    task67_log = ROOT / "model_deployment/phase7d_task67/task67_clean_build.log"
    task67_env_count = read(task67_log).count("ESP_ROM_ELF_DIR") if task67_log.exists() else None
    results["task67_log_environment_error_count"] = task67_env_count
    results["this_log_environment_error_count"] = log.count("ESP_ROM_ELF_DIR")
    results["same_environment_errors_in_task67_log"] = \
        task67_env_count is not None and \
        task67_env_count == log.count("ESP_ROM_ELF_DIR")
    results["build_executed_successfully"] = "Project build complete" in log

    m = re.search(r"binary size (0x[0-9a-f]+) bytes\. Smallest app partition is "
                  r"(0x[0-9a-f]+) bytes\. (0x[0-9a-f]+) bytes \((\d+)%\) free\.", log)
    results["app_partition"] = {
        "binary": m.group(1), "partition": m.group(2), "free": m.group(3),
        "free_percent": int(m.group(4))} if m else None
    for pat, key in ((r"bootloader size (0x[0-9a-f]+) bytes\. .*?\((\d+)%\) free", "bootloader"),
                     (r"partition table size (0x[0-9a-f]+) bytes", "partition_table")):
        mm = re.search(pat, log)
        if mm:
            results[key] = mm.group(0)

    artifacts = {}
    for name, rel in (("app", "espdl_inference.bin"),
                      ("elf", "espdl_inference.elf"),
                      ("partition_table", "partition_table/partition-table.bin"),
                      ("bootloader", "bootloader/bootloader.bin")):
        path = BUILD / rel
        if path.exists():
            artifacts[name] = {"path": rel, "bytes": path.stat().st_size,
                               "sha256": sha256(path)}
    results["built_artifacts"] = artifacts

    # Build-verified rather than inferred: the new strings are searched for in
    # the bytes this task produced.
    probes = {
        "json_field_tie_count": b'"tie_count"',
        "json_field_tied_class_indices": b'"tied_class_indices"',
        "json_field_tied_class_names": b'"tied_class_names"',
        "json_field_max_output_int8": b'"max_output_int8"',
        "ambiguous_status_string": b"AMBIGUOUS",
        "tied_names_log_format": b"Tied class names: [%s]",
        "tied_indices_log_format": b"Tied class indices: [%s]",
        "phase64_raw_output_log": b"Phase 6.4:   [%d] %s: %d (dequantized: %.6f)",
        "truncation_refusal_message": b"JSON record not written, buffer too small (%s)",
        "old_placeholder_gone": b"Tied class indices: %s",
        "checkpoint_after_staging_alloc": b"after staging alloc",
        "checkpoint_after_staging_free": b"after staging free",
        "worst_case_heap_line": b"Worst-case free heap: internal=%u B, psram=%u B",
        "class_alternaria": b"Alternaria_Leaf",
        "class_verticillium": b"Verticillium_Wilt",
    }
    app = BUILD / "espdl_inference.bin"
    elf = BUILD / "espdl_inference.elf"
    app_bytes = app.read_bytes() if app.exists() else b""
    elf_bytes = elf.read_bytes() if elf.exists() else b""
    results["artifact_probes"] = {
        name: {"needle": needle.decode(), "in_bin": needle in app_bytes,
               "in_elf": needle in elf_bytes}
        for name, needle in probes.items()}
    results["negative_probe_old_placeholder_absent_from_bin"] = \
        b"Tied class indices: %s (" not in app_bytes

    results["task67_verified_binary_changed"] = \
        results.get("built_artifacts", {}).get("app", {}).get("sha256") != TASK67_APP_SHA256
    results["task67_verified_binary_was_1408592"] = TASK67_APP_BYTES

    preserved = ROOT / "firmware/esp32/flash_backups/20261106_task73_prebuild_verified"
    archive = ROOT / "firmware/esp32/flash_backups/20261106_task67_production_build"
    for label, folder, expected in (
        ("preserved_prebuild_verified_copy", preserved, TASK67_APP_SHA256),
        ("previous_build_archive", archive,
         "7d447b4e7c1968c7d90ac20f260837fa624324d868519fd030e54736694dafef"),
    ):
        path = folder / "espdl_inference.bin"
        results[label] = {"path": str(folder.relative_to(ROOT)),
                          "bytes": path.stat().st_size if path.exists() else None,
                          "sha256": sha256(path) if path.exists() else None,
                          "unchanged_from_recorded":
                              path.exists() and sha256(path) == expected}
    return results


def main():
    results = {}
    step2_tie_detection(results)
    step3_json_record(results)
    step4_input_staging(results)
    step5_class_mapping(results)
    step6_build_evidence(results)

    checks = {k: v for k, v in results.items() if isinstance(v, bool)}
    checks["class_mapping_all_sources_agree"] = results.get("mapping_all_sources_agree", False)
    checks["build_log_has_zero_compiler_errors"] = results.get("compiler_errors") == []
    checks["build_log_has_zero_compiler_warnings"] = results.get("compiler_warnings") == []
    results["check_summary"] = checks
    results["all_passed"] = all(checks.values())

    payload = {
        "task": "Task #73 Steps 2-5 corrections and Step 6 build evidence",
        "generated": datetime.now(timezone.utc).isoformat(),
        "verification_levels": {
            "source": "present in the C++ this task compiled",
            "literal-text": "JSON rendered from the real format literals lifted "
                            "out of prediction_record.h and parsed with json; a "
                            "text check of the actual strings, not an execution "
                            "of the device code path (no host C++ compiler here)",
            "mapping": "agreement between firmware, training, export and "
                       "evaluation definitions",
            "build-log": "measured from this task's ESP-IDF build log",
            "artifact": "found by byte search in this task's built .bin/.elf",
            "hardware-tested": "NONE - the board was not flashed, no COM port "
                               "was present and no device produced a prediction",
        },
        "results": results,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    for name, passed in sorted(checks.items()):
        print(f"  {'PASS' if passed else 'FAIL'}  {name}")
    if results.get("placeholder_specifiers_remaining"):
        print("\nplaceholder offenders:")
        for o in results["placeholder_specifiers_remaining"]:
            print("   ", o)
    if results.get("compiler_warnings"):
        print("\ncompiler warnings:")
        for w in results["compiler_warnings"][:20]:
            print("   ", w.strip())
    if results.get("compiler_errors"):
        print("\ncompiler errors:")
        for e in results["compiler_errors"][:20]:
            print("   ", e.strip())
    if results.get("environment_error_lines"):
        print("\nnon-project environment errors (also present in the Task #67 log: "
              f"{results.get('same_environment_errors_in_task67_log')}):")
        for e in results["environment_error_lines"]:
            print("   ", e[:120])
    print("\nclass-mapping disagreements:", results.get("mapping_disagreements"))
    print("class-mapping missing sources:", results.get("mapping_missing_sources"))
    print("\napp partition:", results.get("app_partition"))
    print("built app:", results.get("built_artifacts", {}).get("app"))
    print("\nartifact probes:", json.dumps(
        {k: v["in_bin"] for k, v in results.get("artifact_probes", {}).items()}, indent=2))
    print(f"\nall_passed={results['all_passed']}")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
