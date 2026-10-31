# Phase 2A — Wi-Fi Connectivity and Image Upload

**Phase:** 2A — ESP32 Wi-Fi connection and FastAPI image upload
**Status:** Implementation complete, compilation successful
**Hardware:** Keyestudio MB0184 ESP32-S3-CAM with OV3660
**Arduino ESP32 Core:** 3.3.7

---

## Overview

Phase 2A implements Wi-Fi connectivity between the ESP32 device and the laptop's FastAPI server, enabling image upload for remote processing.

---

## Implementation Summary

### New Modules

#### 1. Wi-Fi Manager (`wifi_manager.h` / `wifi_manager.cpp`)

**Features:**
- Configurable Wi-Fi SSID and password (via `config.h`)
- Connection timeout handling
- Automatic reconnection monitoring
- Connection status reporting
- Non-blocking connection checks

**Key Functions:**
- `connect()` - Connect to Wi-Fi network
- `disconnect()` - Disconnect from Wi-Fi
- `isConnected()` - Check connection status
- `reconnect()` - Attempt reconnection
- `update()` - Periodic connection monitoring (call in loop)
- `getIP()` - Get assigned IP address
- `getRSSI()` - Get signal strength

**Configuration (in `config.h`):**
```cpp
#define WIFI_SSID "YOUR_WIFI_SSID"
#define WIFI_PASSWORD "YOUR_WIFI_PASSWORD"
#define WIFI_TIMEOUT_MS 30000  // 30 seconds
#define WIFI_RECONNECT_INTERVAL_MS 5000  // 5 seconds
```

#### 2. API Client (`api_client.h` / `api_client.cpp`)

**Features:**
- HTTP communication with FastAPI server using WiFiClient
- Bearer token authentication
- JSON request/response parsing with ArduinoJson
- Health check endpoint
- Inspection start endpoint
- Image upload endpoint (multipart/form-data)
- Error handling and timeout management

**Key Functions:**
- `healthCheck()` - Verify server availability
- `startInspection()` - Create new inspection session
- `uploadImage()` - Upload JPEG image to server
- `setServerURL()` - Configure server URL
- `setDeviceToken()` - Configure authentication token

**Configuration (in `config.h`):**
```cpp
#define SERVER_URL "http://192.168.1.100:8000"
#define DEVICE_TOKEN "your_device_token_here"
#define API_TIMEOUT_MS 30000  // 30 seconds
```

**API Endpoints:**
- `GET /api/v1/health` - Health check
- `POST /api/v1/inspection/start` - Start inspection
- `POST /api/v1/inspection/{inspection_id}/image` - Upload image

---

## Firmware Changes

### Updated Files

1. **`camera_capture.ino`**
   - Added Wi-Fi and API client includes
   - Added WiFiManager and APIClient global objects
   - Added Wi-Fi initialization in `setup()`
   - Added Wi-Fi monitoring in `loop()`
   - Preserved existing camera and SD functionality

### New Files

1. **`wifi_manager.h`** - Wi-Fi manager class declaration
2. **`wifi_manager.cpp`** - Wi-Fi manager implementation
3. **`api_client.h`** - API client class declaration
4. **`api_client.cpp`** - API client implementation

---

## Compilation Result

```
Sketch uses 1023746 bytes (32%) of program storage space. Maximum is 3145728 bytes.
Global variables use 56884 bytes (17%) of dynamic memory, leaving 270796 bytes for local variables. Maximum is 327680 bytes.
```

**Status:** ✅ SUCCESS — No compilation errors

---

## Configuration Required

### 1. Wi-Fi Credentials

Update `firmware/esp32/camera_capture/config.h`:
```cpp
#define WIFI_SSID "Your_WiFi_Network_Name"
#define WIFI_PASSWORD "Your_WiFi_Password"
```

### 2. Server URL

Update `firmware/esp32/camera_capture/config.h`:
```cpp
#define SERVER_URL "http://YOUR_LAPTOP_IP:8000"
```

