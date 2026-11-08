"""Task #67 Phase 2 -- independent visual label check for the hardware test set.

The dataset labels come from datasets/raw/cotton/raw/*.parquet and no per-file
label audit exists anywhere in this repository, so the Phase 2 requirement for
"independently verified labels" cannot be met by trusting the split directory.
Each selected image was therefore opened and inspected on its own, without
looking at any model output first, and the verdict was written down here.

This is an agent visual inspection, not a certified plant-pathology review.
Verdicts are deliberately conservative: "supported" only when the visible signs
match the named disease, "partially_supported" when the image is compatible but
not distinctive, "not_supported" when nothing visible backs the label.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / "model_deployment" / "phase7d_task67" / "phase2_hw_dataset"
MANIFEST = WORK / "manifest.json"

INSPECTION_DATE = "2026-11-06"

VERDICTS = {
    "t67_0_0": {
        "verdict": "supported",
        "confidence": "moderate",
        "observation": (
            "Detached cotton leaf with purple-red interveinal blotches and yellow "
            "chlorotic margins. Consistent with Alternaria leaf spot, though the same "
            "reddish blotching appears in the Verticillium_Wilt images of this set."
        ),
    },
    "t67_0_1": {
        "verdict": "supported",
        "confidence": "moderate",
        "observation": (
            "Extensive reddish-purple discoloration between still-green veins, leaf "
            "flat and not wilted. Compatible with Alternaria; not distinguishable on "
            "appearance alone from the Verticillium_Wilt class images here."
        ),
    },
    "t67_1_0": {
        "verdict": "partially_supported",
        "confidence": "low",
        "observation": (
            "Tan necrotic sectors, broad yellow chlorosis and several holes. Necrotic "
            "spots with yellow surrounding tissue fit bacterial blight, but no "
            "water-soaked angular lesions are visible and the tissue loss could "
            "equally be insect feeding."
        ),
    },
    "t67_1_1": {
        "verdict": "not_supported",
        "confidence": "high",
        "observation": (
            "Green leaf dominated by large insect-feeding holes. No foliar lesion, "
            "chlorosis, necrotic margin or water-soaked angular spot is visible, so "
            "nothing in the image backs a Bacterial_Blight label."
        ),
    },
    "t67_2_0": {
        "verdict": "partially_supported",
        "confidence": "moderate",
        "observation": (
            "Uniformly yellow, slightly drooping leaf with a few residual green "
            "flecks. Compatible with Fusarium wilt chlorosis, but the same appearance "
            "occurs with ordinary senescence or nutrient chlorosis."
        ),
    },
    "t67_2_1": {
        "verdict": "supported",
        "confidence": "moderate",
        "observation": (
            "Yellow-green mottling with brown marginal and tip necrosis and some "
            "leaf curling. Consistent with wilt-induced chlorosis progressing from "
            "the margins."
        ),
    },
    "t67_3_0": {
        "verdict": "supported",
        "confidence": "high",
        "observation": (
            "Turgid, evenly green lamina with pale veins and no lesion, chlorotic "
            "patch, or necrotic edge. Clearly healthy."
        ),
    },
    "t67_3_1": {
        "verdict": "supported",
        "confidence": "high",
        "observation": (
            "Turgid green leaf, one tiny pale dot, no disease signs. Clearly healthy."
        ),
    },
    "t67_4_0": {
        "verdict": "partially_supported",
        "confidence": "moderate",
        "observation": (
            "Dark green leaf with reddish-brown blotching concentrated at the margins "
            "and between veins. Consistent with Verticillium wilt, but visually close "
            "to the Alternaria_Leaf images in this set."
        ),
    },
    "t67_4_1": {
        "verdict": "supported",
        "confidence": "moderate",
        "observation": (
            "Cupped, wilted leaf with brown necrotic margins and interveinal "
            "bronzing over a dull green base. Consistent with a vascular wilt."
        ),
    },
}


def main():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))

    counts = {"supported": 0, "partially_supported": 0, "not_supported": 0}
    disputed = []
    for entry in manifest["images"]:
        verdict = VERDICTS[entry["slot"]]
        entry["label_verified_by_visual_inspection"] = {
            **verdict,
            "inspected_date": INSPECTION_DATE,
            "agrees_with_dataset_label": verdict["verdict"] != "not_supported",
        }
        counts[verdict["verdict"]] += 1
        if verdict["verdict"] == "not_supported":
            disputed.append(entry["slot"])

    manifest["label_verification"] = {
        "method": (
            "Each of the 10 selected images was opened and inspected individually. "
            "The model output for that image was not consulted before the verdict "
            "was written, so the check is independent of the classifier under test."
        ),
        "inspected_date": INSPECTION_DATE,
        "inspector": "agent visual inspection (Qoder), not a certified plant pathologist",
        "result_counts": counts,
        "disputed_slots": disputed,
        "dataset_label_provenance": (
            "Labels originate from the 'label' column of datasets/raw/cotton/raw/*.parquet. "
            "No per-file label audit exists in this repository, so directory labels are "
            "not independently verified ground truth."
        ),
        "structural_findings": [
            "Alternaria_Leaf and Verticillium_Wilt images in this set share a "
            "reddish-purple interveinal blotch signature; appearance alone does not "
            "separate the two classes reliably.",
            "t67_1_1 (Bacterial_Blight/val_01307.jpg) shows insect damage only and is "
            "recorded as label-disputed; it must not be counted as verified ground "
            "truth when scoring hardware accuracy.",
            "Two of the ten images (t67_1_0, t67_2_0) are compatible with their label "
            "but not distinctive; treat them as weak ground truth.",
        ],
        "consequence_for_phase_3": (
            "Hardware accuracy computed against these directory labels measures "
            "agreement with a label source that is itself unverified. Report accuracy "
            "with the disputed slot excluded, and do not describe the result as "
            "independently verified accuracy."
        ),
    }

    MANIFEST.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    keys = list(manifest["images"][0].keys())
    with open(WORK / "manifest.csv", "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=keys)
        writer.writeheader()
        for entry in manifest["images"]:
            row = dict(entry)
            check = row["label_verified_by_visual_inspection"]
            row["label_verified_by_visual_inspection"] = (
                f"{check['verdict']} (confidence={check['confidence']})"
            )
            writer.writerow(row)

    print(f"  supported={counts['supported']} "
          f"partially={counts['partially_supported']} "
          f"not_supported={counts['not_supported']}")
    print(f"  disputed slots: {disputed or 'none'}")
    print(f"  updated: {MANIFEST}")


if __name__ == "__main__":
    main()
