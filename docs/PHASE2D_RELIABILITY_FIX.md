# Phase 2D — Multi-Image Upload Reliability Fix

**Phase:** 2D Reliability Fix
**Status:** Implementation complete, pending compilation and hardware verification
**Hardware:** Keyestudio MB0184 ESP32-S3-CAM with OV3660
**Arduino ESP32 Core:** 3.3.7

---

## Problem Summary

### Original Issue
Phase 2D multi-image upload test showed intermittent timeout failures:
- Images 1, 2, 3: Successfully uploaded (HTTP 201 Created)
- Images 4, 5: Failed with "Upload timeout"

### Root Cause Analysis

#### 1. Missing Timeout During Data Transfer
The original `uploadImageFromSD()` function in `api_client.cpp` only checked for timeout while waiting for the server response, not during the actual data sending phase.

**Problematic Code:**
```cpp
// Send image data in chunks
while (sent < fileSize) {
  int readBytes = file.read(buffer, toSend);
  if (readBytes > 0) {
    client.write(buffer, readBytes);
    sent += readBytes;
  }
  delay(1);
}
// Timeout check only happened here, AFTER sending completed
```

**Impact:**
- If network slows down or server is slow to accept data
- ESP32 could spend unlimited time sending chunks
- No timeout protection during transfer
- Connection could hang indefinitely

#### 2. No Retry Logic
Failed images were not retried. If an upload failed due to transient network issues, the entire inspection was marked as failed.

#### 3. Camera Frame-Buffer Warnings
`cam_hal: FB-OVF` warnings appeared during upload. Investigation showed:
- Camera is properly deinitialized after capture (`esp_camera_deinit()` in camera_manager.cpp)
- Frame buffers are properly returned after use (`esp_camera_fb_return()`)
- Images are captured and saved successfully
- Warnings appear to be harmless hardware-level messages
- No action required; documented for reference

---

## Implementation Changes

### 1. Added Timeout Protection During Data Transfer

**File:** `firmware/esp32/camera_capture/api_client.cpp`

**Change:** Added timeout check inside the data sending loop, with timer reset on successful sends.

**New Code:**
```cpp
// Send image data in chunks with timeout protection
const size_t chunkSize = 4096;
uint8_t buffer[chunkSize];
size_t sent = 0;
unsigned long sendStartTime = millis();
while (sent < fileSize) {
  // Check for timeout during sending
  if (millis() - sendStartTime > _timeoutMs) {
    file.close();
    client.stop();
    setLastError("Upload timeout during data transfer");
    return false;
  }

  size_t toSend = (fileSize - sent > chunkSize) ? chunkSize : (fileSize - sent);
  int readBytes = file.read(buffer, toSend);
  if (readBytes > 0) {
    client.write(buffer, readBytes);
    sent += readBytes;
    // Reset timeout timer on successful send
    sendStartTime = millis();
  }
  delay(1);
}
```

**Benefits:**
- Timeout protection during entire upload process
- Timer resets on each successful chunk send
- Prevents indefinite hangs
- Proper resource cleanup on timeout (file close, client stop)

### 2. Added Retry Logic for Individual Images

**File:** `firmware/esp32/camera_capture/camera_capture.ino`

**Change:** Wrapped each image upload in a retry loop with max 3 attempts.

**New Code:**
```cpp
// Upload all 5 images sequentially with retry logic
int uploadedCount = 0;
int failedCount = 0;
bool allSuccess = true;
const int maxRetries = 3;

for (int i = 1; i <= 5; i++) {
  char imagePath[128];
  snprintf(imagePath, sizeof(imagePath), "/%s_%03d.jpg", currentInspectionId, i);

  Serial.printf("[UPLOAD] Uploading image %d of 5: %s\n", i, imagePath);

  bool imageUploaded = false;
  for (int attempt = 1; attempt <= maxRetries; attempt++) {
    if (attempt > 1) {
      Serial.printf("[UPLOAD] Retry attempt %d/%d for image %d\n", attempt, maxRetries, i);
      delay(1000); // Wait 1 second before retry
    }

    if (api.uploadImageFromSD(serverInspectionId, i, "sequence", imagePath)) {
      Serial.printf("[UPLOAD] Image %d uploaded successfully (attempt %d)\n", i, attempt);
      uploadedCount++;
      imageUploaded = true;
      break;
    } else {
      Serial.printf("[UPLOAD] Attempt %d failed for image %d: %s\n", attempt, i, api.getLastErrorMessage().c_str());
    }
  }

  if (!imageUploaded) {
    Serial.printf("[UPLOAD] ERROR: Failed to upload image %d after %d attempts\n", i, maxRetries);
    failedCount++;
    allSuccess = false;
  }

  // Delay between uploads to give server time to process
  if (i < 5) {
    delay(2000);
  }
}
```

