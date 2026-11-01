"""
MobileNetV3-Small Model for Plant Disease Classification
"""

import torch
import torch.nn as nn
from torchvision import models


def create_mobilenet_v3_small(num_classes, pretrained=True):
    """
    Create MobileNetV3-Small model for plant disease classification

    Args:
        num_classes: Number of output classes
        pretrained: Whether to use pretrained weights from ImageNet

    Returns:
        model: MobileNetV3-Small model
    """
    # Load pretrained MobileNetV3-Small
    model = models.mobilenet_v3_small(pretrained=pretrained)

    # Get the number of input features for the classifier
    num_features = model.classifier[0].in_features

    # Replace the classifier with a new one for our number of classes
    model.classifier = nn.Sequential(
        nn.Linear(num_features, 1024),
        nn.Hardswish(inplace=True),
        nn.Dropout(p=0.2),
        nn.Linear(1024, num_classes)
    )

    return model


class MobileNetClassifier(nn.Module):
    """Wrapper for MobileNetV3-Small with custom forward pass"""

    def __init__(self, num_classes, pretrained=True):
        super(MobileNetClassifier, self).__init__()
        self.model = create_mobilenet_v3_small(num_classes, pretrained)
        self.num_classes = num_classes

    def forward(self, x):
        return self.model(x)

    def get_features(self, x):
        """Extract features before the final classifier"""
        # Get features before the classifier
        x = self.model.features(x)
        return x


def count_parameters(model):
    """Count trainable parameters in the model"""
    return sum(p.numel() for p in model.parameters() if p.requires_grad)


def test_model():
    """Test model creation and forward pass"""
    num_classes = 10  # Example number of classes
    model = create_mobilenet_v3_small(num_classes, pretrained=False)

    # Print model info
    print(f"Model: MobileNetV3-Small")
    print(f"Number of classes: {num_classes}")
    print(f"Trainable parameters: {count_parameters(model):,}")

    # Test forward pass
    batch_size = 4
    input_tensor = torch.randn(batch_size, 3, 224, 224)
    output = model(input_tensor)

    print(f"Input shape: {input_tensor.shape}")
    print(f"Output shape: {output.shape}")
    print("Model test passed!")


if __name__ == "__main__":
    test_model()
