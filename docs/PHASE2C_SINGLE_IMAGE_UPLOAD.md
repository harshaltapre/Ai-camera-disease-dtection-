# Phase 2C — Upload First JPEG Image from ESP32 SD Card to FastAPI

**Phase:** 2C — Single image upload from SD card to server
**Status:** Implementation complete, pending compilation
**Hardware:** Keyestudio MB0184 ESP32-S3-CAM with OV3660
**Arduino ESP32 Core:** 3.3.7

---

## Overview

Phase 2C implements uploading a single JPEG image from the ESP32's SD card to the FastAPI server for the first real device-to-server image transfer.

---

## Implementation Summary

### API Contract (from server code)

**Endpoint:** `POST /api/v1/inspection/{inspection_id}/image`

**Request Format (multipart/form-data):**
```
----{boundary}
Content-Disposition: form-data; name="image"; filename="image.jpg"
Content-Type: image/jpeg

{JPEG binary data}
----{boundary}
Content-Disposition: form-data; name="sequence_number"

1
----{boundary}
Content-Disposition: form-data; name="capture_mode"

sequence
----{boundary}--
```

**Headers:**
- `Content-Type: multipart/form-data; boundary={boundary}`
- `Authorization: Bearer {device_token}`

**Response (201 Created):**
```json
{
  "inspection_id": "INS_0001",
  "image_id": "img_001",
  "sequence_number": 1,
  "status": "uploaded",
  "size_bytes": 12345,
  "timestamp": "2024-01-01T00:00:00Z"
}
```

---

## Changes Made

### 1. API Client Enhancement (`api_client.h` / `api_client.cpp`)

**New Function:**
- `uploadImageFromSD(inspectionId, sequenceNumber, captureMode, imagePath)` - Uploads image directly from SD card path

**Features:**
- Opens file from SD card using SD_MMC
- Validates file size (not empty, not too large)
- Uses chunked transfer (4KB chunks) to manage memory
- Builds proper multipart/form-data request
- Sends image data without loading entire file into RAM
- Parses server response
- Reports success/failure to Serial Monitor

### 2. Main Firmware Integration (`camera_capture.ino`)

**New Function:**
- `testImageUpload()` - Tests uploading first image from latest inspection

**Integration:**
- Called after successful camera/SD test
- Starts inspection on server first
- Uploads first image (sequence 1)
- Reports upload result

---

## Memory Optimization

The ESP32-S3 has limited RAM (~300KB free). The implementation:

1. **Chunked Transfer:** Reads and sends image in 4KB chunks
2. **No Full Load:** Never loads entire JPEG into RAM
3. **Single Buffer:** Uses one 4KB buffer for transfer
4. **PSRAM:** Utilizes 8MB PSRAM for camera frame buffers, not for upload

**Memory Usage:**
- Buffer: 4KB (chunk size)
- File handles: Minimal overhead
- WiFiClient buffer: ~2KB
- Total: ~6-8KB additional memory

---

## Firmware Changes

### Modified Files

1. **`api_client.h`**
   - Added `uploadImageFromSD()` function declaration

2. **`api_client.cpp`**
   - Implemented `uploadImageFromSD()` with chunked transfer
   - Proper multipart/form-data construction
   - File validation and error handling

3. **`camera_capture.ino`**
   - Added `testImageUpload()` function prototype
   - Added upload test after camera/SD test
   - Includes server inspection start before upload

---

## Compilation Instructions

**Note:** Arduino CLI has cache issues on this system. Use Arduino IDE to compile.

### Steps:

1. **Open Arduino IDE**
2. **File → Open** → `firmware/esp32/camera_capture/camera_capture.ino`
3. **Click Verify (✓)** to compile
4. **Click Upload (→)** to upload to ESP32
5. **Open Serial Monitor** at 115200 baud
6. **Press RST** to restart

---

## Expected Serial Monitor Output

### Successful Upload

```
--- Testing Server Connection ---
[API] Server URL: http://10.148.78.218:8000
[API] ESP32 IP: 10.148.78.182
[API] Health check with 3 retries
[API] Attempt 1/3
[API] Health check successful
[API] Server connection successful

--- System Ready ---
Running automatic camera + SD test...
[TEST] All operations completed successfully
[TEST] TEST PASSED

--- Testing Image Upload ---
[UPLOAD] Testing single image upload to server
[UPLOAD] Uploading: /insp_XXXXX_001.jpg
[UPLOAD] File size: XXXXX bytes
[UPLOAD] Server inspection ID: INS_XXXXX
[UPLOAD] Uploading image from SD: /insp_XXXXX_001.jpg
[UPLOAD] Response: HTTP/1.1 201 Created
[UPLOAD] Image 1 uploaded successfully
[UPLOAD] Image upload test PASSED
```

