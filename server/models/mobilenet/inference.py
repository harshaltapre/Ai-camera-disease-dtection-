"""
MobileNetV3-Small Inference Service
Performs classification on plant disease images
"""

import torch
import torch.nn as nn
from torchvision import transforms
from PIL import Image
import json
from pathlib import Path

from .model import create_mobilenet_v3_small


class MobileNetInference:
    """Inference service for MobileNetV3-Small"""

    def __init__(self, model_path, class_mapping_path, device=None):
        """
        Args:
            model_path: Path to trained model weights
            class_mapping_path: Path to class mapping JSON
            device: Device to run inference on (cuda/cpu)
        """
        if device is None:
            self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        else:
            self.device = torch.device(device)

        print(f"Loading MobileNet model on {self.device}...")

        # Load class mapping
        with open(class_mapping_path, "r") as f:
            raw_mapping = json.load(f)
        # Convert string keys to integers
        self.idx_to_class = {int(k): v for k, v in raw_mapping.items()}
        self.num_classes = len(self.idx_to_class)

        # Load model
        self.model = create_mobilenet_v3_small(self.num_classes, pretrained=False)
        checkpoint = torch.load(model_path, map_location=self.device)

        # Handle different checkpoint formats
        if "model_state_dict" in checkpoint:
            self.model.load_state_dict(checkpoint["model_state_dict"])
        else:
            self.model.load_state_dict(checkpoint)

        self.model = self.model.to(self.device)
        self.model.eval()

        print(f"Model loaded successfully. Number of classes: {self.num_classes}")

        # Setup transforms
        self.transform = transforms.Compose([
            transforms.Resize((224, 224)),
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
        ])

    def preprocess_image(self, image_path_or_pil):
        """
        Preprocess image for inference

        Args:
            image_path_or_pil: Either file path or PIL Image

        Returns:
            Preprocessed tensor
        """
        if isinstance(image_path_or_pil, str):
            image = Image.open(image_path_or_pil).convert('RGB')
        else:
            image = image_path_or_pil.convert('RGB')

        return self.transform(image).unsqueeze(0)  # Add batch dimension

    def predict(self, image_path_or_pil):
        """
        Run inference on a single image

        Args:
            image_path_or_pil: Either file path or PIL Image

        Returns:
            dict: {
                "class": str,
                "score": float,
                "all_scores": dict
            }
        """
        # Preprocess
        input_tensor = self.preprocess_image(image_path_or_pil)
        input_tensor = input_tensor.to(self.device)

        # Inference
        with torch.no_grad():
            outputs = self.model(input_tensor)
            probabilities = torch.nn.functional.softmax(outputs, dim=1)
            confidence, predicted = torch.max(probabilities, 1)

        # Get class name
        predicted_class = self.idx_to_class[predicted.item()]
        score = confidence.item()

        # Get all class scores
        all_scores = {}
        for idx, prob in enumerate(probabilities[0]):
            class_name = self.idx_to_class[idx]
            all_scores[class_name] = prob.item()

        return {
            "class": predicted_class,
            "score": score,
            "all_scores": all_scores
        }

    def predict_batch(self, image_paths):
        """
        Run inference on multiple images

        Args:
            image_paths: List of image file paths

        Returns:
            List of prediction dictionaries
        """
        results = []
        for image_path in image_paths:
            try:
                result = self.predict(image_path)
                results.append(result)
            except Exception as e:
                print(f"Error processing {image_path}: {e}")
                results.append(None)

        return results


def test_inference():
    """Test inference service"""
    # This is a placeholder - update paths when model is trained
    MODEL_PATH = "models/mobilenet_v3_small_best.pt"
    CLASS_MAPPING_PATH = "models/class_mapping.json"
    TEST_IMAGE = "test_leaf.jpg"

    if not Path(MODEL_PATH).exists():
        print(f"Model not found at {MODEL_PATH}")
        print("Please train the model first using trainer.py")
        return

    # Create inference service
    inference = MobileNetInference(MODEL_PATH, CLASS_MAPPING_PATH)

    # Test prediction
    if Path(TEST_IMAGE).exists():
        result = inference.predict(TEST_IMAGE)
        print(f"\nPrediction result:")
        print(f"Class: {result['class']}")
        print(f"Confidence: {result['score']:.4f}")
        print(f"\nTop 3 classes:")
        sorted_scores = sorted(result['all_scores'].items(), key=lambda x: x[1], reverse=True)
        for class_name, score in sorted_scores[:3]:
            print(f"  {class_name}: {score:.4f}")
    else:
        print(f"Test image not found at {TEST_IMAGE}")


if __name__ == "__main__":
    test_inference()
