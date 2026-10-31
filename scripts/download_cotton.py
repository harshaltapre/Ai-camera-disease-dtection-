"""
Download Cotton dataset using huggingface_hub
"""

from huggingface_hub import snapshot_download
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.parent
DATASETS_DIR = PROJECT_ROOT / "datasets" / "raw"
COTTON_DIR = DATASETS_DIR / "cotton"

DATASETS_DIR.mkdir(parents=True, exist_ok=True)

print("Downloading Cotton dataset from Hugging Face...")
print(f"Target directory: {COTTON_DIR}")

try:
    snapshot_download(
        repo_id="Project-AgML/cotton_leaf_disease_classification",
        repo_type="dataset",
        local_dir=str(COTTON_DIR),
        local_dir_use_symlinks=False
    )
    print("✅ Cotton dataset downloaded successfully")
except Exception as e:
    print(f"❌ Error: {e}")
    import traceback
    traceback.print_exc()