To find your laptop's IP:
- Windows: `ipconfig` (look for IPv4 under Wi-Fi adapter)
- macOS: `ifconfig` or `ip a` (look for inet under en0)
- Linux: `ip addr` or `ifconfig`

### 3. Device Token

Update `firmware/esp32/camera_capture/config.h`:
```cpp
#define DEVICE_TOKEN "your_secure_token_here"
```

This token must match the token expected by the FastAPI server (configured in `server/config.py`).

---

## Server Setup

### Start the FastAPI Server

```bash
cd "D:\Student Projects\Disease Identification System\Plant_Disease_Identifier\server"

# Install dependencies (if not already done)
python -m pip install -r requirements.txt

# Start server
uvicorn main:app --host 0.0.0.0 --port 8000
```

The server will:
- Listen on all interfaces (0.0.0.0)
- Accept connections on port 8000
- Serve API documentation at `http://localhost:8000/docs`

### Verify Server

Open in browser:
- `http://localhost:8000` - Root endpoint
- `http://localhost:8000/docs` - API documentation (Swagger UI)
- `http://localhost:8000/api/v1/health` - Health check

---

## Network Requirements

### Wi-Fi Network

Both ESP32 and laptop must be:
- Connected to the same Wi-Fi network
- Able to communicate on the local network
- No firewall blocking port 8000

### Firewall Configuration

If the laptop firewall blocks incoming connections:
- Windows: Allow port 8000 in Windows Defender Firewall
- macOS: Allow connections in System Preferences → Security → Firewall
- Linux: Configure iptables or ufw to allow port 8000

---

## Usage Workflow

### Phase 2A Test Procedure

1. **Configure Wi-Fi credentials** in `config.h`
2. **Configure server URL** with laptop's IP address
3. **Configure device token** matching server
4. **Upload firmware** to ESP32
5. **Start FastAPI server** on laptop
6. **Monitor Serial Monitor** at 115200 baud
7. **Verify Wi-Fi connection** in Serial Monitor output
8. **Test health check** (manual call or automatic)

### Expected Serial Monitor Output

```
========================================
  PLANT DISEASE IDENTIFICATION SYSTEM
  Phase 2A: Camera + SD + Wi-Fi
========================================

--- System Information ---
Chip model: ESP32-S3
...
Free PSRAM: 8384788 bytes

--- Initializing Camera ---
[CAMERA] PSRAM detected
[CAMERA] Camera initialized successfully

--- Initializing SD Card ---
[SD] Card type: SDHC
[SD] SD card initialized successfully

--- Initializing Wi-Fi ---
[WIFI] Connecting to Wi-Fi...
[WIFI] SSID: Your_Network
...
[WIFI] Connected successfully!
[WIFI] IP address: 192.168.1.XXX
[WIFI] Signal strength: -XX dBm

--- System Ready ---
Running automatic camera + SD test...
```

---

## Error Handling

### Wi-Fi Connection Failures

**Symptoms:**
- `[WIFI] ERROR: Connection timeout`
- `[WIFI] Failed to connect`

**Solutions:**
- Verify Wi-Fi SSID and password are correct
- Check Wi-Fi network availability
- Ensure ESP32 is within range
- Verify Wi-Fi security mode (WPA2 is recommended)

### Server Connection Failures

**Symptoms:**
- `[API] Failed to connect to server`
- `[API] Health check timeout`

**Solutions:**
- Verify server is running
- Check server URL is correct
- Verify laptop IP address
- Ensure both devices on same network
- Check firewall settings
- Verify port 8000 is not blocked

### Authentication Failures

**Symptoms:**
- `[API] Start inspection failed` (401 Unauthorized)

**Solutions:**
- Verify device token matches server configuration
- Check token is not expired
- Ensure Bearer token format is correct

---

## API Contract Summary

### Start Inspection

**Endpoint:** `POST /api/v1/inspection/start`

