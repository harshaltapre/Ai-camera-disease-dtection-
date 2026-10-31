/**
 * Camera Manager Implementation
 */

#include "camera_manager.h"

CameraManager::CameraManager() {
  _initialized = false;
}

bool CameraManager::init() {
  Serial.println("[CAMERA] Initializing OV3660 camera...");

  // Configure camera settings
  _config.ledc_channel = LEDC_CHANNEL_0;
  _config.ledc_timer = LEDC_TIMER_0;
  _config.pin_d0 = Y2_GPIO_NUM;
  _config.pin_d1 = Y3_GPIO_NUM;
  _config.pin_d2 = Y4_GPIO_NUM;
  _config.pin_d3 = Y5_GPIO_NUM;
  _config.pin_d4 = Y6_GPIO_NUM;
  _config.pin_d5 = Y7_GPIO_NUM;
  _config.pin_d6 = Y8_GPIO_NUM;
  _config.pin_d7 = Y9_GPIO_NUM;
  _config.pin_xclk = XCLK_GPIO_NUM;
  _config.pin_pclk = PCLK_GPIO_NUM;
  _config.pin_vsync = VSYNC_GPIO_NUM;
  _config.pin_href = HREF_GPIO_NUM;
  _config.pin_sccb_sda = SIOD_GPIO_NUM;
  _config.pin_sccb_scl = SIOC_GPIO_NUM;
  _config.pin_pwdn = PWDN_GPIO_NUM;
  _config.pin_reset = RESET_GPIO_NUM;
  _config.xclk_freq_hz = CAMERA_XCLK_FREQ;
  _config.pixel_format = CAMERA_PIXEL_FORMAT;
  _config.frame_size = CAMERA_FRAME_SIZE;
  _config.jpeg_quality = CAMERA_JPEG_QUALITY;
  _config.fb_count = CAMERA_FB_COUNT;

  // Check PSRAM availability
  if (psramFound()) {
    Serial.println("[CAMERA] PSRAM detected");
    Serial.printf("[CAMERA] Total PSRAM: %d bytes\n", ESP.getPsramSize());
    Serial.printf("[CAMERA] Free PSRAM: %d bytes\n", ESP.getFreePsram());
  } else {
    Serial.println("[CAMERA] WARNING: PSRAM not detected");
    Serial.println("[CAMERA] Camera may not work without PSRAM");
  }

  // Initialize camera
  esp_err_t err = esp_camera_init(&_config);
  if (err != ESP_OK) {
    Serial.printf("[CAMERA] ERROR: Camera init failed with error 0x%x\n", err);
    return false;
  }

  _initialized = true;

  // Get sensor information
  sensor_t* s = esp_camera_sensor_get();
  Serial.println("[CAMERA] Camera initialized successfully");
  Serial.printf("[CAMERA] Sensor PID: 0x%x\n", s->id.PID);
  Serial.printf("[CAMERA] Frame size: %d\n", s->status.framesize);
  Serial.printf("[CAMERA] JPEG quality: %d\n", s->status.quality);

  return true;
}

void CameraManager::end() {
  if (_initialized) {
    esp_camera_deinit();
    _initialized = false;
    Serial.println("[CAMERA] Camera deinitialized");
  }
}

bool CameraManager::captureImage() {
  if (!_initialized) {
    Serial.println("[CAMERA] ERROR: Camera not initialized");
    return false;
  }

  // Capture happens when we get the frame buffer
  return true;
}

camera_fb_t* CameraManager::getFrameBuffer() {
  if (!_initialized) {
    Serial.println("[CAMERA] ERROR: Camera not initialized");
    return nullptr;
  }

  // Try to get frame buffer with retry mechanism
  camera_fb_t* fb = nullptr;
  int retryCount = 0;
  const int maxRetries = 3;

  while (retryCount < maxRetries && !fb) {
    fb = esp_camera_fb_get();
    if (!fb) {
      retryCount++;
      if (retryCount < maxRetries) {
        Serial.printf("[CAMERA] Retrying frame buffer capture (attempt %d/%d)\n", retryCount + 1, maxRetries);
        delay(100);
      }
    }
  }

  if (!fb) {
    Serial.println("[CAMERA] ERROR: Failed to get frame buffer after retries");
    return nullptr;
  }

  // Validate frame buffer
  if (fb->len == 0) {
    Serial.println("[CAMERA] ERROR: Frame buffer has zero length");
    esp_camera_fb_return(fb);
    return nullptr;
  }

  if (fb->buf == nullptr) {
    Serial.println("[CAMERA] ERROR: Frame buffer is null");
    esp_camera_fb_return(fb);
    return nullptr;
  }

  Serial.printf("[CAMERA] Image captured: %d bytes\n", fb->len);
  return fb;
}

void CameraManager::returnFrameBuffer(camera_fb_t* fb) {
  if (fb) {
    esp_camera_fb_return(fb);
  }
}

bool CameraManager::setJpegQuality(uint8_t quality) {
  if (!_initialized) {
    return false;
  }

  sensor_t* s = esp_camera_sensor_get();
  if (s) {
    s->set_quality(s, quality);
    Serial.printf("[CAMERA] JPEG quality set to %d\n", quality);
    return true;
  }

  return false;
}

bool CameraManager::setFrameSize(framesize_t size) {
  if (!_initialized) {
    return false;
  }

  sensor_t* s = esp_camera_sensor_get();
  if (s) {
    s->set_framesize(s, size);
    Serial.printf("[CAMERA] Frame size set to %d\n", size);
    return true;
  }

  return false;
}

bool CameraManager::isInitialized() {
  return _initialized;
}

sensor_t* CameraManager::getSensor() {
  if (_initialized) {
    return esp_camera_sensor_get();
  }
  return nullptr;
}

bool CameraManager::configureCamera() {
  // Additional configuration if needed
  return true;
}
