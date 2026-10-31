# Communication Protocol - Plant Disease Identification System

## Overview

The ESP32-S3-CAM device communicates with the FastAPI inference server using HTTP REST over Wi-Fi. All communication is initiated by the ESP32; the server does not push data to the device.

**Protocol Version:** 1.0
**Transport:** HTTP/1.1
**Encoding:** UTF-8
**Authentication:** Bearer token (configurable device token)

## Server Endpoints

### Base URL

**Development Mode:**
```
http://<laptop-ip>:8000
```

**Cloud Mode:**
```
https://<cloud-domain>/api/v1
```

The base URL is configurable in firmware via `SERVER_URL` constant.

### API Endpoints

#### 1. Health Check

**GET /health**

Check if the server is running.

**Request:**
```http
GET /health HTTP/1.1
Host: server:8000
```

**Response (200 OK):**
```json
{
  "status": "healthy",
  "server_version": "1.0.0",
  "timestamp": "2024-01-15T10:30:00Z"
}
```

**Response (503 Service Unavailable):**
```json
{
  "status": "unhealthy",
  "reason": "Database connection failed"
}
```

---

#### 2. Start Inspection

**POST /api/v1/inspection/start**

Create a new inspection session and obtain a unique inspection ID.

**Request:**
```http
POST /api/v1/inspection/start HTTP/1.1
Host: server:8000
Authorization: Bearer <device_token>
Content-Type: application/json

{
  "device_id": "ESP32-001",
  "capture_mode": "manual",
  "planned_image_count": 5
}
```

**Request Parameters:**

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| device_id | string | Yes | Unique device identifier |
| capture_mode | string | Yes | "manual" or "sequence" |
| planned_image_count | integer | Yes | Number of images in this inspection (1-10) |

**Response (201 Created):**
```json
{
  "inspection_id": "insp_20240115_103000_abc123",
  "status": "created",
  "server_config": {
    "max_image_size_mb": 5,
    "allowed_formats": ["image/jpeg"],
    "upload_timeout_seconds": 30
  },
  "timestamp": "2024-01-15T10:30:00Z"
}
```

**Response (400 Bad Request):**
```json
{
  "error": "invalid_capture_mode",
  "message": "capture_mode must be 'manual' or 'sequence'"
}
```

**Response (401 Unauthorized):**
```json
{
  "error": "unauthorized",
  "message": "Invalid or missing device token"
}
```

---

#### 3. Upload Image

**POST /api/v1/inspection/{inspection_id}/image**

Upload a single JPEG image to an existing inspection.

**Request:**
```http
POST /api/v1/inspection/insp_20240115_103000_abc123/image HTTP/1.1
Host: server:8000
Authorization: Bearer <device_token>
Content-Type: multipart/form-data; boundary=----WebKitFormBoundary

------WebKitFormBoundary
Content-Disposition: form-data; name="image"; filename="001.jpg"
Content-Type: image/jpeg

<binary JPEG data>
------WebKitFormBoundary
Content-Disposition: form-data; name="sequence_number"

1
------WebKitFormBoundary
Content-Disposition: form-data; name="capture_mode"

manual
------WebKitFormBoundary--
```

**Request Parameters:**

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| image | file | Yes | JPEG image file |
| sequence_number | integer | Yes | Image sequence number (1-based) |
| capture_mode | string | Yes | "manual" or "sequence" |

**Response (201 Created):**
```json
{
  "inspection_id": "insp_20240115_103000_abc123",
  "image_id": "img_001",
  "sequence_number": 1,
  "status": "uploaded",
  "size_bytes": 245760,
  "timestamp": "2024-01-15T10:30:05Z"
}
```

**Response (400 Bad Request):**
```json
{
  "error": "invalid_image_format",
  "message": "Only JPEG images are allowed"
}
```

**Response (404 Not Found):**
```json
{
  "error": "inspection_not_found",
  "message": "Inspection ID does not exist"
}
```

**Response (409 Conflict):**
```json
{
  "error": "duplicate_sequence",
  "message": "Sequence number 1 already exists for this inspection"
}
```

**Response (413 Payload Too Large):**
```json
{
  "error": "image_too_large",
  "message": "Image exceeds maximum size of 5MB"
}
```

---

#### 4. Request Analysis

**POST /api/v1/inspection/{inspection_id}/analyze**

Trigger AI analysis for an inspection. Server validates that images exist and starts the analysis pipeline.

**Request:**
```http
POST /api/v1/inspection/insp_20240115_103000_abc123/analyze HTTP/1.1
Host: server:8000
Authorization: Bearer <device_token>
Content-Type: application/json

{
  "image_count": 5
}
```