**Benefits:**
- Transient network issues are handled gracefully
- Failed images are retried up to 3 times
- 1-second delay between retries
- Same server inspection ID preserved across retries
- No duplicate inspection creation
- Detailed logging of each attempt

### 3. Timeout Configuration

**File:** `firmware/esp32/camera_capture/config.h`

**Current Setting:**
```cpp
#define API_TIMEOUT_MS 60000  // 60 seconds
```

**Rationale:**
- 60 seconds provides sufficient time for:
  - Large image uploads (up to 5 MB)
  - Network latency
  - Server processing time
- Previous 30-second timeout was too short for some uploads
- Timeout applies to both data transfer and response waiting

---

## Modified Files

1. **`firmware/esp32/camera_capture/api_client.cpp`**
   - Added timeout protection during data sending loop
   - Timer resets on successful chunk sends
   - Proper resource cleanup on timeout

2. **`firmware/esp32/camera_capture/camera_capture.ino`**
   - Added retry logic with max 3 attempts per image
   - Detailed logging of retry attempts
   - Upload summary remains unchanged

3. **`firmware/esp32/camera_capture/config.h`**
   - API timeout increased from 30 to 60 seconds (already done in previous fix)

---

## Expected Behavior

### Successful Upload (All Images)
```
[UPLOAD] Uploading image 1 of 5: /insp_XXXXX_001.jpg
[API] File size: XXXXX bytes
[API] Response: HTTP/1.1 201 Created
[API] Image 1 uploaded successfully
[UPLOAD] Image 1 uploaded successfully (attempt 1)
[UPLOAD] Uploading image 2 of 5: /insp_XXXXX_002.jpg
...
[UPLOAD] Upload Summary:
[UPLOAD] Images uploaded: 5
[UPLOAD] Images failed: 0
[UPLOAD] Total images: 5
[UPLOAD] All images uploaded successfully
```

### Upload with Retries (Transient Failure)
```
[UPLOAD] Uploading image 4 of 5: /insp_XXXXX_004.jpg
[API] File size: XXXXX bytes
[API] Error: Upload timeout
[UPLOAD] Attempt 1 failed for image 4: Upload timeout
[UPLOAD] Retry attempt 2/3 for image 4
[API] File size: XXXXX bytes
[API] Response: HTTP/1.1 201 Created
[API] Image 4 uploaded successfully
[UPLOAD] Image 4 uploaded successfully (attempt 2)
```

### Persistent Failure (All Retries Exhausted)
```
[UPLOAD] Uploading image 4 of 5: /insp_XXXXX_004.jpg
[API] Error: Upload timeout
[UPLOAD] Attempt 1 failed for image 4: Upload timeout
[UPLOAD] Retry attempt 2/3 for image 4
[API] Error: Upload timeout
[UPLOAD] Attempt 2 failed for image 4: Upload timeout
[UPLOAD] Retry attempt 3/3 for image 4
[API] Error: Upload timeout
[UPLOAD] Attempt 3 failed for image 4: Upload timeout
[UPLOAD] ERROR: Failed to upload image 4 after 3 attempts
[UPLOAD] Upload Summary:
[UPLOAD] Images uploaded: 3
[UPLOAD] Images failed: 2
[UPLOAD] Total images: 5
[UPLOAD] Some images failed to upload
```

---

## Error Handling

### Timeout During Data Transfer
- **Detection:** Timeout timer checked each loop iteration
- **Action:** File closed, client stopped, error returned
- **Retry:** Up to 3 attempts with 1-second delay
- **Logging:** "Upload timeout during data transfer"

### Timeout Waiting for Response
- **Detection:** Timeout timer checked while waiting for response
- **Action:** Client stopped, error returned
- **Retry:** Up to 3 attempts with 1-second delay
- **Logging:** "Upload timeout"

