"""
FastAPI routes for the Plant Disease Identification System
"""

import logging
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form
from fastapi.security import HTTPAuthorizationCredentials
import sys
from pathlib import Path

# Add parent directory to path for model imports
sys.path.append(str(Path(__file__).parent.parent.parent))

from api.models import (
    InspectionStartRequest,
    InspectionStartResponse,
    ImageUploadResponse,
    AnalysisRequest,
    AnalysisTriggerResponse,
    AnalysisStatusResponse,
    InspectionResultResponse,
    HealthResponse,
    ErrorResponse,
    ServerConfig
)
from utils.storage import StorageManager
from utils.auth import verify_device_token
from config import (
    MAX_IMAGE_SIZE_BYTES,
    UPLOAD_TIMEOUT_SECONDS,
    MAX_ANALYSIS_DURATION_SECONDS,
    MOBILENET_MODEL_PATH,
    CLASS_MAPPING_PATH
)

# Import MobileNet inference
try:
    from server.models.mobilenet.inference import MobileNetInference
    MOBILENET_AVAILABLE = True
    logger = logging.getLogger(__name__)
    logger.info("MobileNet inference module loaded successfully")
except ImportError as e:
    MOBILENET_AVAILABLE = False
    logger = logging.getLogger(__name__)
    logger.warning(f"MobileNet inference module not available: {e}")

# Import Gemini analysis
try:
    from server.models.gemini.gemini_analysis import GeminiAnalysis
    GEMINI_AVAILABLE = True
    logger.info("Gemini analysis module loaded successfully")
except ImportError as e:
    GEMINI_AVAILABLE = False
    logger.warning(f"Gemini analysis module not available: {e}")

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Create router
router = APIRouter()

# Initialize storage manager
storage = StorageManager()

# Initialize MobileNet inference service
mobilenet_inference = None
if MOBILENET_AVAILABLE:
    try:
        if Path(MOBILENET_MODEL_PATH).exists() and Path(CLASS_MAPPING_PATH).exists():
            mobilenet_inference = MobileNetInference(
                MOBILENET_MODEL_PATH,
                CLASS_MAPPING_PATH,
                device="cpu"
            )
            logger.info("MobileNet inference service initialized successfully")
        else:
            logger.warning(f"Model or class mapping not found: {MOBILENET_MODEL_PATH}, {CLASS_MAPPING_PATH}")
    except Exception as e:
        logger.error(f"Failed to initialize MobileNet inference: {e}")
        MOBILENET_AVAILABLE = False

# Initialize Gemini analysis service
gemini_analysis = None
if GEMINI_AVAILABLE:
    try:
        gemini_analysis = GeminiAnalysis()
        if gemini_analysis.available:
            logger.info("Gemini analysis service initialized successfully")
        else:
            logger.warning("Gemini API key not configured")
            GEMINI_AVAILABLE = False
    except Exception as e:
        logger.error(f"Failed to initialize Gemini analysis: {e}")
        GEMINI_AVAILABLE = False

# In-memory storage for analysis status (placeholder - would use database in production)
analysis_status = {}


