/**
 * API Client Implementation
 * Uses WiFiClient directly for HTTP communication
 */

#include "api_client.h"
#include <SD_MMC.h>

APIClient::APIClient() {
  _initialized = false;
  _timeoutMs = API_TIMEOUT_MS;
  _serverPort = 8000;

  // Load configuration
  strncpy(_serverURL, SERVER_URL, sizeof(_serverURL) - 1);
  strncpy(_deviceToken, DEVICE_TOKEN, sizeof(_deviceToken) - 1);
  parseServerURL();
  _initialized = true;
}

void APIClient::parseServerURL() {
  // Parse server URL to extract host and port
  // Example: http://192.168.1.100:8000
  String urlStr = String(_serverURL);

  // Remove protocol
  int protocolEnd = urlStr.indexOf("://");
  if (protocolEnd >= 0) {
    urlStr = urlStr.substring(protocolEnd + 3);
  }

  // Extract port if present
  int portStart = urlStr.indexOf(':');
  if (portStart >= 0) {
    _serverPort = urlStr.substring(portStart + 1).toInt();
    strncpy(_serverHost, urlStr.substring(0, portStart).c_str(), sizeof(_serverHost) - 1);
  } else {
    _serverPort = 80;
    strncpy(_serverHost, urlStr.c_str(), sizeof(_serverHost) - 1);
  }

  Serial.printf("[API] Parsed server: %s:%d\n", _serverHost, _serverPort);
}

void APIClient::setServerURL(const char* url) {
  strncpy(_serverURL, url, sizeof(_serverURL) - 1);
  parseServerURL();
}

void APIClient::setDeviceToken(const char* token) {
  strncpy(_deviceToken, token, sizeof(_deviceToken) - 1);
}

void APIClient::setTimeout(unsigned long timeoutMs) {
  _timeoutMs = timeoutMs;
}

bool APIClient::healthCheck() {
  Serial.println(">>> HEALTH_CHECK_ENTRY_POINT <<<");

  if (!_initialized) {
    setLastError("API client not initialized");
    return false;
  }

  if (WiFi.status() != WL_CONNECTED) {
    setLastError("Wi-Fi not connected");
    return false;
  }

  Serial.printf("[API] Health check - Server: %s:%d\n", _serverHost, _serverPort);

  WiFiClient client;
  if (!client.connect(_serverHost, _serverPort)) {
    setLastError("Failed to connect to server");
    return false;
  }

  client.println("GET /api/v1/health HTTP/1.1");
  client.printf("Host: %s\r\n", _serverHost);
  client.println("Connection: close");
  client.println();

  unsigned long startTime = millis();
  while (client.available() == 0) {
    if (millis() - startTime > _timeoutMs) {
      client.stop();
      setLastError("Health check timeout");
      return false;
    }
    delay(10);
  }

  // Read response
  String response = "";
  while (client.available()) {
    response += (char)client.read();
  }
  client.stop();

  if (response.indexOf("200 OK") >= 0 || response.indexOf("\"status\":\"healthy\"") >= 0) {
    Serial.println("[API] Health check successful");
    Serial.printf("[API] Response: %s\n", response.c_str());
    return true;
  } else {
    setLastError("Health check failed");
    Serial.printf("[API] Response: %s\n", response.c_str());
    return false;
  }
}

bool APIClient::healthCheckWithRetry(int maxRetries) {
  Serial.printf("[API] Health check with %d retries\n", maxRetries);

  for (int attempt = 1; attempt <= maxRetries; attempt++) {
    Serial.printf("[API] Attempt %d/%d\n", attempt, maxRetries);

    if (healthCheck()) {
      return true;
    }

    if (attempt < maxRetries) {
      Serial.printf("[API] Retrying in 2 seconds...\n");
      delay(2000);
    }
  }

  Serial.printf("[API] Health check failed after %d attempts\n", maxRetries);
  return false;
}

