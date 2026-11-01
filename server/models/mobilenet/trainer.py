"""
MobileNetV3-Small Training Pipeline
"""

import os
import time
import json
from pathlib import Path
import torch
import torch.nn as nn
import torch.optim as optim
from torch.optim.lr_scheduler import CosineAnnealingLR
from torchvision import models
from tqdm import tqdm

from model import create_mobilenet_v3_small
from dataset import create_dataloaders, verify_dataset_structure


class MobileNetTrainer:
    """Trainer for MobileNetV3-Small plant disease classification"""

    def __init__(self, data_root, num_classes, output_dir, batch_size=32, image_size=224, num_epochs=50, learning_rate=0.001):
        """
        Args:
            data_root: Path to dataset root
            num_classes: Number of disease classes
            output_dir: Directory to save model and logs
            batch_size: Batch size for training
            image_size: Size to resize images to
            num_epochs: Number of training epochs
            learning_rate: Initial learning rate
        """
        self.data_root = Path(data_root)
        self.num_classes = num_classes
        self.output_dir = Path(output_dir)
        self.batch_size = batch_size
        self.image_size = image_size
        self.num_epochs = num_epochs
        self.learning_rate = learning_rate

        # Create output directory
        self.output_dir.mkdir(parents=True, exist_ok=True)

        # Device
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        print(f"Using device: {self.device}")

        # Initialize model
        self.model = create_mobilenet_v3_small(num_classes, pretrained=True)
        self.model = self.model.to(self.device)

        # Loss function
        self.criterion = nn.CrossEntropyLoss()

        # Optimizer
        self.optimizer = optim.Adam(self.model.parameters(), lr=learning_rate, weight_decay=1e-4)

        # Learning rate scheduler
        self.scheduler = CosineAnnealingLR(self.optimizer, T_max=num_epochs)

        # Training history
        self.history = {
            "train_loss": [],
            "train_acc": [],
            "val_loss": [],
            "val_acc": []
        }

    def train_epoch(self, train_loader, epoch):
        """Train for one epoch"""
        self.model.train()
        running_loss = 0.0
        correct = 0
        total = 0

        pbar = tqdm(train_loader, desc=f"Epoch {epoch+1}/{self.num_epochs} [Train]")
        for images, labels in pbar:
            images, labels = images.to(self.device), labels.to(self.device)

            # Zero gradients
            self.optimizer.zero_grad()

            # Forward pass
            outputs = self.model(images)
            loss = self.criterion(outputs, labels)

            # Backward pass
            loss.backward()
            self.optimizer.step()

            # Statistics
            running_loss += loss.item()
            _, predicted = torch.max(outputs.data, 1)
            total += labels.size(0)
            correct += (predicted == labels).sum().item()

            # Update progress bar
            pbar.set_postfix({
                "loss": f"{loss.item():.4f}",
                "acc": f"{100.*correct/total:.2f}%"
            })

        epoch_loss = running_loss / len(train_loader)
        epoch_acc = 100. * correct / total

        return epoch_loss, epoch_acc

    def validate(self, val_loader):
        """Validate the model"""
        self.model.eval()
        running_loss = 0.0
        correct = 0
        total = 0

        with torch.no_grad():
            pbar = tqdm(val_loader, desc="[Validate]")
            for images, labels in pbar:
                images, labels = images.to(self.device), labels.to(self.device)

                # Forward pass
                outputs = self.model(images)
                loss = self.criterion(outputs, labels)

                # Statistics
                running_loss += loss.item()
                _, predicted = torch.max(outputs.data, 1)
                total += labels.size(0)
                correct += (predicted == labels).sum().item()

                # Update progress bar
                pbar.set_postfix({
                    "loss": f"{loss.item():.4f}",
                    "acc": f"{100.*correct/total:.2f}%"
                })

        epoch_loss = running_loss / len(val_loader)
        epoch_acc = 100. * correct / total

        return epoch_loss, epoch_acc

    def train(self, train_loader, val_loader):
        """Full training loop"""
        best_val_acc = 0.0
        best_model_path = None

        print(f"\nStarting training for {self.num_epochs} epochs...")
        print(f"Device: {self.device}")
        print(f"Batch size: {self.batch_size}")
        print(f"Learning rate: {self.learning_rate}\n")

        for epoch in range(self.num_epochs):
            start_time = time.time()

            # Train
            train_loss, train_acc = self.train_epoch(train_loader, epoch)

            # Validate
            val_loss, val_acc = self.validate(val_loader)

            # Update learning rate
            self.scheduler.step()

            # Save history
            self.history["train_loss"].append(train_loss)
            self.history["train_acc"].append(train_acc)
            self.history["val_loss"].append(val_loss)
            self.history["val_acc"].append(val_acc)

            # Print epoch summary
            epoch_time = time.time() - start_time
            print(f"\nEpoch {epoch+1}/{self.num_epochs} - {epoch_time:.2f}s")
            print(f"Train Loss: {train_loss:.4f}, Train Acc: {train_acc:.2f}%")
            print(f"Val Loss: {val_loss:.4f}, Val Acc: {val_acc:.2f}%")
            print(f"Learning Rate: {self.optimizer.param_groups[0]['lr']:.6f}")

            # Save best model
            if val_acc > best_val_acc:
                best_val_acc = val_acc
                best_model_path = self.output_dir / "mobilenet_v3_small_best.pt"
                torch.save({
                    "epoch": epoch,
                    "model_state_dict": self.model.state_dict(),
                    "optimizer_state_dict": self.optimizer.state_dict(),
                    "val_acc": val_acc,
                    "val_loss": val_loss
                }, best_model_path)
                print(f"Saved best model with val_acc: {val_acc:.2f}%")

            # Save checkpoint every 10 epochs
            if (epoch + 1) % 10 == 0:
                checkpoint_path = self.output_dir / f"mobilenet_v3_small_epoch_{epoch+1}.pt"
                torch.save({
                    "epoch": epoch,
                    "model_state_dict": self.model.state_dict(),
                    "optimizer_state_dict": self.optimizer.state_dict(),
                    "scheduler_state_dict": self.scheduler.state_dict(),
                    "val_acc": val_acc,
                    "val_loss": val_loss
                }, checkpoint_path)
                print(f"Saved checkpoint at epoch {epoch+1}")

        print("\nTraining completed!")
        print(f"Best validation accuracy: {best_val_acc:.2f}%")

        # Save final model
        final_model_path = self.output_dir / "mobilenet_v3_small_final.pt"
        torch.save(self.model.state_dict(), final_model_path)
        print(f"Saved final model to {final_model_path}")

        # Save training history
        history_path = self.output_dir / "training_history.json"
        with open(history_path, "w") as f:
            json.dump(self.history, f, indent=2)
        print(f"Saved training history to {history_path}")

        return best_model_path

    def save_class_mapping(self, class_to_idx):
        """Save class name to index mapping"""
        idx_to_class = {idx: class_name for class_name, idx in class_to_idx.items()}
        class_mapping_path = self.output_dir / "class_mapping.json"
        with open(class_mapping_path, "w") as f:
            json.dump(idx_to_class, f, indent=2)
        print(f"Saved class mapping to {class_mapping_path}")


