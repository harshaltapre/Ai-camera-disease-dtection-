#!/usr/bin/env python3
"""
Project Audit and Inventory Script
Generates a comprehensive inventory of the project directory for cleanup planning.
"""

import os
import json
import hashlib
from pathlib import Path
from collections import defaultdict
from datetime import datetime

ROOT = Path(r"D:\Student Projects\Plant_Disease_Identifier -loacal")
OUTPUT = ROOT / "PROJECT_AUDIT_REPORT.json"

# Patterns to identify file types
PYTHON_CACHE_PATTERNS = ["__pycache__", "*.pyc", ".pyo"]
BUILD_PATTERNS = ["build", "dist", "*.egg-info"]
TEMP_PATTERNS = ["*.tmp", "*.temp", "*.log", "*.bak"]
VENV_PATTERNS = ["venv", "env", ".venv"]

# Important directories to keep
KEEP_DIRS = {
    "firmware",
    "model_training",
    "model_deployment",
    "datasets",
    "docs",
    "server",
}

# Important file extensions to keep
KEEP_EXTENSIONS = {
    ".py", ".h", ".cpp", ".c", ".ino", ".md", ".json", ".yaml", ".yml",
    ".txt", ".tflite", ".espdl", ".onnx", ".pt", ".jpg", ".jpeg", ".png"
}

def get_file_hash(filepath):
    """Calculate SHA-256 hash of a file."""
    sha256_hash = hashlib.sha256()
    try:
        with open(filepath, "rb") as f:
            for byte_block in iter(lambda: f.read(4096), b""):
                sha256_hash.update(byte_block)
        return sha256_hash.hexdigest()
    except Exception as e:
        return f"ERROR: {e}"

def get_directory_size(path):
    """Calculate total size of a directory."""
    total_size = 0
    try:
        for dirpath, dirnames, filenames in os.walk(path):
            for filename in filenames:
                filepath = os.path.join(dirpath, filename)
                if os.path.exists(filepath):
                    total_size += os.path.getsize(filepath)
    except Exception as e:
        pass
    return total_size

def scan_directory(root_path):
    """Scan directory and build inventory."""
    inventory = {
        "scan_date": datetime.now().isoformat(),
        "root": str(root_path),
        "total_files": 0,
        "total_directories": 0,
        "total_size_bytes": 0,
        "directories": {},
        "files_by_extension": defaultdict(int),
        "files_by_category": defaultdict(list),
        "large_files": [],
        "potential_duplicates": defaultdict(list),
    }

    # Scan all files and directories
    for root, dirs, files in os.walk(root_path):
        # Skip .git directory
        if ".git" in root:
            continue

        rel_path = Path(root).relative_to(root_path)

        # Count directories
        inventory["total_directories"] += len(dirs)

        # Process files
        for filename in files:
            filepath = Path(root) / filename
            rel_filepath = filepath.relative_to(root_path)

            try:
                size = os.path.getsize(filepath)
                inventory["total_files"] += 1
                inventory["total_size_bytes"] += size

                # File extension
                ext = filepath.suffix.lower()
                inventory["files_by_extension"][ext] += 1

                # Track large files (> 10 MB)
                if size > 10 * 1024 * 1024:
                    inventory["large_files"].append({
                        "path": str(rel_filepath),
                        "size_bytes": size,
                        "size_mb": round(size / (1024 * 1024), 2)
                    })

                # Categorize files
                category = categorize_file(filepath, rel_path)
                inventory["files_by_category"][category].append({
                    "path": str(rel_filepath),
                    "size_bytes": size,
                    "extension": ext
                })

            except Exception as e:
                print(f"Error processing {filepath}: {e}")

    # Calculate directory sizes
    for dirpath in [d for d in root_path.rglob("*") if d.is_dir() and ".git" not in str(d)]:
        rel_dir = dirpath.relative_to(root_path)
        size = get_directory_size(dirpath)
        inventory["directories"][str(rel_dir)] = {
            "size_bytes": size,
            "size_mb": round(size / (1024 * 1024), 2)
        }

    # Convert defaultdicts to regular dicts
    inventory["files_by_extension"] = dict(inventory["files_by_extension"])
    inventory["files_by_category"] = {
        k: {"count": len(v), "total_size": sum(item["size_bytes"] for item in v)}
        for k, v in inventory["files_by_category"].items()
    }

    # Sort large files by size
    inventory["large_files"].sort(key=lambda x: x["size_bytes"], reverse=True)

    # Sort directories by size
    inventory["directories"] = dict(sorted(
        inventory["directories"].items(),
        key=lambda x: x[1]["size_bytes"],
        reverse=True
    ))

    return inventory