bool APIClient::startInspection(const char* deviceId, const char* captureMode, int plannedImageCount, char* inspectionId, size_t idLength) {
  Serial.println("========================================");
  Serial.println(">>> START_INSPECTION v2.1.0 DEBUG <<<");
  Serial.println("========================================");

  if (!_initialized) {
    Serial.println("[DEBUG] ERROR: API client not initialized");
    setLastError("API client not initialized");
    return false;
  }

  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("[DEBUG] ERROR: Wi-Fi not connected");
    setLastError("Wi-Fi not connected");
    return false;
  }

  Serial.printf("[DEBUG] Wi-Fi status: Connected\n");
  Serial.printf("[DEBUG] ESP32 IP: %s\n", WiFi.localIP().toString().c_str());
  Serial.printf("[DEBUG] Server host: [%s]\n", _serverHost);
  Serial.printf("[DEBUG] Server port: %d\n", _serverPort);
  Serial.printf("[DEBUG] Timeout: %lu ms\n", _timeoutMs);

  Serial.println("[DEBUG] Creating WiFiClient...");
  WiFiClient client;
  Serial.println("[DEBUG] WiFiClient created");

  Serial.printf("[DEBUG] Attempting client.connect(%s, %d)...\n", _serverHost, _serverPort);

  unsigned long connectStartTime = millis();
  bool connected = client.connect(_serverHost, _serverPort);
  unsigned long connectDuration = millis() - connectStartTime;

  Serial.printf("[DEBUG] connect() returned: %s\n", connected ? "TRUE" : "FALSE");
  Serial.printf("[DEBUG] Connection attempt duration: %lu ms\n", connectDuration);

  if (!connected) {
    Serial.printf("[DEBUG] ERROR: Connection failed\n");
    setLastError("Failed to connect to server");
    return false;
  }

  Serial.printf("[DEBUG] Connected to server successfully\n");

  // Create JSON request body
  StaticJsonDocument<256> doc;
  doc["device_id"] = deviceId;
  doc["capture_mode"] = captureMode;
  doc["planned_image_count"] = plannedImageCount;

  String requestBody;
  serializeJson(doc, requestBody);

  Serial.printf("[API] Starting inspection for device %s\n", deviceId);
  Serial.printf("[API] Request URL: POST /api/v1/inspection/start\n");
  Serial.printf("[API] Request body: %s\n", requestBody.c_str());

  client.println("POST /api/v1/inspection/start HTTP/1.1");
  client.printf("Host: %s\r\n", _serverHost);
  client.println("Content-Type: application/json");
  client.printf("Authorization: Bearer %s\r\n", _deviceToken);
  client.printf("Content-Length: %d\r\n", requestBody.length());
  client.println("Connection: close");
  client.println();
  client.println(requestBody);

  Serial.printf("[API] Request sent, waiting for response...\n");

  unsigned long startTime = millis();
  while (client.available() == 0) {
    if (millis() - startTime > _timeoutMs) {
      client.stop();
      setLastError("Start inspection timeout");
      Serial.printf("[API] Timeout after %lu ms\n", _timeoutMs);
      return false;
    }
    delay(10);
  }

  // Read response
  String response = "";
  while (client.available()) {
    response += (char)client.read();
  }
  client.stop();

  Serial.printf("[API] Response received (%d bytes)\n", response.length());
  Serial.printf("[API] Response: %s\n", response.substring(0, 300).c_str());

  // Check for HTTP 201 Created
  if (response.indexOf("201 Created") >= 0) {
    Serial.println("[API] Inspection started successfully");
    return parseStartInspectionResponse(response, inspectionId, idLength);
  } else {
    setLastError("Start inspection failed");
    Serial.printf("[API] HTTP status not 201 Created\n");
    return false;
  }
}

bool APIClient::uploadImage(const char* inspectionId, int sequenceNumber, const char* captureMode, uint8_t* imageData, size_t imageSize) {
  if (!_initialized) {
    setLastError("API client not initialized");
    return false;
  }

  if (WiFi.status() != WL_CONNECTED) {
    setLastError("Wi-Fi not connected");
    return false;
  }

  WiFiClient client;
  if (!client.connect(_serverHost, _serverPort)) {
    setLastError("Failed to connect to server");
    return false;
  }

  Serial.printf("[API] Uploading image %d (%d bytes)\n", sequenceNumber, imageSize);
  Serial.printf("[API] Upload URL: POST /api/v1/inspection/%s/image\n", inspectionId);

  // Build multipart/form-data boundary
  String boundary = "----WebKitFormBoundary7MA4YWxkTrZu0gW";

  // Calculate content length
  String header = "--" + boundary + "\r\n";
  header += "Content-Disposition: form-data; name=\"image\"; filename=\"image.jpg\"\r\n";
  header += "Content-Type: image/jpeg\r\n\r\n";

  String middle = "\r\n--" + boundary + "\r\n";
  middle += "Content-Disposition: form-data; name=\"sequence_number\"\r\n\r\n";
  middle += String(sequenceNumber) + "\r\n";

  String middle2 = "\r\n--" + boundary + "\r\n";
  middle2 += "Content-Disposition: form-data; name=\"capture_mode\"\r\n\r\n";
  middle2 += String(captureMode) + "\r\n";

  String footer = "--" + boundary + "--\r\n";

  size_t contentLength = header.length() + imageSize + middle.length() + middle2.length() + footer.length();

  Serial.printf("[API] Content-Length: %d\n", contentLength);

  client.println("POST /api/v1/inspection/" + String(inspectionId) + "/image HTTP/1.1");
  client.printf("Host: %s\r\n", _serverHost);
  client.println("Content-Type: multipart/form-data; boundary=" + boundary);
  client.printf("Authorization: Bearer %s\r\n", _deviceToken);
  client.printf("Content-Length: %d\r\n", contentLength);
  client.println("Connection: close");
  client.println();

  // Send multipart data
  client.print(header);
  client.write(imageData, imageSize);
  client.print(middle);
  client.print(middle2);
  client.print(footer);

  unsigned long startTime = millis();
  while (client.available() == 0) {
    if (millis() - startTime > _timeoutMs) {
      client.stop();
      setLastError("Upload timeout");
      return false;
    }
    delay(10);
  }

  // Read response
  String response = "";
  while (client.available()) {
    response += (char)client.read();
  }
  client.stop();

  // Extract HTTP status code
  int statusCode = 0;
  int spacePos = response.indexOf(' ');
  if (spacePos > 0) {
    statusCode = response.substring(spacePos + 1, spacePos + 4).toInt();
  }

  Serial.printf("[API] HTTP Status Code: %d\n", statusCode);
  Serial.printf("[API] Response: %s\n", response.substring(0, 300).c_str());

  if (statusCode == 201) {
    Serial.printf("[API] Image %d uploaded successfully\n", sequenceNumber);
    return true;
  } else {
    setLastError("Upload failed");
    Serial.printf("[API] Upload failed with status %d\n", statusCode);
    return false;
  }
}

