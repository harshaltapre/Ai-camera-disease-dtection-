import argparse
import csv
import json
import pickle
import shutil

import numpy as np
import torch

from common import (
    TASK_DIR,
    calibration_samples,
    evaluate_graph,
    load_image,
    pytorch_reference,
    quantization_compatibility,
    restore_graph_links,
    set_deterministic,
    sha256,
    write_predictions,
)
from run_experiment import recalibrate_output


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True)
    parser.add_argument("--name", required=True)
    args = parser.parse_args()
    set_deterministic(0)

    source_dir = TASK_DIR / "experiments" / args.source
    output_dir = TASK_DIR / "experiments" / args.name
    if output_dir.exists():
        raise FileExistsError(output_dir)
    output_dir.mkdir(parents=True)
    with open(source_dir / "config.json", "r", encoding="utf-8") as f:
        source_config = json.load(f)
    with open(source_dir / "graph.pkl", "rb") as f:
        graph = restore_graph_links(pickle.load(f))

    samples = calibration_samples(source_config["calibration"]["samples"])
    config = dict(source_config)
    config["name"] = args.name
    config["combined_from"] = args.source
    config["output_recalibration"] = True
    with open(output_dir / "config.json", "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2)
    shutil.copyfile(source_dir / "calibration_manifest.csv", output_dir / "calibration_manifest.csv")

    config["output_recalibration"] = recalibrate_output(graph, samples)
    with open(output_dir / "config.json", "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2)

    import esp_ppq.lib as PFL
    from esp_ppq.api.espdl_interface import generate_test_value
    from esp_ppq.core import TargetPlatform

    espdl_path = output_dir / "candidate.espdl"
    values = generate_test_value(graph, "cpu", load_image(samples[0]), output_names=None)
    PFL.Exporter(platform=TargetPlatform.ESPDL_S3_INT8).export(
        file_path=str(espdl_path), graph=graph, values_for_test=values, export_config=True,
    )
    with open(output_dir / "graph.pkl", "wb") as f:
        pickle.dump(graph, f, protocol=pickle.HIGHEST_PROTOCOL)

    reference = pytorch_reference("val")
    metrics, arrays = evaluate_graph(graph, "val", reference)
    np.savez_compressed(output_dir / "validation_arrays.npz", **arrays)
    write_predictions(
        output_dir / "validation_predictions.csv", reference[0], arrays["labels"],
        reference[1]["predictions"], arrays["predictions"], arrays["logits"],
    )
    metrics["configuration"] = config
    metrics["compatibility"] = quantization_compatibility(graph)
    metrics["compatibility"]["espdl_sha256"] = sha256(espdl_path)
    metrics["compatibility"]["espdl_size_bytes"] = espdl_path.stat().st_size
    metrics["compatibility"]["input_tensor_bytes"] = 224 * 224 * 3
    metrics["compatibility"]["output_tensor_bytes"] = 5
    with open(output_dir / "validation_metrics.json", "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2)
    print(json.dumps({
        "name": args.name,
        "source": args.source,
        "accuracy": metrics["accuracy"],
        "macro_f1": metrics["macro_f1"],
        "agreement": metrics["prediction_agreement"],
        "output_scale": metrics["output_quantization"]["scale"],
        "positive_rail_images": metrics["output_quantization"]["images_with_positive_rail"],
        "exponent_violations": len(metrics["compatibility"]["negative_requantize_shift_violations"]),
    }, indent=2), flush=True)


if __name__ == "__main__":
    main()
