"""
Process Cotton Dataset - Phase 3
Extracts images from parquet, creates train/val/test splits, and applies augmentation to training set only.

Dataset: Project-AgML Cotton Leaf Disease Classification
License: cc-by-nc-4.0
Classes: 5 (Alternaria_Leaf, Bacterial_Blight, Fusarium_Wilt, Healthy_Leaf, Verticillium_Wilt)
"""

import pandas as pd
from pathlib import Path
from PIL import Image
import io
from tqdm import tqdm
import json
import shutil
from sklearn.model_selection import train_test_split
import albumentations as A
import numpy as np

# Configuration
PROJECT_ROOT = Path(__file__).parent.parent
DATASETS_DIR = PROJECT_ROOT / "datasets"
RAW_DIR = DATASETS_DIR / "raw" / "cotton" / "raw"
PROCESSED_DIR = DATASETS_DIR / "processed"
METADATA_DIR = DATASETS_DIR / "metadata"

# Class mapping from dataset README
CLASS_MAPPING = {
    0: "Alternaria_Leaf",
    1: "Bacterial_Blight",
    2: "Fusarium_Wilt",
    3: "Healthy_Leaf",
    4: "Verticillium_Wilt"
}

# Split ratios
TRAIN_RATIO = 0.70
VAL_RATIO = 0.15
TEST_RATIO = 0.15

# Augmentation for training set only
TRAIN_AUGMENTATION = A.Compose([
    A.RandomRotate90(p=0.5),
    A.HorizontalFlip(p=0.5),
    A.VerticalFlip(p=0.5),
    A.RandomBrightnessContrast(p=0.3),
    A.ShiftScaleRotate(shift_limit=0.1, scale_limit=0.1, rotate_limit=30, p=0.5),
])

def create_directories():
    """Create output directory structure"""
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    METADATA_DIR.mkdir(parents=True, exist_ok=True)
    
    for split in ['train', 'val', 'test']:
        for class_name in CLASS_MAPPING.values():
            (PROCESSED_DIR / split / class_name).mkdir(parents=True, exist_ok=True)
    
    print("Directory structure created")

def extract_images_from_parquet():
    """Extract images from parquet file"""
    parquet_file = RAW_DIR / "train-00000-of-00001.parquet"
    
    if not parquet_file.exists():
        print(f"ERROR: Parquet file not found: {parquet_file}")
        return None
    
    print(f"Reading parquet file: {parquet_file}")
    df = pd.read_parquet(parquet_file)
    print(f"Total rows in parquet: {len(df)}")
    
    # Extract images
    images_data = []
    class_counts = {v: 0 for v in CLASS_MAPPING.values()}
    
    print("\nExtracting images...")
    for idx, row in tqdm(df.iterrows(), total=len(df), desc="Extracting"):
        label_idx = row['label']
        class_name = CLASS_MAPPING[label_idx]
        
        # Extract image data
        image_data = row['image']
        if isinstance(image_data, dict) and 'bytes' in image_data:
            image_bytes = image_data['bytes']
            try:
                img = Image.open(io.BytesIO(image_bytes))
                
                # Convert to RGB if needed
                if img.mode != 'RGB':
                    img = img.convert('RGB')
                
                images_data.append({
                    'index': idx,
                    'label': label_idx,
                    'class_name': class_name,
                    'image': img,
                    'original_bytes': image_bytes
                })
                
                class_counts[class_name] += 1
                
            except Exception as e:
                print(f"Warning: Failed to process image {idx}: {e}")
        elif isinstance(image_data, bytes):
            try:
                img = Image.open(io.BytesIO(image_data))
                if img.mode != 'RGB':
                    img = img.convert('RGB')
                
                images_data.append({
                    'index': idx,
                    'label': label_idx,
                    'class_name': class_name,
                    'image': img,
                    'original_bytes': image_bytes
                })
                
                class_counts[class_name] += 1
                
            except Exception as e:
                print(f"Warning: Failed to process image {idx}: {e}")
    
    print("\n" + "=" * 60)
    print("Image Extraction Complete")
    print("=" * 60)
    print(f"Total images extracted: {len(images_data)}")
    print("\nClass distribution:")
    for class_name, count in class_counts.items():
        print(f"  {class_name}: {count}")
    
    return images_data

def split_dataset(images_data):
    """Split dataset into train/val/test with stratification"""
    print("\nSplitting dataset...")
    
    # Group by class
    class_groups = {}
    for item in images_data:
        class_name = item['class_name']
        if class_name not in class_groups:
            class_groups[class_name] = []
        class_groups[class_name].append(item)
    
    # Split each class
    train_data = []
    val_data = []
    test_data = []
    
    for class_name, items in class_groups.items():
        # First split: train + (val+test)
        train_split, temp_split = train_test_split(
            items, 
            test_size=(VAL_RATIO + TEST_RATIO),
            random_state=42,
            shuffle=True
        )
        
        # Second split: val + test
        val_split, test_split = train_test_split(
            temp_split,
            test_size=(TEST_RATIO / (VAL_RATIO + TEST_RATIO)),
            random_state=42,
            shuffle=True
        )
        
        train_data.extend(train_split)
        val_data.extend(val_split)
        test_data.extend(test_split)
    
    print(f"Train split: {len(train_data)} images")
    print(f"Val split: {len(val_data)} images")
    print(f"Test split: {len(test_data)} images")
    
    return train_data, val_data, test_data

