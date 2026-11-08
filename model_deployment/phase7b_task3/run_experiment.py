import argparse
import csv
import json
import math
import pickle
import shutil
import sys
from pathlib import Path

import numpy as np
import torch

from common import (
    ONNX,
    ROOT,
    TASK_DIR,
    calibration_loader,
    calibration_samples,
    evaluate_graph,
    load_image,
    output_variable,
    pytorch_reference,
    quantization_compatibility,
    set_deterministic,
    sha256,
    write_predictions,
)

if sys.platform == "win32":
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8")


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--name", required=True)
    parser.add_argument("--algorithm", choices=["kl", "minmax", "percentile"], required=True)
    parser.add_argument("--calib-size", type=int, required=True)
    parser.add_argument("--quant-type", choices=["w8a8", "w16a16"], default="w8a8")
    parser.add_argument("--per-channel", action="store_true")
    parser.add_argument("--output-recal", action="store_true")
    return parser.parse_args()


def make_setting(algorithm, quant_type="w8a8"):
    from esp_ppq import QuantizationSettingFactory

    setting = QuantizationSettingFactory.espdl_setting()
    setting.quantize_activation_setting.calib_algorithm = algorithm
    # Equalization and TQT are int8-oriented passes; int16 (w16a16) quantization
    # is fine-grained enough that they add risk without measurable benefit, so
    # they are only applied to the w8a8 path.
    if quant_type == "w8a8":
        setting.equalization = True
        setting.equalization_setting.iterations = 4
        setting.equalization_setting.value_threshold = 0.1
        setting.equalization_setting.opt_level = 2
        setting.equalization_setting.interested_layers = None
        setting.tqt_optimization = True
        tqt = setting.tqt_optimization_setting
        tqt.lr = 5e-5
        tqt.steps = 800
        tqt.block_size = 4
        tqt.is_scale_trainable = True
        tqt.gamma = 0.0
        tqt.int_lambda = 0.0
        tqt.collecting_device = "cpu"
    else:
        setting.equalization = False
        setting.tqt_optimization = False
    return setting


def install_per_channel_patch():
    from esp_ppq.core import TargetPlatform
    from esp_ppq.quantization.quantizer.EspdlQuantizer import EspdlS3Quantizer, _PER_CHANNEL_POLICY

    original = EspdlS3Quantizer.init_quantize_config

    def patched(self, operation):
        config = original(self, operation)
        if operation.platform == TargetPlatform.ESPDL_S3_INT8 and operation.type in {"Conv", "Gemm"}:
            if operation.num_of_input > 1 and operation.inputs[1].is_parameter:
                weight = config.input_quantization_config[1]
                weight.policy = _PER_CHANNEL_POLICY
                if operation.type == "Gemm":
                    weight.channel_axis = 0 if operation.attributes.get("transB", 0) == 1 else 1
                else:
                    weight.channel_axis = 0
                weight.observer_algorithm = "minmax"
            if operation.num_of_input > 2 and operation.inputs[-1].is_parameter:
                bias = config.input_quantization_config[-1]
                bias.policy = _PER_CHANNEL_POLICY
                bias.channel_axis = 0
        return config

    EspdlS3Quantizer.init_quantize_config = patched
    return original


def recalibrate_output(graph, samples):
    import esp_ppq.lib as PFL
    from esp_ppq.core import TargetPlatform
    from esp_ppq.executor import TorchExecutor

    output_op = output_variable(graph).source_op
    config = output_op.config.output_quantization_config[0]
    original_scale = float(config.scale)
    config.scale = torch.tensor(1.0, dtype=torch.float32)
    executor = TorchExecutor(graph=graph, device="cpu")
    maximum = 0.0
    for index, sample in enumerate(samples):
        value = executor.forward(load_image(sample), output_names=["output"])[0].detach().cpu().numpy()
        maximum = max(maximum, float(np.abs(value).max()))
        if (index + 1) % 100 == 0:
            print(f"  output recalibration {index + 1}/{len(samples)}, absmax={maximum:.4f}", flush=True)
    required = max(maximum / 127.0, 2 ** -20)
    new_scale = float(2 ** math.ceil(math.log2(required)))
    config.scale = torch.tensor(new_scale, dtype=torch.float32)
    print(f"  output scale: {original_scale} -> {new_scale} (observed absmax {maximum:.4f})", flush=True)
    return {
        "original_scale": original_scale,
        "observed_absmax": maximum,
        "required_scale": required,
        "new_scale": new_scale,
        "method": "post-TQT power-of-two minmax on the same train calibration manifest",
    }