bool APIClient::parseStartInspectionResponse(const String& responseBody, char* inspectionId, size_t idLength) {
  // Find JSON body (skip HTTP headers)
  int jsonStart = responseBody.indexOf("{");
  if (jsonStart < 0) {
    setLastError("No JSON in response");
    return false;
  }

  String jsonBody = responseBody.substring(jsonStart);

  StaticJsonDocument<512> doc;
  DeserializationError error = deserializeJson(doc, jsonBody);

  if (error) {
    setLastError("Failed to parse JSON response");
    return false;
  }

  const char* id = doc["inspection_id"];
  if (id) {
    strncpy(inspectionId, id, idLength - 1);
    inspectionId[idLength - 1] = '\0';
    Serial.printf("[API] Inspection ID: %s\n", inspectionId);
    return true;
  }

  setLastError("No inspection_id in response");
  return false;
}

bool APIClient::parseUploadResponse(const String& responseBody) {
  // Find JSON body
  int jsonStart = responseBody.indexOf("{");
  if (jsonStart < 0) {
    return false;
  }

  String jsonBody = responseBody.substring(jsonStart);

  StaticJsonDocument<512> doc;
  DeserializationError error = deserializeJson(doc, jsonBody);

  if (error) {
    return false;
  }

  const char* status = doc["status"];
  if (status && strcmp(status, "uploaded") == 0) {
    return true;
  }

  return false;
}

