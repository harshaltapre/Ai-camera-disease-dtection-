# Phase 2B — ESP32 to FastAPI Server Health Check

**Phase:** 2B — Server connectivity verification
**Status:** Implementation complete, compilation successful
**Hardware:** Keyestudio MB0184 ESP32-S3-CAM with OV3660
**Arduino ESP32 Core:** 3.3.7

---

## Overview

Phase 2B implements automatic server health check after Wi-Fi connection to verify the ESP32 can communicate with the FastAPI server on the laptop.

---

## Implementation Summary

### Changes Made

#### 1. API Client Enhancement (`api_client.h` / `api_client.cpp`)

**New Function:**
- `healthCheckWithRetry(int maxRetries)` - Performs health check with configurable retry logic

**Enhanced Function:**
- `healthCheck()` - Now prints full server response for debugging

**Retry Logic:**
- Attempts health check up to `maxRetries` times
- 2-second delay between attempts
- Reports each attempt to Serial Monitor
- Returns true on first successful connection

#### 2. Main Firmware Integration (`camera_capture.ino`)

**Added to setup():**
- Server connection test after successful Wi-Fi connection
- Displays server URL and ESP32 IP
- Calls `healthCheckWithRetry(3)` with 3 retry attempts
- Reports success or failure
- Allows device to continue even if server check fails

---

## Compilation Result

```
Sketch uses 1038642 bytes (33%) of program storage space. Maximum is 3145728 bytes.
Global variables use 58140 bytes (17%) of dynamic memory, leaving 269540 bytes for local variables. Maximum is 327680 bytes.
```

**Status:** ✅ SUCCESS — No compilation errors

---

## Files Modified

1. **`firmware/esp32/camera_capture/api_client.h`**
   - Added `healthCheckWithRetry()` function declaration

2. **`firmware/esp32/camera_capture/api_client.cpp`**
   - Implemented `healthCheckWithRetry()` with retry logic
   - Enhanced `healthCheck()` to print full response

3. **`firmware/esp32/camera_capture/camera_capture.ino`**
   - Added server health check after Wi-Fi connection
   - Added connection status reporting

---

## Server Configuration

### Laptop IP Address
- **Confirmed:** 10.148.78.218
- **ESP32 IP:** 10.148.78.182
- **Both on same subnet:** 10.148.78.x ✅

### Server Configuration
- **Host:** 0.0.0.0 (all interfaces)
- **Port:** 8000
- **Server URL:** http://10.148.78.218:8000

### Health Endpoint
- **URL:** http://10.148.78.218:8000/api/v1/health
- **Method:** GET
- **Response:**
```json
{
  "status": "healthy",
  "server_version": "1.0.0",
  "timestamp": "2026-10-30T20:48:32.287017Z"
}
```

---

## Expected Serial Monitor Output

### Successful Connection

```
--- Initializing Wi-Fi ---
[WIFI] Connecting to Wi-Fi...
[WIFI] SSID: Harshal
...
[WIFI] Connected successfully!
[WIFI] IP address: 10.148.78.182
[WIFI] Signal strength: -44 dBm

--- Testing Server Connection ---
[API] Server URL: http://10.148.78.218:8000
[API] ESP32 IP: 10.148.78.182
[API] Health check with 3 retries
[API] Attempt 1/3
[API] Health check successful
[API] Response: {"status":"healthy","server_version":"1.0.0","timestamp":"..."}
[API] Server connection successful
```

### Failed Connection (Server Offline)

```
--- Testing Server Connection ---
[API] Server URL: http://10.148.78.218:8000
[API] ESP32 IP: 10.148.78.182
[API] Health check with 3 retries
[API] Attempt 1/3
[API] Error: Failed to connect to server
[API] Retrying in 2 seconds...
[API] Attempt 2/3
[API] Error: Failed to connect to server
[API] Retrying in 2 seconds...
[API] Attempt 3/3
[API] Error: Failed to connect to server
[API] Health check failed after 3 attempts
[API] Server connection failed
[API] Device will continue without server connection
```

---

## Hardware Test Procedure

### Prerequisites

1. **Start FastAPI Server**
   ```bash
   cd "D:\Student Projects\Disease Identification System\Plant_Disease_Identifier\server"
   uvicorn main:app --host 0.0.0.0 --port 8000
   ```

2. **Verify Server is Running**
   - Open browser: http://10.148.78.218:8000/api/v1/health
   - Should return: `{"status":"healthy",...}`

3. **Check Windows Firewall**
   - Ensure port 8000 is not blocked
   - Allow Python/uvicorn through firewall if prompted

### Test Steps