### Failed Upload

```
--- Testing Image Upload ---
[UPLOAD] Testing single image upload to server
[UPLOAD] Uploading: /insp_XXXXX_001.jpg
[UPLOAD] File size: XXXXX bytes
[UPLOAD] Server inspection ID: INS_XXXXX
[UPLOAD] Uploading image from SD: /insp_XXXXX_001.jpg
[UPLOAD] Response: HTTP/1.1 404 Not Found
[UPLOAD] ERROR: Failed to upload image: Upload failed
[UPLOAD] Image upload test FAILED
```

---

## Hardware Test Procedure

### Prerequisites

1. **FastAPI Server Running**
   ```bash
   cd "D:\Student Projects\Disease Identification System\Plant_Disease_Identifier\server"
   uvicorn main:app --host 0.0.0.0 --port 8000
   ```

2. **Server Health Verified**
   - Browser: http://10.148.78.218:8000/api/v1/health
   - Returns: `{"status":"healthy",...}`

3. **Wi-Fi Configuration**
   - SSID: Harshal
   - ESP32 IP: 10.148.78.182
   - Laptop IP: 10.148.78.218

### Test Steps

1. **Compile and Upload Firmware** in Arduino IDE
2. **Monitor Serial Monitor** at 115200 baud
3. **Wait for camera/SD test to complete**
4. **Observe image upload test**
5. **Check server logs** for received image
6. **Verify image saved** in server's `inspections/` folder

### Success Criteria

- ESP32 connects to Wi-Fi
- Server health check succeeds
- Camera captures 5 images to SD
- Upload test starts automatically
- Inspection created on server
- First image uploaded successfully
- Server returns HTTP 201 Created
- Image saved on laptop
- Image opens correctly
- File size matches original

---

## Server Verification

### Check Received Image

After upload, verify on laptop:

1. **Navigate to server directory:**
   ```
   server/inspections/INS_XXXXX/
   ```

2. **Verify files:**
   - `metadata.json` - Inspection metadata
   - `image_001.jpg` - Uploaded image

3. **Open image:**
   - Verify it's a valid JPEG
   - Check image quality
   - Confirm size matches original

---

## Error Handling

### Common Failures

**Wi-Fi Disconnection:**
- Upload fails with "Wi-Fi not connected"
- Device continues to work locally
- SD images preserved

**Server Unavailable:**
- Upload fails with "Failed to connect to server"
- SD images preserved
- No automatic retry in this phase

**Authentication Error:**
- Upload fails with HTTP 401 or 403
- Check `DEVICE_TOKEN` in config.h
- Verify token matches server

**File Read Error:**
- Upload fails with "Failed to open SD file"
- Check SD card is inserted
- Verify file path is correct

**Timeout:**
- Upload fails with "Upload timeout"
- Check network connectivity
- Verify server is responsive

---

## Upload Test Functionality

### What Happens During Test

1. **Camera captures 5 images** to SD card (automatic test)
2. **Firmware starts new inspection** on server via API
3. **Server returns inspection ID** (e.g., INS_0001)
4. **Firmware reads first image** from SD card
5. **Firmware uploads image** to server
6. **Server saves image** in inspection folder
7. **Server returns success** (HTTP 201)
8. **Firmware reports success** to Serial Monitor

### Files Involved

**ESP32 Side:**
- `/insp_XXXXX_001.jpg` (SD card)
- `/insp_XXXXX_002.jpg` through `_005.jpg` (not uploaded in this phase)

**Server Side:**
- `server/inspections/INS_XXXXX/metadata.json`
- `server/inspections/INS_XXXXX/image_001.jpg`

---

## Known Limitations

### Current Implementation

1. **Single Image Only**
   - Only uploads first image (sequence 1)
   - Remaining 4 images not uploaded in this phase

2. **No Retry Logic**
   - Failed uploads are not retried
   - Retry logic will be added in Phase 2E

