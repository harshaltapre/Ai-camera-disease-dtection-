"""
Phase 3B: Verify Classification Datasets
Verifies downloaded PlantVillage and Cotton datasets for integrity and quality.
"""

import os
import sys
from pathlib import Path
from PIL import Image
import hashlib
import json
from collections import defaultdict
from tqdm import tqdm

# Configuration
PROJECT_ROOT = Path(__file__).parent.parent
DATASETS_DIR = PROJECT_ROOT / "datasets" / "raw"
PLANTVILLAGE_DIR = DATASETS_DIR / "plantvillage"
COTTON_DIR = DATASETS_DIR / "raw"


def get_file_hash(filepath):
    """Calculate MD5 hash of a file."""
    hash_md5 = hashlib.md5()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(4096), b""):
            hash_md5.update(chunk)
    return hash_md5.hexdigest()


def analyze_image(image_path):
    """Analyze a single image file."""
    try:
        with Image.open(image_path) as img:
            return {
                "format": img.format,
                "mode": img.mode,
                "size": img.size,
                "width": img.width,
                "height": img.height,
                "corrupt": False
            }
    except Exception as e:
        return {
            "format": None,
            "mode": None,
            "size": None,
            "width": None,
            "height": None,
            "corrupt": True,
            "error": str(e)
        }


def verify_dataset(dataset_dir, dataset_name):
    """Verify a dataset directory."""
    print("=" * 60)
    print(f"Verifying {dataset_name}")
    print("=" * 60)
    
    results = {
        "dataset_name": dataset_name,
        "dataset_path": str(dataset_dir),
        "total_images": 0,
        "classes": {},
        "corrupt_images": [],
        "duplicate_images": [],
        "formats": defaultdict(int),
        "modes": defaultdict(int),
        "resolutions": [],
        "min_resolution": None,
        "max_resolution": None,
        "hashes": {},
        "empty_classes": []
    }
    
    # Load metadata if available
    metadata_path = dataset_dir / "metadata.json"
    metadata = {}
    if metadata_path.exists():
        with open(metadata_path, "r") as f:
            metadata = json.load(f)
    
    # Find all class directories
    if dataset_name == "PlantVillage":
        train_dir = dataset_dir / "train"
        class_dirs = [d for d in train_dir.iterdir() if d.is_dir()]
    else:  # Cotton
        raw_dir = dataset_dir / "raw"
        class_dirs = [d for d in raw_dir.iterdir() if d.is_dir()]
    
    print(f"Found {len(class_dirs)} class directories")
    
    # Analyze each class
    for class_dir in tqdm(class_dirs, desc="Analyzing classes"):
        class_name = class_dir.name
        print(f"\n  Class: {class_name}")
        
        image_files = list(class_dir.glob("*.jpg")) + list(class_dir.glob("*.jpeg")) + list(class_dir.glob("*.png"))
        
        if len(image_files) == 0:
            results["empty_classes"].append(class_name)
            print(f"    ⚠️  Empty class: 0 images")
            results["classes"][class_name] = 0
            continue
        
        print(f"    Images: {len(image_files)}")
        results["classes"][class_name] = len(image_files)
        
        # Analyze each image
        for image_path in tqdm(image_files, desc=f"  {class_name}", leave=False):
            results["total_images"] += 1
            
            # Calculate hash
            file_hash = get_file_hash(image_path)
            
            # Check for duplicates
            if file_hash in results["hashes"]:
                results["duplicate_images"].append({
                    "path": str(image_path),
                    "hash": file_hash,
                    "duplicate_of": results["hashes"][file_hash]
                })
            else:
                results["hashes"][file_hash] = str(image_path)
            
            # Analyze image
            img_info = analyze_image(image_path)
            
            if img_info["corrupt"]:
                results["corrupt_images"].append({
                    "path": str(image_path),
                    "error": img_info.get("error", "Unknown error")
                })
            else:
                results["formats"][img_info["format"]] += 1
                results["modes"][img_info["mode"]] += 1
                results["resolutions"].append(img_info["size"])
                
                # Track min/max resolution
                if results["min_resolution"] is None:
                    results["min_resolution"] = img_info["size"]
                else:
                    if img_info["size"][0] * img_info["size"][1] < results["min_resolution"][0] * results["min_resolution"][1]:
                        results["min_resolution"] = img_info["size"]
                
                if results["max_resolution"] is None:
                    results["max_resolution"] = img_info["size"]
                else:
                    if img_info["size"][0] * img_info["size"][1] > results["max_resolution"][0] * results["max_resolution"][1]:
                        results["max_resolution"] = img_info["size"]
    
    # Add metadata info
    results["metadata"] = metadata
    
    return results


