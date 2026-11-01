"""
Configuration for Plant Disease Identification System Server
Environment variables are loaded from .env file
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Server Configuration
SERVER_HOST = os.getenv("SERVER_HOST", "0.0.0.0")
SERVER_PORT = int(os.getenv("SERVER_PORT", "8000"))
DEVICE_TOKEN = os.getenv("DEVICE_TOKEN", "test_token_12345")

# Storage Configuration
BASE_DIR = Path(__file__).parent.parent
INSPECTIONS_ROOT = BASE_DIR / "inspections"
MAX_IMAGE_SIZE_MB = int(os.getenv("MAX_IMAGE_SIZE_MB", "5"))
MAX_IMAGE_SIZE_BYTES = MAX_IMAGE_SIZE_MB * 1024 * 1024
UPLOAD_TIMEOUT_SECONDS = int(os.getenv("UPLOAD_TIMEOUT_SECONDS", "30"))

# Analysis Configuration (placeholders for now)
MOBILENET_TIMEOUT_SECONDS = int(os.getenv("MOBILENET_TIMEOUT_SECONDS", "15"))
YOLO_TIMEOUT_SECONDS = int(os.getenv("YOLO_TIMEOUT_SECONDS", "20"))
GEMINI_TIMEOUT_SECONDS = int(os.getenv("GEMINI_TIMEOUT_SECONDS", "60"))
MAX_ANALYSIS_DURATION_SECONDS = int(os.getenv("MAX_ANALYSIS_DURATION_SECONDS", "120"))

# AI Model Configuration - Override with actual paths
MOBILENET_MODEL_PATH = r"D:\Student Projects\Plant_Disease_Identifier -loacal\mobilenet_v3_small_best.pt"
CLASS_MAPPING_PATH = r"D:\Student Projects\Plant_Disease_Identifier -loacal\class_mapping.json"
YOLO_MODEL_PATH = "models/yolo_weights.pt"

# Gemini API Configuration (placeholder)
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-pro-vision")

# Ensure inspections directory exists
INSPECTIONS_ROOT.mkdir(parents=True, exist_ok=True)

# CORS Configuration (for local development)
CORS_ORIGINS = os.getenv("CORS_ORIGINS", "*").split(",")

# Logging
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
