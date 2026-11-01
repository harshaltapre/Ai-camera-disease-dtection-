# Plant Disease Identification System - Server

Python FastAPI server for the Plant Disease Identification System. Handles image uploads, inspection management, and AI model execution.

## Features

- RESTful API for ESP32-S3-CAM device communication
- Image upload and validation
- Inspection lifecycle management
- Device authentication via Bearer token
- Placeholder AI analysis (full AI integration in Phases 4-7)
- File-based storage (inspectations stored as JSON + images)

## Requirements

- Python 3.9 or higher
- pip package manager

## Installation

1. **Navigate to server directory:**
   ```bash
   cd Plant_Disease_Identifier/server
   ```

2. **Create virtual environment (recommended):**
   ```bash
   python -m venv venv

   # On Windows:
   venv\Scripts\activate

   # On Linux/Mac:
   source venv/bin/activate
   ```

3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment variables:**
   ```bash
   # Copy the example environment file
   copy .env.example .env

   # Edit .env and set your values:
   # - DEVICE_TOKEN (change from default)
   # - SERVER_HOST (default: 0.0.0.0)
   # - SERVER_PORT (default: 8000)
   ```

## Running the Server

### Development Mode (with auto-reload)
```bash
python main.py
```

Or using uvicorn directly:
```bash
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

### Production Mode (without auto-reload)
```bash
uvicorn main:app --host 0.0.0.0 --port 8000 --workers 4
```

The server will start at `http://localhost:8000`

## API Documentation

Once the server is running, access the interactive API documentation:

- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

## API Endpoints

### Health Check
- `GET /health` - Check if server is running

### Inspection Management
- `POST /api/v1/inspection/start` - Create new inspection
- `POST /api/v1/inspection/{id}/image` - Upload image to inspection
- `POST /api/v1/inspection/{id}/analyze` - Trigger AI analysis
- `GET /api/v1/inspection/{id}/status` - Check analysis progress
- `GET /api/v1/inspection/{id}/result` - Get final analysis result

All endpoints require authentication via Bearer token in the Authorization header.

## Testing

Run the API test script to verify all endpoints:

```bash
# From the project root
cd tests
python test_api.py
```

**Before running tests:**
1. Make sure the server is running
2. Update `DEVICE_TOKEN` in `tests/test_api.py` to match your `.env` file
3. Press Enter when prompted

The test script will:
- Create a test inspection
- Upload 3 test images
- Trigger analysis
- Check status
- Retrieve result
- Test error handling

## Project Structure

```
server/
├── main.py              # FastAPI application entry point
├── config.py            # Configuration and environment variables
├── requirements.txt     # Python dependencies
├── .env.example         # Example environment variables
├── api/
│   ├── __init__.py
│   ├── models.py        # Pydantic models for request/response
│   └── routes.py        # API route handlers
└── utils/
    ├── __init__.py
    ├── auth.py          # Authentication utilities
    └── storage.py       # File system storage management
```

## Configuration

### Environment Variables

Edit `.env` file to configure:

```bash
# Server
SERVER_HOST=0.0.0.0              # Host to bind to
SERVER_PORT=8000                  # Port to listen on
DEVICE_TOKEN=your_token_here      # Device authentication token

# Storage
MAX_IMAGE_SIZE_MB=5               # Maximum image upload size
UPLOAD_TIMEOUT_SECONDS=30        # Upload timeout

# Analysis (for future phases)
MOBILENET_TIMEOUT_SECONDS=15
YOLO_TIMEOUT_SECONDS=20
GEMINI_TIMEOUT_SECONDS=60
MAX_ANALYSIS_DURATION_SECONDS=120

# AI Models (for future phases)
MOBILENET_MODEL_PATH=models/mobilenet_v3_small.pt
YOLO_MODEL_PATH=models/yolo_weights.pt

# Gemini API (for Phase 6)
GEMINI_API_KEY=your_key_here
GEMINI_MODEL=gemini-pro-vision

# CORS
CORS_ORIGINS=*                    # Allowed origins for CORS

# Logging
LOG_LEVEL=INFO                    # Log level (DEBUG, INFO, WARNING, ERROR)
```

## Data Storage

Inspections are stored in the `inspections/` directory:

```
inspections/
└── insp_20240115_103000_abc123/
    ├── metadata.json             # Inspection metadata
    ├── images/                   # Uploaded images
    │   ├── 001.jpg
    │   ├── 002.jpg
    │   └── 003.jpg
    └── results/                  # Analysis results
        └── final.json            # Final analysis result
```

## Current Limitations (Phase 3)

This is a Phase 3 implementation. The following features are placeholders:

- **AI Models**: MobileNet, YOLO, and Gemini are not yet integrated
- **Analysis**: Returns placeholder results indicating models are not integrated
- **Comparison Engine**: Not yet implemented
- **Database**: Uses file system storage instead of database

These features will be implemented in Phases 4-7.

## Troubleshooting

### Server won't start
- Check if port 8000 is already in use
- Verify Python version is 3.9+
- Ensure all dependencies are installed

### Authentication errors (401)
- Verify DEVICE_TOKEN in `.env` matches the token used in requests
- Check Authorization header format: `Bearer <token>`

### Image upload fails
- Check image is JPEG format
- Verify image size is within MAX_IMAGE_SIZE_MB limit
- Ensure inspection ID is valid

### Analysis returns placeholder
- This is expected in Phase 3
- AI models will be integrated in Phases 4-7

## Next Steps

1. **Phase 4**: Integrate MobileNetV3-Small classification
2. **Phase 5**: Integrate YOLO detection
3. **Phase 6**: Integrate Gemini Vision API
4. **Phase 7**: Implement comparison engine

## References

- [FastAPI Documentation](https://fastapi.tiangolo.com/)
- [Uvicorn Documentation](https://www.uvicorn.org/)
- [Pydantic Documentation](https://docs.pydantic.dev/)