def generate_report(plantvillage_results, cotton_results):
    """Generate a comprehensive verification report."""
    report = []
    
    report.append("# Phase 3B — Dataset Verification Report")
    report.append("")
    report.append("## Overview")
    report.append("")
    report.append("This report documents the verification of downloaded classification datasets.")
    report.append("")
    
    # PlantVillage section
    report.append("## PlantVillage Dataset")
    report.append("")
    report.append(f"**Source:** {plantvillage_results.get('metadata', {}).get('source', 'N/A')}")
    report.append(f"**License:** {plantvillage_results.get('metadata', {}).get('license', 'N/A')}")
    report.append(f"**Path:** `{plantvillage_results['dataset_path']}`")
    report.append("")
    report.append("### Statistics")
    report.append("")
    report.append(f"- **Total Images:** {plantvillage_results['total_images']}")
    report.append(f"- **Total Classes:** {len(plantvillage_results['classes'])}")
    report.append(f"- **Corrupt Images:** {len(plantvillage_results['corrupt_images'])}")
    report.append(f"- **Duplicate Images:** {len(plantvillage_results['duplicate_images'])}")
    report.append(f"- **Empty Classes:** {len(plantvillage_results['empty_classes'])}")
    report.append("")
    
    report.append("### Class Distribution")
    report.append("")
    report.append("| Class | Image Count |")
    report.append("|-------|------------|")
    for class_name, count in sorted(plantvillage_results['classes'].items()):
        report.append(f"| {class_name} | {count} |")
    report.append("")
    
    report.append("### Image Formats")
    report.append("")
    for fmt, count in plantvillage_results['formats'].items():
        report.append(f"- {fmt}: {count}")
    report.append("")
    
    report.append("### Image Modes")
    report.append("")
    for mode, count in plantvillage_results['modes'].items():
        report.append(f"- {mode}: {count}")
    report.append("")
    
    if plantvillage_results['min_resolution'] and plantvillage_results['max_resolution']:
        report.append("### Resolution Statistics")
        report.append("")
        report.append(f"- **Minimum:** {plantvillage_results['min_resolution'][0]}x{plantvillage_results['min_resolution'][1]}")
        report.append(f"- **Maximum:** {plantvillage_results['max_resolution'][0]}x{plantvillage_results['max_resolution'][1]}")
        report.append("")
    
    if plantvillage_results['corrupt_images']:
        report.append("### Corrupt Images")
        report.append("")
        for img in plantvillage_results['corrupt_images'][:10]:  # Show first 10
            report.append(f"- `{img['path']}`: {img['error']}")
        if len(plantvillage_results['corrupt_images']) > 10:
            report.append(f"- ... and {len(plantvillage_results['corrupt_images']) - 10} more")
        report.append("")
    
    if plantvillage_results['duplicate_images']:
        report.append("### Duplicate Images")
        report.append("")
        report.append(f"- Total duplicates: {len(plantvillage_results['duplicate_images'])}")
        report.append("")
    
    if plantvillage_results['empty_classes']:
        report.append("### Empty Classes")
        report.append("")
        for cls in plantvillage_results['empty_classes']:
            report.append(f"- {cls}")
        report.append("")
    
    # Cotton section
    report.append("## Cotton Dataset")
    report.append("")
    report.append(f"**Source:** {cotton_results.get('metadata', {}).get('source', 'N/A')}")
    report.append(f"**License:** {cotton_results.get('metadata', {}).get('license', 'N/A')}")
    report.append(f"**Subset:** {cotton_results.get('metadata', {}).get('subset', 'N/A')}")
    report.append(f"**Path:** `{cotton_results['dataset_path']}`")
    report.append("")
    report.append("### Statistics")
    report.append("")
    report.append(f"- **Total Images:** {cotton_results['total_images']}")
    report.append(f"- **Total Classes:** {len(cotton_results['classes'])}")
    report.append(f"- **Corrupt Images:** {len(cotton_results['corrupt_images'])}")
    report.append(f"- **Duplicate Images:** {len(cotton_results['duplicate_images'])}")
    report.append(f"- **Empty Classes:** {len(cotton_results['empty_classes'])}")
    report.append("")
    
    report.append("### Class Distribution")
    report.append("")
    report.append("| Class | Image Count |")
    report.append("|-------|------------|")
    for class_name, count in sorted(cotton_results['classes'].items()):
        report.append(f"| {class_name} | {count} |")
    report.append("")
    
    report.append("### Image Formats")
    report.append("")
    for fmt, count in cotton_results['formats'].items():
        report.append(f"- {fmt}: {count}")
    report.append("")
    
    report.append("### Image Modes")
    report.append("")
    for mode, count in cotton_results['modes'].items():
        report.append(f"- {mode}: {count}")
    report.append("")
    
    if cotton_results['min_resolution'] and cotton_results['max_resolution']:
        report.append("### Resolution Statistics")
        report.append("")
        report.append(f"- **Minimum:** {cotton_results['min_resolution'][0]}x{cotton_results['min_resolution'][1]}")
        report.append(f"- **Maximum:** {cotton_results['max_resolution'][0]}x{cotton_results['max_resolution'][1]}")
        report.append("")
    
    if cotton_results['corrupt_images']:
        report.append("### Corrupt Images")
        report.append("")
        for img in cotton_results['corrupt_images'][:10]:  # Show first 10
            report.append(f"- `{img['path']}`: {img['error']}")
        if len(cotton_results['corrupt_images']) > 10:
            report.append(f"- ... and {len(cotton_results['corrupt_images']) - 10} more")
        report.append("")
    
    if cotton_results['duplicate_images']:
        report.append("### Duplicate Images")
        report.append("")
        report.append(f"- Total duplicates: {len(cotton_results['duplicate_images'])}")
        report.append("")
    
    if cotton_results['empty_classes']:
        report.append("### Empty Classes")
        report.append("")
        for cls in cotton_results['empty_classes']:
            report.append(f"- {cls}")
        report.append("")
    
    # Summary
    report.append("## Summary")
    report.append("")
    report.append("### Total Images Across All Datasets")
    report.append("")
    total_images = plantvillage_results['total_images'] + cotton_results['total_images']
    report.append(f"- **PlantVillage:** {plantvillage_results['total_images']}")
    report.append(f"- **Cotton:** {cotton_results['total_images']}")
    report.append(f"- **Total:** {total_images}")
    report.append("")
    
    report.append("### Quality Assessment")
    report.append("")
    total_corrupt = len(plantvillage_results['corrupt_images']) + len(cotton_results['corrupt_images'])
    total_duplicates = len(plantvillage_results['duplicate_images']) + len(cotton_results['duplicate_images'])
    
    if total_corrupt == 0 and total_duplicates == 0:
        report.append("✅ **No corrupt or duplicate images found.**")
    else:
        if total_corrupt > 0:
            report.append(f"⚠️  **Corrupt images:** {total_corrupt}")
        if total_duplicates > 0:
            report.append(f"⚠️  **Duplicate images:** {total_duplicates}")
    report.append("")
    
    report.append("### License Notes")
    report.append("")
    report.append("- **PlantVillage:** CC BY-SA 3.0 (Share-alike required)")
    report.append("- **Cotton:** CC BY-NC 4.0 (Non-commercial use only)")
    report.append("")
    
    return "\n".join(report)


