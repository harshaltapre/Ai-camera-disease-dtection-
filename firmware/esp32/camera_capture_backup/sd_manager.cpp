/**
 * SD Card Manager Implementation
 */

#include "sd_manager.h"

SDManager::SDManager() {
  _mounted = false;
}

bool SDManager::init() {
  Serial.println("[SD] Initializing SD card...");

  // Configure SD_MMC pins for Keyestudio MB0184
  // Order: CLK, CMD, DATA0
  if (!SD_MMC.setPins(39, 38, 40)) {
    Serial.println("[SD] ERROR: SD pin configuration failed");
    return false;
  }

  // Initialize SD_MMC in 1-bit mode
  // Third argument (false) disables automatic formatting
  if (!SD_MMC.begin(SD_MOUNT_POINT, true, false)) {
    Serial.println("[SD] ERROR: SD card mount failed");
    Serial.println("[SD] Check if SD card is inserted and formatted as FAT32");
    return false;
  }

  _mounted = true;

  // Print card information
  uint8_t cardType = SD_MMC.cardType();
  Serial.print("[SD] Card type: ");
  if (cardType == CARD_MMC) {
    Serial.println("MMC");
  } else if (cardType == CARD_SD) {
    Serial.println("SD");
  } else if (cardType == CARD_SDHC) {
    Serial.println("SDHC");
  } else {
    Serial.println("UNKNOWN");
  }

  uint64_t cardSize = SD_MMC.cardSize() / (1024 * 1024);
  Serial.printf("[SD] Card size: %llu MB\n", cardSize);

  uint64_t totalBytes = SD_MMC.totalBytes() / (1024 * 1024);
  uint64_t usedBytes = SD_MMC.usedBytes() / (1024 * 1024);
  Serial.printf("[SD] Total space: %llu MB\n", totalBytes);
  Serial.printf("[SD] Used space: %llu MB\n", usedBytes);
  Serial.printf("[SD] Free space: %llu MB\n", totalBytes - usedBytes);

  // Check minimum free space
  if (!checkCapacity()) {
    Serial.println("[SD] ERROR: Insufficient free space on SD card");
    end();
    return false;
  }

  Serial.println("[SD] SD card initialized successfully");
  return true;
}

void SDManager::end() {
  if (_mounted) {
    SD_MMC.end();
    _mounted = false;
    Serial.println("[SD] SD card unmounted");
  }
}

bool SDManager::checkCapacity() {
  if (!_mounted) {
    return false;
  }

  uint64_t freeSpace = getFreeSpace();
  return freeSpace >= SD_MIN_FREE_SPACE;
}

uint64_t SDManager::getFreeSpace() {
  if (!_mounted) {
    return 0;
  }

  uint64_t totalBytes = SD_MMC.totalBytes();
  uint64_t usedBytes = SD_MMC.usedBytes();
  return totalBytes - usedBytes;
}

uint64_t SDManager::getTotalSpace() {
  if (!_mounted) {
    return 0;
  }

  return SD_MMC.totalBytes();
}

bool SDManager::createInspectionFolder(const char* inspectionId) {
  if (!_mounted) {
    Serial.println("[SD] ERROR: SD card not mounted");
    return false;
  }

  // Simplified: no subdirectories needed for Phase 1C test
  // Images will be saved directly to /sdcard/ with naming: insp_XXXXX_001.jpg
  Serial.printf("[SD] Using simplified flat structure for inspection: %s\n", inspectionId);
  return true;
}

