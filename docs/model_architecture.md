# Model Architecture - Plant Disease Identification System

## Overview

This document describes the AI model architecture for the Plant Disease Identification System, including the three independent models (MobileNetV3, YOLOv5, and Gemini Vision) and the comparison engine that aggregates their outputs.

## Reference Project Model

**Original Aislyn Model:** YOLOv5
- Purpose: Object detection for disease symptoms
- Training: Custom-trained on plant disease dataset
- Inference: GPU-accelerated on computer
- Output: Bounding boxes with class labels and confidence scores

**Limitations of Single-Model Approach:**
- No independent validation
- No classification of overall crop/disease
- No uncertainty handling
- No multi-view aggregation

## Our Multi-Model Architecture

### Model 1: MobileNetV3-Small (Classification)

**Purpose:** Image-level classification of crop and disease

**Architecture:**
- Base model: MobileNetV3-Small (pre-trained on ImageNet)
- Modified final layer: Custom output classes for crop-disease combinations
- Input size: 224x224 RGB
- Output: Softmax probabilities for each class

**Why MobileNetV3-Small:**
- Lightweight (~2.5M parameters)
- Fast inference on CPU/GPU
- Good accuracy for image classification
- Suitable for edge deployment (future)

**Classes (Example):**
```
tomato_healthy
tomato_early_blight
tomato_late_blight
potato_healthy
potato_early_blight
grape_healthy
grape_black_rot
cotton_healthy
cotton_leaf_spot
```

**Output Format:**
```json
{
  "sequence": 1,
  "class": "tomato_early_blight",
  "score": 0.92
}
```

**Training Pipeline:**
- Dataset: Organized by class folders
- Augmentation: Rotation, flip, color jitter, random crop
- Loss: Cross-entropy
- Optimizer: Adam
- Learning rate: 0.001 with cosine annealing
- Batch size: 32
- Epochs: 50 (with early stopping)

**Evaluation Metrics:**
- Overall accuracy
- Per-class precision, recall, F1
- Confusion matrix

### Model 2: YOLOv5 (Detection)

**Purpose:** Object detection for disease symptom localization

**Architecture:**
- Base model: YOLOv5n (nano) or YOLOv5s (small)
- Input size: 640x640 RGB
- Output: Bounding boxes with class labels and confidence scores

**Why YOLOv5:**
- State-of-the-art object detection
- Fast inference
- Good balance of speed and accuracy
- Matches reference project approach
- Wide community support

**Classes (Example):**
```
early_blight_spot
late_blight_lesion
powdery_mildew
leaf_rust
healthy_leaf
```

**Output Format:**
```json
{
  "sequence": 1,
  "objects": [
    {
      "class": "early_blight_spot",
      "bbox": [100, 150, 200, 250],
      "score": 0.88
    }
  ]
}
```

**Training Pipeline:**
- Dataset: YOLO format (images + labels)
- Annotation: Bounding boxes in YOLO format (class, x_center, y_center, width, height)
- Augmentation: Mosaic, mixup, HSV augmentation
- Loss: CIoU loss + objectness loss + class loss
- Optimizer: SGD with momentum
- Learning rate: 0.01 with step decay
- Batch size: 16
- Epochs: 100

**Evaluation Metrics:**
- mAP@0.5 (mean Average Precision at IoU 0.5)
- mAP@0.5:0.95
- Per-class precision, recall
- F1 score

### Model 3: Gemini Vision API (Assessment)

**Purpose:** Independent visual assessment using large vision-language model

