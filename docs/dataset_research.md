# Dataset Research Guide for Plant Disease Classification

## Overview

This guide provides resources and recommendations for obtaining plant disease datasets for MobileNet classification and YOLO detection.

## Important Considerations

1. **Do NOT fabricate datasets** - Use real plant disease data
2. **Verify licensing** - Check dataset usage rights
3. **Check data quality** - Image resolution, labeling accuracy
4. **Prevent data leakage** - Use plant/session-based splits
5. **Dataset size matters** - Aim for thousands of images per class

## Public Datasets

### 1. PlantVillage Dataset

**Source:** https://www.kaggle.com/datasets/emmarex/plantdisease

**Crops:** Tomato, Potato, Grape, Apple, etc.
**Diseases:** Multiple diseases per crop
**Images:** ~54,000 images
**Format:** JPG
**License:** CC0 (public domain)

**Pros:**
- Large dataset
- Multiple crops
- Well-documented
- Widely used in research

**Cons:**
- All healthy leaves (no real field conditions)
- Uniform lighting/background
- May not represent field variability

**Usage:** Good starting point for MobileNet classification

### 2. PlantDoc Dataset

**Source:** https://www.kaggle.com/datasets/abdallahalideh/plantdoc-dataset

**Crops:** Multiple crops
**Diseases:** Multiple diseases
**Images:** ~2,300 images
**Format:** JPG
**License:** CC BY 4.0

**Pros:**
- Field-collected images
- More realistic conditions
- Annotated with bounding boxes (suitable for YOLO)

**Cons:**
- Smaller dataset
- Variable image quality

**Usage:** Good for YOLO detection training

### 3. Rice Disease Dataset

**Source:** https://www.kaggle.com/datasets/minhhuy2810/rice-diseases-image-dataset

**Crops:** Rice
**Diseases:** Brown spot, leaf blast, bacterial blight
**Images:** ~3,000 images
**Format:** JPG

**Usage:** If adding rice to system

### 4. Cassava Leaf Disease Dataset

**Source:** https://www.kaggle.com/c/cassava-disease

**Crops:** Cassava
**Diseases:** Multiple diseases
**Images:** ~21,000 images
**Format:** JPG
**License:** CC BY-SA 4.0

**Usage:** If adding cassava to system

### 5. Apple Leaf Disease Dataset

**Source:** https://www.kaggle.com/datasets/lalitharajesh/apple-disease-dataset

**Crops:** Apple
**Diseases:** Multiple diseases
**Images:** ~3,000 images
**Format:** JPG

**Usage:** If adding apple to system

## Dataset Organization

### For MobileNet Classification

```
classification_dataset/
├── train/
│   ├── tomato_healthy/
│   ├── tomato_early_blight/
│   ├── tomato_late_blight/
│   ├── potato_healthy/
│   ├── potato_early_blight/
│   ├── grape_healthy/
│   ├── grape_black_rot/
│   └── cotton_healthy/
├── validation/
│   └── (same structure as train)
└── test/
    └── (same structure as train)
```

### For YOLO Detection

```
detection_dataset/
├── images/
│   ├── train/
│   ├── val/
│   └── test/
├── labels/
│   ├── train/
│   ├── val/
│   └── test/
└── data.yaml
```

**data.yaml example:**
```yaml
path: ./detection_dataset
train: images/train
val: images/val
test: images/test

names:
  0: early_blight_spot
  1: late_blight_lesion
  2: powdery_mildew
```

**Label format (YOLO):**
```
class_id x_center y_center width height
```

## Data Collection Strategy

### Option 1: Use Public Datasets (Recommended for Initial Development)

1. Download PlantVillage dataset
2. Extract relevant crops (tomato, potato, grape, cotton)
3. Organize into train/val/test folders
4. Start with 3-5 diseases per crop
5. Train MobileNet and evaluate

### Option 2: Collect Custom Dataset

**Equipment Needed:**
- Camera (similar to OV3660 resolution)
- Field locations with diseased plants
- Expert consultation for disease identification
- Time: Several weeks to months

**Process:**
1. Identify target crops and diseases
2. Visit fields with confirmed cases
3. Capture multiple images per leaf
4. Document crop, disease, date, location
5. Have expert verify labels
6. Organize into proper structure

**Estimated Effort:**
- 100 images per class: 1-2 weeks
- 1000 images per class: 1-2 months
- 5000 images per class: 3-6 months

### Option 3: Augment Existing Datasets

Use data augmentation to increase dataset size:
- Rotation, flip
- Color jitter
- Random cropping
- Noise addition
- Mixup (advanced)

## Dataset Splits

### Random Split (Simple, but risk of leakage)
```python
# 70% train, 15% val, 15% test
train, temp = train_test_split(all_images, test_size=0.3)
val, test = train_test_split(temp, test_size=0.5)
```

### Plant-Based Split (Better, prevents leakage)
```python
# Group images by plant/session
# Split groups rather than individual images
plants = get_unique_plants(all_images)
train_plants, test_plants = train_test_split(plants, test_size=0.3)
```

**Why Plant-Based Splits:**
- Prevents near-identical images in train and test
- More realistic evaluation
- Better generalization to new plants

## Minimum Dataset Requirements

### For MobileNet Classification
- **Minimum:** 500 images per class
- **Recommended:** 2,000-5,000 images per class
- **Optimal:** 10,000+ images per class

### For YOLO Detection
- **Minimum:** 300 annotated images per class
- **Recommended:** 1,000-2,000 annotated images per class
- **Optimal:** 5,000+ annotated images per class

## Dataset Quality Checklist

- [ ] Images are in focus
- [ ] Lighting is adequate
- [ ] Disease symptoms are visible
- [ ] Labels are accurate (expert-verified)
- [ ] No duplicates in train/val/test
- [ ] Balanced class distribution (or documented imbalance)
- [ ] Appropriate image resolution (≥ 640x480)
- [ ] Consistent file naming
- [ ] Metadata documented (crop, disease, date, location)

## Recommended Starting Point

**Phase 1 (MobileNet):**
- Use PlantVillage dataset
- Focus on: Tomato, Potato, Grape
- Diseases: Healthy + 2-3 common diseases per crop
- Expected classes: ~10-15

**Phase 2 (YOLO):**
- Use PlantDoc dataset
- Focus on: Tomato early/late blight
- Annotate bounding boxes if not provided
- Expected classes: ~5-10

## Dataset Preprocessing Script

```python
# Script to organize downloaded dataset
import shutil
from pathlib import Path

def organize_plantvillage(source_dir, target_dir):
    # Extract relevant crops and diseases
    # Organize into train/val/test structure
    # Ensure consistent naming
    pass
```

## Verification Before Training

1. **Visual Inspection**
   - Randomly sample images from each class
   - Verify labels are correct
   - Check image quality

2. **Statistics**
   - Count images per class
   - Check for imbalance
   - Verify train/val/test sizes

3. **Metadata**
   - Document source
   - Document license
   - Document preprocessing steps

## Notes

- Start with smaller dataset for initial testing
- Expand dataset as needed
- Keep track of dataset version
- Document any transformations applied
- Never fabricate accuracy values
- Be transparent about dataset limitations