**Request Parameters:**

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| image_count | integer | Yes | Number of images uploaded |

**Response (202 Accepted):**
```json
{
  "inspection_id": "insp_20240115_103000_abc123",
  "status": "analyzing",
  "estimated_duration_seconds": 30,
  "timestamp": "2024-01-15T10:30:10Z"
}
```

**Response (400 Bad Request):**
```json
{
  "error": "insufficient_images",
  "message": "At least 1 image is required for analysis"
}
```

**Response (404 Not Found):**
```json
{
  "error": "inspection_not_found",
  "message": "Inspection ID does not exist"
}
```

**Response (409 Conflict):**
```json
{
  "error": "already_analyzed",
  "message": "This inspection has already been analyzed"
}
```

---

#### 5. Check Analysis Status

**GET /api/v1/inspection/{inspection_id}/status**

Poll for analysis progress. ESP32 should poll this endpoint at intervals (e.g., every 2-5 seconds) until analysis is complete.

**Request:**
```http
GET /api/v1/inspection/insp_20240115_103000_abc123/status HTTP/1.1
Host: server:8000
Authorization: Bearer <device_token>
```

**Response (200 OK) - In Progress:**
```json
{
  "inspection_id": "insp_20240115_103000_abc123",
  "status": "analyzing",
  "current_stage": "mobilenet",
  "progress_percent": 33,
  "images_processed": 2,
  "total_images": 5,
  "timestamp": "2024-01-15T10:30:15Z"
}
```

**Response (200 OK) - Complete:**
```json
{
  "inspection_id": "insp_20240115_103000_abc123",
  "status": "complete",
  "progress_percent": 100,
  "duration_seconds": 28,
  "timestamp": "2024-01-15T10:30:38Z"
}
```

**Response (200 OK) - Failed:**
```json
{
  "inspection_id": "insp_20240115_103000_abc123",
  "status": "failed",
  "error": "gemini_api_timeout",
  "error_message": "Gemini API request timed out after 60 seconds",
  "timestamp": "2024-01-15T10:30:45Z"
}
```

**Analysis Stages:**
- `validating` - Checking image quality and format
- `mobilenet` - Running MobileNet classification
- `yolo` - Running YOLO detection
- `gemini` - Calling Gemini Vision API
- `comparing` - Running comparison engine
- `complete` - Analysis finished

---

#### 6. Get Final Result

**GET /api/v1/inspection/{inspection_id}/result**

Retrieve the final analysis result for an inspection. Only available after status is "complete".

**Request:**
```http
GET /api/v1/inspection/insp_20240115_103000_abc123/result HTTP/1.1
Host: server:8000
Authorization: Bearer <device_token>
```

**Response (200 OK):**
```json
{
  "inspection_id": "insp_20240115_103000_abc123",
  "device_id": "ESP32-001",
  "timestamp": "2024-01-15T10:30:38Z",
  "crop": "tomato",
  "likely_disease": "early_blight",
  "status": "AGREED",
  "confidence": {
    "mobilenet_avg": 0.92,
    "yolo_detections": 3
  },
  "images": {
    "received": 5,
    "accepted": 5,
    "rejected": 0
  },
  "model_outputs": {
    "mobilenet": {
      "predictions": [
        {"sequence": 1, "class": "tomato_early_blight", "score": 0.91},
        {"sequence": 2, "class": "tomato_early_blight", "score": 0.93},
        {"sequence": 3, "class": "tomato_early_blight", "score": 0.89},
        {"sequence": 4, "class": "tomato_early_blight", "score": 0.95},
        {"sequence": 5, "class": "tomato_early_blight", "score": 0.92}
      ],
      "model_version": "mobilenet_v3_small_v1.0"
    },
    "yolo": {
      "detections": [
        {
          "sequence": 1,
          "objects": [
            {"class": "early_blight_spot", "bbox": [100, 150, 200, 250], "score": 0.88}
          ]
        }
      ],
      "model_version": "yolo_v8n_v1.0"
    },
    "gemini": {
      "assessment": "tomato leaf showing early blight symptoms with characteristic dark lesions",
      "crop": "tomato",
      "disease": "early_blight",
      "confidence": "high",
      "available": true
    }
  },
  "evidence_summary": "All 5 images show consistent early blight symptoms. MobileNet predicts early blight with 0.92 average confidence. YOLO detected 3 symptom regions. Gemini independently confirms early blight diagnosis.",
  "image_quality_warnings": [],
  "recommended_action": "Apply fungicide treatment and monitor progression",
  "processing_duration_seconds": 28
}
```

