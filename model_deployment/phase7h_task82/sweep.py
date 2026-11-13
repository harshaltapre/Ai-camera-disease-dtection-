"""Task 82 candidate sweep (PC-only). Usage: python sweep.py <config_name> [...]"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import task82_lib as L  # noqa: E402

CONFIGS = {
    # baseline: kl PTQ, eq (fc1 dead-SE excluded), SE/output fixed, no training
    "P0_ptq_eq": dict(eq508=False, equalization=True, tqt=False),
    "P1_ptq_eq508": dict(eq508=True, equalization=True, tqt=False),
    "P2_ptq_eq508_allse": dict(eq508=True, equalization=True, eq_exclude="all_se", tqt=False),
    "P3_ptq_eq508_bc": dict(eq508=True, equalization=True, tqt=False, bias_correct=True),
    "T1_tqt_eq508": dict(eq508=True, equalization=True, tqt=True, steps=800, lr=5e-5),
    "T2_tqt_eq508_c256": dict(eq508=True, equalization=True, tqt=True, steps=800, lr=5e-5, calib_n=256),
    "T3_tqt_fixedscale": dict(eq508=True, equalization=True, tqt=True, steps=800, lr=5e-5, scale_trainable=False),
}

if __name__ == "__main__":
    out_dir = L.TASK_DIR / "sweep"
    out_dir.mkdir(parents=True, exist_ok=True)
    for name in sys.argv[1:]:
        cfg = dict(CONFIGS[name])
        t0 = time.time()
        graph, prep = L.quantize(cfg, out_dir / name)
        a = L.audit(graph)
        m, _ = L.evaluate(graph)
        res = dict(name=name, cfg=cfg, prep=prep, seconds=round(time.time() - t0, 1),
                   accuracy=m["accuracy"], macro_f1=m["macro_f1"], agreement=m["prediction_agreement"],
                   confusion=m["confusion_matrix"], outq=m["output_quantization"],
                   audit_summary=dict(total=a["total"], per_channel=len(a["per_channel"]),
                                      bias_viol=len(a["bias_violations"]), neg_shift=len(a["negative_shift"]),
                                      shift_gt_15=[(r["op"], r["mac_shift"]) for r in a["shift_gt_15"]],
                                      near_zero=[(r["op"], r["w_nonzero_pct"]) for r in a["near_zero_weight_ops"]],
                                      bias_clip=[r["op"] for r in a["bias_20bit_clipped"]]))
        (out_dir / f"{name}.json").write_text(json.dumps(res, indent=2))
        print("RESULT", json.dumps({k: res[k] for k in ("name", "accuracy", "macro_f1", "agreement", "seconds")}),
              json.dumps(res["audit_summary"]), "outq:", res["outq"]["clipped_positive_values"],
              res["outq"]["clipped_negative_values"], flush=True)
