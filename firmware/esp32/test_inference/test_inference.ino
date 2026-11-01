/**
 * Enhanced TFLite Micro Inference Test with Detailed Error Reporting
 * Keyestudio MB0184 ESP32-S3-CAM
 *
 * Purpose: Diagnose INT8 model inference crash at AllocateTensors()
 */

#include <Arduino.h>
#include <SD_MMC.h>
#include <esp_psram.h>

// TFLite Micro includes
#include <tensorflow/lite/micro/micro_interpreter.h>
#include <tensorflow/lite/micro/micro_mutable_op_resolver.h>
#include <tensorflow/lite/schema/schema_generated.h>
#include <tensorflow/lite/micro/micro_error_reporter.h>

// ============================================================
// CONFIGURATION
// ============================================================

#define MODEL_PATH "/plant_ai/model/cotton_disease_int8.tflite"
#define LABELS_PATH "/plant_ai/model/labels.txt"
#define TENSOR_ARENA_SIZE (512 * 1024)  // 512 KB
#define NUM_LABELS 5

// ============================================================
// GLOBAL VARIABLES
// ============================================================

uint8_t* tensor_arena = nullptr;
uint8_t* model_buffer = nullptr;
size_t model_size = 0;

const tflite::Model* model = nullptr;
tflite::MicroInterpreter* interpreter = nullptr;
tflite::MicroMutableOpResolver<32> resolver;  // Reduced from 64

tflite::ErrorReporter* error_reporter = nullptr;

char labels[NUM_LABELS][32];  // Fixed-size char arrays instead of String

#define SD_CLK_GPIO 39
#define SD_CMD_GPIO 38
#define SD_D0_GPIO 40

// Custom error reporter to capture detailed messages
class SerialErrorReporter : public tflite::ErrorReporter {
 public:
  int Report(const char* format, va_list args) override {
    char buffer[256];
    vsnprintf(buffer, sizeof(buffer), format, args);
    Serial.print("[TFLITE ERROR] ");
    Serial.println(buffer);
    return 0;
  }
};

SerialErrorReporter serial_error_reporter;

