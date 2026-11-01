/**
 * Wi-Fi Manager
 * Handles Wi-Fi connection, reconnection, and status monitoring
 */

#ifndef WIFI_MANAGER_H
#define WIFI_MANAGER_H

#include <Arduino.h>
#include <WiFi.h>
#include "config.h"

class WiFiManager {
public:
  WiFiManager();

  // Connection management
  bool connect();
  void disconnect();
  bool isConnected();
  bool reconnect();

  // Status
  String getSSID();
  String getIP();
  int getRSSI();
  String getStatusString();

  // Configuration
  void setSSID(const char* ssid);
  void setPassword(const char* password);
  void setTimeout(unsigned long timeoutMs);

  // Monitoring
  void update();  // Call this in loop() to check connection status
  bool shouldReconnect();

private:
  char _ssid[64];
  char _password[64];
  unsigned long _timeoutMs;
  unsigned long _lastCheckTime;
  unsigned long _reconnectInterval;
  bool _initialized;
  bool _connected;

  // Helper functions
  void printConnectionInfo();
  bool waitForConnection();
};

#endif // WIFI_MANAGER_H
