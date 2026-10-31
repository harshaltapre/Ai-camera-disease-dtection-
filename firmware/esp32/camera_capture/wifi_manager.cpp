/**
 * Wi-Fi Manager Implementation
 */

#include "wifi_manager.h"

WiFiManager::WiFiManager() {
  _initialized = false;
  _connected = false;
  _timeoutMs = WIFI_TIMEOUT_MS;
  _lastCheckTime = 0;
  _reconnectInterval = WIFI_RECONNECT_INTERVAL_MS;

  // Load credentials from config
  strncpy(_ssid, WIFI_SSID, sizeof(_ssid) - 1);
  strncpy(_password, WIFI_PASSWORD, sizeof(_password) - 1);
  _initialized = true;
}

void WiFiManager::setSSID(const char* ssid) {
  strncpy(_ssid, ssid, sizeof(_ssid) - 1);
}

void WiFiManager::setPassword(const char* password) {
  strncpy(_password, password, sizeof(_password) - 1);
}

void WiFiManager::setTimeout(unsigned long timeoutMs) {
  _timeoutMs = timeoutMs;
}

bool WiFiManager::connect() {
  if (!_initialized) {
    Serial.println("[WIFI] ERROR: WiFiManager not initialized");
    return false;
  }

  Serial.println("[WIFI] Connecting to Wi-Fi...");
  Serial.printf("[WIFI] SSID: %s\n", _ssid);

  // Set WiFi mode
  WiFi.mode(WIFI_STA);

  // Start connection
  WiFi.begin(_ssid, _password);

  // Wait for connection with timeout
  if (waitForConnection()) {
    _connected = true;
    printConnectionInfo();
    return true;
  } else {
    Serial.println("[WIFI] ERROR: Connection timeout");
    _connected = false;
    return false;
  }
}

bool WiFiManager::waitForConnection() {
  unsigned long startTime = millis();

  while (WiFi.status() != WL_CONNECTED) {
    if (millis() - startTime > _timeoutMs) {
      return false;
    }
    delay(500);
    Serial.print(".");
  }

  Serial.println();
  return true;
}

void WiFiManager::disconnect() {
  Serial.println("[WIFI] Disconnecting from Wi-Fi");
  WiFi.disconnect();
  _connected = false;
  delay(100);
}

bool WiFiManager::isConnected() {
  return WiFi.status() == WL_CONNECTED;
}

bool WiFiManager::reconnect() {
  Serial.println("[WIFI] Attempting to reconnect...");
  disconnect();
  delay(1000);
  return connect();
}

String WiFiManager::getSSID() {
  return String(_ssid);
}

String WiFiManager::getIP() {
  if (isConnected()) {
    return WiFi.localIP().toString();
  }
  return "Not connected";
}

int WiFiManager::getRSSI() {
  if (isConnected()) {
    return WiFi.RSSI();
  }
  return -999;
}

String WiFiManager::getStatusString() {
  switch (WiFi.status()) {
    case WL_IDLE_STATUS: return "Idle";
    case WL_NO_SSID_AVAIL: return "No SSID available";
    case WL_SCAN_COMPLETED: return "Scan complete";
    case WL_CONNECTED: return "Connected";
    case WL_CONNECT_FAILED: return "Connection failed";
    case WL_CONNECTION_LOST: return "Connection lost";
    case WL_DISCONNECTED: return "Disconnected";
    default: return "Unknown";
  }
}

void WiFiManager::update() {
  // Periodically check connection status
  if (millis() - _lastCheckTime > _reconnectInterval) {
    _lastCheckTime = millis();

    if (!isConnected() && _connected) {
      Serial.println("[WIFI] Connection lost");
      _connected = false;
    }
  }
}

bool WiFiManager::shouldReconnect() {
  return !isConnected() && _initialized;
}

void WiFiManager::printConnectionInfo() {
  Serial.println("[WIFI] Connected successfully!");
  Serial.printf("[WIFI] IP address: %s\n", getIP().c_str());
  Serial.printf("[WIFI] Signal strength: %d dBm\n", getRSSI());
  Serial.printf("[WIFI] MAC address: %s\n", WiFi.macAddress().c_str());
}
