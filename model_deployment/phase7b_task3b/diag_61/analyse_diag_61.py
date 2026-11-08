"""Analyse the ESP-DL repeated-inference diagnostic (espdl_diag_61).

Usage:
    python analyse_diag_61.py <diag_61_results.json> [--log <serial_capture.log>]

Reads only. Compares device measurements against the frozen PC parity
reference for E01_shift_fixed sample 0 and prints the Phase 3 classification.
"""

import argparse
import json
import os
import re
import sys

PC_SAMPLE = {
    "filename": "val_00002.jpg",
    "input_fnv1a": "0x72fb1e27",
    "input_sha256": ("ed64f6c32dbea762103e36977081b96d37f272c0e5c5f3c7e50fb97baecb1d96"),
    "pc_raw_int8_output": [127, -5, -128, -128, 60],
}

RUN_LINE = re.compile(
    r"S(?P<stage>\d) r(?P<index>\d\d) lat=(?P<lat>\d+)us in_fnv=(?P<fnv>[0-9a-f]{8}) "
    r"run_dmg=(?P<run_dmg>-?\d+) cum_dmg=(?P<cum_dmg>-?\d+) regions=(?P<regions>-?\d+) "
    r"(?P<state>input-UNCHANGED|input-CHANGED)"
)

RUN_RANGE_LINE = re.compile(
    r"S(?P<stage>\d) r(?P<index>\d\d) ranges=(?P<ranges>\[[^\]]*\]) "
    r"out=\[(?P<out>[^\]]*)\] out_diff=(?P<diff>-?\d+)"
)


STAGING_LINE = re.compile(
    r"staging integrity \[(?P<where>[^\]]*)\]: FNV=(?P<fnv>[0-9a-f]{8}) SHA=(?P<sha>\S+) "
    r"-> (?P<state>INTACT|CORRUPTED)"
)
MEMCPY_LINE = re.compile(
    r"memcpy (?P<where>[^:]+): (?P<bytes>\d+) B, live FNV=(?P<fnv>[0-9a-f]{8}) -> "
    r"(?P<state>VERIFIED|MISMATCH)"
)
S3_LINE = re.compile(r"S3 raw=\[(?P<out>[^\]]*)\] lat=(?P<lat>\d+)us SHA=(?P<sha>\S+)")
S3_CMP_LINE = re.compile(r"S3 vs PC \[(?P<pc>[^\]]*)\] -> (?P<verdict>MATCH|MISMATCH)")
S5_LINE = re.compile(r"S5 model->test\(\): (?P<state>PASSED|FAILED)")
S5_INFER_LINE = re.compile(r"S5 infer vector: \[(?P<out>[^\]]*)\]")
S5_GT_LINE = re.compile(r"S5 ground truth : \[(?P<out>[^\]]*)\] \((?P<name>[^)]*)\)")
BANNER_PROJECT = re.compile(r"Project name:\s+(?P<name>\S+)")
BANNER_ELF = re.compile(r"ELF file SHA256:\s+(?P<hash>[0-9a-f]+)")
PTR_LINE = re.compile(r"input '(?P<iname>\S+)' @(?P<iptr>0x[0-9a-f]+).*output "
                      r"'(?P<oname>\S+)' @(?P<optr>0x[0-9a-f]+)", re.S)
MODEL_SHA_LINE = re.compile(r"model SHA-256: (?P<sha>[0-9a-f]{64}) -> (?P<state>MATCH|MISMATCH)")
MODEL_FILE_LINE = re.compile(r"model: (?P<path>\S+\.espdl) \((?P<bytes>\d+) B\)")
STAGING_FILE_LINE = re.compile(
    r"staging input: (?P<path>\S+), (?P<bytes>\d+) B, FNV-1a=(?P<fnv>[0-9a-f]{8}), "
    r"SHA-256=(?P<sha>[0-9a-f]+)")
EXPECTED_FNV_LINE = re.compile(r"expected\s+: FNV-1a=(?P<fnv>[0-9a-f]{8}) -> (?P<state>MATCH|MISMATCH)")
IN_EXP_LINE = re.compile(r"input '(?P<name>\S+)' @(?P<ptr>0x[0-9a-f]+) exp=(?P<exp>-?\d+) "
                         r"\(expected (?P<expected>-?\d+)\)")
OUT_EXP_LINE = re.compile(r"output '(?P<name>\S+)' @(?P<ptr>0x[0-9a-f]+) exp=(?P<exp>-?\d+) "
                          r"\(expected (?P<expected>-?\d+)\) (?P<bytes>\d+) B")
