/**
 * Camera Manager
 * Handles OV3660 camera initialization and image capture
 * Uses verified pin mapping for Keyestudio MB0184
 */

#ifndef CAMERA_MANAGER_H
#define CAMERA_MANAGER_H

#include <Arduino.h>
#include <esp_camera.h>
#include "config.h"

class CameraManager {
public:
  CameraManager();

  // Initialization
  bool init();
  void end();

  // Capture operations
  bool captureImage();
  camera_fb_t* getFrameBuffer();
  void returnFrameBuffer(camera_fb_t* fb);

  // Configuration
  bool setJpegQuality(uint8_t quality);
  bool setFrameSize(framesize_t size);

  // Status
  bool isInitialized();
  sensor_t* getSensor();

private:
  bool _initialized;
  camera_config_t _config;
  uint8_t* _currentBuffer;
  size_t _currentSize;

  // Helper to configure camera
  bool configureCamera();
};

#endif // CAMERA_MANAGER_H
