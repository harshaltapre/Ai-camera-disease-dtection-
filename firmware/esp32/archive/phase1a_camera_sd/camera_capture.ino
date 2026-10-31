/**
 * Plant Disease Identification System - Phase 1 Firmware
 * Camera Capture and SD Card Storage
 *
 * Keyestudio MB0184 ESP32-S3 CAM with OV3660
 *
 * Verified Pin Assignments:
 * Camera: SIOD=4, SIOC=5, VSYNC=6, HREF=7, XCLK=15, Y9=16, Y8=17, Y7=18, Y6=12, Y5=10, Y4=8, Y3=9, Y2=11, PCLK=13
 * SD Card: CMD=38, CLK=39, DATA0=40 (SD_MMC 1-bit mode)
 *
 * Button GPIO: TBD (must be confirmed by user)
 * This firmware implements camera and SD functionality without button handling
 * Button will be added after GPIO is confirmed
 *
 * ARCHIVE NOTE: Preserved from phase1a_camera_sd/ during Phase 1B consolidation.
 * This version has correct pin_sccb_sda / pin_sccb_scl fields in camera_manager.cpp.
 */

#include <Arduino.h>
#include "config.h"
#include "camera_manager.h"
#include "sd_manager.h"
#include "serial_display.h"

// Global objects
CameraManager camera;
SDManager sdCard;
SerialDisplay display;

// Inspection state
char currentInspectionId[INSPECTION_ID_LENGTH + 1];
int imageCount = 0;
bool inspectionActive = false;

// Function prototypes
void generateInspectionId(char* buffer, size_t length);
void printSystemInfo();
bool runCameraSDTest();

void setup() {
  Serial.begin(SERIAL_BAUD_RATE);
  Serial.setDebugOutput(true);
  delay(1000);

  Serial.println("\n========================================");
  Serial.println("  PLANT DISEASE IDENTIFICATION SYSTEM");
  Serial.println("  Phase 1: Camera + SD Card Test");
  Serial.println("========================================");

  printSystemInfo();
  display.init();
  display.showStartup();

  Serial.println("\n--- Initializing Camera ---");
  if (!camera.init()) {
    display.showError("Camera initialization failed");
    Serial.println("[FATAL] Camera initialization failed. System halted.");
    while (true) { delay(1000); }
  }

  Serial.println("\n--- Initializing SD Card ---");
  if (!sdCard.init()) {
    display.showError("SD card initialization failed");
    Serial.println("[FATAL] SD card initialization failed. System halted.");
    Serial.println("Check: SD card inserted, formatted as FAT32");
    while (true) { delay(1000); }
  }

  display.showReady();
  Serial.println("\n--- System Ready ---");
  Serial.println("Running automatic camera + SD test...");
  Serial.println("This will capture 5 test images and save them to SD card.\n");
  delay(2000);

  if (runCameraSDTest()) {
    Serial.println("\n========================================");
    Serial.println("  TEST PASSED");
    Serial.println("========================================");
    display.showResult("Test", "Complete", "SUCCESS");
  } else {
    Serial.println("\n========================================");
    Serial.println("  TEST FAILED");
    Serial.println("========================================");
    display.showError("Test failed - check Serial Monitor");
  }
}

void loop() {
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
  snprintf(buffer, length, "insp_%ld", millis());
}

bool runCameraSDTest() {
  Serial.println("[TEST] Starting camera + SD card test\n");

  generateInspectionId(currentInspectionId, sizeof(currentInspectionId));
  Serial.printf("[TEST] Inspection ID: %s\n", currentInspectionId);

  if (!sdCard.createInspectionFolder(currentInspectionId)) {
    Serial.println("[TEST] ERROR: Failed to create inspection folder");
    return false;
  }

  int testImages = 5;
  bool allSuccess = true;

  for (int i = 1; i <= testImages; i++) {
    Serial.printf("[TEST] Capturing image %d of %d...\n", i, testImages);
    display.showCapturing(i, testImages);
    delay(500);

    camera_fb_t* fb = camera.getFrameBuffer();
    if (!fb) { allSuccess = false; continue; }

    if (fb->len == 0) {
      camera.returnFrameBuffer(fb); allSuccess = false; continue;
    }
    if (fb->len > SD_MAX_FILE_SIZE) {
      camera.returnFrameBuffer(fb); allSuccess = false; continue;
    }
    if (fb->format != PIXFORMAT_JPEG) {
      camera.returnFrameBuffer(fb); allSuccess = false; continue;
    }

    if (!sdCard.saveImage(currentInspectionId, i, fb->buf, fb->len)) {
      camera.returnFrameBuffer(fb); allSuccess = false; continue;
    }

    camera.returnFrameBuffer(fb);
    Serial.printf("[TEST] Image %d saved successfully (%d bytes)\n", i, fb->len);

    if (i < testImages) {
      delay(1000);
      display.showRepositionPrompt();
      delay(1000);
    }
  }

  int savedCount = sdCard.getImageCount(currentInspectionId);
  if (savedCount != testImages) { allSuccess = false; }

  uint64_t freeSpace = sdCard.getFreeSpace() / (1024 * 1024);
  Serial.printf("[TEST] Free space after test: %llu MB\n", freeSpace);

  return allSuccess;
}
