"""
Dataset Verification Script
Phase 4: Verify cotton dataset integrity before training
"""

import json
from pathlib import Path
from PIL import Image

PROJECT_ROOT = Path(__file__).parent.parent.parent
DATA_ROOT = PROJECT_ROOT / "datasets" / "processed"
METADATA_DIR = PROJECT_ROOT / "datasets" / "metadata"

def verify_dataset():
    """Verify dataset structure and integrity"""

    print("=" * 60)
    print("Dataset Verification")
    print("=" * 60)

    # Load metadata
    with open(METADATA_DIR / "dataset_summary.json", 'r') as f:
        metadata = json.load(f)

    with open(METADATA_DIR / "class_mapping.json", 'r') as f:
        class_mapping = json.load(f)

    print(f"\nDataset: {metadata['dataset_name']}")
    print(f"Source: {metadata['source']}")
    print(f"License: {metadata['license']}")
    print(f"Total images: {metadata['total_images']}")

    print(f"\nExpected splits:")
    print(f"  Train: {metadata['splits']['train']['count']} ({metadata['splits']['train']['ratio']*100:.0f}%)")
    print(f"  Val: {metadata['splits']['val']['count']} ({metadata['splits']['val']['ratio']*100:.0f}%)")
    print(f"  Test: {metadata['splits']['test']['count']} ({metadata['splits']['test']['ratio']*100:.0f}%)")

    print(f"\nClasses:")
    for idx, name in class_mapping.items():
        print(f"  {idx}: {name}")

    # Verify actual counts
    print(f"\nActual file counts:")
    actual_counts = {}
    for split in ['train', 'val', 'test']:
        split_path = DATA_ROOT / split
        if split_path.exists():
            count = sum(1 for f in split_path.rglob('*') if f.is_file())
            actual_counts[split] = count
            print(f"  {split}: {count} files")
        else:
            print(f"  {split}: ERROR - directory not found")
            return False

    # Verify class distribution
    print(f"\nActual class distribution:")
    for split in ['train', 'val', 'test']:
        split_path = DATA_ROOT / split
        if split_path.exists():
            print(f"  {split}:")
            for class_dir in sorted(split_path.iterdir()):
                if class_dir.is_dir():
                    count = len(list(class_dir.glob('*')))
                    print(f"    {class_dir.name}: {count}")

    # Check for corrupted images
    print(f"\nChecking for corrupted images...")
    corrupted = []
    for split in ['train', 'val', 'test']:
        split_path = DATA_ROOT / split
        if split_path.exists():
            for class_dir in split_path.iterdir():
                if class_dir.is_dir():
                    for img_path in class_dir.glob('*'):
                        try:
                            with Image.open(img_path) as img:
                                img.verify()
                        except Exception as e:
                            corrupted.append(str(img_path))
                            print(f"  Corrupted: {img_path}")

    if corrupted:
        print(f"\nWARNING: Found {len(corrupted)} corrupted images")
        return False
    else:
        print(f"  No corrupted images found")

    # Compare with metadata
    print(f"\nVerification against metadata:")
    metadata_match = True
    for split in ['train', 'val', 'test']:
        expected = metadata['splits'][split]['count']
        actual = actual_counts.get(split, 0)
        if expected == actual:
            print(f"  {split}: MATCH ({expected} == {actual})")
        else:
            print(f"  {split}: MISMATCH (expected {expected}, got {actual})")
            metadata_match = False

    print("\n" + "=" * 60)
    if metadata_match and not corrupted:
        print("VERIFICATION PASSED")
        print("=" * 60)
        return True
    else:
        print("VERIFICATION FAILED")
        print("=" * 60)
        return False

if __name__ == "__main__":
    success = verify_dataset()
    exit(0 if success else 1)
