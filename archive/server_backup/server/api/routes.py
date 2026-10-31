"""
FastAPI routes for the Plant Disease Identification System
"""

import logging
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form
from fastapi.security import HTTPAuthorizationCredentials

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
    MAX_ANALYSIS_DURATION_SECONDS
)

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Create router
router = APIRouter()

# Initialize storage manager
storage = StorageManager()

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

        # Placeholder: Start background analysis task
        # In Phase 4+, this would trigger the actual AI pipeline
        # For now, we'll create a placeholder result after a short delay
        # This would normally be a background task with Celery or similar
        _create_placeholder_result(inspection_id, actual_image_count)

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


def _create_placeholder_result(inspection_id: str, image_count: int):
    """
    Create a placeholder analysis result
    This is a temporary function for Phase 3
    In Phase 4+, this will be replaced by actual AI model execution
    """
    # This would normally be a background task
    # For now, we'll immediately create a placeholder result
    # In production, use Celery or similar for async processing

    metadata = storage.get_inspection_metadata(inspection_id)

    placeholder_result = {
        "inspection_id": inspection_id,
        "device_id": metadata.get("device_id", "unknown"),
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "crop": "unknown",
        "likely_disease": "unknown",
        "status": "INCOMPLETE",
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
            "mobilenet": None,
            "yolo": None,
            "gemini": {
                "available": False,
                "error": "Models not yet integrated (Phase 4+)"
            }
        },
        "evidence_summary": "Placeholder result - AI models not yet integrated. See Phase 4+ for actual analysis.",
        "image_quality_warnings": [],
        "recommended_action": "Integrate AI models in Phase 4+",
        "processing_duration_seconds": 0
    }

    storage.save_analysis_result(inspection_id, placeholder_result)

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
