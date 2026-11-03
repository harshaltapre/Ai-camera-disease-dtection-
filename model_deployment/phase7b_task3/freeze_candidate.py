import argparse
import json
import shutil
from datetime import datetime, timezone

from common import TASK_DIR, sha256


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True)
    args = parser.parse_args()
    source = TASK_DIR / "experiments" / args.source
    frozen = TASK_DIR / "frozen_candidate"
    if frozen.exists():
        raise FileExistsError(f"Frozen candidate already exists: {frozen}")
    with open(source / "validation_metrics.json", "r", encoding="utf-8") as f:
        validation = json.load(f)
    frozen.mkdir(parents=True)
    for filename in [
        "candidate.espdl", "candidate.info", "candidate.json", "graph.pkl",
        "config.json", "calibration_manifest.csv", "validation_metrics.json",
        "validation_predictions.csv", "validation_arrays.npz",
    ]:
        shutil.copyfile(source / filename, frozen / filename)
    manifest = {
        "source_experiment": args.source,
        "frozen_utc": datetime.now(timezone.utc).isoformat(),
        "selection_split": "val",
        "test_evaluated": False,
        "validation_accuracy": validation["accuracy"],
        "validation_macro_f1": validation["macro_f1"],
        "espdl_sha256": sha256(frozen / "candidate.espdl"),
        "graph_sha256": sha256(frozen / "graph.pkl"),
    }
    with open(frozen / "frozen_manifest.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
