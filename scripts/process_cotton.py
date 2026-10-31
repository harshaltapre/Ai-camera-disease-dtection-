"""
Process Cotton dataset from parquet to individual images
"""

import pandas as pd
from pathlib import Path
from PIL import Image
import io
from tqdm import tqdm

PROJECT_ROOT = Path(__file__).parent.parent
COTTON_DIR = PROJECT_ROOT / "datasets" / "raw" / "cotton"
COTTON_RAW_DIR = COTTON_DIR / "raw"
COTTON_IMAGES_DIR = COTTON_DIR / "images"

COTTON_IMAGES_DIR.mkdir(parents=True, exist_ok=True)

print("Processing Cotton dataset from parquet...")

try:
    # Read parquet file
    parquet_file = COTTON_RAW_DIR / "train-00000-of-00001.parquet"
    print(f"Reading {parquet_file}...")
    
    df = pd.read_parquet(parquet_file)
    print(f"Total rows in parquet: {len(df)}")
    print(f"Columns: {df.columns.tolist()}")
    
    # Extract images
    print("\nExtracting images...")
    class_counts = {}
    
    for idx, row in tqdm(df.iterrows(), total=len(df), desc="Extracting"):
        # Get class label
        if 'label' in df.columns:
            label_idx = row['label']
            label = f"class_{label_idx}"
        elif 'class' in df.columns:
            label = row['class']
        else:
            print(f"Warning: No label column found. Columns: {df.columns.tolist()}")
            break
        
        # Create class directory
        class_dir = COTTON_IMAGES_DIR / str(label)
        class_dir.mkdir(parents=True, exist_ok=True)
        
        # Count
        if label not in class_counts:
            class_counts[label] = 0
        class_counts[label] += 1
        
        # Extract image from dict (Hugging Face format)
        if 'image' in df.columns:
            image_data = row['image']
            if isinstance(image_data, dict):
                # Hugging Face image format: {'bytes': bytes, 'path': str}
                if 'bytes' in image_data:
                    image_bytes = image_data['bytes']
                    img = Image.open(io.BytesIO(image_bytes))
                    filename = f"{label}_{class_counts[label]:05d}.jpg"
                    img.save(class_dir / filename)
                else:
                    print(f"Row {idx}: Image dict has no 'bytes' key. Keys: {image_data.keys()}")
            elif isinstance(image_data, bytes):
                img = Image.open(io.BytesIO(image_data))
                filename = f"{label}_{class_counts[label]:05d}.jpg"
                img.save(class_dir / filename)
            else:
                print(f"Row {idx}: Image is unexpected type: {type(image_data)}")
    
    print("\n" + "=" * 60)
    print("Cotton Dataset Extraction Complete")
    print("=" * 60)
    print(f"Total images extracted: {sum(class_counts.values())}")
    print("\nClass distribution:")
    for label, count in class_counts.items():
        print(f"  {label}: {count}")
    
except Exception as e:
    print(f"Error: {e}")
    import traceback
    traceback.print_exc()