void setup() {
  Serial.begin(115200);
  delay(1000);

  Serial.println("\n========================================");
  Serial.println("ENHANCED TFLITE DIAGNOSTIC TEST v3.0");
  Serial.println("========================================");
  Serial.printf("Free heap: %d bytes\n", ESP.getFreeHeap());
  Serial.printf("Free PSRAM: %d bytes\n", ESP.getFreePsram());
  Serial.println();

  // Initialize SD
  Serial.println("[1/6] Initializing SD card...");
  if (!SD_MMC.setPins(SD_CLK_GPIO, SD_CMD_GPIO, SD_D0_GPIO) ||
      !SD_MMC.begin("/sdcard", true)) {
    Serial.println("  ERROR: SD card initialization failed");
    while(1) delay(1000);
  }
  Serial.println("  OK: SD card initialized");
  Serial.printf("  Free heap after SD: %d bytes\n", ESP.getFreeHeap());
  Serial.println();

  // Load labels
  Serial.println("[2/6] Loading labels...");
  File f = SD_MMC.open(LABELS_PATH);
  if (!f) {
    Serial.printf("  ERROR: Labels file not found: %s\n", LABELS_PATH);
    while(1) delay(1000);
  }
  for (int i = 0; i < NUM_LABELS && f.available(); i++) {
    f.readBytesUntil('\n', labels[i], 31);
    labels[i][strcspn(labels[i], "\r\n")] = 0;
    Serial.printf("  Label %d: %s\n", i, labels[i]);
  }
  f.close();
  Serial.println("  OK: Labels loaded");
  Serial.println();

  // Load model
  Serial.println("[3/6] Loading TFLite model...");
  f = SD_MMC.open(MODEL_PATH);
  if (!f) {
    Serial.printf("  ERROR: Model file not found: %s\n", MODEL_PATH);
    while(1) delay(1000);
  }
  model_size = f.size();
  Serial.printf("  Model file size: %d bytes (%.2f MB)\n", model_size, model_size / 1024.0 / 1024.0);
  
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
  Serial.println("[4/6] Allocating tensor arena...");
  Serial.printf("  Arena size: %d bytes (%.2f MB)\n", TENSOR_ARENA_SIZE, TENSOR_ARENA_SIZE / 1024.0 / 1024.0);
  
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

  // Add operators
  Serial.println("[5/6] Registering operators...");
  Serial.println("  Adding Conv2D...");
  resolver.AddConv2D();
  Serial.println("  Adding DepthwiseConv2D...");
  resolver.AddDepthwiseConv2D();
  Serial.println("  Adding FullyConnected...");
  resolver.AddFullyConnected();
  Serial.println("  Adding Mean...");
  resolver.AddMean();
  Serial.println("  Adding Add...");
  resolver.AddAdd();
  Serial.println("  Adding Mul...");
  resolver.AddMul();
  Serial.println("  Adding HardSwish...");
  resolver.AddHardSwish();
  Serial.println("  Adding Reshape...");
  resolver.AddReshape();
  Serial.println("  Adding Shape...");
  resolver.AddShape();
  Serial.println("  Adding StridedSlice...");
  resolver.AddStridedSlice();
  Serial.println("  Adding Pack...");
  resolver.AddPack();
  Serial.println("  Adding Unpack...");
  resolver.AddUnpack();
  Serial.println("  Adding Pad...");
  resolver.AddPad();
  Serial.println("  Adding Squeeze...");
  resolver.AddSqueeze();
  Serial.println("  Adding ExpandDims...");
  resolver.AddExpandDims();
  Serial.println("  Adding Quantize...");
  resolver.AddQuantize();
  Serial.println("  Adding Dequantize...");
  resolver.AddDequantize();
  Serial.println("  Adding Relu...");
  resolver.AddRelu();
  Serial.println("  Adding Softmax...");
  resolver.AddSoftmax();
  Serial.println("  OK: All operators registered");
  Serial.println();

  // Build interpreter
  Serial.println("[6/6] Building interpreter and allocating tensors...");
  Serial.println("  Creating interpreter...");
  
  static tflite::MicroInterpreter static_interpreter(model, resolver, tensor_arena, TENSOR_ARENA_SIZE, &serial_error_reporter);
  interpreter = &static_interpreter;
  
  Serial.println("  Calling AllocateTensors()...");
  Serial.println("  >>> CRITICAL SECTION - WATCH FOR CRASH <<<");
  
  TfLiteStatus status = interpreter->AllocateTensors();
  
  if (status != kTfLiteOk) {
    Serial.printf("  ERROR: AllocateTensors() failed with status: %d\n", status);
    Serial.println("  This indicates a model/operator compatibility issue");
    while(1) delay(1000);
  }

  Serial.println("  OK: Tensors allocated successfully");
  Serial.println();

  // Get input/output details
  Serial.println("INPUT TENSOR DETAILS:");
  TfLiteTensor* input = interpreter->input(0);
  Serial.printf("  Name: %s\n", input->name);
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
  Serial.printf("  Name: %s\n", output->name);
  Serial.printf("  Type: %d\n", output->type);
  Serial.printf("  Dimensions: %d\n", output->dims->size);
  for (int i = 0; i < output->dims->size; i++) {
    Serial.printf("    Dim[%d]: %d\n", i, output->dims->data[i]);
  }
  Serial.printf("  Quantization scale: %f\n", output->params.scale);
  Serial.printf("  Quantization zero_point: %d\n", output->params.zero_point);
  Serial.println();

  Serial.println("========================================");
  Serial.println("SUCCESS: All initialization completed");
  Serial.println("========================================");
  Serial.printf("Final free heap: %d bytes\n", ESP.getFreeHeap());
  Serial.printf("Final free PSRAM: %d bytes\n", ESP.getFreePsram());
  Serial.println();
  Serial.println("Model is ready for inference!");
}

void loop() {
  delay(1000);
}
