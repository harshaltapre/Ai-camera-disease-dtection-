"""
Storage utilities for managing inspection data
"""

import json
import uuid
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, Any
from config import INSPECTIONS_ROOT


class StorageManager:
    """Manages file system storage for inspections"""

    def __init__(self):
        self.inspections_root = INSPECTIONS_ROOT

    def generate_inspection_id(self) -> str:
        """Generate a unique inspection ID"""
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        random_suffix = uuid.uuid4().hex[:6]
        return f"insp_{timestamp}_{random_suffix}"

    def create_inspection_folder(self, inspection_id: str) -> Path:
        """Create folder structure for a new inspection"""
        inspection_path = self.inspections_root / inspection_id
        images_path = inspection_path / "images"
        results_path = inspection_path / "results"

        images_path.mkdir(parents=True, exist_ok=True)
        results_path.mkdir(parents=True, exist_ok=True)

        return inspection_path

    def save_inspection_metadata(
        self,
        inspection_id: str,
        device_id: str,
        capture_mode: str,
        planned_image_count: int
    ) -> None:
        """Save inspection metadata to JSON file"""
        metadata = {
            "inspection_id": inspection_id,
            "device_id": device_id,
            "capture_mode": capture_mode,
            "planned_image_count": planned_image_count,
            "created_at": datetime.utcnow().isoformat() + "Z",
            "status": "created"
        }

        metadata_path = self.inspections_root / inspection_id / "metadata.json"
        with open(metadata_path, 'w') as f:
            json.dump(metadata, f, indent=2)

    def get_inspection_metadata(self, inspection_id: str) -> Optional[Dict[str, Any]]:
        """Load inspection metadata from JSON file"""
        metadata_path = self.inspections_root / inspection_id / "metadata.json"

        if not metadata_path.exists():
            return None

        with open(metadata_path, 'r') as f:
            return json.load(f)

    def update_inspection_status(self, inspection_id: str, status: str) -> None:
        """Update inspection status in metadata"""
        metadata = self.get_inspection_metadata(inspection_id)
        if metadata:
            metadata["status"] = status
            metadata["updated_at"] = datetime.utcnow().isoformat() + "Z"

            metadata_path = self.inspections_root / inspection_id / "metadata.json"
            with open(metadata_path, 'w') as f:
                json.dump(metadata, f, indent=2)

    def save_image(
        self,
        inspection_id: str,
        sequence_number: int,
        image_data: bytes
    ):
        """Save an image to the inspection folder"""
        images_path = self.inspections_root / inspection_id / "images"
        filename = f"{sequence_number:03d}.jpg"
        image_path = images_path / filename

        with open(image_path, 'wb') as f:
            f.write(image_data)

        return image_path, len(image_data)

    def image_exists(self, inspection_id: str, sequence_number: int) -> bool:
        """Check if an image with the given sequence number exists"""
        filename = f"{sequence_number:03d}.jpg"
        image_path = self.inspections_root / inspection_id / "images" / filename
        return image_path.exists()

    def get_image_count(self, inspection_id: str) -> int:
        """Count the number of images in an inspection"""
        images_path = self.inspections_root / inspection_id / "images"
        if not images_path.exists():
            return 0
        return len(list(images_path.glob("*.jpg")))

    def get_all_image_paths(self, inspection_id: str) -> list:
        """Get all image file paths for an inspection"""
        images_path = self.inspections_root / inspection_id / "images"
        if not images_path.exists():
            return []
        return sorted([str(p) for p in images_path.glob("*.jpg")])

    def save_analysis_result(self, inspection_id: str, result: Dict[str, Any]) -> None:
        """Save the final analysis result to JSON file"""
        result_path = self.inspections_root / inspection_id / "results" / "final.json"
        with open(result_path, 'w') as f:
            json.dump(result, f, indent=2)

    def get_analysis_result(self, inspection_id: str) -> Optional[Dict[str, Any]]:
        """Load the final analysis result from JSON file"""
        result_path = self.inspections_root / inspection_id / "results" / "final.json"

        if not result_path.exists():
            return None

        with open(result_path, 'r') as f:
            return json.load(f)

    def inspection_exists(self, inspection_id: str) -> bool:
        """Check if an inspection folder exists"""
        inspection_path = self.inspections_root / inspection_id
        return inspection_path.exists()

    def delete_inspection(self, inspection_id: str) -> bool:
        """Delete an inspection folder and all its contents"""
        inspection_path = self.inspections_root / inspection_id

        if not inspection_path.exists():
            return False

        # Delete all contents
        for item in inspection_path.iterdir():
            if item.is_file():
                item.unlink()
            elif item.is_dir():
                for sub_item in item.iterdir():
                    if sub_item.is_file():
                        sub_item.unlink()
                    elif sub_item.is_dir():
                        for sub_sub_item in sub_item.iterdir():
                            sub_sub_item.unlink()
                        sub_item.rmdir()
                item.rmdir()

        inspection_path.rmdir()
        return True
