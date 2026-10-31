# Phase 3A — Crop and Disease Classes

**Phase:** 3A — Finalize crop and disease classes
**Status:** Complete
**Target Crops:** Cotton, Tomato, Grape, Potato

---

## Overview

Phase 3A defines the target crops and their corresponding disease classes based on available public datasets. Disease classes are derived from actual dataset labels, not invented.

---

## Target Crops

| Crop | Status | Dataset Source |
|------|--------|----------------|
| Cotton | ✅ Selected | Project-AgML, Kaggle |
| Tomato | ✅ Selected | PlantVillage |
| Grape | ✅ Selected | PlantVillage |
| Potato | ✅ Selected | PlantVillage |

---

## Disease Classes by Crop

### Cotton

**Primary Dataset:** Project-AgML Cotton Leaf Disease Classification
**Secondary Dataset:** Kaggle Cotton Plant Disease

| Disease Class | Available In | Notes |
|---------------|-------------|-------|
| Bacterial Blight | Project-AgML, Kaggle | Common across datasets |
| Fusarium Wilt | Project-AgML | Major cotton disease |
| Alternaria Leaf Spot | Project-AgML | Leaf spot disease |
| Verticillium Wilt | Project-AgML | Vascular wilt disease |
| Healthy | Project-AgML, Kaggle | Disease-free leaves |

**Total Cotton Classes:** 5

---

### Tomato

**Primary Dataset:** PlantVillage Dataset

| Disease Class | Description |
|---------------|-------------|
| Early Blight | Fungal disease causing leaf spots |
| Late Blight | Serious fungal disease |
| Bacterial Spot | Bacterial infection |
| Septoria Leaf Spot | Fungal leaf spot |
| Target Spot | Fungal disease |
| Leaf Mold | Fungal disease |
| Spider Mites | Pest damage |
| Yellow Leaf Curl Virus | Viral disease |
| Mosaic Virus | Viral disease |
| Healthy | Disease-free leaves |

**Total Tomato Classes:** 10

---

### Grape

**Primary Dataset:** PlantVillage Dataset

| Disease Class | Description |
|---------------|-------------|
| Black Rot | Fungal disease |
| Esca (Black Measles) | Fungal trunk disease |
| Leaf Blight (Isariopsis Leaf Spot) | Fungal leaf disease |
| Healthy | Disease-free leaves |

**Total Grape Classes:** 4

---

### Potato

**Primary Dataset:** PlantVillage Dataset

| Disease Class | Description |
|---------------|-------------|
| Early Blight | Fungal disease |
| Late Blight | Serious fungal disease |
| Healthy | Disease-free leaves |

**Total Potato Classes:** 3

---

## Summary Statistics

| Crop | Disease Classes | Healthy Class | Total Classes |
|------|-----------------|---------------|--------------|
| Cotton | 4 | Yes | 5 |
| Tomato | 9 | Yes | 10 |
| Grape | 3 | Yes | 4 |
| Potato | 2 | Yes | 3 |
| **Total** | **18** | **4** | **22** |

---

## Dataset Details

### PlantVillage Dataset

**Source:** Hugging Face / GitHub
**License:** CC-BY-SA-3.0
**Total Images:** 54,305
**Crops Covered:** Apple, Blueberry, Cherry, Corn, Grape, Orange, Peach, Bell Pepper, Potato, Raspberry, Soybean, Squash, Strawberry, Tomato
**Our Crops in PlantVillage:** Tomato, Grape, Potato

**Advantages:**
- Well-curated and widely used
- High-quality images
- Consistent labeling
- Multiple crops in one dataset

**Limitations:**
- Does not include Cotton
- No bounding box annotations (classification only)

---

### Project-AgML Cotton Leaf Disease Classification

**Source:** Hugging Face
**License:** Open
**Total Images:** 6,336 (raw + augmented)
**Classes:** 5 (Alternaria Leaf Spot, Bacterial Blight, Fusarium Wilt, Healthy, Verticillium Wilt)