def save_images(images_data, split_name, apply_augmentation=False):
    """Save images to appropriate directories"""
    print(f"\nSaving {split_name} images...")
    
    split_dir = PROCESSED_DIR / split_name
    saved_count = 0
    corrupted_count = 0
    
    for item in tqdm(images_data, desc=f"Saving {split_name}"):
        class_name = item['class_name']
        img = item['image']
        
        class_dir = split_dir / class_name
        filename = f"{split_name}_{item['index']:05d}.jpg"
        
        try:
            # Apply augmentation for training set only
            if apply_augmentation:
                # Convert PIL to numpy for albumentations
                img_array = np.array(img)
                augmented = TRAIN_AUGMENTATION(image=img_array)
                img_array = augmented['image']
                img = Image.fromarray(img_array)
            
            # Save image
            img.save(class_dir / filename, quality=95)
            saved_count += 1
            
        except Exception as e:
            print(f"Warning: Failed to save {filename}: {e}")
            corrupted_count += 1
    
    print(f"Saved: {saved_count} images")
    print(f"Corrupted: {corrupted_count} images")
    
    return saved_count, corrupted_count

def generate_metadata(train_data, val_data, test_data):
    """Generate metadata files"""
    print("\nGenerating metadata...")
    
    # Class mapping
    class_mapping_path = METADATA_DIR / "class_mapping.json"
    with open(class_mapping_path, 'w') as f:
        json.dump(CLASS_MAPPING, f, indent=2)
    print(f"Saved: {class_mapping_path}")
    
    # Dataset summary
    summary = {
        'dataset_name': 'Cotton Leaf Disease Classification',
        'source': 'Project-AgML/cotton_leaf_disease_classification',
        'license': 'cc-by-nc-4.0',
        'total_images': len(train_data) + len(val_data) + len(test_data),
        'splits': {
            'train': {
                'count': len(train_data),
                'ratio': TRAIN_RATIO
            },
            'val': {
                'count': len(val_data),
                'ratio': VAL_RATIO
            },
            'test': {
                'count': len(test_data),
                'ratio': TEST_RATIO
            }
        },
        'classes': CLASS_MAPPING,
        'class_distribution': {
            'train': {},
            'val': {},
            'test': {}
        }
    }
    
    # Calculate class distribution per split
    for split_name, data in [('train', train_data), ('val', val_data), ('test', test_data)]:
        class_dist = {}
        for item in data:
            class_name = item['class_name']
            class_dist[class_name] = class_dist.get(class_name, 0) + 1
        summary['class_distribution'][split_name] = class_dist
    
    summary_path = METADATA_DIR / "dataset_summary.json"
    with open(summary_path, 'w') as f:
        json.dump(summary, f, indent=2)
    print(f"Saved: {summary_path}")
    
    # Split manifest
    manifest = []
    for split_name, data in [('train', train_data), ('val', val_data), ('test', test_data)]:
        for item in data:
            manifest.append({
                'split': split_name,
                'index': item['index'],
                'label': item['label'],
                'class_name': item['class_name'],
                'filename': f"{split_name}_{item['index']:05d}.jpg"
            })
    
    manifest_path = METADATA_DIR / "split_manifest.csv"
    import csv
    with open(manifest_path, 'w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=['split', 'index', 'label', 'class_name', 'filename'])
        writer.writeheader()
        writer.writerows(manifest)
    print(f"Saved: {manifest_path}")

def main():
    print("=" * 60)
    print("Cotton Dataset Processing - Phase 3")
    print("=" * 60)
    
    # Create directories
    create_directories()
    
    # Extract images from parquet
    images_data = extract_images_from_parquet()
    if images_data is None:
        print("ERROR: Failed to extract images")
        return
    
    # Split dataset
    train_data, val_data, test_data = split_dataset(images_data)
    
    # Save images (augmentation only for training)
    train_saved, train_corrupted = save_images(train_data, 'train', apply_augmentation=True)
    val_saved, val_corrupted = save_images(val_data, 'val', apply_augmentation=False)
    test_saved, test_corrupted = save_images(test_data, 'test', apply_augmentation=False)
    
    # Generate metadata
    generate_metadata(train_data, val_data, test_data)
    
    print("\n" + "=" * 60)
    print("Processing Complete")
    print("=" * 60)
    print(f"Total saved: {train_saved + val_saved + test_saved} images")
    print(f"Total corrupted: {train_corrupted + val_corrupted + test_corrupted} images")
    print(f"Dataset location: {PROCESSED_DIR}")
    print(f"Metadata location: {METADATA_DIR}")

if __name__ == "__main__":
    main()
