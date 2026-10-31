"""
Phase 3B: Download Classification Datasets
Downloads PlantVillage (Tomato, Grape, Potato) and Cotton datasets from Hugging Face.
"""

import os
import sys
from pathlib import Path
from datasets import load_dataset
from tqdm import tqdm
import json

# Configuration
PROJECT_ROOT = Path(__file__).parent.parent
DATASETS_DIR = PROJECT_ROOT / "datasets" / "raw"
PLANTVILLAGE_DIR = DATASETS_DIR / "plantvillage"
COTTON_DIR = DATASETS_DIR / "cotton"

# Target crops for PlantVillage
TARGET_CROPS = ["Tomato", "Grape", "Potato"]

# Create directories
DATASETS_DIR.mkdir(parents=True, exist_ok=True)
PLANTVILLAGE_DIR.mkdir(parents=True, exist_ok=True)
COTTON_DIR.mkdir(parents=True, exist_ok=True)


def download_plantvillage():
    """Download PlantVillage dataset and filter for target crops."""
    print("=" * 60)
    print("Downloading PlantVillage Dataset")
    print("=" * 60)
    
    try:
        # Load PlantVillage dataset
        print("Loading PlantVillage from Hugging Face...")
        dataset = load_dataset("mohanty/PlantVillage", split="train")
        
        print(f"Total images in PlantVillage: {len(dataset)}")
        
        # Filter for target crops
        print(f"\nFiltering for target crops: {', '.join(TARGET_CROPS)}")
        
        # Get label names
        label_names = dataset.features["label"].names
        print(f"\nTotal classes in PlantVillage: {len(label_names)}")
        
        # Find indices for target crops
        target_indices = []
        target_classes = []
        
        for idx, label in enumerate(label_names):
            crop = label.split("___")[0]
            if crop in TARGET_CROPS:
                target_indices.append(idx)
                target_classes.append(label)
        
        print(f"\nTarget classes found: {len(target_classes)}")
        for cls in target_classes:
            print(f"  - {cls}")
        
        # Filter dataset
        filtered_dataset = dataset.filter(
            lambda example: example["label"] in target_indices,
            desc="Filtering dataset"
        )
        
        print(f"\nFiltered dataset size: {len(filtered_dataset)} images")
        
        # Save images to disk
        print("\nSaving images to disk...")
        os.makedirs(PLANTVILLAGE_DIR / "train", exist_ok=True)
        
        # Count per class
        class_counts = {cls: 0 for cls in target_classes}
        
        for i, example in enumerate(tqdm(filtered_dataset, desc="Saving images")):
            label = label_names[example["label"]]
            class_counts[label] += 1
            
            # Create class directory
            class_dir = PLANTVILLAGE_DIR / "train" / label
            class_dir.mkdir(parents=True, exist_ok=True)
            
            # Save image
            image = example["image"]
            filename = f"{label}_{class_counts[label]:05d}.jpg"
            image_path = class_dir / filename
            image.save(image_path)
        
        # Save metadata
        metadata = {
            "dataset": "PlantVillage",
            "source": "https://huggingface.co/datasets/mohanty/PlantVillage",
            "license": "CC BY-SA 3.0",
            "target_crops": TARGET_CROPS,
            "total_images": len(filtered_dataset),
            "classes": target_classes,
            "class_counts": class_counts
        }
        
        with open(PLANTVILLAGE_DIR / "metadata.json", "w") as f:
            json.dump(metadata, f, indent=2)
        
        print("\n" + "=" * 60)
        print("PlantVillage Download Complete")
        print("=" * 60)
        print(f"Total images downloaded: {len(filtered_dataset)}")
        print(f"Classes: {len(target_classes)}")
        for cls, count in class_counts.items():
            print(f"  {cls}: {count}")
        
        return True
        
    except Exception as e:
        print(f"\nError downloading PlantVillage: {e}")
        import traceback
        traceback.print_exc()
        return False


def download_cotton():
    """Download Cotton leaf disease dataset (raw subset only)."""
    print("\n" + "=" * 60)
    print("Downloading Cotton Leaf Disease Dataset")
    print("=" * 60)
    
    try:
        # Load cotton dataset (raw subset)
        print("Loading Cotton dataset from Hugging Face (raw subset)...")
        dataset = load_dataset("Project-AgML/cotton_leaf_disease_classification", split="raw")
        
        print(f"Total images in Cotton raw dataset: {len(dataset)}")
        
        # Get label names
        label_names = dataset.features["label"].names
        print(f"\nClasses in Cotton dataset: {len(label_names)}")
        for label in label_names:
            print(f"  - {label}")
        
        # Save images to disk
        print("\nSaving images to disk...")
        os.makedirs(COTTON_DIR / "raw", exist_ok=True)
        
        # Count per class
        class_counts = {label: 0 for label in label_names}
        
        for i, example in enumerate(tqdm(dataset, desc="Saving images")):
            label = label_names[example["label"]]
            class_counts[label] += 1
            
            # Create class directory
            class_dir = COTTON_DIR / "raw" / label
            class_dir.mkdir(parents=True, exist_ok=True)
            
            # Save image
            image = example["image"]
            filename = f"{label}_{class_counts[label]:05d}.jpg"
            image_path = class_dir / filename
            image.save(image_path)
        
        # Save metadata
        metadata = {
            "dataset": "cotton_leaf_disease_classification",
            "source": "https://huggingface.co/datasets/Project-AgML/cotton_leaf_disease_classification",
            "license": "CC BY-NC 4.0",
            "subset": "raw",
            "total_images": len(dataset),
            "classes": label_names,
            "class_counts": class_counts
        }
        
        with open(COTTON_DIR / "metadata.json", "w") as f:
            json.dump(metadata, f, indent=2)
        
        print("\n" + "=" * 60)
        print("Cotton Dataset Download Complete")
        print("=" * 60)
        print(f"Total images downloaded: {len(dataset)}")
        print(f"Classes: {len(label_names)}")
        for cls, count in class_counts.items():
            print(f"  {cls}: {count}")
        
        return True
        
    except Exception as e:
        print(f"\nError downloading Cotton dataset: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    print("\n" + "=" * 60)
    print("Phase 3B: Classification Dataset Download")
    print("=" * 60)
    print(f"Project root: {PROJECT_ROOT}")
    print(f"Datasets directory: {DATASETS_DIR}")
    
    # Download PlantVillage
    plantvillage_success = download_plantvillage()
    
    # Download Cotton
    cotton_success = download_cotton()
    
    # Summary
    print("\n" + "=" * 60)
    print("Download Summary")
    print("=" * 60)
    print(f"PlantVillage: {'✅ Success' if plantvillage_success else '❌ Failed'}")
    print(f"Cotton: {'✅ Success' if cotton_success else '❌ Failed'}")
    
    if plantvillage_success and cotton_success:
        print("\n✅ All datasets downloaded successfully")
        return 0
    else:
        print("\n❌ Some datasets failed to download")
        return 1


if __name__ == "__main__":
    sys.exit(main())
