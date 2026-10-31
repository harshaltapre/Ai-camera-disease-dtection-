"""
Authentication utilities for device token validation
"""

from fastapi import Security, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from config import DEVICE_TOKEN

security = HTTPBearer()


def verify_device_token(credentials: HTTPAuthorizationCredentials = Security(security)) -> bool:
    """
    Verify the device token from Authorization header

    Args:
        credentials: HTTP Bearer credentials

    Returns:
        True if token is valid

    Raises:
        HTTPException: If token is invalid or missing
    """
    if credentials.credentials != DEVICE_TOKEN:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing device token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return True


def get_device_id_from_token(credentials: HTTPAuthorizationCredentials = Security(security)) -> str:
    """
    Extract device ID from token (placeholder for future multi-device support)

    Args:
        credentials: HTTP Bearer credentials

    Returns:
        Device ID if token is valid

    Raises:
        HTTPException: If token is invalid
    """
    if credentials.credentials != DEVICE_TOKEN:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing device token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # For now, return a default device ID
    # In production, decode token to extract device_id
    return "ESP32-001"