def categorize_file(filepath, rel_path):
    """Categorize a file based on its path and extension."""
    path_str = str(rel_path).lower()
    ext = filepath.suffix.lower()

    # Virtual environments
    if "venv" in path_str or "env" in path_str:
        return "virtual_environment"

    # Python cache
    if "__pycache__" in path_str or ext in [".pyc", ".pyo"]:
        return "python_cache"

    # Build artifacts
    if "build" in path_str or "dist" in path_str or ".egg-info" in path_str:
        return "build_artifact"

    # Git
    if ".git" in path_str:
        return "git_metadata"

    # Devin metadata
    if ".devin" in path_str:
        return "devin_metadata"

    # Model artifacts
    if ext in [".tflite", ".espdl", ".onnx", ".pt"]:
        return "model_artifact"

    # Dataset images
    if ext in [".jpg", ".jpeg", ".png"] and "dataset" in path_str:
        return "dataset_image"

    # Documentation
    if ext == ".md":
        return "documentation"

    # Source code
    if ext in [".py", ".h", ".cpp", ".c", ".ino"]:
        return "source_code"

    # Configuration
    if ext in [".json", ".yaml", ".yml", ".toml", ".ini"]:
        return "configuration"

    # Logs
    if ext == ".log":
        return "log_file"

    # Temporary
    if ext in [".tmp", ".temp", ".bak"]:
        return "temporary"

    # Archives
    if ext in [".zip", ".tar", ".gz", ".7z"]:
        return "archive"

    # Calibration data
    if "calibration" in path_str:
        return "calibration_data"

    # Inspection reports
    if "inspection" in path_str:
        return "inspection_report"

    # Phase/task directories
    if "phase" in path_str or "task" in path_str:
        return "experimental_phase"

    # Default
    return "other"

def main():
    print(f"Scanning project directory: {ROOT}")
    print("This may take a few minutes...")

    inventory = scan_directory(ROOT)

    # Write output
    with open(OUTPUT, "w") as f:
        json.dump(inventory, f, indent=2)

    print(f"\nAudit complete!")
    print(f"Total files: {inventory['total_files']}")
    print(f"Total directories: {inventory['total_directories']}")
    print(f"Total size: {inventory['total_size_bytes'] / (1024**3):.2f} GB")
    print(f"\nReport saved to: {OUTPUT}")

    # Print summary
    print("\n=== File Categories ===")
    for category, info in sorted(inventory["files_by_category"].items(), key=lambda x: x[1]["total_size"], reverse=True):
        print(f"{category}: {info['count']} files, {info['total_size'] / (1024**2):.2f} MB")

    print("\n=== Top 10 Largest Directories ===")
    for i, (dirpath, info) in enumerate(list(inventory["directories"].items())[:10]):
        print(f"{i+1}. {dirpath}: {info['size_mb']:.2f} MB")

    print("\n=== Top 10 Largest Files ===")
    for i, file_info in enumerate(inventory["large_files"][:10]):
        print(f"{i+1}. {file_info['path']}: {file_info['size_mb']:.2f} MB")

if __name__ == "__main__":
    main()
