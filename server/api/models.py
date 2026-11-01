"""
Pydantic models for API request/response validation
"""

from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime


# Request Models

class InspectionStartRequest(BaseModel):
    device_id: str = Field(..., description="Unique device identifier")
    capture_mode: str = Field(..., description="Capture mode: 'manual' or 'sequence'")
    planned_image_count: int = Field(..., ge=1, le=10, description="Number of images in inspection (1-10)")


class AnalysisRequest(BaseModel):
    image_count: int = Field(..., ge=1, description="Number of images uploaded for analysis")


# Response Models

class ServerConfig(BaseModel):
    max_image_size_mb: int
    allowed_formats: List[str]
    upload_timeout_seconds: int


class InspectionStartResponse(BaseModel):
    inspection_id: str
    status: str
    server_config: ServerConfig
    timestamp: str


class ImageUploadResponse(BaseModel):
    inspection_id: str
    image_id: str
    sequence_number: int
    status: str
    size_bytes: int
    timestamp: str


class AnalysisTriggerResponse(BaseModel):
    inspection_id: str
    status: str
    estimated_duration_seconds: int
    timestamp: str


class AnalysisStatusResponse(BaseModel):
    inspection_id: str
    status: str
    current_stage: Optional[str] = None
    progress_percent: Optional[int] = None
    images_processed: Optional[int] = None
    total_images: Optional[int] = None
    error: Optional[str] = None
    error_message: Optional[str] = None
    timestamp: str


class MobileNetPrediction(BaseModel):
    sequence: int
    class_name: str
    score: float


class MobileNetOutput(BaseModel):
    predictions: List[MobileNetPrediction]
    model_version: str
    all_average_scores: Optional[Dict[str, float]] = None
    individual_results: Optional[List[Dict[str, Any]]] = None


class YOLODetection(BaseModel):
    class_name: str
    bbox: List[int]  # [x1, y1, x2, y2]
    score: float


class YOLOImageDetections(BaseModel):
    sequence: int
    objects: List[YOLODetection]


class YOLOOutput(BaseModel):
    detections: List[YOLOImageDetections]
    model_version: str


class GeminiOutput(BaseModel):
    disease: Optional[str] = None
    confidence: Optional[str] = None
    symptoms: Optional[str] = None
    precautions: Optional[str] = None
    available: bool
    error: Optional[str] = None


class ModelOutputs(BaseModel):
    mobilenet: Optional[MobileNetOutput] = None
    yolo: Optional[YOLOOutput] = None
    gemini: Optional[GeminiOutput] = None


class ImageCounts(BaseModel):
    received: int
    accepted: int
    rejected: int


class ConfidenceInfo(BaseModel):
    mobilenet_avg: Optional[float] = None
    yolo_detections: Optional[int] = None


class InspectionResultResponse(BaseModel):
    inspection_id: str
    device_id: str
    timestamp: str
    crop: str
    likely_disease: str
    status: str  # AGREED, PARTIAL_AGREEMENT, DISAGREEMENT, UNCERTAIN, INCOMPLETE
    confidence: Optional[ConfidenceInfo] = None
    images: ImageCounts
    model_outputs: ModelOutputs
    evidence_summary: str
    image_quality_warnings: List[str]
    recommended_action: str
    processing_duration_seconds: int


class HealthResponse(BaseModel):
    status: str
    server_version: str
    timestamp: str


class ErrorResponse(BaseModel):
    error: str
    message: str
    details: Optional[Dict[str, Any]] = None