**Response (200 OK) - Uncertain:**
```json
{
  "inspection_id": "insp_20240115_103000_abc123",
  "crop": "unknown",
  "likely_disease": "unknown",
  "status": "UNCERTAIN",
  "images": {
    "received": 5,
    "accepted": 3,
    "rejected": 2
  },
  "model_outputs": {
    "mobilenet": {
      "predictions": [
        {"sequence": 1, "class": "tomato_early_blight", "score": 0.65},
        {"sequence": 2, "class": "potato_early_blight", "score": 0.58},
        {"sequence": 3, "class": "tomato_healthy", "score": 0.52}
      ]
    },
    "yolo": {
      "detections": []
    },
    "gemini": {
      "available": false,
      "error": "api_timeout"
    }
  },
  "evidence_summary": "Insufficient evidence for confident diagnosis. MobileNet predictions vary across images. YOLO detected no symptoms. Gemini API unavailable.",
  "image_quality_warnings": [
    "Image 2: low lighting",
    "Image 4: motion blur"
  ],
  "recommended_action": "Capture new images with better lighting and less motion",
  "processing_duration_seconds": 15
}
```

**Response (404 Not Found):**
```json
{
  "error": "inspection_not_found",
  "message": "Inspection ID does not exist"
}
```

**Response (425 Too Early):**
```json
{
  "error": "analysis_not_complete",
  "message": "Analysis is still in progress. Use /status endpoint to check progress."
}
```

---

## Error Handling

### HTTP Status Codes

| Code | Meaning | Action |
|------|---------|--------|
| 200 | Success | Process response |
| 201 | Created | Use returned ID |
| 202 | Accepted | Poll status endpoint |
| 400 | Bad Request | Fix request and retry |
| 401 | Unauthorized | Check device token |
| 404 | Not Found | Verify inspection ID |
| 409 | Conflict | Handle duplicate/conflict |
| 413 | Payload Too Large | Reduce image size |
| 425 | Too Early | Wait and poll status |
| 500 | Server Error | Retry or contact support |
| 503 | Service Unavailable | Retry later |

### Error Response Format

All error responses follow this format:
```json
{
  "error": "error_code",
  "message": "Human-readable error message",
  "details": {
    "additional": "context"
  }
}
```

### Firmware Error Handling Strategy

1. **Network Errors:** Retry with exponential backoff (max 3 attempts)
2. **Timeout Errors:** Increase timeout or retry
3. **401 Unauthorized:** Check device token configuration
4. **404 Not Found:** Verify inspection ID was correctly stored
5. **5xx Server Errors:** Retry after delay, log to Serial Monitor
6. **Persistent Failures:** Display error on TFT, wait for user action

## Authentication

### Device Token

The server authenticates ESP32 devices using a Bearer token sent in the `Authorization` header.

**Firmware Configuration:**
```cpp
const char* DEVICE_TOKEN = "your_device_token_here";
```

**Server Configuration:**
```bash
DEVICE_TOKEN=your_device_token_here
```

**Security Notes:**
- Token should be stored securely (not hardcoded in production)
- Token should be unique per device
- Token should be rotated periodically in production
- HTTPS should be used in cloud mode to protect token in transit

## Timeouts

### Firmware Timeouts

| Operation | Timeout | Reason |
|-----------|---------|--------|
| Wi-Fi Connection | 30 seconds | Network availability |
| Server Connection | 10 seconds | Server reachability |
| HTTP Request | 30 seconds | API response time |
| Image Upload | 60 seconds per image | File size dependent |
| Analysis Polling | 5 seconds per poll | Quick status check |
| Total Analysis Wait | 120 seconds | Maximum analysis time |

### Server Timeouts

| Operation | Timeout | Reason |
|-----------|---------|--------|
| Image Validation | 5 seconds | Quick check |
| MobileNet Inference | 15 seconds | Per image |
| YOLO Inference | 20 seconds | Per image |
| Gemini API Call | 60 seconds | External API |
| Comparison Engine | 5 seconds | Logic only |

## Data Formats

### Inspection ID Format

```
insp_<YYYYMMDD>_<HHMMSS>_<random>
```

Example: `insp_20240115_103000_abc123`

This format ensures:
- Uniqueness (timestamp + random suffix)
- Sortability (chronological)
- Human readability

### Image Filename Format

```
<sequence_number>.jpg
```

Example: `001.jpg`, `002.jpg`, etc.

### Timestamp Format

ISO 8601 UTC: `YYYY-MM-DDTHH:MM:SSZ`

Example: `2024-01-15T10:30:00Z`

## Firmware Implementation Notes

### HTTP Client

Use `HTTPClient` from ESP32 Arduino Core for HTTP requests.

**Example:**
```cpp
HTTPClient http;
http.begin(serverUrl);
http.addHeader("Authorization", String("Bearer ") + DEVICE_TOKEN);
http.addHeader("Content-Type", "application/json");
int httpResponseCode = http.POST(jsonData);
```

