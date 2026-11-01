/**
 * Serial Display Implementation
 * Mock display using Serial Monitor for debugging
 * Implements DisplayInterface for TFT abstraction
 */

#include "serial_display.h"
#include "config.h"

SerialDisplay::SerialDisplay() {
  // Constructor
}

void SerialDisplay::init() {
  Serial.println("[DISPLAY] Serial display initialized");
}

void SerialDisplay::clear() {
  // Serial monitor doesn't have a clear command
  // Just print a separator
  Serial.println("========================================");
}

void SerialDisplay::print(const char* text) {
  Serial.print(text);
}

void SerialDisplay::println(const char* text) {
  Serial.println(text);
}

void SerialDisplay::showStartup() {
  Serial.println("\n========================================");
  Serial.println("  PLANT DISEASE IDENTIFICATION SYSTEM");
  Serial.println("========================================");
  Serial.println("[DISPLAY] Initializing system...");
}

void SerialDisplay::showReady() {
  Serial.println("\n========================================");
  Serial.println("  READY TO SCAN");
  Serial.println("========================================");
  Serial.println("[DISPLAY] Press button to start inspection");
}

void SerialDisplay::showCapturing(int current, int total) {
  Serial.printf("[DISPLAY] Capturing view %d of %d...\n", current, total);
}

void SerialDisplay::showRepositionPrompt() {
  Serial.println("[DISPLAY] Turn leaf to expose another side");
  Serial.println("[DISPLAY] Reposition leaf before next capture");
}

void SerialDisplay::showUploading(int current, int total) {
  Serial.printf("[DISPLAY] Uploading image %d of %d...\n", current, total);
}

void SerialDisplay::showProcessing(const char* stage, int progress) {
  Serial.printf("[DISPLAY] Processing: %s (%d%%)\n", stage, progress);
}

void SerialDisplay::showResult(const char* crop, const char* disease, const char* status) {
  Serial.println("\n========================================");
  Serial.println("  FINAL ASSESSMENT");
  Serial.println("========================================");
  Serial.printf("Crop: %s\n", crop);
  Serial.printf("Disease: %s\n", disease);
  Serial.printf("Status: %s\n", status);
  Serial.println("========================================");
}

void SerialDisplay::showError(const char* errorMessage) {
  Serial.println("\n========================================");
  Serial.println("  ERROR");
  Serial.println("========================================");
  Serial.printf("Error: %s\n", errorMessage);
  Serial.println("========================================");
}

void SerialDisplay::update() {
  // No action needed for serial display
}
