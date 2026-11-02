/**
 * Simple TFLite Model Test for ESP32-S3
 * Purpose: Verify TFLite Micro can allocate tensors and run inference
 * Model: Simple fully connected network (10 input -> 16 -> 8 -> 3 output)
 */

#include <Arduino.h>
#include <SD_MMC.h>
#include <esp_psram.h>

// TFLite Micro includes
#include <tensorflow/lite/micro/micro_interpreter.h>
#include <tensorflow/lite/micro/micro_mutable_op_resolver.h>
#include <tensorflow/lite/schema/schema_generated.h>

// ============================================================
// CONFIGURATION
// ============================================================

#define MODEL_PATH "/plant_ai/model/simple_test_model_int8.tflite"
#define TENSOR_ARENA_SIZE (64 * 1024)  // 64 KB - much smaller for simple model
#define NUM_OUTPUTS 3

// ============================================================
// GLOBAL VARIABLES
// ============================================================

uint8_t* tensor_arena = nullptr;
uint8_t* model_buffer = nullptr;
size_t model_size = 0;

const tflite::Model* model = nullptr;
tflite::MicroInterpreter* interpreter = nullptr;
tflite::MicroMutableOpResolver<4> resolver;  // Only need 4 operators

#define SD_CLK_GPIO 39
#define SD_CMD_GPIO 38
#define SD_D0_GPIO 40

