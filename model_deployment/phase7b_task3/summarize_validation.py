import json

from common import TASK_DIR


rows = []
for path in sorted((TASK_DIR / "experiments").glob("*/validation_metrics.json")):
    with open(path, "r", encoding="utf-8") as f:
        metrics = json.load(f)
    rows.append({
        "name": path.parent.name,
        "algorithm": metrics["configuration"]["calibration"]["algorithm"],
        "calibration_samples": metrics["configuration"]["calibration"]["samples"],
        "weight_policy": metrics["configuration"]["weight_policy"],
        "output_recalibration": bool(metrics["configuration"].get("output_recalibration")),
        "accuracy": metrics["accuracy"],
        "macro_precision": metrics["macro_precision"],
        "macro_recall": metrics["macro_recall"],
        "macro_f1": metrics["macro_f1"],
        "prediction_agreement": metrics["prediction_agreement"],
        "logit_correlation": metrics["logit_pearson_correlation"],
        "output_scale": metrics["output_quantization"]["scale"],
        "positive_rail_images": metrics["output_quantization"]["images_with_positive_rail"],
        "argmax_tie_images": metrics["output_quantization"]["images_with_argmax_tie"],
        "distinct_int8_values": metrics["output_quantization"]["distinct_int8_values"],
        "exponent_violations": len(metrics["compatibility"]["negative_requantize_shift_violations"]),
        "per_channel_weight_operations": metrics["compatibility"]["per_channel_weight_operations"],
        "espdl_size_bytes": metrics["compatibility"]["espdl_size_bytes"],
        "espdl_sha256": metrics["compatibility"]["espdl_sha256"],
        "per_class": metrics["per_class"],
        "confusion_matrix": metrics["confusion_matrix"],
    })
rows.sort(key=lambda r: (r["accuracy"], r["macro_f1"], r["prediction_agreement"]), reverse=True)
with open(TASK_DIR / "validation_summary.json", "w", encoding="utf-8") as f:
    json.dump(rows, f, indent=2)
for row in rows:
    print(
        f"{row['name']:<38} acc={row['accuracy']*100:6.2f}% "
        f"F1={row['macro_f1']:.4f} agree={row['prediction_agreement']*100:6.2f}% "
        f"scale={row['output_scale']:<8g} rail={row['positive_rail_images']:3d} "
        f"ties={row['argmax_tie_images']:3d} violations={row['exponent_violations']}"
    )