**Advantages:**
- Focused on cotton
- Includes augmentation
- Well-documented
- Citations available

**Limitations:**
- Smaller dataset compared to PlantVillage
- Classification only (no detection)

---

### Kaggle Cotton Plant Disease

**Source:** Kaggle
**License:** Open Database
**Total Images:** ~26,000
**Classes:** 5 (Aphids, Army worm, Bacterial Blight, Powdery Mildew, Target spot, Healthy)

**Advantages:**
- Large dataset
- Includes pest classes (Aphids, Army worm)
- Real-world conditions

**Limitations:**
- Some classes are pests, not diseases
- May need curation for consistency

---

## Classification vs Detection

### Classification (MobileNetV3-Small)
- **Goal:** Classify entire image as one of the disease classes
- **Output:** Single class label per image
- **Datasets:** PlantVillage, Project-AgML
- **Use Case:** "What disease is present in this leaf?"

### Object Detection (YOLOv5)
- **Goal:** Detect and localize disease symptoms within image
- **Output:** Bounding boxes with class labels
- **Datasets:** LibreYOLO (cotton only currently available)
- **Use Case:** "Where are the disease symptoms on this leaf?"

**Current Plan:**
- Phase 3E: MobileNetV3-Small classification (all 4 crops)
- Phase 3F: YOLOv5 detection (cotton only initially, expand if datasets available)

---

## Label Format Standards

### Classification Labels
```
dataset/
├── train/
│   ├── Cotton_Bacterial_Blight/
│   ├── Cotton_Fusarium_Wilt/
│   ├── ...
│   └── Tomato_Healthy/
├── val/
│   └── ...
└── test/
    └── ...
```

### Detection Labels (YOLO format)
```
dataset/
├── train/
│   ├── images/
│   │   ├── image001.jpg
│   │   └── image002.jpg
│   └── labels/
│       ├── image001.txt
│       └── image002.txt
├── val/
│   └── ...
└── test/
    └── ...
```

Label file format (normalized coordinates):
```
<class_id> <x_center> <y_center> <width> <height>
```

---

## Naming Convention

### Class Names
- Format: `{Crop}_{Disease}`
- Examples: `Cotton_Bacterial_Blight`, `Tomato_Early_Blight`, `Grape_Black_Rot`
- Underscores instead of spaces
- Title case for readability

### File Names
- Format: `{crop}_{disease}_{index}.jpg`
- Examples: `cotton_bacterial_blight_001.jpg`, `tomato_early_blight_123.jpg`
- Lowercase with underscores
- Sequential numbering

---

## Next Steps

### Phase 3B: Identify Classification Datasets
- Download PlantVillage dataset (Tomato, Grape, Potato)
- Download Project-AgML cotton dataset
- Verify dataset integrity
- Check image quality and resolution
- Confirm class distributions

### Phase 3C: Identify Detection Datasets
- Download LibreYOLO cotton detection dataset
- Search for YOLO-format datasets for other crops
- Evaluate bounding box quality
- Check annotation consistency

### Phase 3D: Download and Organize
- Create dataset directory structure
- Download all datasets
- Organize by crop and task (classification/detection)
- Validate file counts
- Check for corrupted images

---

## References

### Datasets
1. PlantVillage: https://huggingface.co/datasets/mohanty/PlantVillage
2. Project-AgML Cotton: https://huggingface.co/datasets/Project-AgML/cotton_leaf_disease_classification
3. Kaggle Cotton: https://www.kaggle.com/datasets/dhamur/cotton-plant-disease
4. LibreYOLO Cotton: https://huggingface.co/datasets/LibreYOLO/cotton-plant-disease

### Citations
- PlantVillage: Hughes, D. P., & Salathé, M. (2015). An open access repository of images on plant health for the development of disease detection algorithms.
- Project-AgML Cotton: Ripon, S. et al. (2025). Cotton leaf image dataset for disease classification and health monitoring. Data in Brief.

---

**End of Phase 3A Documentation**