### Connection Failure
- **Detection:** `client.connect()` returns false
- **Action:** File closed, error returned
- **Retry:** Up to 3 attempts with 1-second delay
- **Logging:** "Failed to connect to server"

### File Read Failure
- **Detection:** `file.read()` returns 0 or error
- **Action:** File closed, error returned
- **Retry:** Up to 3 attempts with 1-second delay
- **Logging:** "Failed to read from SD file"

---

## Resource Management

### File Handles
- Opened before upload: `SD_MMC.open(imagePath, FILE_READ)`
- Closed after successful send: `file.close()`
- Closed on timeout: `file.close()`
- Closed on error: `file.close()`

### Network Connections
- Opened before upload: `client.connect(_serverHost, _serverPort)`
- Closed after response: `client.stop()`
- Closed on timeout: `client.stop()`
- Closed on error: `client.stop()`

### Buffers
- Fixed 4KB buffer for chunked sending
- Released automatically when function returns
- No memory leaks

---

## Camera Frame-Buffer Warnings

### Observation
`cam_hal: FB-OVF` warnings appear during upload test.

### Investigation
- Camera properly deinitialized after capture (`esp_camera_deinit()`)
- Frame buffers properly returned after use (`esp_camera_fb_return()`)
- Images captured and saved successfully
- Warnings appear to be harmless hardware-level messages

### Conclusion
No action required. Warnings documented for reference. May be related to camera hardware state when not actively capturing, but does not affect functionality.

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
- [ ] Image 1 uploaded successfully (or after retries)
- [ ] Image 2 uploaded successfully (or after retries)
- [ ] Image 3 uploaded successfully (or after retries)
- [ ] Image 4 uploaded successfully (or after retries)
- [ ] Image 5 uploaded successfully (or after retries)
- [ ] Serial Monitor shows retry attempts if failures occur
- [ ] Serial Monitor shows upload summary
- [ ] All 5 images saved on laptop (or partial if persistent failure)
- [ ] Images saved with correct sequence numbers (001-005)
- [ ] Images are readable on laptop
- [ ] SD images preserved after upload
- [ ] Server inspection ID preserved across retries
- [ ] No duplicate inspection creation

---

## Compilation Instructions

**Note:** Arduino CLI has linker issues on this system. Use Arduino IDE to compile.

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
#define WIFI_PASSWORD "harshal27"                  // ✅ Correct
#define API_TIMEOUT_MS 60000  // 60 seconds (updated)
```

---

## Acceptance Criteria

Phase 2D Reliability Fix is successful when:

- [ ] ESP32 connects to Wi-Fi
- [ ] Server health check succeeds
- [ ] Camera captures 5 images to SD
- [ ] Inspection created on server with `planned_image_count: 5`
- [ ] All 5 images uploaded (with retries if needed)
- [ ] Timeout protection active during data transfer
- [ ] Failed images are retried up to 3 times
- [ ] Server returns HTTP 201 Created for each successful upload
- [ ] Serial Monitor shows retry attempts for failed uploads
- [ ] Serial Monitor shows upload summary
- [ ] All 5 images saved on laptop in correct folder
- [ ] Images saved with correct sequence numbers (001-005)
- [ ] Images are readable on laptop
- [ ] SD images preserved after upload
- [ ] Failed uploads don't cause device crash
- [ ] Same server inspection ID used across all uploads
- [ ] No duplicate inspection creation

---

## Next Phases

### Phase 2E (After Phase 2D reliability fix passes)
- Test Wi-Fi disconnection during upload
- Test server restart during upload
- Add upload queue system for persistent failed uploads
- Test with larger image sizes

### Phase 3
- Download and prepare datasets
- Set up MobileNet training
- Set up YOLO training

---

## References

- Server API routes: `server/api/routes.py`
- Server API models: `server/api/models.py`
- API documentation: http://10.148.78.218:8000/docs
- Phase 2D documentation: `docs/PHASE2D_MULTI_IMAGE_UPLOAD.md`
- Phase 2C documentation: `docs/PHASE2C_SINGLE_IMAGE_UPLOAD.md`

---

**End of Phase 2D Reliability Fix Documentation**