def main():
    print("\n" + "=" * 60)
    print("Phase 3B: Dataset Verification")
    print("=" * 60)
    
    # Verify PlantVillage
    plantvillage_results = None
    if PLANTVILLAGE_DIR.exists():
        plantvillage_results = verify_dataset(PLANTVILLAGE_DIR, "PlantVillage")
    else:
        print("❌ PlantVillage directory not found. Run download script first.")
    
    # Verify Cotton
    cotton_results = None
    if COTTON_DIR.exists():
        cotton_results = verify_dataset(COTTON_DIR, "Cotton")
    else:
        print("❌ Cotton directory not found. Run download script first.")
    
    # Generate report
    if plantvillage_results and cotton_results:
        report = generate_report(plantvillage_results, cotton_results)
        
        # Save report
        report_path = PROJECT_ROOT / "docs" / "PHASE3B_DATASET_VERIFICATION.md"
        report_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(report_path, "w") as f:
            f.write(report)
        
        print("\n" + "=" * 60)
        print("Verification Complete")
        print("=" * 60)
        print(f"Report saved to: {report_path}")
        
        # Print summary
        print("\nQuick Summary:")
        print(f"PlantVillage: {plantvillage_results['total_images']} images, {len(plantvillage_results['classes'])} classes")
        print(f"Cotton: {cotton_results['total_images']} images, {len(cotton_results['classes'])} classes")
        print(f"Total corrupt: {len(plantvillage_results['corrupt_images']) + len(cotton_results['corrupt_images'])}")
        print(f"Total duplicates: {len(plantvillage_results['duplicate_images']) + len(cotton_results['duplicate_images'])}")
        
        return 0
    else:
        print("\n❌ Verification failed. Missing datasets.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
