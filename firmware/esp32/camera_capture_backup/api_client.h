/**
 * API Client
 * Handles HTTP communication with FastAPI server
 */

#ifndef API_CLIENT_H
#define API_CLIENT_H

#include <Arduino.h>
#include <WiFi.h>
#include <WiFiClient.h>
#include <ArduinoJson.h>
#include "config.h"

class APIClient {
public:
  APIClient();

  // Configuration
  void setServerURL(const char* url);
  void setDeviceToken(const char* token);
  void setTimeout(unsigned long timeoutMs);

  // Health check
  bool healthCheck();
  bool healthCheckWithRetry(int maxRetries = 3);

  // Inspection operations
  bool startInspection(const char* deviceId, const char* captureMode, int plannedImageCount, char* inspectionId, size_t idLength);
  bool uploadImage(const char* inspectionId, int sequenceNumber, const char* captureMode, uint8_t* imageData, size_t imageSize);
  bool uploadImageFromSD(const char* inspectionId, int sequenceNumber, const char* captureMode, const char* imagePath);
  bool triggerAnalysis(const char* inspectionId, int imageCount);

  // Status
  bool isConnected();
  String getLastErrorMessage();

private:
  char _serverURL[128];
  char _deviceToken[64];
  char _serverHost[64];
  int _serverPort;
  unsigned long _timeoutMs;
  String _lastError;
  bool _initialized;

  // Helper functions
  bool parseStartInspectionResponse(const String& responseBody, char* inspectionId, size_t idLength);
  bool parseUploadResponse(const String& responseBody);
  void setLastError(const char* error);
  void parseServerURL();
};

#endif // API_CLIENT_H