def main():
    args = parse_args()
    set_deterministic(0)
    experiment_dir = TASK_DIR / "experiments" / args.name
    if experiment_dir.exists():
        raise FileExistsError(f"Refusing to overwrite {experiment_dir}")
    experiment_dir.mkdir(parents=True)

    protected_hashes = {"onnx": sha256(ONNX), "checkpoint": sha256(ROOT / "mobilenet_v3_small_best.pt")}
    samples = calibration_samples(args.calib_size)
    reference = pytorch_reference("val")
    print(f"Validation PyTorch accuracy: {np.mean(reference[1]['predictions'] == reference[1]['labels']):.6f}", flush=True)

    config = {
        "name": args.name,
        "onnx": str(ONNX.relative_to(ROOT)),
        "protected_sha256": protected_hashes,
        "class_mapping": "class_mapping.json",
        "calibration": {
            "split": "train",
            "samples": len(samples),
            "algorithm": args.algorithm,
            "selection": "deterministic class-balanced prefix; full manifest for 959",
        },
        "validation": {"split": "val", "samples": len(reference[0]), "selection_use": True},
        "test": {"used": False},
        "target": "esp32s3",
        "quant_type": args.quant_type,
        "weight_policy": "per_channel" if args.per_channel else "per_tensor",
        "equalization": {"enabled": True, "iterations": 4, "value_threshold": 0.1, "opt_level": 2},
        "tqt": {"enabled": True, "lr": 5e-5, "steps": 800, "block_size": 4,
                "is_scale_trainable": True, "gamma": 0.0, "int_lambda": 0.0, "device": "cpu"},
        "output_recalibration": args.output_recal,
        "seed": 0,
    }
    with open(experiment_dir / "config.json", "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2)
    with open(experiment_dir / "calibration_manifest.csv", "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["label", "class_name", "filename"])
        for sample in samples:
            writer.writerow([sample["label"], sample["class_name"], sample["filename"]])

    local_onnx = experiment_dir / "model.onnx"
    shutil.copyfile(ONNX, local_onnx)
    espdl_path = experiment_dir / "candidate.espdl"
    setting = make_setting(args.algorithm, args.quant_type)
    if args.per_channel and args.quant_type != "w8a8":
        raise ValueError("--per-channel is only valid for w8a8")
    original_quantizer = install_per_channel_patch() if args.per_channel else None

    try:
        from esp_ppq.api import espdl_quantize_onnx

        print(
            f"Starting {args.name}: {args.algorithm}, calib={len(samples)}, "
            f"quant_type={args.quant_type}, per_channel={args.per_channel}",
            flush=True,
        )
        graph = espdl_quantize_onnx(
            onnx_import_file=str(local_onnx),
            espdl_export_file=str(espdl_path),
            calib_dataloader=calibration_loader(samples),
            calib_steps=len(samples),
            input_shape=[1, 3, 224, 224],
            inputs={"input": load_image(samples[0])},
            target="esp32s3",
            quant_type=args.quant_type,
            setting=setting,
            device="cpu",
            error_report=False,
            export_test_values=not args.output_recal,
            skip_export=args.output_recal,
            verbose=0,
        )
        if args.output_recal:
            import esp_ppq.lib as PFL
            from esp_ppq.api.espdl_interface import generate_test_value
            from esp_ppq.core import TargetPlatform

            export_platform = (
                TargetPlatform.ESPDL_S3_INT16 if args.quant_type == "w16a16"
                else TargetPlatform.ESPDL_S3_INT8
            )
            config["output_recalibration"] = recalibrate_output(graph, samples)
            values = generate_test_value(graph, "cpu", load_image(samples[0]), output_names=None)
            PFL.Exporter(platform=export_platform).export(
                file_path=str(espdl_path), graph=graph, values_for_test=values, export_config=True,
            )
        with open(experiment_dir / "graph.pkl", "wb") as f:
            pickle.dump(graph, f, protocol=pickle.HIGHEST_PROTOCOL)
    except Exception as exc:
        with open(experiment_dir / "failure.json", "w", encoding="utf-8") as f:
            json.dump({"error": str(exc), "type": type(exc).__name__}, f, indent=2)
        raise
    finally:
        if original_quantizer is not None:
            from esp_ppq.quantization.quantizer.EspdlQuantizer import EspdlS3Quantizer
            EspdlS3Quantizer.init_quantize_config = original_quantizer

    print("Evaluating validation split", flush=True)
    metrics, arrays = evaluate_graph(graph, "val", reference)
    np.savez_compressed(experiment_dir / "validation_arrays.npz", **arrays)
    write_predictions(
        experiment_dir / "validation_predictions.csv", reference[0], arrays["labels"],
        reference[1]["predictions"], arrays["predictions"], arrays["logits"],
    )
    metrics["configuration"] = config
    metrics["compatibility"] = quantization_compatibility(graph)
    metrics["compatibility"]["espdl_sha256"] = sha256(espdl_path)
    metrics["compatibility"]["espdl_size_bytes"] = espdl_path.stat().st_size
    metrics["compatibility"]["input_tensor_bytes"] = 1 * 224 * 224 * 3
    metrics["compatibility"]["output_tensor_bytes"] = 5
    with open(experiment_dir / "validation_metrics.json", "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2)

    assert protected_hashes == {"onnx": sha256(ONNX), "checkpoint": sha256(ROOT / "mobilenet_v3_small_best.pt")}
    print(json.dumps({
        "name": args.name,
        "accuracy": metrics["accuracy"],
        "macro_f1": metrics["macro_f1"],
        "agreement": metrics["prediction_agreement"],
        "output_scale": metrics["output_quantization"]["scale"],
        "positive_rail_images": metrics["output_quantization"]["images_with_positive_rail"],
        "exponent_violations": len(metrics["compatibility"]["negative_requantize_shift_violations"]),
        "espdl_sha256": metrics["compatibility"]["espdl_sha256"],
    }, indent=2), flush=True)


if __name__ == "__main__":
    main()