bool APIClient::uploadImageFromSD(const char* inspectionId, int sequenceNumber, const char* captureMode, const char* imagePath) {
  if (!_initialized) {
    setLastError("API client not initialized");
    return false;
  }

  if (WiFi.status() != WL_CONNECTED) {
    setLastError("Wi-Fi not connected");
    return false;
  }

  Serial.printf("[API] Uploading image from SD: %s\n", imagePath);
  Serial.printf("[API] Upload URL: POST /api/v1/inspection/%s/image\n", inspectionId);
  Serial.printf("[API] Sequence number: %d\n", sequenceNumber);
  Serial.printf("[API] Capture mode: %s\n", captureMode);

  // Open file from SD card
  File file = SD_MMC.open(imagePath, FILE_READ);
  if (!file) {
    setLastError("Failed to open SD file");
    Serial.printf("[API] ERROR: Cannot open file %s\n", imagePath);
    return false;
  }

  size_t fileSize = file.size();
  if (fileSize == 0) {
    file.close();
    setLastError("File is empty");
    Serial.printf("[API] ERROR: File is empty\n");
    return false;
  }

  if (fileSize > SD_MAX_FILE_SIZE) {
    file.close();
    setLastError("File too large");
    Serial.printf("[API] ERROR: File too large (%d bytes)\n", fileSize);
    return false;
  }

  Serial.printf("[API] File size: %d bytes\n", fileSize);

  // Connect to server
  WiFiClient client;
  if (!client.connect(_serverHost, _serverPort)) {
    file.close();
    setLastError("Failed to connect to server");
    return false;
  }

  // Build multipart/form-data boundary
  String boundary = "----WebKitFormBoundary7MA4YWxkTrZu0gW";

  // Calculate content length
  String header = "--" + boundary + "\r\n";
  header += "Content-Disposition: form-data; name=\"image\"; filename=\"image.jpg\"\r\n";
  header += "Content-Type: image/jpeg\r\n\r\n";

  String middle = "\r\n--" + boundary + "\r\n";
  middle += "Content-Disposition: form-data; name=\"sequence_number\"\r\n\r\n";
  middle += String(sequenceNumber) + "\r\n";

  String middle2 = "\r\n--" + boundary + "\r\n";
  middle2 += "Content-Disposition: form-data; name=\"capture_mode\"\r\n\r\n";
  middle2 += String(captureMode) + "\r\n";

  String footer = "--" + boundary + "--\r\n";

  size_t contentLength = header.length() + fileSize + middle.length() + middle2.length() + footer.length();

  Serial.printf("[API] Content-Length: %d\n", contentLength);

  client.println("POST /api/v1/inspection/" + String(inspectionId) + "/image HTTP/1.1");
  client.printf("Host: %s\r\n", _serverHost);
  client.println("Content-Type: multipart/form-data; boundary=" + boundary);
  client.printf("Authorization: Bearer %s\r\n", _deviceToken);
  client.printf("Content-Length: %d\r\n", contentLength);
  client.println("Connection: close");
  client.println();

  // Send multipart data
  client.print(header);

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

  client.print(middle);
  client.print(middle2);
  client.print(footer);

  file.close();

  // Wait for response
  unsigned long startTime = millis();
  while (client.available() == 0) {
    if (millis() - startTime > _timeoutMs) {
      client.stop();
      setLastError("Upload timeout");
      return false;
    }
    delay(10);
  }

  // Read response
  String response = "";
  while (client.available()) {
    response += (char)client.read();
  }
  client.stop();

  // Extract HTTP status code
  int statusCode = 0;
  int spacePos = response.indexOf(' ');
  if (spacePos > 0) {
    statusCode = response.substring(spacePos + 1, spacePos + 4).toInt();
  }

  Serial.printf("[API] HTTP Status Code: %d\n", statusCode);
  Serial.printf("[API] Response: %s\n", response.substring(0, 300).c_str());

  if (statusCode == 201) {
    Serial.printf("[API] Image %d uploaded successfully\n", sequenceNumber);
    return true;
  } else {
    setLastError("Upload failed");
    Serial.printf("[API] Upload failed with status %d\n", statusCode);
    return false;
  }
}

bool APIClient::isConnected() {
  return WiFi.status() == WL_CONNECTED;
}

String APIClient::getLastErrorMessage() {
  return _lastError;
}

void APIClient::setLastError(const char* error) {
  _lastError = String(error);
  Serial.printf("[API] Error: %s\n", error);
}

bool APIClient::triggerAnalysis(const char* inspectionId, int imageCount) {
  if (!_initialized) {
    setLastError("API client not initialized");
    return false;
  }

  if (WiFi.status() != WL_CONNECTED) {
    setLastError("Wi-Fi not connected");
    return false;
  }

  Serial.printf("[API] Triggering analysis for inspection %s (%d images)\n", inspectionId, imageCount);

  WiFiClient client;
  if (!client.connect(_serverHost, _serverPort)) {
    setLastError("Failed to connect to server");
    return false;
  }

  // Build JSON request body
  StaticJsonDocument<64> doc;
  doc["image_count"] = imageCount;
  String requestBody;
  serializeJson(doc, requestBody);

  client.println("POST /api/v1/inspection/" + String(inspectionId) + "/analyze HTTP/1.1");
  client.printf("Host: %s\r\n", _serverHost);
  client.println("Content-Type: application/json");
  client.printf("Authorization: Bearer %s\r\n", _deviceToken);
  client.printf("Content-Length: %d\r\n", requestBody.length());
  client.println("Connection: close");
  client.println();
  client.print(requestBody);

  unsigned long startTime = millis();
  while (client.available() == 0) {
    if (millis() - startTime > _timeoutMs) {
      client.stop();
      setLastError("Analysis trigger timeout");
      return false;
    }
    delay(10);
  }

  String response = "";
  while (client.available()) {
    response += (char)client.read();
  }
  client.stop();

  Serial.printf("[API] Analysis trigger response: %s\n", response.substring(0, 200).c_str());

  if (response.indexOf("202 Accepted") >= 0) {
    Serial.printf("[API] Analysis triggered successfully\n");
    return true;
  } else {
    setLastError("Analysis trigger failed");
    Serial.printf("[API] Error: %s\n", response.c_str());
    return false;
  }
}
