/**
 * Serial Display Header
 * Mock display using Serial Monitor
 */

#ifndef SERIAL_DISPLAY_H
#define SERIAL_DISPLAY_H

#include "display_interface.h"

class SerialDisplay : public DisplayInterface {
public:
  SerialDisplay();

  void init() override;
  void clear() override;
  void print(const char* text) override;
  void println(const char* text) override;

  void showStartup() override;
  void showReady() override;
  void showCapturing(int current, int total) override;
  void showRepositionPrompt() override;
  void showUploading(int current, int total) override;
  void showProcessing(const char* stage, int progress) override;
  void showResult(const char* crop, const char* disease, const char* status) override;
  void showError(const char* errorMessage) override;

  void update() override;
};

#endif // SERIAL_DISPLAY_H
