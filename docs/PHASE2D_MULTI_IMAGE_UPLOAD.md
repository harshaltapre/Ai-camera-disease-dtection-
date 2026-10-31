# Phase 2D — Multi-Image Inspection Upload

**Phase:** 2D — Upload all five images for one inspection
**Status:** Implementation complete, pending compilation
**Hardware:** Keyestudio MB0184 ESP32-S3-CAM with OV3660
**Arduino ESP32 Core:** 3.3.7

---

## Overview

Phase 2D implements uploading all five JPEG images from a single inspection to the FastAPI server, using a single server inspection ID.

---

## Implementation Summary

### Changes Made

#### 1. Multi-Image Upload Function (`camera_capture.ino`)

**Modified Function:** `testImageUpload()`

**New Features:**
- Creates one server inspection for all 5 images (`planned_image_count: 5`)
- Uploads images sequentially (1 through 5)
- Preserves image order (front view, alternate views, etc.)
- Reports detailed progress for each image
- Provides upload summary with success/failure counts
- Continues even if one image fails (doesn't abort entire inspection)
- Uses 500ms delay between uploads to avoid overwhelming server

**Upload Sequence:**
1. Start inspection on server with 5 planned images
2. Upload image 1 (front view)
3. Upload image 2 (alternate view)
4. Upload image 3 (another angle)
5. Upload image 4 (another view)
6. Upload image 5 (final view)
7. Print summary

**Error Handling:**
- If an image fails, reports the specific error
- Continues to next image
- Marks entire inspection as failed only if any image fails
- Reports success/failure count in summary

#### 2. Firmware Header Update

Updated firmware header to reflect Phase 2D:
- Title: "Phase 2D: Camera + SD + Wi-Fi + Multi-Image Upload"
- Test label: "Testing Multi-Image Upload"

---

## Modified Files

1. **`firmware/esp32/camera_capture/camera_capture.ino`**
   - Updated header comment to Phase 2D
   - Modified `testImageUpload()` to upload all 5 images
   - Changed test label to "Multi-Image Upload"
   - Changed `planned_image_count` from 1 to 5

---

## Upload Workflow

### Sequence

```
1. Camera captures 5 images to SD card (automatic test)
   - /insp_XXXXX_001.jpg (front view)
   - /insp_XXXXX_002.jpg (alternate view)
   - /insp_XXXXX_003.jpg (another angle)
   - /insp_XXXXX_004.jpg (another view)
   - /insp_XXXXX_005.jpg (final view)

2. Start inspection on server
   - POST /api/v1/inspection/start
   - planned_image_count: 5
   - capture_mode: "sequence"
   - Returns server inspection ID

3. Upload images sequentially
   - Upload image 1 with sequence_number=1
   - Upload image 2 with sequence_number=2
   - Upload image 3 with sequence_number=3
   - Upload image 4 with sequence_number=4
   - Upload image 5 with sequence_number=5

4. Print summary
   - Images uploaded: X
   - Images failed: Y
   - Total images: 5
```

---

## Memory Management

**Sequential Upload Strategy:**
- Images uploaded one at a time
- 4KB buffer per image (from Phase 2C)
- No simultaneous loading of multiple images
- File handles closed after each upload
- HTTP connections closed after each upload

**Memory Usage:**
- Buffer: 4KB (chunk size)
- File handle: Minimal overhead
- WiFiClient buffer: ~2KB
- Total per upload: ~6-8KB
- No memory buildup across uploads

---

## Expected Serial Monitor Output

### Successful Multi-Image Upload

```
--- Testing Multi-Image Upload ---
[UPLOAD] Testing multi-image upload to server
[UPLOAD] Uploading all 5 images from latest inspection
[UPLOAD] Server inspection ID: insp_20261031_XXXXX_XXXXX
[UPLOAD] Planned image count: 5

[UPLOAD] Uploading image 1 of 5: /insp_XXXXX_001.jpg
[API] File size: XXXXX bytes
[API] Image 1 uploaded successfully

[UPLOAD] Uploading image 2 of 5: /insp_XXXXX_002.jpg
[API] File size: XXXXX bytes
[API] Image 2 uploaded successfully

[UPLOAD] Uploading image 3 of 5: /insp_XXXXX_003.jpg
[API] File size: XXXXX bytes
[API] Image 3 uploaded successfully

[UPLOAD] Uploading image 4 of 5: /insp_XXXXX_004.jpg
[API] File size: XXXXX bytes
[API] Image 4 uploaded successfully

[UPLOAD] Uploading image 5 of 5: /insp_XXXXX_005.jpg
[API] File size: XXXXX bytes
[API] Image 5 uploaded successfully

[UPLOAD] Upload Summary:
[UPLOAD] Images uploaded: 5
[UPLOAD] Images failed: 0
[UPLOAD] Total images: 5

[UPLOAD] All images uploaded successfully
[UPLOAD] Multi-image upload test PASSED
```

### Partial Failure

```
[UPLOAD] Uploading image 1 of 5: /insp_XXXXX_001.jpg
[API] Image 1 uploaded successfully

[UPLOAD] Uploading image 2 of 5: /insp_XXXXX_002.jpg
[API] ERROR: Failed to upload image 2: timeout
[UPLOAD] Uploading image 3 of 5: /insp_XXXXX_003.jpg
[API] Image 3 uploaded successfully
...

[UPLOAD] Upload Summary:
[UPLOAD] Images uploaded: 4
[UPLOAD] Images failed: 1
[UPLOAD] Total images: 5

[UPLOAD] Some images failed to upload
[UPLOAD] Multi-image upload test FAILED
```

---

## API Contract

### Start Inspection

**Request:**
```json
{
  "device_id": "ESP32-001",
  "capture_mode": "sequence",
  "planned_image_count": 5
}
```

**Response (201 Created):**
```json
{
  "inspection_id": "insp_20261031_XXXXX_XXXXX",
  "status": "created",
  "server_config": {
    "max_image_size_mb": 5,
    "allowed_formats": ["image/jpeg"],
    "upload_timeout_seconds": 30
  },
  "timestamp": "2024-01-01T00:00:00Z"
}
```

### Upload Images

For each image, send to:
`POST /api/v1/inspection/{inspection_id}/image`

**Fields:**
- `image`: JPEG file
- `sequence_number`: 1, 2, 3, 4, or 5
- `capture_mode`: "sequence"

**Response (201 Created):**
```json
{
  "inspection_id": "insp_20261031_XXXXX_XXXXX",
  "image_id": "img_001",
  "sequence_number": 1,
  "status": "uploaded",
  "size_bytes": 12345,
  "timestamp": "2024-01-01T00:00:00Z"
}
```

---

## Compilation Instructions

**Note:** Arduino CLI has linker/cache issues on this system. Use Arduino IDE to compile.

### Steps:

1. **Open Arduino IDE**
2. **File → Open** → `firmware/esp32/camera_capture/camera_capture.ino`
3. **Click Verify (✓)** to compile
4. **Click Upload (→)** to upload to ESP32
5. **Open Serial Monitor** at 115200 baud
6. **Press RST** to restart

---

## Server Verification

After successful upload, verify on laptop:

1. **Navigate to server directory:**
   ```
   server/inspections/insp_20261031_XXXXX_XXXXX/
   ```

2. **Verify files:**
   - `metadata.json` - Inspection metadata
   - `image_001.jpg` - First image
   - `image_002.jpg` - Second image
   - `image_003.jpg` - Third image
   - `image_004.jpg` - Fourth image
   - `image_005.jpg` - Fifth image

3. **Verify metadata:**
   ```json
   {
     "device_id": "ESP32-001",
     "capture_mode": "sequence",
     "planned_image_count": 5,
     "status": "complete"
   }
   ```

---

## Testing Checklist

### Pre-Upload Test
- [x] Server is running
- [x] Health endpoint works
- [x] Wi-Fi credentials configured
- [x] Server URL configured (http://10.148.78.218:8000)
- [x] Device token configured
- [x] Both devices on same network (10.148.78.x)

### Firmware Test (Pending)
- [ ] Compile in Arduino IDE
- [ ] Upload to ESP32
- [ ] Camera/SD test passes (5 images captured)
- [ ] Health check passes
- [ ] Multi-image upload test triggers
- [ ] Inspection created on server (planned_image_count: 5)
- [ ] Image 1 uploaded successfully
- [ ] Image 2 uploaded successfully
- [ ] Image 3 uploaded successfully
- [ ] Image 4 uploaded successfully
- [ ] Image 5 uploaded successfully
- [ ] Serial Monitor shows upload summary
- [ ] All 5 images saved on laptop
- [ ] Images open correctly
- [ ] Image order preserved

---

## Error Handling

### Network Errors

**Wi-Fi Disconnection:**
- Upload fails with "Failed to connect to server"
- Continue to next image
- Report in summary
- SD images preserved

**Server Unavailable:**
- Upload fails with timeout
- Continue to next image
- Report in summary
- SD images preserved

### Upload Errors

**HTTP Errors:**
- Report specific HTTP status code
- Continue to next image
- Mark inspection as failed in summary

**File Read Errors:**
- Report "Failed to open SD file"
- Continue to next image
- Mark inspection as failed in summary

**Server Validation Errors:**
- 404: Inspection ID not found
- 409: Duplicate sequence number
- 413: Image too large
- Report error, continue to next image

---

## Known Limitations

### Current Implementation

1. **No Retry Logic**
   - Failed images are not retried
   - Retry logic will be added in Phase 2E

2. **No Queue System**
   - Failed uploads are not queued
   - Queue system will be added in future phases

3. **No Progress Bar**
   - Only reports image number (1/5, 2/5, etc.)
   - Percentage not calculated during upload

4. **HTTP (Not HTTPS)**
   - Data sent unencrypted
   - Suitable for local development only

### Future Enhancements

1. **Retry Logic** (Phase 2E)
   - Retry failed uploads
   - Configurable retry count
   - Exponential backoff

2. **Queue System**
   - Queue failed uploads
   - Persist queue across reboots
   - Automatic retry when server available

3. **Progress Reporting**
   - Detailed upload progress
   - Percentage complete
   - Estimated time remaining

4. **Batch Upload Optimization**
   - Consider parallel uploads if memory allows
   - Better throughput on fast networks

---

## Network Configuration

### Current Setup

| Device | IP Address | Role |
|--------|------------|------|
| Laptop | 10.148.78.218 | FastAPI Server |
| ESP32 | 10.148.78.182 | Camera Device |

### Server Details
- **URL:** http://10.148.78.218:8000
- **Upload Endpoint:** /api/v1/inspection/{id}/image
- **Port:** 8000
- **Binding:** 0.0.0.0

---

## Configuration Required

### Config.h Values

```cpp
#define SERVER_URL "http://10.148.78.218:8000"  // ✅ Correct
#define DEVICE_TOKEN "test_token_12345"    // ✅ Correct
#define WIFI_SSID "Harshal"                        // ✅ Correct
#define WIFI_PASSWORD "your_password"              // ⚠️ Update if needed
```

---

## Acceptance Criteria

Phase 2D is successful when:

- [ ] ESP32 connects to Wi-Fi
- [ ] Server health check succeeds
- [ ] Camera captures 5 images to SD
- [ ] Inspection created on server with `planned_image_count: 5`
- [ ] All 5 images uploaded sequentially
- [ ] Server returns HTTP 201 Created for each image
- [ ] Serial Monitor shows upload progress for each image
- [ ] Upload summary shows correct counts
- [ ] All 5 images saved on laptop in correct folder
- [ ] Images saved with correct sequence numbers (001-005)
- [ ] Images are readable on laptop
- [ ] SD images preserved after upload
- [ ] Failed uploads don't cause device crash

---

## Next Phases

### Phase 2E (After Phase 2D passes)
- Implement retry logic for failed uploads
- Test Wi-Fi disconnection during upload
- Test duplicate upload handling
- Add upload queue system

### Phase 3
- Download and prepare datasets
- Set up MobileNet training
- Set up YOLO training

---

## API Endpoint Details

### Start Inspection

**Request:**
```
POST /api/v1/inspection/start HTTP/1.1
Host: 10.148.78.218:8000
Content-Type: application/json
Authorization: Bearer test_token_12345

{
  "device_id": "ESP32-001",
  "capture_mode": "sequence",
  "planned_image_count": 5
}
```

**Response (201 Created):**
```json
{
  "inspection_id": "insp_20261031_XXXXX_XXXXX",
  "status": "created",
  "server_config": {
    "max_image_size_mb": 5,
    "allowed_formats": ["image/jpeg"],
    "upload_timeout_seconds": 30
  },
  "timestamp": "2024-01-01T00:00:00Z"
}
```

### Upload Image

**Request:**
```
POST /api/v1/inspection/{inspection_id}/image HTTP/1.1
Host: 10.148.78.218:8000
Content-Type: multipart/form-data; boundary=----WebKitFormBoundary7MA4YWxkTrZu0gW
Authorization: Bearer test_token_12345

----WebKitFormBoundary7MA4YWxkTrZu0gW
Content-Disposition: form-data; name="image"; filename="image.jpg"
Content-Type: image/jpeg

{binary image data}
----WebKitFormBoundary7MA4YWxkTrZu0gW
Content-Disposition: form-data; name="sequence_number"

1
----WebKitFormBoundary7MA4YWxkTrZu0gW
Content-Disposition: form-data; name="capture_mode"

sequence
----WebKitFormBoundary7MA4YWxkTrZu0gW--
```

**Response (201 Created):**
```json
{
  "inspection_id": "insp_20261031_XXXXX_XXXXX",
  "image_id": "img_001",
  "sequence_number": 1,
  "status": "uploaded",
  "size_bytes": 12345,
  "timestamp": "2024-01-01T00:00:00Z"
}
```

---

## Compilation Status

**Arduino CLI:** Failed due to linker/cache issues

**Recommended:** Compile in Arduino IDE
1. Open `firmware/esp32/camera_capture/camera_capture.ino`
2. Click Verify (✓)
3. Click Upload (→)

---

## References

- Server API routes: `server/api/routes.py`
- Server API models: `server/api/models.py`
- API documentation: http://10.148.78.218:8000/docs
- Phase 2C documentation: `docs/PHASE2C_SINGLE_IMAGE_UPLOAD.md`
- Phase 2B documentation: `docs/PHASE2B_SERVER_HEALTH_CHECK.md`

---

**End of Phase 2D Documentation**