**Headers:**
```
Authorization: Bearer {device_token}
Content-Type: application/json
```

**Request Body:**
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
  "inspection_id": "INS_0001",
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

**Endpoint:** `POST /api/v1/inspection/{inspection_id}/image`

**Headers:**
```
Authorization: Bearer {device_token}
Content-Type: multipart/form-data; boundary={boundary}
```

**Request Body (multipart/form-data):**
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

## Testing Checklist

### Wi-Fi Connection Test
- [ ] ESP32 connects to Wi-Fi
- [ ] IP address is assigned
- [ ] Signal strength is acceptable (> -70 dBm)
- [ ] Connection remains stable

### Server Connection Test
- [ ] Server is running on laptop
- [ ] Health check succeeds
- [ ] Server is reachable from ESP32
- [ ] No firewall blocking

### Image Upload Test
- [ ] Start inspection succeeds
- [ ] Inspection ID is received
- [ ] Image upload succeeds
- [ ] Server confirms upload
- [ ] Image is saved on server

### Error Handling Test
- [ ] Wi-Fi disconnection is detected
- [ ] Reconnection is attempted
- [ ] Server unavailable is handled
- [ ] Authentication failure is reported

---

## Known Limitations

### Current Implementation

1. **Simplified Multipart Upload**
   - Current implementation uses basic multipart/form-data with WiFiClient
   - Not as robust as HTTPClient library
   - May need refinement for large files

2. **No Automatic Upload**
   - Current firmware only initializes Wi-Fi and API client
   - Does not automatically upload captured images
   - Upload workflow will be integrated with button handling in Phase 1D

3. **No Retry Logic**
   - Failed uploads are not automatically retried
   - Retry logic will be added in future phases

### Future Enhancements

1. **Robust Multipart Library**
   - Consider using ESP32 multipart library
   - Better error handling for chunked uploads

2. **Automatic Upload After Capture**
   - Integrate upload with button capture workflow
   - Upload images immediately after inspection completes

3. **Queue System**
   - Queue failed uploads for retry
   - Persist queue across reboots

4. **Progress Reporting**
   - Detailed upload progress via Serial Monitor
   - Estimated time remaining

---

## Security Notes

### Credentials

- **Never commit real credentials** to Git
- Use `.env` files for environment variables
- Replace placeholder values before deployment
- Use strong device tokens

### Network Security

- **Development only:** Current setup uses HTTP (not HTTPS)
- **Production:** Implement HTTPS for secure communication
- **Token security:** Rotate device tokens periodically
- **Network isolation:** Keep development network isolated

---

## Next Steps

### Phase 1D (Pending)
- Implement external button GPIO selection
- Implement button manager (debouncing, short/long press)
- Integrate upload workflow with button capture
- Test multi-image inspection with upload

### Phase 2B (After Phase 1D)
- Implement automatic upload after inspection
- Add retry logic for failed uploads
- Implement upload queue system
- Add detailed progress reporting

---

## Troubleshooting

### Wi-Fi Won't Connect

1. Check credentials in `config.h`
2. Verify network availability
3. Check ESP32 antenna connection
4. Try different Wi-Fi network
5. Reduce Wi-Fi timeout in config

### Server Unreachable

1. Verify server is running
2. Check laptop IP address
3. Verify both devices on same network
4. Check firewall settings
5. Try pinging ESP32 from laptop

### Upload Fails

1. Check server logs for errors
2. Verify device token matches
3. Check inspection ID is valid
4. Verify image format is JPEG
5. Check image size is within limits

---

## References

- [ESP32 Wi-Fi Documentation](https://docs.espressif.com/projects/arduino-esp32/en/latest/esp32/wifi.html)
- [FastAPI Documentation](https://fastapi.tiangolo.com/)
- [ArduinoJson Documentation](https://arduinojson.org/)
- Server API documentation: `http://localhost:8000/docs`

---

**End of Phase 2A Documentation**
