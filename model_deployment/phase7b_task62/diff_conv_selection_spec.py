"""Task 62 (6): does the locally rewritten kernel-selection spec change the kernel
that ESP32-S3 picks for E01's per-tensor s8 convs?

spec/select/*.yml is a build-time input: idf.py regenerates the selection tables from
it. The local Conv.yml was rewritten on 2026-11-04 02:26, after the ESP-DL component
was installed (2026-10-15) and after the production model last passed model->test() on
device (2026-11-03 20:03). Every build since then - including both E01 parity runs -
used the rewritten tables, so "the spec rewrite mis-routes a per-tensor rule" is an
unexcluded explanation for device-vs-PC divergence.

This compares the two files rule-by-rule on their semantics, not their text.
"""

import sys
from pathlib import Path

import yaml

ROOT = Path(r"D:\Student Projects\Plant_Disease_Identifier -loacal")
LOCAL = ROOT / "firmware/esp32/espdl_test_3b/components/espressif__esp-dl/spec/select/Conv.yml"
UPSTREAM = Path("/tmp/espdl_up/esp-dl-3.3.14/esp-dl/spec/select/Conv.yml")
if not UPSTREAM.exists():
    for candidate in (Path.home() / "AppData/Local/Temp/espdl_up/esp-dl-3.3.14/esp-dl/spec/select/Conv.yml",):
        if candidate.exists():
            UPSTREAM = candidate
            break

KEY = ("target", "dtype", "group", "kshape", "bias", "act", "per_ch", "c_align")


def load(path):
    doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    rules = {}
    duplicates = []
    for r in doc.get("rules", []):
        k = tuple(str(r.get(f)) for f in KEY)
        payload = {slot: r.get(slot) for slot in ("body", "border", "tail")}
        if k in rules:
            duplicates.append((k, rules[k], payload))
        rules[k] = payload
    return doc, rules, duplicates


def main():
    print(f"local    : {LOCAL}")
    print(f"upstream : {UPSTREAM}")
    doc_l, rules_l, dup_l = load(LOCAL)
    doc_u, rules_u, dup_u = load(UPSTREAM)
    print(f"\nrules: local={len(rules_l)} upstream={len(rules_u)} "
          f"(local duplicate keys={len(dup_l)}, upstream={len(dup_u)})")
    print(f"slots: local={doc_l.get('slots')} upstream={doc_u.get('slots')}")

    only_local = sorted(set(rules_l) - set(rules_u))
    only_up = sorted(set(rules_u) - set(rules_l))
    print(f"\nkeys only in local: {len(only_local)}")
    for k in only_local[:15]:
        print(f"    {k} -> {rules_l[k]}")
    print(f"keys only in upstream: {len(only_up)}")
    for k in only_up[:15]:
        print(f"    {k} -> {rules_u[k]}")

    print("\nchanged kernels for shared keys:")
    changed = [(k, rules_u[k], rules_l[k]) for k in sorted(set(rules_l) & set(rules_u))
               if rules_l[k] != rules_u[k]]
    print(f"  count={len(changed)}")
    for k, before, after in changed[:30]:
        print(f"    {k}\n        upstream {before}\n        local    {after}")

    piev1_s8 = [k for k in rules_l if k[0] == "pie_v1" and k[1] == "s8"]
    print(f"\npie_v1/s8 rules present locally: {len(piev1_s8)} "
          f"(upstream: {len([k for k in rules_u if k[0] == 'pie_v1' and k[1] == 's8'])})")
    print("  per_ch=true pie_v1/s8 rules locally: "
          f"{len([k for k in piev1_s8 if k[6] == 'True'])} "
          f"(upstream: {len([k for k in rules_u if k[0] == 'pie_v1' and k[1] == 's8' and k[6] == 'True'])})")
    if dup_l:
        print("\nfirst local duplicate keys (later rule silently wins):")
        for k, first, second in dup_l[:10]:
            print(f"    {k}: {first} then {second} {'<== CONFLICT' if first != second else ''}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