ALIAS_SCAN_LINE = re.compile(r"alias scan: (?P<tensors>\d+) runtime tensors, "
                             r"(?P<overlap>\d+) overlap the input buffer")
SHARED_LINE = re.compile(r"input and output share one buffer")
DTYPE_LINE = re.compile(r"S(?P<stage>\d) output: dtype=(?P<dtype>\S+) size=(?P<size>-?\d+) "
                        r"bytes=(?P<bytes>\d+)")
MEMORY_LINE = re.compile(r"memory '(?P<name>[^']+)': (?P<bytes>\d+) bytes")
HEAP_LINE = re.compile(r"(?P<where>model_load|s3_model_load|s5_model_load|after_all_stages): "
                       r"free internal=(?P<internal>\d+) B, free PSRAM=(?P<psram>\d+) B")
S3_DAMAGE_LINE = re.compile(r"S3 input after run: changed=(?P<changed>\d+) "
                            r"ranges=(?P<ranges>\[[^\]]*\])")
SELFTEST_ERR_LINE = re.compile(r"Inconsistent values, ground truth: (?P<gt>[-\d.]+), "
                               r"infer: (?P<infer>[-\d.]+), epsilon:(?P<epsilon>[\d.]+)")
WRITE_FAIL_LINE = re.compile(r"could not open (?P<path>\S+) for writing")


def scan_log(path):
    """Recover the headline facts from a serial capture when results.json is absent."""
    out = {"staging_checks": 0, "staging_integrity_ok": True, "staging_check_log": [],
           "memcpy_verifies": 0, "memcpy_mismatches": 0, "banner": {}, "pointers": {},
           "memory": {}, "heap": [], "write_failures": [], "selftest_errors": [],
           "wdt_triggers": 0}
    with open(path, "r", encoding="utf-8", errors="replace") as handle:
        text = handle.read()
    for line in text.splitlines():
        if "task_wdt:" in line and "watchdog got triggered" in line:
            out["wdt_triggers"] += 1
        m = STAGING_LINE.search(line)
        if m:
            out["staging_checks"] += 1
            out["staging_check_log"].append(f"{m.group('where')}: {m.group('state')}")
            if m.group("state") != "INTACT":
                out["staging_integrity_ok"] = False
            continue
        m = MEMCPY_LINE.search(line)
        if m:
            if m.group("state") == "VERIFIED":
                out["memcpy_verifies"] += 1
            else:
                out["memcpy_mismatches"] += 1
            continue
        m = MODEL_SHA_LINE.search(line)
        if m:
            out["model_sha256"] = m.group("sha")
            out["model_sha256_matches"] = m.group("state") == "MATCH"
            continue
        m = MODEL_FILE_LINE.search(line)
        if m:
            out["model_path"] = m.group("path")
            out["model_bytes"] = int(m.group("bytes"))
            continue
        m = STAGING_FILE_LINE.search(line)
        if m:
            out["input_bytes"] = int(m.group("bytes"))
            out["input_fnv1a"] = "0x" + m.group("fnv")
            out["input_sha256_prefix"] = m.group("sha")
            continue
        m = EXPECTED_FNV_LINE.search(line)
        if m:
            out["input_hash_matches_pc"] = m.group("state") == "MATCH"
            continue
        m = IN_EXP_LINE.search(line)
        if m:
            out["input_exponent"] = int(m.group("exp"))
            out["input_exponent_ok"] = m.group("exp") == m.group("expected")
            out["pointers"]["input"] = m.group("ptr")
            continue
        m = OUT_EXP_LINE.search(line)
        if m:
            out["output_exponent"] = int(m.group("exp"))
            out["output_exponent_ok"] = m.group("exp") == m.group("expected")
            out["pointers"]["output"] = m.group("ptr")
            continue
        m = ALIAS_SCAN_LINE.search(line)
        if m:
            out["alias_tensors_scanned"] = int(m.group("tensors"))
            out["alias_overlap_count"] = int(m.group("overlap"))
            continue
        if SHARED_LINE.search(line):
            out["input_output_shared"] = True
            continue
        m = DTYPE_LINE.search(line)
        if m:
            out[f"s{m.group('stage')}_dtype"] = m.group("dtype")
            out[f"s{m.group('stage')}_size"] = int(m.group("size"))
            continue
        m = MEMORY_LINE.search(line)
        if m:
            out["memory"][m.group("name")] = int(m.group("bytes"))
            continue
        m = HEAP_LINE.search(line)
        if m:
            out["heap"].append(f"{m.group('where')}: internal={m.group('internal')} B, "
                               f"PSRAM={m.group('psram')} B")
            continue
        m = S3_DAMAGE_LINE.search(line)
        if m:
            out["s3_input_bytes_changed_by_run"] = int(m.group("changed"))
            out["s3_input_region_ranges"] = m.group("ranges")
            continue
        m = S3_LINE.search(line)
        if m:
            out["s3_output"] = [int(v) for v in m.group("out").split(",")]
            out["s3_latency_us"] = int(m.group("lat"))
            out["s3_output_sha"] = m.group("sha")
            continue
        m = S3_CMP_LINE.search(line)
        if m:
            out["s3_matches_pc"] = m.group("verdict") == "MATCH"
            continue
        m = S5_LINE.search(line)
        if m:
            out["s5_test_passed"] = m.group("state") == "PASSED"
            continue
        m = S5_INFER_LINE.search(line)
        if m:
            out["s5_infer"] = [int(v) for v in m.group("out").split(",")]
            continue
        m = S5_GT_LINE.search(line)
        if m:
            out["s5_ground_truth"] = [int(v) for v in m.group("out").split(",")]
            out["s5_ground_truth_source"] = m.group("name")
            continue
        m = SELFTEST_ERR_LINE.search(line)
        if m:
            out["selftest_errors"].append(
                f"ground truth {m.group('gt')} vs infer {m.group('infer')} "
                f"(epsilon {m.group('epsilon')})")
            continue
        m = WRITE_FAIL_LINE.search(line)
        if m:
            out["write_failures"].append(m.group("path"))
            continue
        m = BANNER_PROJECT.search(line)
        if m:
            out["banner"]["project_name"] = m.group("name")
            continue
        m = BANNER_ELF.search(line)
        if m:
            out["banner"]["elf_sha256_prefix"] = m.group("hash")
    return out