**Architecture:**
- Model: Gemini Pro Vision (Google's multimodal model)
- Input: Multiple JPEG images (up to 5)
- Output: Structured JSON assessment

**Why Gemini Vision:**
- Independent model (not trained on our data)
- Strong visual understanding
- Can provide explanations
- Handles uncertainty well
- Can assess multiple images together

**Prompt Strategy:**
```
Analyze these plant leaf images and provide:
1. Crop type (if identifiable)
2. Visible disease symptoms
3. Likely disease (if symptoms match known patterns)
4. Confidence level (high/medium/low/uncertain)
5. Alternative explanations
6. Evidence summary

Return as JSON with fields: crop, disease, confidence, explanation, alternatives.
If evidence is insufficient, set confidence to "uncertain".
```

**Output Format:**
```json
{
  "crop": "tomato",
  "disease": "early_blight",
  "confidence": "high",
  "explanation": "Multiple dark lesions with characteristic concentric rings...",
  "alternatives": ["late_blight", "septoria_leaf_spot"],
  "available": true
}
```

**Advantages:**
- Independent validation
- Can explain reasoning
- Handles ambiguous cases
- No training required
- Always up-to-date with Google's model

**Limitations:**
- API latency (slower than local models)
- API cost per request
- Requires internet connection
- Cannot be fine-tuned on custom data

## Comparison Engine

### Purpose

Aggregate outputs from three independent models and generate a transparent final assessment.

### Input Data

For each inspection:
- MobileNet predictions: List of (sequence, class, score) for each image
- YOLO detections: List of (sequence, objects) for each image
- Gemini assessment: Single inspection-level result
- Image quality metrics: Blur, lighting, coverage

### Aggregation Strategy

1. **Crop Identity Consensus**
   - Collect crop predictions from MobileNet (per image)
   - Collect crop assessment from Gemini
   - Determine dominant crop
   - If disagreement, flag as "unknown"

2. **Disease Prediction Aggregation**
   - Collect disease predictions from MobileNet (per image)
   - Collect disease assessments from YOLO (via detected classes)
   - Collect disease assessment from Gemini
   - Group by disease class
   - Count supporting evidence per disease

3. **Cross-Model Comparison**
   - Compare MobileNet disease predictions across images
   - Compare YOLO detections with MobileNet classifications
   - Compare Gemini assessment with local models
   - Identify agreements and disagreements

4. **Confidence Assessment**
   - Average MobileNet confidence across images
   - Count YOLO detections
   - Consider Gemini confidence level
   - Weight models based on reliability

### Consensus Status Logic

**AGREED:**
- All three models agree on crop and disease
- MobileNet average confidence > 0.8
- Gemini confidence = "high"
- YOLO detections support the diagnosis

**PARTIAL_AGREEMENT:**
- Two models agree, one disagrees
- Or all agree but confidence < 0.8
- Disagreement is minor (e.g., specific vs general disease)

**DISAGREEMENT:**
- Models produce significantly different diagnoses
- No clear majority
- Conflicting evidence

**UNCERTAIN:**
- Low confidence across models
- Conflicting predictions within same model
- Insufficient image quality
- Insufficient number of views

**INCOMPLETE:**
- One or more models failed
- Too few valid images (< 3)
- Model outputs missing

### Final Result Generation

```json
{
  "inspection_id": "insp_20241030_143052_abc123",
  "crop": "tomato",
  "likely_disease": "early_blight",
  "status": "AGREED",
  "confidence": {
    "mobilenet_avg": 0.92,
    "yolo_detections": 3,
    "gemini_confidence": "high"
  },
  "images": {
    "received": 5,
    "accepted": 5,
    "rejected": 0
  },
  "model_outputs": {
    "mobilenet": [...],
    "yolo": [...],
    "gemini": {...}
  },
  "evidence_summary": "All 5 images show consistent early blight symptoms. MobileNet predicts early blight with 0.92 average confidence. YOLO detected 3 symptom regions. Gemini independently confirms early blight diagnosis.",
  "image_quality_warnings": [],
  "recommended_action": "Apply fungicide treatment and monitor progression",
  "processing_duration_seconds": 28
}
```

## Model Execution Order

### Sequential Execution (Initial Implementation)

1. Image validation (quality check)
2. MobileNet on each image (CPU/GPU)
3. YOLO on each image (CPU/GPU)
4. Gemini on image set (API call)
5. Comparison engine
6. Result generation

**Rationale:** Simpler debugging, predictable resource usage

### Parallel Execution (Future Optimization)

1. Image validation
2. Parallel: MobileNet + YOLO on images
3. Sequential: Gemini (after local models complete)
4. Comparison engine
5. Result generation

**Rationale:** Faster total processing, better resource utilization

## Model Independence Principle

**Critical Design Principle:** Never average uncalibrated confidence scores from different model families.

**Why:**
- MobileNet outputs softmax probabilities (calibrated)
- YOLO outputs objectness scores (not calibrated with MobileNet)
- Gemini outputs qualitative confidence (not numeric)
- Different models have different confidence scales

**Correct Approach:**
- Preserve each model's output separately
- Use qualitative comparison (agreement/disagreement)
- Let comparison engine build consensus
- Report uncertainty when models disagree

## Model Versioning

Each model output includes version information:

```json
"mobilenet": {
  "predictions": [...],
  "model_version": "mobilenet_v3_small_v1.0",
  "training_date": "2024-10-30"
},
"yolo": {
  "detections": [...],
  "model_version": "yolov5n_v1.0",
  "training_date": "2024-10-30"
},
"gemini": {
  "assessment": {...},
  "model_version": "gemini-pro-vision",
  "api_date": "2024-10-30"
}
```

## Model Failures

### Handling Model Unavailability

**MobileNet Failure:**
- Log error
- Mark mobilenet output as unavailable
- Continue with YOLO and Gemini
- Flag result as PARTIAL or UNCERTAIN

**YOLO Failure:**
- Log error
- Mark yolo output as unavailable
- Continue with MobileNet and Gemini
- Flag result as PARTIAL or UNCERTAIN

**Gemini Failure:**
- Log error (without exposing API key)
- Mark gemini output as unavailable
- Continue with MobileNet and YOLO
- Flag result as PARTIAL (if local models agree)

**All Models Fail:**
- Log critical error
- Return INCOMPLETE status
- Recommend recapture or manual review

## Performance Targets

### Inference Time (Per Inspection, 5 Images)

- Image validation: < 5 seconds
- MobileNet: < 15 seconds (3 seconds per image)
- YOLO: < 20 seconds (4 seconds per image)
- Gemini: < 60 seconds (API call)
- Comparison engine: < 5 seconds
- **Total target: < 2 minutes**

### Resource Usage

- Memory: < 4 GB (all models loaded)
- CPU: < 80% utilization during inference
- GPU: < 90% utilization (if available)

## Model Training Requirements

### MobileNet Training

- Dataset: 5,000+ images per class (minimum)
- Split: 70% train, 15% validation, 15% test
- Hardware: GPU recommended (RTX 3060 or better)
- Training time: 2-4 hours on GPU

### YOLO Training

- Dataset: 3,000+ annotated images
- Annotations: Bounding boxes in YOLO format
- Hardware: GPU recommended (RTX 3060 or better)
- Training time: 4-8 hours on GPU

### Gemini Training

- No training required (pre-trained by Google)
- Prompt engineering required
- API quota required

## Model Storage

- MobileNet model: ~10 MB
- YOLO model: ~15 MB (YOLOv5n)
- Total model storage: ~25 MB

## Future Improvements

### Model Ensembling
- Add ensemble of multiple MobileNet checkpoints
- Add ensemble of multiple YOLO checkpoints
- Weight voting based on validation performance

### Model Fine-Tuning
- Fine-tune MobileNet on plant-specific dataset
- Fine-tune YOLO on disease-specific dataset
- Domain adaptation for different lighting conditions

### Active Learning
- Collect uncertain cases for manual labeling
- Retrain models with new data
- Continuous improvement loop

### Model Compression
- Quantize models for edge deployment
- Prune redundant connections
- Optimize for ESP32-S3 inference (future)