def main():
    """Main training function"""
    # Configuration
    DATA_ROOT = "datasets/classification"
    OUTPUT_DIR = "models"
    NUM_CLASSES = 10  # Update based on your dataset
    BATCH_SIZE = 32
    IMAGE_SIZE = 224
    NUM_EPOCHS = 50
    LEARNING_RATE = 0.001

    # Verify dataset structure
    print("Verifying dataset structure...")
    if not verify_dataset_structure(DATA_ROOT):
        print("Dataset structure verification failed. Please check your dataset.")
        return

    # Create dataloaders
    print("\nCreating dataloaders...")
    train_loader, val_loader, test_loader, class_to_idx = create_dataloaders(
        DATA_ROOT,
        batch_size=BATCH_SIZE,
        image_size=IMAGE_SIZE,
        num_workers=4
    )

    print(f"Number of classes: {len(class_to_idx)}")
    print(f"Class mapping: {class_to_idx}")

    # Update NUM_CLASSES based on actual dataset
    NUM_CLASSES = len(class_to_idx)

    # Create trainer
    trainer = MobileNetTrainer(
        data_root=DATA_ROOT,
        num_classes=NUM_CLASSES,
        output_dir=OUTPUT_DIR,
        batch_size=BATCH_SIZE,
        image_size=IMAGE_SIZE,
        num_epochs=NUM_EPOCHS,
        learning_rate=LEARNING_RATE
    )

    # Save class mapping
    trainer.save_class_mapping(class_to_idx)

    # Train model
    best_model_path = trainer.train(train_loader, val_loader)

    print(f"\nTraining complete. Best model saved to: {best_model_path}")


if __name__ == "__main__":
    main()