### Multipart Form Data

For image uploads, use multipart/form-data encoding. ESP32 `HTTPClient` supports this via `sendRequest()` with custom headers.

### JSON Parsing

Use `ArduinoJson` library for parsing and generating JSON responses.

**Recommended ArduinoJson Version:** 6.21.0 or later

### Error Logging

All errors should be logged to Serial Monitor with:
- Timestamp
- HTTP status code
- Error message
- Action taken

Example:
```
[10:30:15] ERROR: POST /analyze failed with 409 - already_analyzed
[10:30:15] INFO: Checking inspection status instead
```

## Testing Protocol

### Manual Testing with curl

**Start Inspection:**
```bash
curl -X POST http://localhost:8000/api/v1/inspection/start \
  -H "Authorization: Bearer test_token" \
  -H "Content-Type: application/json" \
  -d '{"device_id":"ESP32-001","capture_mode":"manual","planned_image_count":5}'
```

**Upload Image:**
```bash
curl -X POST http://localhost:8000/api/v1/inspection/insp_20240115_103000_abc123/image \
  -H "Authorization: Bearer test_token" \
  -F "image=@/path/to/leaf.jpg" \
  -F "sequence_number=1" \
  -F "capture_mode=manual"
```

**Request Analysis:**
```bash
curl -X POST http://localhost:8000/api/v1/inspection/insp_20240115_103000_abc123/analyze \
  -H "Authorization: Bearer test_token" \
  -H "Content-Type: application/json" \
  -d '{"image_count":5}'
```

**Check Status:**
```bash
curl http://localhost:8000/api/v1/inspection/insp_20240115_103000_abc123/status \
  -H "Authorization: Bearer test_token"
```

**Get Result:**
```bash
curl http://localhost:8000/api/v1/inspection/insp_20240115_103000_abc123/result \
  -H "Authorization: Bearer test_token"
```

## Server-Side Configuration

### Environment Variables

```bash
# Server Configuration
SERVER_HOST=0.0.0.0
SERVER_PORT=8000
DEVICE_TOKEN=your_device_token_here

# AI Model Configuration
MOBILENET_MODEL_PATH=models/mobilenet_v3_small.pt
YOLO_MODEL_PATH=models/yolo_weights.pt

# Gemini API Configuration
GEMINI_API_KEY=your_gemini_api_key
GEMINI_MODEL=gemini-pro-vision

# Storage Configuration
INSPECTIONS_ROOT=inspections
MAX_IMAGE_SIZE_MB=5
UPLOAD_TIMEOUT_SECONDS=30

# Analysis Configuration
MOBILENET_TIMEOUT_SECONDS=15
YOLO_TIMEOUT_SECONDS=20
GEMINI_TIMEOUT_SECONDS=60
MAX_ANALYSIS_DURATION_SECONDS=120
```

## Migration to Cloud

### Changes Required

1. **Firmware:**
   - Update `SERVER_URL` to cloud domain
   - Ensure HTTPS support (WiFiClientSecure)
   - Verify SSL certificate handling

2. **Server:**
   - Deploy FastAPI app to cloud platform
   - Configure domain and SSL certificate
   - Set up environment variables in cloud platform
   - Configure cloud storage if needed

3. **No Protocol Changes:**
   - API endpoints remain identical
   - Authentication method unchanged
   - Request/response formats unchanged

### Cloud Deployment Options

- Railway, Render, Fly.io (simple deployment)
- AWS EC2, Google Cloud Run, Azure App Service (more control)
- Docker container with cloud registry

## Security Considerations

### Development Mode
- HTTP is acceptable on local network
- Device token provides basic authentication
- No SSL certificate required

### Cloud Mode
- HTTPS required
- SSL certificate validation mandatory
- Device token rotation recommended
- Rate limiting to prevent abuse
- Input validation to prevent injection attacks

### Data Privacy
- Images may contain sensitive crop data
- Consider data retention policies
- Implement data deletion if required
- Encrypt data at rest in cloud storage

## Versioning

Protocol version is included in API path: `/api/v1/`

Future versions will use `/api/v2/`, `/api/v3/`, etc.

Breaking changes will increment the major version.
Non-breaking additions will increment the minor version.

## References

- [FastAPI Documentation](https://fastapi.tiangolo.com/)
- [HTTP/1.1 RFC](https://tools.ietf.org/html/rfc7231)
- [ArduinoJson Documentation](https://arduinojson.org/)
- [ESP32 HTTPClient](https://github.com/espressif/arduino-esp32/tree/master/libraries/HTTPClient)