1. **Upload Firmware**
   - Compile updated firmware
   - Upload to ESP32
   - Press RST to restart

2. **Monitor Serial Monitor**
   - Open Serial Monitor at 115200 baud
   - Watch for Wi-Fi connection
   - Observe server health check output

3. **Verify Results**
   - ✅ Wi-Fi connects successfully
   - ✅ Server health check succeeds
   - ✅ Camera and SD test passes
   - ✅ All 5 images captured and saved

### Success Criteria

- ESP32 connects to Wi-Fi network
- ESP32 receives IP address (10.148.78.x)
- Server health check returns "healthy"
- Camera and SD functionality remains operational
- Device continues to work even if server check fails

---

## Troubleshooting

### Health Check Fails

**Possible Causes:**
1. Server not running
2. Wrong server IP address
3. Firewall blocking connection
4. Different Wi-Fi networks
5. Port 8000 blocked

**Solutions:**
1. Verify server is running: `uvicorn main:app --host 0.0.0.0 --port 8000`
2. Check server IP: Run `ipconfig` on laptop
3. Temporarily disable Windows Firewall for testing
4. Ensure ESP32 and laptop on same Wi-Fi network
5. Check server is listening on `0.0.0.0`, not `127.0.0.1`

### Wi-Fi Connects but Server Unreachable

**Check:**
- ESP32 IP and laptop IP on same subnet (both 10.148.78.x)
- Laptop firewall allows port 8000
- Server is actually running (check terminal)

**Test:**
- Ping ESP32 from laptop: `ping 10.148.78.182`
- Try accessing health endpoint from phone on same network

---

## Network Configuration Summary

### Current Configuration

| Device | IP Address | Role |
|--------|------------|------|
| Laptop | 10.148.78.218 | FastAPI Server |
| ESP32 | 10.148.78.182 | Camera Device |

### Subnet
- **Network:** 10.148.78.0/24
- **Gateway:** 10.148.78.143
- **Mask:** 255.255.255.0

### Server Details
- **Protocol:** HTTP
- **Port:** 8000
- **Binding:** 0.0.0.0 (all interfaces)
- **Health Endpoint:** /api/v1/health

---

## Security Notes

### Credentials
- Wi-Fi password stored in `config.h` (plaintext)
- Device token stored in `config.h` (plaintext)
- **Important:** Do not commit real credentials to Git

### Network Security
- HTTP (not HTTPS) - development only
- No encryption for data in transit
- Suitable for local development
- **Not** suitable for production deployment

### Future Security
- Implement HTTPS for production
- Use secure credential storage
- Add mutual TLS authentication
- Implement rate limiting

---

## Next Phases

### Phase 2C (Next)
- Upload single JPEG image from SD card to server
- Test image upload endpoint
- Verify file saved on laptop

### Phase 2D
- Upload all 5 images under one inspection ID
- Implement inspection start workflow
- Verify all images saved in correct folder

### Phase 2E
- Test retry logic for failed uploads
- Test duplicate upload handling
- Test Wi-Fi disconnection during upload

### Phase 3
- Download and prepare datasets
- Set up MobileNet training
- Set up YOLO training

---

## API Contract

### Health Check Endpoint

**Request:**
```
GET /api/v1/health HTTP/1.1
Host: 10.148.78.218:8000
Connection: close
```

**Response (200 OK):**
```json
{
  "status": "healthy",
  "server_version": "1.0.0",
  "timestamp": "2026-10-30T20:48:32.287017Z"
}
```

**Error Response (500 Internal Server Error):**
```json
{
  "detail": "Internal server error"
}
```

---

## Remaining Work

### Immediate (Phase 2C)
- Implement image upload from SD card
- Test single image upload
- Verify image saved on server

### Future
- Implement automatic upload after inspection
- Add upload queue for failed uploads
- Implement retry logic for uploads
- Add progress reporting for uploads

---

## Testing Checklist

### Server Connection Test
- [x] Server starts successfully
- [x] Health endpoint accessible from browser
- [x] Health endpoint returns valid JSON
- [x] Laptop IP verified: 10.148.78.218
- [x] ESP32 and laptop on same subnet

### Firmware Test (Pending)
- [ ] Upload updated firmware to ESP32
- [ ] Wi-Fi connects successfully
- [ ] Server health check succeeds
- [ ] Serial Monitor shows server response
- [ ] Camera and SD test still passes
- [ ] Device continues if server check fails

---

## References

- FastAPI server: `server/main.py`
- API routes: `server/api/routes.py`
- API models: `server/api/models.py`
- API documentation: http://10.148.78.218:8000/docs

---

**End of Phase 2B Documentation**
