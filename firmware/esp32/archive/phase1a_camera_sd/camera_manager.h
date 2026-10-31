/**
 * Camera Manager - phase1a_camera_sd archive copy
 * ARCHIVE NOTE: Preserved from phase1a_camera_sd/ during Phase 1B consolidation.
 */

#ifndef CAMERA_MANAGER_H
#define CAMERA_MANAGER_H

#include <Arduino.h>
#include <esp_camera.h>
#include "config.h"

class CameraManager {
public:
  CameraManager();
  bool init();
  void end();
  bool captureImage();
  camera_fb_t* getFrameBuffer();
  void returnFrameBuffer(camera_fb_t* fb);
  bool setJpegQuality(uint8_t quality);
  bool setFrameSize(framesize_t size);
  bool isInitialized();
  sensor_t* getSensor();

private:
  bool _initialized;
  camera_config_t _config;
  uint8_t* _currentBuffer;
  size_t _currentSize;
  bool configureCamera();
};

#endif // CAMERA_MANAGER_H
