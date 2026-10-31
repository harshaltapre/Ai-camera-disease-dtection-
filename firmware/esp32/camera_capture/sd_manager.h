/**
 * SD Card Manager
 * Handles SD card initialization, file operations, and capacity checking
 * Uses SD_MMC 1-bit mode with verified pins (CMD=38, CLK=39, DATA0=40)
 */

#ifndef SD_MANAGER_H
#define SD_MANAGER_H

#include <Arduino.h>
#include <SD_MMC.h>
#include "config.h"

class SDManager {
public:
  SDManager();

  // Initialization
  bool init();
  void end();

  // Capacity checking
  bool checkCapacity();
  uint64_t getFreeSpace();
  uint64_t getTotalSpace();

  // File operations
  bool saveImage(const char* inspectionId, int sequenceNumber, uint8_t* imageData, size_t imageSize);
  bool fileExists(const char* inspectionId, int sequenceNumber);
  int getImageCount(const char* inspectionId);
  bool createInspectionFolder(const char* inspectionId);

  // Utility
  const char* getMountPoint();
  bool isMounted();

private:
  bool _mounted;
  char _pathBuffer[256];  // Buffer for file path construction

  // Helper to construct file path
  const char* constructPath(const char* inspectionId, const char* filename);
};

#endif // SD_MANAGER_H
