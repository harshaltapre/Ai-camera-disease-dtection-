"""
MobileNetV3-Small Evaluation Script
Evaluates trained model on test set and generates metrics
"""

import torch
import torch.nn as nn
from sklearn.metrics import confusion_matrix, classification_report
import seaborn as sns
import matplotlib.pyplot as plt
import json
import numpy as np
from pathlib import Path

from model import create_mobilenet_v3_small
from dataset import create_dataloaders


def evaluate_model(model, test_loader, device, class_to_idx):
    """
    Evaluate model on test set

    Args:
        model: Trained model
        test_loader: Test data loader
        device: Device to run on
        class_to_idx: Class name to index mapping

    Returns:
        accuracy, confusion matrix, classification report
    """
    model.eval()
    all_preds = []
    all_labels = []

    idx_to_class = {idx: class_name for class_name, idx in class_to_idx.items()}
    class_names = [idx_to_class[i] for i in range(len(class_to_idx))]

    with torch.no_grad():
        for images, labels in test_loader:
            images, labels = images.to(device), labels.to(device)

            outputs = model(images)
            _, predicted = torch.max(outputs, 1)

            all_preds.extend(predicted.cpu().numpy())
            all_labels.extend(labels.cpu().numpy())

    # Calculate accuracy
    accuracy = 100. * np.mean(np.array(all_preds) == np.array(all_labels))

    # Confusion matrix
    cm = confusion_matrix(all_labels, all_preds)

    # Classification report
    report = classification_report(
        all_labels,
        all_preds,
        target_names=class_names,
        output_dict=True
    )

    return accuracy, cm, report, class_names


def plot_confusion_matrix(cm, class_names, output_path):
    """Plot and save confusion matrix"""
    plt.figure(figsize=(10, 8))
    sns.heatmap(cm, annot=True, fmt='d', cmap='Blues', xticklabels=class_names, yticklabels=class_names)
    plt.title('Confusion Matrix')
    plt.ylabel('True Label')
    plt.xlabel('Predicted Label')
    plt.tight_layout()
    plt.savefig(output_path)
    print(f"Confusion matrix saved to {output_path}")
    plt.close()


def save_evaluation_results(accuracy, report, output_path):
    """Save evaluation results to JSON"""
    results = {
        "accuracy": accuracy,
        "per_class_metrics": report
    }

    with open(output_path, "w") as f:
        json.dump(results, f, indent=2)

    print(f"Evaluation results saved to {output_path}")


def main():
    """Main evaluation function"""
    # Configuration
    DATA_ROOT = "datasets/classification"
    MODEL_PATH = "models/mobilenet_v3_small_best.pt"
    OUTPUT_DIR = "models"

    # Device
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Using device: {device}")

    # Load test data
    print("Loading test data...")
    _, _, test_loader, class_to_idx = create_dataloaders(
        DATA_ROOT,
        batch_size=32,
        image_size=224,
        num_workers=4
    )

    num_classes = len(class_to_idx)

    # Load model
    print(f"Loading model from {MODEL_PATH}...")
    model = create_mobilenet_v3_small(num_classes, pretrained=False)
    checkpoint = torch.load(MODEL_PATH, map_location=device)

    if "model_state_dict" in checkpoint:
        model.load_state_dict(checkpoint["model_state_dict"])
    else:
        model.load_state_dict(checkpoint)

    model = model.to(device)
    model.eval()

    # Evaluate
    print("Evaluating model on test set...")
    accuracy, cm, report, class_names = evaluate_model(model, test_loader, device, class_to_idx)

    print(f"\nTest Accuracy: {accuracy:.2f}%")

    # Print per-class metrics
    print("\nPer-class metrics:")
    for class_name in class_names:
        if class_name in report:
            metrics = report[class_name]
            print(f"{class_name}:")
            print(f"  Precision: {metrics['precision']:.4f}")
            print(f"  Recall: {metrics['recall']:.4f}")
            print(f"  F1-score: {metrics['f1-score']:.4f}")

    # Save confusion matrix plot
    cm_path = Path(OUTPUT_DIR) / "confusion_matrix.png"
    plot_confusion_matrix(cm, class_names, cm_path)

    # Save evaluation results
    results_path = Path(OUTPUT_DIR) / "evaluation_results.json"
    save_evaluation_results(accuracy, report, results_path)

    print("\nEvaluation complete!")


if __name__ == "__main__":
    main()