void setup() {
  Serial.begin(115200);
  delay(1000);

  Serial.println("\n========================================");
  Serial.println("SIMPLE TFLITE MODEL TEST v1.1");
  Serial.println("========================================");
  Serial.printf("Free heap: %d bytes\n", ESP.getFreeHeap());
  Serial.printf("Free PSRAM: %d bytes\n", ESP.getFreePsram());
  Serial.println();

  // Initialize SD
  Serial.println("[1/5] Initializing SD card...");
  if (!SD_MMC.setPins(SD_CLK_GPIO, SD_CMD_GPIO, SD_D0_GPIO) ||
      !SD_MMC.begin("/sdcard", true)) {
    Serial.println("  ERROR: SD card initialization failed");
    while(1) delay(1000);
  }
  Serial.println("  OK: SD card initialized");
  Serial.printf("  Free heap after SD: %d bytes\n", ESP.getFreeHeap());
  Serial.println();

  // Load model
  Serial.println("[2/5] Loading TFLite model...");
  File f = SD_MMC.open(MODEL_PATH);
  if (!f) {
    Serial.printf("  ERROR: Model file not found: %s\n", MODEL_PATH);
    Serial.println("  Expected: /plant_ai/model/simple_test_model_int8.tflite");
    while(1) delay(1000);
  }
  model_size = f.size();
  Serial.printf("  Model file size: %d bytes (%.2f KB)\n", model_size, model_size / 1024.0);
  
  model_buffer = (uint8_t*)ps_malloc(model_size);
  if (!model_buffer) {
    Serial.println("  ERROR: Failed to allocate model buffer from PSRAM");
    while(1) delay(1000);
  }
  Serial.printf("  Model buffer allocated at: %p\n", model_buffer);
  
  size_t bytes_read = f.read(model_buffer, model_size);
  f.close();
  Serial.printf("  Bytes read: %d\n", bytes_read);
  
  model = tflite::GetModel(model_buffer);
  if (!model) {
    Serial.println("  ERROR: Failed to parse TFLite model");
    while(1) delay(1000);
  }
  Serial.printf("  Model version: %d\n", model->version());
  Serial.println("  OK: Model loaded successfully");
  Serial.printf("  Free heap after model: %d bytes\n", ESP.getFreeHeap());
  Serial.printf("  Free PSRAM after model: %d bytes\n", ESP.getFreePsram());
  Serial.println();

  // Allocate arena
  Serial.println("[3/5] Allocating tensor arena...");
  Serial.printf("  Arena size: %d bytes (%.2f KB)\n", TENSOR_ARENA_SIZE, TENSOR_ARENA_SIZE / 1024.0);
  
  tensor_arena = (uint8_t*)ps_malloc(TENSOR_ARENA_SIZE);
  if (!tensor_arena) {
    Serial.println("  ERROR: Failed to allocate tensor arena from PSRAM");
    while(1) delay(1000);
  }
  Serial.printf("  Arena allocated at: %p\n", tensor_arena);
  Serial.printf("  Free heap after arena: %d bytes\n", ESP.getFreeHeap());
  Serial.printf("  Free PSRAM after arena: %d bytes\n", ESP.getFreePsram());
  Serial.println("  OK: Tensor arena allocated");
  Serial.println();

  // Add operators (only what simple model needs)
  Serial.println("[4/5] Registering operators...");
  Serial.println("  Adding FullyConnected...");
  resolver.AddFullyConnected();
  Serial.println("  Adding Relu...");
  resolver.AddRelu();
  Serial.println("  Adding Softmax...");
  resolver.AddSoftmax();
  Serial.println("  OK: All operators registered");
  Serial.println();

  // Build interpreter
  Serial.println("[5/5] Building interpreter and allocating tensors...");
  Serial.println("  Creating interpreter...");
  
  static tflite::MicroInterpreter static_interpreter(model, resolver, tensor_arena, TENSOR_ARENA_SIZE);
  interpreter = &static_interpreter;
  
  Serial.println("  Calling AllocateTensors()...");
  Serial.println("  >>> CRITICAL SECTION - WATCH FOR CRASH <<<");
  
  TfLiteStatus status = interpreter->AllocateTensors();
  
  if (status != kTfLiteOk) {
    Serial.printf("  ERROR: AllocateTensors() failed with status: %d\n", status);
    while(1) delay(1000);
  }

  Serial.println("  OK: Tensors allocated successfully");
  Serial.println();

  // Get input/output details
  Serial.println("INPUT TENSOR DETAILS:");
  TfLiteTensor* input = interpreter->input(0);
  Serial.printf("  Type: %d\n", input->type);
  Serial.printf("  Dimensions: %d\n", input->dims->size);
  for (int i = 0; i < input->dims->size; i++) {
    Serial.printf("    Dim[%d]: %d\n", i, input->dims->data[i]);
  }
  Serial.printf("  Quantization scale: %f\n", input->params.scale);
  Serial.printf("  Quantization zero_point: %d\n", input->params.zero_point);
  Serial.println();

  Serial.println("OUTPUT TENSOR DETAILS:");
  TfLiteTensor* output = interpreter->output(0);
  Serial.printf("  Type: %d\n", output->type);
  Serial.printf("  Dimensions: %d\n", output->dims->size);
  for (int i = 0; i < output->dims->size; i++) {
    Serial.printf("    Dim[%d]: %d\n", i, output->dims->data[i]);
  }
  Serial.printf("  Quantization scale: %f\n", output->params.scale);
  Serial.printf("  Quantization zero_point: %d\n", output->params.zero_point);
  Serial.println();

  // Prepare input using the quantized representation of real zero
  Serial.println("[6] Preparing input...");

  if (!input || !output || input->type != kTfLiteInt8 ||
      output->type != kTfLiteInt8) {
    Serial.println("ERROR: Unexpected tensor configuration");
    while(1) delay(1000);
  }

  for (int i = 0; i < input->bytes; i++) {
    input->data.int8[i] = input->params.zero_point;
  }

  // Execute inference
  Serial.println("[7] Running Invoke()...");

  status = interpreter->Invoke();

  if (status != kTfLiteOk) {
    Serial.println("ERROR: Invoke() failed");
    while(1) delay(1000);
  }

  // Print output
  Serial.println("INFERENCE SUCCESS");

  for (int i = 0; i < output->bytes; i++) {
    Serial.printf("Output[%d] = %d\n", i, output->data.int8[i]);
  }

  Serial.println();

  Serial.println("========================================");
  Serial.println("SUCCESS: Complete inference completed");
  Serial.println("========================================");
  Serial.printf("Final free heap: %d bytes\n", ESP.getFreeHeap());
  Serial.printf("Final free PSRAM: %d bytes\n", ESP.getFreePsram());
  Serial.println();
  Serial.println(">>> TEST PASSED: Simple model can execute on ESP32-S3 <<<");
  Serial.println("TFLite Micro runtime is fully functional.");
  Serial.println("MobileNet crash is likely due to model/operator incompatibility.");
}

void loop() {
  delay(1000);
}