def runs_from_log(path):
    runs = []
    by_key = {}
    with open(path, "r", encoding="utf-8", errors="replace") as handle:
        for line in handle:
            m = RUN_LINE.search(line)
            if m:
                rec = {
                    "stage": int(m.group("stage")),
                    "index": int(m.group("index")),
                    "latency_us": int(m.group("lat")),
                    "input_fnv_after": "0x" + m.group("fnv"),
                    "input_changed_during_run": int(m.group("run_dmg")),
                    "input_cumulative_diff_bytes": int(m.group("cum_dmg")),
                    "input_regions_total": int(m.group("regions")),
                    "output": None,
                }
                runs.append(rec)
                by_key[(rec["stage"], rec["index"])] = rec
                continue
            m = RUN_RANGE_LINE.search(line)
            if m:
                rec = by_key.get((int(m.group("stage")), int(m.group("index"))))
                if rec is None:
                    continue
                rec["input_region_ranges"] = m.group("ranges")
                rec["output"] = [int(v) for v in m.group("out").split(",") if v.strip()]
                rec["output_diff_vs_prev"] = int(m.group("diff"))
    return [r for r in runs if r.get("output") is not None]


def stage_stats(runs, stage):
    subset = [r for r in runs if r["stage"] == stage]
    if not subset:
        return None
    vectors = [tuple(r["output"]) for r in subset]
    distinct = sorted(set(vectors))
    mutating = [r["index"] for r in subset if r.get("input_changed_during_run", 0) != 0]
    drifted = [r["index"] for r in subset if r.get("input_cumulative_diff_bytes", 0) != 0]
    wrong_width = [r["index"] for r in subset if len(r["output"]) != 5]
    latencies = [r["latency_us"] for r in subset]
    post_run_fnv = [r.get("input_fnv_after") for r in subset]
    ranges = [(r["index"], r.get("input_region_ranges", "")) for r in subset
              if r.get("input_changed_during_run", 0) != 0]
    return {
        "runs": len(subset),
        "distinct_output_vectors": len(distinct),
        "outputs_identical": len(distinct) == 1,
        "output_vectors": list(vectors),
        "post_run_input_fnv": post_run_fnv,
        "first_vector": list(vectors[0]),
        "runs_with_wrong_output_width": wrong_width,
        "mutating_runs": mutating,
        "input_stable": not mutating,
        "input_matches_reference_at_every_run": not drifted,
        "drifted_runs": drifted,
        "changed_ranges": ranges,
        "latency_min_us": min(latencies),
        "latency_max_us": max(latencies),
        "latency_mean_us": sum(latencies) // len(latencies),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("results", help="diag_61 results.json copied off the SD card")
    ap.add_argument("--log", help="serial capture; used for runs if the JSON lacks them, "
                                  "and as the only source if the JSON is unavailable")
    args = ap.parse_args()

    if os.path.exists(args.results):
        with open(args.results, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    elif args.log:
        print(f"NOTE: {args.results} not available - analysing the serial capture only. "
              f"Alias map, per-run SHA-256 and latency detail beyond the log lines are absent.")
        data = {}
    else:
        print(f"neither {args.results} nor a --log fallback is available")
        return 1
    runs = data.get("runs") or []
    source = "results.json"
    scan = scan_log(args.log) if args.log else {}
    if not runs and args.log:
        runs = runs_from_log(args.log)
        source = args.log
    if scan:
        banner = scan.get("banner", {})
        print(f"running project  : {banner.get('project_name')} "
              f"(ELF SHA256 {banner.get('elf_sha256_prefix')})")
        print(f"memcpy verifies  : {scan['memcpy_verifies']} verified, "
              f"{scan['memcpy_mismatches']} mismatched")
        if scan.get("wdt_triggers"):
            print(f"task watchdog    : fired {scan['wdt_triggers']} time(s) - see log; "
                  f"runs keep their own esp_timer measurements")
        for path in scan.get("write_failures") or []:
            print(f"file NOT written : {path} (directory is created only when results.json "
                  f"is saved)")
    merged = dict(scan)
    merged.update({k: v for k, v in data.items() if k not in scan or data.get(k) is not None})
    data = merged

    def val(key, default="n/a"):
        value = data.get(key)
        return default if value is None else value

    print(f"measurements from: {source} ({len(runs)} runs)")
    print(f"model            : {val('model_path')} ({val('model_bytes', '?')} B)")
    print(f"model sha256 ok  : {val('model_sha256_matches')} ({val('model_sha256', 'not logged')})")
    print(f"input sha256 ok  : {val('input_hash_matches_pc')} "
          f"(device {val('input_fnv1a')} / PC {PC_SAMPLE['input_fnv1a']}, "
          f"{val('input_bytes', '?')} B)")
    print(f"exponents        : input {val('input_exponent')} (ok {val('input_exponent_ok')}), "
          f"output {val('output_exponent')} (ok {val('output_exponent_ok')})")
    print(f"dtypes           : input {val('input_dtype', val('s0_dtype'))}, "
          f"output {val('output_dtype', val('s0_dtype'))} "
          f"(size {val('output_size', val('s0_size'))})")
    ptrs = data.get("pointers") or {}
    in_ptr = val("input_ptr", ptrs.get("input", "n/a"))
    out_ptr = val("output_ptr", ptrs.get("output", "n/a"))
    shared = val("input_output_shared", False) or (in_ptr == out_ptr and in_ptr != "n/a")
    print(f"buffer addresses : input {in_ptr}, output {out_ptr}, shared={shared}")
    print(f"PC reference     : intact={val('staging_integrity_ok')} over "
          f"{val('staging_checks')} checks")
    for note in data.get("staging_check_log") or []:
        print(f"                   {note}")
    unverified = [f"S{r.get('stage')}r{r.get('index')}" for r in runs
                  if r.get("memcpy_verified") is False]
    if unverified:
        print(f"UNVERIFIED memcpy: {unverified} - those runs are not trustworthy")

    overlaps = data.get("alias_overlaps") or []
    overlap_note = ("" if overlaps else
                    f" (log reports {val('alias_overlap_count', 'n/a')} overlapping)")
    print(f"\nS4 alias map: {val('alias_tensors_scanned')} tensors scanned, "
          f"{len(overlaps)} overlap the input buffer{overlap_note}")
    for a in overlaps[:10]:
        print(f"  '{a['name']}' @ {a['base']} {a['bytes']} B, overlap {a['overlap_bytes']} B, "
              f"zeroed={a['all_zero']}")

    mem = data.get("memory") or {}
    if mem:
        print(f"\nESP-DL memory map : " +
              ", ".join(f"{k}={v} B" for k, v in sorted(mem.items())))
    for note in data.get("heap") or []:
        print(f"  heap            : {note}")

    s1 = stage_stats(runs, 1)
    s2 = stage_stats(runs, 2)
    for name, st in (("S1 memcpy-once", s1), ("S2 memcpy-every-run", s2)):
        print(f"\n{name}")
        if not st:
            print("  no runs captured")
            continue
        print(f"  runs                     : {st['runs']}")
        print(f"  distinct output vectors  : {st['distinct_output_vectors']}")
        print(f"  outputs identical        : {st['outputs_identical']}")
        print(f"  runs with !=5 outputs    : {st['runs_with_wrong_output_width']}")
        for idx, vec in enumerate(st["output_vectors"]):
            fnv = st["post_run_input_fnv"][idx]
            print(f"    run {idx:02d} out={list(vec)} input_fnv_after={fnv}")
        print(f"  runs mutating input      : {st['mutating_runs']}")
        print(f"  input stable             : {st['input_stable']}")
        print(f"  input == PC reference    : "
              f"{st['input_matches_reference_at_every_run']} (drifted runs "
              f"{st['drifted_runs']}) - measured AFTER each run, before any re-populate")
        for idx, rng in st["changed_ranges"][:6]:
            print(f"  run {idx} changed ranges   : {rng}")
        print(f"  latency                  : {st['latency_min_us']}..{st['latency_max_us']} us "
              f"(mean {st['latency_mean_us']} us)")

    s4 = data.get("s4") or {}
    if s4:
        print("\nS4 input buffer, S1 run 1")
        print(f"  bytes changed by run 1     : {s4.get('bytes_changed_by_run1')}")
        print(f"  changed ranges of run 1    : {s4.get('run1_region_ranges')}")
        print(f"  last diff offset of run 1  : {s4.get('run1_last_diff_offset')}")
        print(f"  cumulative after run 10    : {s4.get('cumulative_changed_after_run10')}")
        print(f"  expected 16 B at first diff: {s4.get('first_diff_staging_hex16')}")
        print(f"  found     16 B at first diff: {s4.get('first_diff_live_hex16')}")

    summary = data.get("summary") or {}

    def field(key, default=None):
        value = summary.get(key)
        return data.get(key, default) if value is None else value

    s3 = field("s3_output")
    print("\nS3 cold single-shot vs PC")
    print(f"  device : {s3}")
    print(f"  PC     : {PC_SAMPLE['pc_raw_int8_output']}  ({PC_SAMPLE['filename']})")
    print(f"  match  : {field('s3_matches_pc')}")
    print(f"  output SHA-256: {field('s3_output_sha', 'n/a')}")
    print(f"  latency: {field('s3_latency_us')} us")
    print(f"  input SHA before/after the run: {field('s3_input_sha_pre', 'n/a from log')} / "
          f"{field('s3_input_sha_post', 'n/a from log')}")
    print(f"  bytes that one run took from its own input: "
          f"{field('s3_input_bytes_changed_by_run')} ({field('s3_input_region_ranges')})")
    print(f"  S5 model->test(): passed={field('s5_test_passed')}, "
          f"infer={field('s5_infer')}, "
          f"ground truth={field('s5_ground_truth')} "
          f"({field('s5_ground_truth_source', 'embedded')})")
    for note in data.get("selftest_errors") or []:
        print(f"    compare_elements: {note}")

    print("\nClassification")
    if data.get("staging_integrity_ok") is False:
        print("  INVALID: the PC reference tensor itself changed in device RAM; "
              "no divergence verdict is trustworthy")
        return 1
    if not s1:
        print("  inconclusive - S1 produced no runs")
        return 1
    if not s1["input_stable"] and s2 and s2["outputs_identical"]:
        print("  C (methodology): ESP-DL reuses the graph-input buffer; re-populating before "
              "every run restores determinism")
    elif not s1["input_stable"]:
        print("  C + A: input is reused AND re-populated runs still diverge")
    elif not s1["outputs_identical"]:
        print("  A or D: input stayed intact but outputs still vary")
    else:
        print("  repeated inference is deterministic even with a single populate")
    if field("s3_matches_pc") is False or (s3 and s3 != PC_SAMPLE["pc_raw_int8_output"]):
        print("  B/E (arithmetic): with a freshly populated input the device is "
              "deterministic but disagrees with the PC reference")
    if field("s5_test_passed") is False:
        print("  B/E (corroboration): the embedded model->test() self-check fails on the "
              "model's own ground-truth vector")
    if data.get("error"):
        print(f"  device reported error: {data['error']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
