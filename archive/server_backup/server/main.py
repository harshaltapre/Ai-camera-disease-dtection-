"""
Main FastAPI application for Plant Disease Identification System
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import logging

from api.routes import router
from config import CORS_ORIGINS, SERVER_HOST, SERVER_PORT, LOG_LEVEL

# Configure logging
logging.basicConfig(
    level=getattr(logging, LOG_LEVEL),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Create FastAPI application
app = FastAPI(
    title="Plant Disease Identification System API",
    description="API for ESP32-S3-CAM plant disease identification device",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API routes
app.include_router(router, prefix="/api/v1")


@app.on_event("startup")
async def startup_event():
    """Actions to perform on server startup"""
    logger.info("Starting Plant Disease Identification System server")
    logger.info(f"Server will run on {SERVER_HOST}:{SERVER_PORT}")
    logger.info("API documentation available at /docs")


@app.on_event("shutdown")
async def shutdown_event():
    """Actions to perform on server shutdown"""
    logger.info("Shutting down Plant Disease Identification System server")


@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "message": "Plant Disease Identification System API",
        "version": "1.0.0",
        "docs": "/docs",
        "health": "/health"
    }


if __name__ == "__main__":
    import uvicorn

    logger.info(f"Starting server on {SERVER_HOST}:{SERVER_PORT}")
    uvicorn.run(
        "main:app",
        host=SERVER_HOST,
        port=SERVER_PORT,
        reload=True,  # Enable auto-reload for development
        log_level=LOG_LEVEL.lower()
    )
