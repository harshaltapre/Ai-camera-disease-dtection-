"""
MobileNet Dataset Preparation and Loading
Supports multi-crop plant disease classification
"""

import os
from pathlib import Path
from torch.utils.data import Dataset, DataLoader
from torchvision import transforms
from PIL import Image
import torch


class PlantDiseaseDataset(Dataset):
    """Dataset for plant disease classification"""

    def __init__(self, root_dir, transform=None, class_to_idx=None):
        """
        Args:
            root_dir: Path to dataset root (e.g., 'datasets/classification/train')
            transform: Optional transform to be applied on images
            class_to_idx: Optional dictionary mapping class names to indices
        """
        self.root_dir = Path(root_dir)
        self.transform = transform

        # Get all class folders
        self.classes = sorted([d.name for d in self.root_dir.iterdir() if d.is_dir()])

        if class_to_idx:
            self.class_to_idx = class_to_idx
        else:
            self.class_to_idx = {cls_name: idx for idx, cls_name in enumerate(self.classes)}

        # Collect all image paths and labels
        self.samples = []
        for class_name in self.classes:
            class_dir = self.root_dir / class_name
            if not class_dir.exists():
                print(f"Warning: Class directory not found: {class_dir}")
                continue

            for img_path in class_dir.glob("*.jpg"):
                self.samples.append((str(img_path), self.class_to_idx[class_name]))
            for img_path in class_dir.glob("*.jpeg"):
                self.samples.append((str(img_path), self.class_to_idx[class_name]))
            for img_path in class_dir.glob("*.png"):
                self.samples.append((str(img_path), self.class_to_idx[class_name]))

        print(f"Loaded {len(self.samples)} images from {len(self.classes)} classes")
        print(f"Classes: {self.classes}")

    def __len__(self):
        return len(self.samples)

    def __getitem__(self, idx):
        img_path, label = self.samples[idx]

        # Load image
        image = Image.open(img_path).convert('RGB')

        # Apply transforms
        if self.transform:
            image = self.transform(image)

        return image, label


def get_data_transforms(image_size=224):
    """
    Get data transforms for training, validation, and testing
    """
    # Training transforms with augmentation
    train_transform = transforms.Compose([
        transforms.Resize((image_size, image_size)),
        transforms.RandomHorizontalFlip(p=0.5),
        transforms.RandomRotation(degrees=15),
        transforms.ColorJitter(brightness=0.2, contrast=0.2, saturation=0.2),
        transforms.ToTensor(),
        transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
    ])

    # Validation/test transforms (no augmentation)
    val_transform = transforms.Compose([
        transforms.Resize((image_size, image_size)),
        transforms.ToTensor(),
        transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
    ])

    return train_transform, val_transform


def create_dataloaders(data_root, batch_size=32, image_size=224, num_workers=4):
    """
    Create train, validation, and test dataloaders

    Args:
        data_root: Root directory containing train/val/test folders
        batch_size: Batch size for dataloaders
        image_size: Size to resize images to
        num_workers: Number of worker processes for data loading

    Returns:
        train_loader, val_loader, test_loader, class_to_idx
    """
    data_root = Path(data_root)

    # Get transforms
    train_transform, val_transform = get_data_transforms(image_size)

    # Create datasets
    train_dir = data_root / "train"
    val_dir = data_root / "validation"
    test_dir = data_root / "test"

    train_dataset = PlantDiseaseDataset(train_dir, transform=train_transform)
    val_dataset = PlantDiseaseDataset(val_dir, transform=val_transform, class_to_idx=train_dataset.class_to_idx)
    test_dataset = PlantDiseaseDataset(test_dir, transform=val_transform, class_to_idx=train_dataset.class_to_idx)

    # Create dataloaders
    train_loader = DataLoader(
        train_dataset,
        batch_size=batch_size,
        shuffle=True,
        num_workers=num_workers,
        pin_memory=True if torch.cuda.is_available() else False
    )

    val_loader = DataLoader(
        val_dataset,
        batch_size=batch_size,
        shuffle=False,
        num_workers=num_workers,
        pin_memory=True if torch.cuda.is_available() else False
    )

    test_loader = DataLoader(
        test_dataset,
        batch_size=batch_size,
        shuffle=False,
        num_workers=num_workers,
        pin_memory=True if torch.cuda.is_available() else False
    )

    return train_loader, val_loader, test_loader, train_dataset.class_to_idx


def verify_dataset_structure(data_root):
    """
    Verify that the dataset has the correct structure
    """
    data_root = Path(data_root)

    required_dirs = ["train", "validation", "test"]
    for dir_name in required_dirs:
        dir_path = data_root / dir_name
        if not dir_path.exists():
            print(f"Error: Required directory not found: {dir_path}")
            return False

        # Check for class folders
        class_dirs = [d for d in dir_path.iterdir() if d.is_dir()]
        if len(class_dirs) == 0:
            print(f"Warning: No class folders found in {dir_path}")
        else:
            print(f"{dir_name}: {len(class_dirs)} classes")

    return True
