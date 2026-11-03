import json
import pickle
from datetime import datetime, timezone

import numpy as np
import torch

from common import (
    TASK_DIR,
    calculate_metrics,
    evaluate_graph,
    load_image,
    load_pytorch_model,
    manifest_samples,
    restore_graph_links,
    set_deterministic,
    sha256,
    write_predictions,
)


def main():
    set_deterministic(0)
    frozen = TASK_DIR / "frozen_candidate"
    final_path = frozen / "final_test_metrics.json"
    if final_path.exists():
        raise RuntimeError("Final test evaluation has already run; refusing a second test-set evaluation")
    with open(frozen / "frozen_manifest.json", "r", encoding="utf-8") as f:
        manifest = json.load(f)
    if manifest["test_evaluated"]:
        raise RuntimeError("Frozen manifest says the test split was already evaluated")
    if sha256(frozen / "candidate.espdl") != manifest["espdl_sha256"]:
        raise RuntimeError("Frozen ESP-DL checksum mismatch")
    if sha256(frozen / "graph.pkl") != manifest["graph_sha256"]:
        raise RuntimeError("Frozen graph checksum mismatch")
    with open(frozen / "graph.pkl", "rb") as f:
        graph = restore_graph_links(pickle.load(f))

    samples = manifest_samples("test")
    model, checkpoint_info = load_pytorch_model()
    labels, predictions, logits = [], [], []
    with torch.no_grad():
        for sample in samples:
            output = model(load_image(sample))[0].numpy()
            logits.append(output)
            predictions.append(int(np.argmax(output)))
            labels.append(sample["label"])
    reference_arrays = {
        "labels": np.asarray(labels, dtype=np.int64),
        "predictions": np.asarray(predictions, dtype=np.int64),
        "logits": np.asarray(logits, dtype=np.float32),
    }
    pytorch_metrics = calculate_metrics(reference_arrays["labels"], reference_arrays["predictions"])
    pytorch_metrics["checkpoint"] = checkpoint_info
    with open(frozen / "final_test_pytorch_metrics.json", "w", encoding="utf-8") as f:
        json.dump(pytorch_metrics, f, indent=2)
    np.savez_compressed(TASK_DIR / "reference" / "test_pytorch.npz", **reference_arrays)

    metrics, arrays = evaluate_graph(graph, "test", (samples, reference_arrays))
    metrics["frozen_source"] = manifest["source_experiment"]
    metrics["espdl_sha256"] = manifest["espdl_sha256"]
    metrics["graph_sha256"] = manifest["graph_sha256"]
    metrics["evaluated_utc"] = datetime.now(timezone.utc).isoformat()
    with open(final_path, "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2)
    np.savez_compressed(frozen / "final_test_arrays.npz", **arrays)
    write_predictions(
        frozen / "final_test_predictions.csv", samples, arrays["labels"],
        reference_arrays["predictions"], arrays["predictions"], arrays["logits"],
    )
    manifest["test_evaluated"] = True
    manifest["test_evaluated_utc"] = metrics["evaluated_utc"]
    with open(frozen / "frozen_manifest.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
    print(json.dumps({
        "source": manifest["source_experiment"],
        "test_accuracy": metrics["accuracy"],
        "test_macro_f1": metrics["macro_f1"],
        "test_agreement": metrics["prediction_agreement"],
        "pytorch_test_accuracy": metrics["pytorch_accuracy"],
        "confusion_matrix": metrics["confusion_matrix"],
    }, indent=2), flush=True)


if __name__ == "__main__":
    main()