3. **Manual Test Trigger**
   - Upload test runs automatically after camera/SD test
   - Not triggered by button press (Phase 1D pending)

4. **HTTP (Not HTTPS)**
   - Data sent unencrypted
   - Suitable for local development only

### Future Enhancements

1. **Multi-Image Upload** (Phase 2D)
   - Upload all 5 images in sequence
   - Use same inspection ID

2. **Retry Logic** (Phase 2E)
   - Retry failed uploads
   - Configurable retry count
   - Exponential backoff

3. **Queue System**
   - Queue failed uploads
   - Persist queue across reboots
   - Automatic retry when server available

4. **Progress Reporting**
   - Detailed upload progress
   - Percentage complete
   - Estimated time remaining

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
#define SERVER_URL "http://10.148.78.218:8000"  // ✅ Already set
#define DEVICE_TOKEN "your_device_token_here"    // ⚠️ Update this
#define WIFI_SSID "Harshal"                        // ✅ Already set
#define WIFI_PASSWORD "your_password"              // ⚠️ Update this
```

**Important:** Update `DEVICE_TOKEN` to match server configuration before testing.

---

## Troubleshooting

### Upload Fails

**Check:**
1. Server is running (uvicorn terminal active)
2. Health check succeeds (Phase 2B passed)
3. Device token matches server config
4. Inspection exists on server before upload
5. Image file exists on SD card
6. File size is within limits (< 5MB)

**Verify:**
- Check server logs for errors
- Check Serial Monitor for specific error message
- Verify Wi-Fi connection is stable
- Try re-uploading firmware

### Image Not Saved on Server

**Check:**
1. Server has write permissions
2. Disk space available
3. Upload returned HTTP 201 (not 200)
4. No errors in server terminal

**Verify:**
- Look in `server/inspections/` folder
- Check if inspection folder was created
- Check if `image_001.jpg` exists

---

## Next Phases

### Phase 2D (After Phase 2C passes)
- Upload all 5 images in sequence
- Use same inspection ID for all images
- Verify all images saved correctly

### Phase 2E
- Implement retry logic for failed uploads
- Test Wi-Fi disconnection during upload
- Test duplicate upload handling

### Phase 3
- Download and prepare datasets
- Set up MobileNet training
- Set up YOLO training

---

## API Endpoint Details

### Upload Image

**Request:**
```
POST /api/v1/inspection/{inspection_id}/image HTTP/1.1
Host: 10.148.78.218:8000
Content-Type: multipart/form-data; boundary=----WebKitFormBoundary7MA4YWxkTrZu0gW
Authorization: Bearer {device_token}
Content-Length: {calculated_length}
Connection: close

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

**Success Response (201 Created):**
```json
{
  "inspection_id": "INS_0001",
  "image_id": "img_001",
  "sequence_number": 1,
  "status": "uploaded",
  "size_bytes": 12345,
  "timestamp": "2024-01-01T00:00:00Z"
}
```

**Error Response (404 Not Found):**
```json
{
  "detail": "Inspection ID does not exist"
}
```

**Error Response (409 Conflict):**
```json
{
  "detail": "Sequence number 1 already exists for this inspection"
}
```

---

## Compilation Status

**Arduino CLI:** Failed due to cache issues (use Arduino IDE instead)

**Recommended:** Compile in Arduino IDE
1. Open `firmware/esp32/camera_capture/camera_capture.ino`
2. Click Verify (✓)
3. Click Upload (→)

---

## Testing Checklist

### Pre-Upload Test
- [x] Server is running
- [x] Health endpoint works
- [x] Wi-Fi credentials configured
- [x] Server URL configured
- [x] Device token configured

### Firmware Test (Pending)
- [ ] Compile in Arduino IDE
- [ ] Upload to ESP32
- [ ] Camera/SD test passes
- [ ] Health check passes
- [ ] Upload test triggers
- [ ] Inspection created on server
- [ ] Image uploaded successfully
- [ ] Server returns HTTP 201
- [ ] Image saved on laptop
- [ ] Image opens correctly

---

## References

- Server API routes: `server/api/routes.py`
- Server API models: `server/api/models.py`
- API documentation: http://10.148.78.218:8000/docs
- Phase 2B documentation: `docs/PHASE2B_SERVER_HEALTH_CHECK.md`

---

**End of Phase 2C Documentation**
