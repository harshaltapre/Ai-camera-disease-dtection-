/**
 * Display Interface Abstraction
 * Allows switching between Serial Monitor mock and actual TFT display
 */

#ifndef DISPLAY_INTERFACE_H
#define DISPLAY_INTERFACE_H

#include <Arduino.h>

// Screen states
enum ScreenState {
  SCREEN_STARTUP,
  SCREEN_READY,
  SCREEN_CAPTURING,
  SCREEN_REPOSITION,
  SCREEN_UPLOADING,
  SCREEN_PROCESSING,
  SCREEN_RESULT,
  SCREEN_ERROR
};

class DisplayInterface {
public:
  virtual ~DisplayInterface() {}

  // Initialization
  virtual void init() = 0;

  // Clear display
  virtual void clear() = 0;

  // Basic text output
  virtual void print(const char* text) = 0;
  virtual void println(const char* text) = 0;

  // Screen-specific displays
  virtual void showStartup() = 0;
  virtual void showReady() = 0;
  virtual void showCapturing(int current, int total) = 0;
  virtual void showRepositionPrompt() = 0;
  virtual void showUploading(int current, int total) = 0;
  virtual void showProcessing(const char* stage, int progress) = 0;
  virtual void showResult(const char* crop, const char* disease, const char* status) = 0;
  virtual void showError(const char* errorMessage) = 0;

  // Utility
  virtual void update() = 0;
};

#endif // DISPLAY_INTERFACE_H