@router.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint"""
    return HealthResponse(
        status="healthy",
        server_version="1.0.0",
        timestamp=datetime.utcnow().isoformat() + "Z"
    )


@router.post("/inspection/start", response_model=InspectionStartResponse, status_code=status.HTTP_201_CREATED)
async def start_inspection(
    request: InspectionStartRequest,
    credentials: HTTPAuthorizationCredentials = Depends(verify_device_token)
):
    """
    Create a new inspection session

    Args:
        request: Inspection start request with device_id, capture_mode, planned_image_count
        credentials: Device authentication token

    Returns:
        Inspection ID and server configuration
    """
    try:
        logger.info(f"Starting inspection for device {request.device_id}, mode: {request.capture_mode}")

        # Validate capture mode
        if request.capture_mode not in ["manual", "sequence"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="capture_mode must be 'manual' or 'sequence'"
            )

        # Generate inspection ID
        inspection_id = storage.generate_inspection_id()

        # Create inspection folder structure
        storage.create_inspection_folder(inspection_id)

        # Save metadata
        storage.save_inspection_metadata(
            inspection_id=inspection_id,
            device_id=request.device_id,
            capture_mode=request.capture_mode,
            planned_image_count=request.planned_image_count
        )

        # Initialize analysis status
        analysis_status[inspection_id] = {
            "status": "created",
            "current_stage": None,
            "progress_percent": 0,
            "images_processed": 0,
            "total_images": request.planned_image_count,
            "error": None
        }

        logger.info(f"Inspection {inspection_id} created successfully")

        return InspectionStartResponse(
            inspection_id=inspection_id,
            status="created",
            server_config=ServerConfig(
                max_image_size_mb=MAX_IMAGE_SIZE_BYTES // (1024 * 1024),
                allowed_formats=["image/jpeg"],
                upload_timeout_seconds=UPLOAD_TIMEOUT_SECONDS
            ),
            timestamp=datetime.utcnow().isoformat() + "Z"
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error starting inspection: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error"
        )


@router.post("/inspection/{inspection_id}/image", response_model=ImageUploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_image(
    inspection_id: str,
    image: UploadFile = File(...),
    sequence_number: int = Form(...),
    capture_mode: str = Form(...),
    credentials: HTTPAuthorizationCredentials = Depends(verify_device_token)
):
    """
    Upload a single image to an inspection

    Args:
        inspection_id: Inspection ID
        image: JPEG image file
        sequence_number: Image sequence number (1-based)
        capture_mode: Capture mode ('manual' or 'sequence')
        credentials: Device authentication token

    Returns:
        Upload confirmation with image details
    """
    try:
        logger.info(f"Uploading image {sequence_number} for inspection {inspection_id}")

        # Verify inspection exists
        if not storage.inspection_exists(inspection_id):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Inspection ID does not exist"
            )

        # Validate image format
        if image.content_type != "image/jpeg":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Only JPEG images are allowed"
            )

        # Read image data
        image_data = await image.read()

        # Validate image size
        if len(image_data) > MAX_IMAGE_SIZE_BYTES:
            raise HTTPException(
                status_code=status.HTTP_413_PAYLOAD_TOO_LARGE,
                detail=f"Image exceeds maximum size of {MAX_IMAGE_SIZE_BYTES // (1024 * 1024)}MB"
            )

        # Check for duplicate sequence number
        if storage.image_exists(inspection_id, sequence_number):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Sequence number {sequence_number} already exists for this inspection"
            )

        # Save image
        image_path, size_bytes = storage.save_image(inspection_id, sequence_number, image_data)

        logger.info(f"Image {sequence_number} saved successfully, size: {size_bytes} bytes")

        return ImageUploadResponse(
            inspection_id=inspection_id,
            image_id=f"img_{sequence_number:03d}",
            sequence_number=sequence_number,
            status="uploaded",
            size_bytes=size_bytes,
            timestamp=datetime.utcnow().isoformat() + "Z"
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error uploading image: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error"
        )


@router.post("/inspection/{inspection_id}/analyze", response_model=AnalysisTriggerResponse, status_code=status.HTTP_202_ACCEPTED)
async def trigger_analysis(
    inspection_id: str,
    request: AnalysisRequest,
    credentials: HTTPAuthorizationCredentials = Depends(verify_device_token)
):
    """
    Trigger AI analysis for an inspection

    Args:
        inspection_id: Inspection ID
        request: Analysis request with image count
        credentials: Device authentication token

    Returns:
        Analysis trigger confirmation
    """
    try:
        logger.info(f"Triggering analysis for inspection {inspection_id}")

        # Verify inspection exists
        if not storage.inspection_exists(inspection_id):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Inspection ID does not exist"
            )

        # Check if already analyzed
        if storage.get_analysis_result(inspection_id) is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This inspection has already been analyzed"
            )

        # Validate image count
        actual_image_count = storage.get_image_count(inspection_id)
        if actual_image_count == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="At least 1 image is required for analysis"
            )

        if request.image_count != actual_image_count:
            logger.warning(
                f"Image count mismatch: reported {request.image_count}, actual {actual_image_count}"
            )

        # Update inspection status
        storage.update_inspection_status(inspection_id, "analyzing")

        # Update analysis status
        analysis_status[inspection_id] = {
            "status": "analyzing",
            "current_stage": "validating",
            "progress_percent": 0,
            "images_processed": 0,
            "total_images": actual_image_count,
            "error": None
        }

        # Run actual MobileNet inference
        _create_actual_result(inspection_id, actual_image_count)

        logger.info(f"Analysis triggered for inspection {inspection_id}")

        return AnalysisTriggerResponse(
            inspection_id=inspection_id,
            status="analyzing",
            estimated_duration_seconds=MAX_ANALYSIS_DURATION_SECONDS,
            timestamp=datetime.utcnow().isoformat() + "Z"
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error triggering analysis: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error"
        )


def _create_actual_result(inspection_id: str, image_count: int):
    """
    Create actual analysis result using MobileNet and Gemini inference
    """
    metadata = storage.get_inspection_metadata(inspection_id)
    
    # Get all image paths for this inspection
    image_paths = storage.get_all_image_paths(inspection_id)
    
    if not image_paths:
        logger.error(f"No images found for inspection {inspection_id}")
        return
    
    # Run MobileNet inference on all images
    mobilenet_results = []
    if mobilenet_inference:
        try:
            logger.info(f"Running MobileNet inference on {len(image_paths)} images")
            mobilenet_results = mobilenet_inference.predict_batch(image_paths)
            logger.info(f"MobileNet inference completed for {len(mobilenet_results)} images")
        except Exception as e:
            logger.error(f"MobileNet inference failed: {e}")
            mobilenet_results = None
    else:
        logger.warning("MobileNet inference not available, using placeholder")
    
    # Run Gemini analysis on first image (representative)
    gemini_result = None
    if gemini_analysis and gemini_analysis.available and len(image_paths) > 0:
        try:
            logger.info(f"Running Gemini analysis on representative image")
            gemini_result = gemini_analysis.analyze_cotton_leaf(image_paths[0], "cotton")
            if gemini_result:
                logger.info(f"Gemini analysis completed: {gemini_result.get('disease', 'unknown')}")
            else:
                logger.warning("Gemini analysis returned None")
        except Exception as e:
            logger.error(f"Gemini analysis failed: {e}")
            gemini_result = None
    
    # Aggregate results across multiple images
    if mobilenet_results and all(r is not None for r in mobilenet_results):
        # Average confidence for each class across all images
        class_scores = {}
        for result in mobilenet_results:
            for class_name, score in result["all_scores"].items():
                if class_name not in class_scores:
                    class_scores[class_name] = []
                class_scores[class_name].append(score)
        
        # Calculate average scores
        avg_scores = {k: sum(v)/len(v) for k, v in class_scores.items()}
        
        # Get predicted class (highest average score)
        predicted_class = max(avg_scores, key=avg_scores.get)
        avg_confidence = avg_scores[predicted_class]
        
        # Determine overall status
        if avg_confidence > 0.7:
            status = "HIGH_CONFIDENCE"
        elif avg_confidence > 0.5:
            status = "MODERATE_CONFIDENCE"
        else:
            status = "LOW_CONFIDENCE"
        
        # Convert individual results to predictions format
        predictions = []
        for i, result in enumerate(mobilenet_results, 1):
            predictions.append({
                "sequence": i,
                "class_name": result["class"],
                "score": result["score"]
            })

        # Prepare Gemini output
        gemini_output = None
        if gemini_result:
            gemini_output = {
                "disease": gemini_result.get("disease", "unknown"),
                "confidence": gemini_result.get("confidence", "unknown"),
                "symptoms": gemini_result.get("symptoms", ""),
                "precautions": gemini_result.get("precautions", ""),
                "available": True
            }
        else:
            gemini_output = {
                "available": GEMINI_AVAILABLE,
                "error": "Gemini analysis failed or not configured"
            }

        actual_result = {
            "inspection_id": inspection_id,
            "device_id": metadata.get("device_id", "unknown"),
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "crop": "cotton",
            "likely_disease": predicted_class,
            "status": status,
            "confidence": {
                "mobilenet_avg": avg_confidence,
                "yolo_detections": None
            },
            "images": {
                "received": image_count,
                "accepted": image_count,
                "rejected": 0
            },
            "model_outputs": {
                "mobilenet": {
                    "predictions": predictions,
                    "model_version": "mobilenet_v3_small_cotton_v1",
                    "all_average_scores": avg_scores,
                    "individual_results": mobilenet_results
                },
                "yolo": None,
                "gemini": gemini_output
            },
            "evidence_summary": f"Analysis completed on {image_count} images using MobileNetV3-Small. Predicted disease: {predicted_class} with {avg_confidence:.2%} confidence.",
            "image_quality_warnings": [],
            "recommended_action": f"Based on {predicted_class} detection with {avg_confidence:.2%} confidence, consult agricultural guidelines for treatment.",
            "processing_duration_seconds": 0
        }
    else:
        # Fallback to placeholder if inference failed
        actual_result = {
            "inspection_id": inspection_id,
            "device_id": metadata.get("device_id", "unknown"),
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "crop": "cotton",
            "likely_disease": "unknown",
            "status": "INFERENCE_FAILED",
            "confidence": {
                "mobilenet_avg": None,
                "yolo_detections": None
            },
            "images": {
                "received": image_count,
                "accepted": image_count,
                "rejected": 0
            },
            "model_outputs": {
                "mobilenet": {
                    "predictions": [],
                    "model_version": "mobilenet_v3_small_cotton_v1"
                },
                "yolo": None,
                "gemini": {
                    "available": GEMINI_AVAILABLE,
                    "error": "MobileNet inference failed"
                }
            },
            "evidence_summary": "MobileNet inference failed. Check server logs for details.",
            "image_quality_warnings": [],
            "recommended_action": "Check server configuration and model files.",
            "processing_duration_seconds": 0
        }
    
    storage.save_analysis_result(inspection_id, actual_result)
    
    # Update analysis status to complete
    analysis_status[inspection_id] = {
        "status": "complete",
        "current_stage": None,
        "progress_percent": 100,
        "images_processed": image_count,
        "total_images": image_count,
        "error": None
    }
    
    storage.update_inspection_status(inspection_id, "complete")


@router.get("/inspection/{inspection_id}/status", response_model=AnalysisStatusResponse)
async def get_analysis_status(
    inspection_id: str,
    credentials: HTTPAuthorizationCredentials = Depends(verify_device_token)
):
    """
    Check analysis progress for an inspection

    Args:
        inspection_id: Inspection ID
        credentials: Device authentication token

    Returns:
        Current analysis status and progress
    """
    try:
        # Verify inspection exists
        if not storage.inspection_exists(inspection_id):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Inspection ID does not exist"
            )

        # Get analysis status from memory
        status_data = analysis_status.get(inspection_id)

        if status_data is None:
            # Fallback to metadata status
            metadata = storage.get_inspection_metadata(inspection_id)
            if metadata:
                status_data = {
                    "status": metadata.get("status", "unknown"),
                    "current_stage": None,
                    "progress_percent": 100 if metadata.get("status") == "complete" else 0,
                    "images_processed": storage.get_image_count(inspection_id),
                    "total_images": metadata.get("planned_image_count", 0),
                    "error": None
                }
            else:
                status_data = {
                    "status": "unknown",
                    "current_stage": None,
                    "progress_percent": 0,
                    "images_processed": 0,
                    "total_images": 0,
                    "error": None
                }

        response = AnalysisStatusResponse(
            inspection_id=inspection_id,
            status=status_data["status"],
            current_stage=status_data.get("current_stage"),
            progress_percent=status_data.get("progress_percent"),
            images_processed=status_data.get("images_processed"),
            total_images=status_data.get("total_images"),
            error=status_data.get("error"),
            error_message=status_data.get("error_message"),
            timestamp=datetime.utcnow().isoformat() + "Z"
        )

        return response

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting analysis status: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error"
        )


@router.get("/inspection/{inspection_id}/result", response_model=InspectionResultResponse)
async def get_inspection_result(
    inspection_id: str,
    credentials: HTTPAuthorizationCredentials = Depends(verify_device_token)
):
    """
    Get the final analysis result for an inspection

    Args:
        inspection_id: Inspection ID
        credentials: Device authentication token

    Returns:
        Final analysis result with all model outputs
    """
    try:
        # Verify inspection exists
        if not storage.inspection_exists(inspection_id):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Inspection ID does not exist"
            )

        # Get analysis result
        result = storage.get_analysis_result(inspection_id)

        if result is None:
            # Check if analysis is still in progress
            status_data = analysis_status.get(inspection_id)
            if status_data and status_data["status"] == "analyzing":
                raise HTTPException(
                    status_code=status.HTTP_425_TOO_EARLY,
                    detail="Analysis is still in progress. Use /status endpoint to check progress."
                )
            else:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Analysis result not found"
                )

        return result

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting inspection result: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error"
        )
