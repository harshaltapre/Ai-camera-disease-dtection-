/**
 * Plant Disease Identification System - Phase 2D Firmware
 * Camera Capture, SD Card Storage, Wi-Fi Connectivity, and Multi-Image Upload
 *
 * Keyestudio MB0184 ESP32-S3 CAM with OV3660
 *
 * Verified Pin Assignments:
 * Camera: SIOD=4, SIOC=5, VSYNC=6, HREF=7, XCLK=15, Y9=16, Y8=17, Y7=18, Y6=12, Y5=10, Y4=8, Y3=9, Y2=11, PCLK=13
 * SD Card: CMD=38, CLK=39, DATA0=40 (SD_MMC 1-bit mode)
 *
 * Button GPIO: TBD (must be confirmed by user)
 * This firmware implements camera, SD, Wi-Fi and sequential multi-image upload
 * Button handling will be added after GPIO is confirmed
 */

#include <Arduino.h>
#include "config.h"
#include "camera_manager.h"
#include "sd_manager.h"
#include "serial_display.h"
#include "wifi_manager.h"
#include "api_client.h"

// Global objects
CameraManager camera;
SDManager sdCard;
SerialDisplay display;
WiFiManager wifi;
APIClient api;

// Inspection state
char currentInspectionId[INSPECTION_ID_LENGTH + 1];
int imageCount = 0;
bool inspectionActive = false;

// Function prototypes
void generateInspectionId(char* buffer, size_t length);
void printSystemInfo();
bool runCameraSDTest();
bool testImageUpload();

void setup() {
  // Initialize Serial Monitor
  Serial.begin(SERIAL_BAUD_RATE);
  Serial.setDebugOutput(true);
  delay(1000);

  Serial.println("\n========================================");
  Serial.println("  PLANT DISEASE IDENTIFICATION SYSTEM");
  Serial.println("  Phase 2D: Camera + SD + Wi-Fi + Multi-Image Upload");
  Serial.println("  Firmware Version: 2.1.0 (API Debug Build)");
  Serial.println("========================================");

  // Print system information
  printSystemInfo();

  // Initialize display
  display.init();
  display.showStartup();

  // Initialize camera
  Serial.println("\n--- Initializing Camera ---");
  if (!camera.init()) {
    display.showError("Camera initialization failed");
    Serial.println("[FATAL] Camera initialization failed. System halted.");
    while (true) {
      delay(1000);
    }
  }

  // Initialize SD card
  Serial.println("\n--- Initializing SD Card ---");
  if (!sdCard.init()) {
    display.showError("SD card initialization failed");
    Serial.println("[FATAL] SD card initialization failed. System halted.");
    Serial.println("Check: SD card inserted, formatted as FAT32");
    while (true) {
      delay(1000);
    }
  }

  // Initialize Wi-Fi
  Serial.println("\n--- Initializing Wi-Fi ---");
  Serial.println("[WIFI] Note: Update config.h with your Wi-Fi credentials");
  if (wifi.connect()) {
    Serial.println("[WIFI] Connected successfully");

    // Test server connection
    Serial.println("\n--- Testing Server Connection ---");
    Serial.printf("[API] Server URL: %s\n", SERVER_URL);
    Serial.printf("[API] ESP32 IP: %s\n", wifi.getIP().c_str());

    if (api.healthCheckWithRetry(3)) {
      Serial.println("[API] Server connection successful");
      delay(1000); // Allow connection to close properly
    } else {
      Serial.println("[API] Server connection failed");
      Serial.println("[API] Device will continue without server connection");
    }
  } else {
    Serial.println("[WIFI] Failed to connect");
    Serial.println("[WIFI] Device will continue without Wi-Fi");
  }

  // Ready for testing
  display.showReady();
  Serial.println("\n--- System Ready ---");
  Serial.println("Running automatic camera + SD test...");
  Serial.println("This will capture 5 test images and save them to SD card.\n");

  delay(2000);

  // Run automatic test
  if (runCameraSDTest()) {
    Serial.println("\n========================================");
    Serial.println("  TEST PASSED");
    Serial.println("========================================");
    Serial.println("Camera and SD card working correctly.");
    Serial.println("Images saved to SD card successfully.");
    display.showResult("Test", "Complete", "SUCCESS");

    // Test image upload
    Serial.println("\n--- Testing Multi-Image Upload ---");
    if (testImageUpload()) {
      Serial.println("[UPLOAD] Multi-image upload test PASSED");
    } else {
      Serial.println("[UPLOAD] Multi-image upload test FAILED");
    }
  } else {
    Serial.println("\n========================================");
    Serial.println("  TEST FAILED");
    Serial.println("========================================");
    display.showError("Test failed - check Serial Monitor");
  }
}

void loop() {
  // Monitor Wi-Fi connection
  wifi.update();

  // Handle reconnection if needed
  if (wifi.shouldReconnect()) {
    Serial.println("[WIFI] Attempting to reconnect...");
    if (wifi.reconnect()) {
      Serial.println("[WIFI] Reconnected successfully");
    }
  }

  delay(1000);
}

void printSystemInfo() {
  Serial.println("\n--- System Information ---");
  Serial.printf("Chip model: %s\n", ESP.getChipModel());
  Serial.printf("Chip revision: %d\n", ESP.getChipRevision());
  Serial.printf("CPU cores: %d\n", ESP.getChipCores());
  Serial.printf("CPU frequency: %d MHz\n", ESP.getCpuFreqMHz());
  Serial.printf("Flash size: %d MB\n", ESP.getFlashChipSize() / (1024 * 1024));
  Serial.printf("Free heap: %d bytes\n", ESP.getFreeHeap());
  Serial.printf("Free PSRAM: %d bytes\n", ESP.getFreePsram());
  Serial.println();
}