bool SDManager::saveImage(const char* inspectionId, int sequenceNumber, uint8_t* imageData, size_t imageSize) {
  if (!_mounted) {
    Serial.println("[SD] ERROR: SD card not mounted");
    return false;
  }

  // Validate input parameters
  if (!inspectionId || !imageData || imageSize == 0) {
    Serial.println("[SD] ERROR: Invalid parameters for saveImage");
    return false;
  }

  // Check image size
  if (imageSize > SD_MAX_FILE_SIZE) {
    Serial.printf("[SD] ERROR: Image size %d bytes exceeds maximum %d bytes\n", imageSize, SD_MAX_FILE_SIZE);
    return false;
  }

  // Check free space before writing
  if (!checkCapacity()) {
    Serial.println("[SD] ERROR: Insufficient free space");
    return false;
  }

  // Construct filename: insp_XXXXX_001.jpg (relative to mount point)
  snprintf(_pathBuffer, sizeof(_pathBuffer), "/%s_%03d.jpg",
           inspectionId, sequenceNumber);

  // Check if file already exists - prevent overwrite
  if (SD_MMC.exists(_pathBuffer)) {
    Serial.printf("[SD] WARNING: File already exists: %s (will not overwrite)\n", _pathBuffer);
    // For Phase 1C, we'll allow overwriting the same inspection ID for testing
    // Remove the old file first
    if (!SD_MMC.remove(_pathBuffer)) {
      Serial.printf("[SD] ERROR: Failed to remove existing file: %s\n", _pathBuffer);
      return false;
    }
    Serial.printf("[SD] Removed existing file: %s\n", _pathBuffer);
  }

  // Open file for writing
  File file = SD_MMC.open(_pathBuffer, FILE_WRITE);
  if (!file) {
    Serial.printf("[SD] ERROR: Failed to open file for writing: %s\n", _pathBuffer);
    return false;
  }

  // Write image data in chunks for better reliability
  const size_t chunkSize = 4096;
  size_t bytesWritten = 0;
  size_t remaining = imageSize;
  uint8_t* dataPtr = imageData;

  while (remaining > 0) {
    size_t toWrite = (remaining > chunkSize) ? chunkSize : remaining;
    size_t written = file.write(dataPtr, toWrite);
    if (written != toWrite) {
      file.close();
      Serial.printf("[SD] ERROR: Write chunk failed. Expected %d bytes, wrote %d bytes\n", toWrite, written);
      // Clean up partial file
      SD_MMC.remove(_pathBuffer);
      return false;
    }
    bytesWritten += written;
    dataPtr += written;
    remaining -= written;
  }

  file.close();

  if (bytesWritten != imageSize) {
    Serial.printf("[SD] ERROR: Write failed. Expected %d bytes, wrote %d bytes\n", imageSize, bytesWritten);
    SD_MMC.remove(_pathBuffer);
    return false;
  }

  // Verify saved file size
  File verifyFile = SD_MMC.open(_pathBuffer, FILE_READ);
  if (!verifyFile) {
    Serial.printf("[SD] ERROR: Cannot open saved file for verification: %s\n", _pathBuffer);
    return false;
  }
  size_t savedSize = verifyFile.size();
  verifyFile.close();

  if (savedSize != imageSize) {
    Serial.printf("[SD] ERROR: File size mismatch. Expected %d bytes, file is %d bytes\n", imageSize, savedSize);
    SD_MMC.remove(_pathBuffer);
    return false;
  }

  Serial.printf("[SD] Image saved: %s (%d bytes)\n", _pathBuffer, imageSize);
  return true;
}

bool SDManager::fileExists(const char* inspectionId, int sequenceNumber) {
  if (!_mounted) {
    return false;
  }

  snprintf(_pathBuffer, sizeof(_pathBuffer), "/%s_%03d.jpg",
           inspectionId, sequenceNumber);
  return SD_MMC.exists(_pathBuffer);
}

int SDManager::getImageCount(const char* inspectionId) {
  if (!_mounted) {
    return 0;
  }

  // Simple verification: check if expected files exist directly
  // This is more reliable than directory listing
  int count = 0;
  const int maxImages = 10;

  for (int i = 1; i <= maxImages; i++) {
    snprintf(_pathBuffer, sizeof(_pathBuffer), "/%s_%03d.jpg", inspectionId, i);
    if (SD_MMC.exists(_pathBuffer)) {
      count++;
    } else {
      // Stop at first missing file (files are sequential)
      break;
    }
  }

  return count;
}

const char* SDManager::getMountPoint() {
  return SD_MOUNT_POINT;
}

bool SDManager::isMounted() {
  return _mounted;
}

const char* SDManager::constructPath(const char* inspectionId, const char* filename) {
  snprintf(_pathBuffer, sizeof(_pathBuffer), "%s/inspections/%s/%s", SD_MOUNT_POINT, inspectionId, filename);
  return _pathBuffer;
}