void generateInspectionId(char* buffer, size_t length) {
  // Generate inspection ID: insp_XXXXX (using millis for uniqueness)
  unsigned long id = millis();
  snprintf(buffer, length, "insp_%lu", id);
}

bool runCameraSDTest() {
  Serial.println("[TEST] Starting camera + SD card test\n");

  // Generate inspection ID
  generateInspectionId(currentInspectionId, sizeof(currentInspectionId));
  Serial.printf("[TEST] Inspection ID: %s\n", currentInspectionId);

  // Create inspection folder
  if (!sdCard.createInspectionFolder(currentInspectionId)) {
    Serial.println("[TEST] ERROR: Failed to create inspection folder");
    return false;
  }

  // Capture and save 5 test images
  int testImages = 5;
  bool allSuccess = true;

  for (int i = 1; i <= testImages; i++) {
    Serial.printf("[TEST] Capturing image %d of %d...\n", i, testImages);
    display.showCapturing(i, testImages);

    // Allow camera to settle
    delay(500);

    // Capture image
    camera_fb_t* fb = camera.getFrameBuffer();
    if (!fb) {
      Serial.printf("[TEST] ERROR: Failed to capture image %d\n", i);
      allSuccess = false;
      continue;
    }

    // Validate captured image
    if (fb->len == 0) {
      Serial.printf("[TEST] ERROR: Image %d has zero size\n", i);
      camera.returnFrameBuffer(fb);
      allSuccess = false;
      continue;
    }

    if (fb->len > SD_MAX_FILE_SIZE) {
      Serial.printf("[TEST] ERROR: Image %d size %d exceeds maximum %d\n", i, fb->len, SD_MAX_FILE_SIZE);
      camera.returnFrameBuffer(fb);
      allSuccess = false;
      continue;
    }

    if (fb->format != PIXFORMAT_JPEG) {
      Serial.printf("[TEST] ERROR: Image %d format is not JPEG (format: %d)\n", i, fb->format);
      camera.returnFrameBuffer(fb);
      allSuccess = false;
      continue;
    }

    // Save to SD card
    if (!sdCard.saveImage(currentInspectionId, i, fb->buf, fb->len)) {
      Serial.printf("[TEST] ERROR: Failed to save image %d\n", i);
      camera.returnFrameBuffer(fb);
      allSuccess = false;
      continue;
    }

    // Return frame buffer
    camera.returnFrameBuffer(fb);

    Serial.printf("[TEST] Image %d saved successfully (%d bytes)\n", i, fb->len);

    // Delay between captures
    if (i < testImages) {
      delay(1000);
      display.showRepositionPrompt();
      delay(1000);
    }
  }

  // Verify saved images
  Serial.println("\n[TEST] Verifying saved images...");
  int savedCount = sdCard.getImageCount(currentInspectionId);
  Serial.printf("[TEST] Images saved: %d\n", savedCount);
  Serial.printf("[TEST] Images expected: %d\n", testImages);

  if (savedCount != testImages) {
    Serial.println("[TEST] ERROR: Image count mismatch");
    allSuccess = false;
  }

  // Check SD card capacity
  uint64_t freeSpace = sdCard.getFreeSpace() / (1024 * 1024);
  Serial.printf("[TEST] Free space after test: %llu MB\n", freeSpace);

  if (allSuccess) {
    Serial.println("\n[TEST] All operations completed successfully");
  } else {
    Serial.println("\n[TEST] Some operations failed");
  }

  return allSuccess;
}

bool testImageUpload() {
  Serial.println("[UPLOAD] Testing multi-image upload to server");
  Serial.println("[UPLOAD] Uploading all 5 images from latest inspection");

  // Use the most recent inspection ID
  if (strlen(currentInspectionId) == 0) {
    Serial.println("[UPLOAD] ERROR: No inspection ID available");
    return false;
  }

  // Allow time for previous connections to close
  delay(1000);

  // Start inspection on server first with planned 5 images
  char serverInspectionId[64];
  if (!api.startInspection(DEVICE_ID, "sequence", 5, serverInspectionId, sizeof(serverInspectionId))) {
    Serial.println("[UPLOAD] ERROR: Failed to start inspection on server");
    return false;
  }

  Serial.printf("[UPLOAD] Server inspection ID: %s\n", serverInspectionId);
  Serial.println("[UPLOAD] Planned image count: 5");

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
      delay(3000);
    }
  }

  // Print upload summary
  Serial.println("\n[UPLOAD] Upload Summary:");
  Serial.printf("[UPLOAD] Images uploaded: %d\n", uploadedCount);
  Serial.printf("[UPLOAD] Images failed: %d\n", failedCount);
  Serial.printf("[UPLOAD] Total images: 5\n");

  if (allSuccess) {
    Serial.println("[UPLOAD] All images uploaded successfully");

    // Trigger analysis on server
    Serial.println("[UPLOAD] Triggering analysis on server...");
    if (api.triggerAnalysis(serverInspectionId, uploadedCount)) {
      Serial.println("[UPLOAD] Analysis triggered successfully");
    } else {
      Serial.printf("[UPLOAD] Failed to trigger analysis: %s\n", api.getLastErrorMessage().c_str());
    }
  } else {
    Serial.println("[UPLOAD] Some images failed to upload");
  }

  return allSuccess;
}
