# Inspection Workflow - Plant Disease Identification System

## Overview

This document describes the complete inspection workflow for the Plant Disease Identification System, based on the reference project (Aislyn) with significant improvements.

## Reference Project: Aislyn

**Original Project:** Real-Time Leaf Disease Detection using YOLOv5 and ESP32-CAM
**URL:** https://aislyn.in/engineering-projects/real-time-leaf-disease-detection-using-yolov5-and-esp32-cam-for-smart-agriculture-ai

### Original Approach
- ESP32-CAM with OV2640 camera
- Continuous video frame streaming over Wi-Fi
- Computer running custom-trained YOLOv5 model with GPU acceleration
- Flask server for video stream and detection results
- Frame skipping and resolution scaling for latency management
- Web-based result interface

### Limitations of Original
- Single AI model (YOLOv5 only)
- Continuous processing of every frame (resource-intensive)
- Web dashboard interface (not field-deployable)
- Single-frame analysis (no multi-view aggregation)
- No independent model comparison
- No uncertainty handling

## Our Improved Design

### Key Improvements

| Aspect | Reference Project | Our System |
|--------|-------------------|------------|
| Camera | OV2640 ESP32-CAM | OV3660 ESP32-S3-CAM (higher resolution) |
| AI Models | YOLOv5 only | YOLOv5 + MobileNetV3 + Gemini Vision |
| Inference Location | Computer with GPU | Laptop initially, cloud-ready |
| User Interface | Flask web dashboard | TFT display + Serial Monitor |
| Capture Mode | Continuous video stream | Manual captures, multi-image sequences, optional live mode |
| Analysis | Single-frame processing | Multi-image inspection with aggregation |
| Model Comparison | None | Three independent models with comparison engine |
| Uncertainty Handling | Not addressed | Explicit uncertainty reporting |
| Image Storage | Not specified | Onboard SD card preservation |

### Hardware Upgrades
- **Better camera**: OV3660 provides higher resolution than OV2640
- **More powerful MCU**: ESP32-S3 with 8 MB PSRAM vs original ESP32
- **Onboard storage**: SD card for image preservation
- **Field-deployable interface**: TFT display instead of web dashboard

### Software Improvements
- **Multi-model approach**: Three independent AI assessments instead of one
- **Multi-image aggregation**: Multiple views of one leaf analyzed together
- **Comparison engine**: Transparent consensus building from model outputs
- **Uncertainty handling**: Explicit reporting when models disagree
- **Quality checks**: Image validation before processing
- **Modular design**: Cloud-ready architecture

## Operation Modes

The system supports three distinct operation modes:

### 1. Inspection Mode (Primary)

**Purpose:** Comprehensive multi-view analysis of one leaf

**Workflow:**
1. **Start Inspection**
   - Device creates unique inspection ID
   - User prepares leaf for examination
   - Device ready for first capture

2. **Capture Front View**
   - User positions leaf front side facing camera
   - User presses physical button (short press)
   - Device captures image
   - Device saves to SD card under inspection ID folder
   - Serial Monitor: "Captured view 1/5"
   - TFT: "View 1 captured"

3. **Reposition Leaf**
   - Device prompts: "Turn leaf to expose back side"
   - User manually rotates/positions leaf
   - User waits for next capture prompt

4. **Capture Additional Views**
   - Repeat capture/reposition cycle for desired number of views
   - Default: 5 views per inspection
   - Each view saved with sequence number (001.jpg, 002.jpg, etc.)
   - Device tracks capture count

5. **Finish Inspection**
   - User presses button (long press) or selects "Finish" option
   - Device confirms all images saved to SD
   - Device prepares for upload

6. **Upload to Server**
   - Device connects to Wi-Fi (if not already connected)
   - Device sends POST /inspection/start to get inspection ID
   - Device uploads each image via POST /inspection/{id}/image
   - Device triggers analysis via POST /inspection/{id}/analyze

7. **AI Processing**
   - Server validates images
   - Server runs MobileNet on each image
   - Server runs YOLOv5 on each image
   - Server sends image set to Gemini Vision API
   - Server aggregates results across views
   - Server runs comparison engine
   - Server generates final assessment

8. **Receive Assessment**
   - Device polls GET /inspection/{id}/status until complete
   - Device retrieves result via GET /inspection/{id}/result
   - Device displays final assessment on TFT
   - Serial Monitor logs complete result JSON

9. **Display Result**
   - TFT shows:
     - Crop name (e.g., "Tomato")
     - Likely disease (e.g., "Early Blight")
     - Model agreement status (e.g., "AGREED")
     - Confidence information where available
     - Evidence summary
     - Recommended action
   - Serial Monitor shows detailed diagnostic information

**Key Characteristics:**
- User-controlled capture timing
- Manual leaf repositioning between views
- All three AI models run on complete image set
- Comparison engine builds consensus
- Comprehensive assessment with uncertainty reporting

### 2. Sequence Mode (Automatic)

**Purpose:** Timed capture sequence for repeatable multi-view collection

**Workflow:**
1. **User selects sequence mode**
2. **User sets sequence parameters:**
   - Number of images (default: 5)
   - Interval between captures (default: 2 seconds)
3. **Device starts sequence**
4. **Device captures image at each interval**
5. **Device prompts user to reposition leaf between captures**
6. **After sequence complete, proceeds to upload and analysis (same as Inspection Mode)**

**Key Characteristics:**
- Automated timing for consistency
- Still requires manual leaf repositioning
- Same AI processing as Inspection Mode
- Useful for standardized data collection

### 3. Live Mode (Optional)

**Purpose:** Real-time preview and sampling for field scouting

**Workflow:**
1. **User selects live mode**
2. **Device streams camera frames to laptop via Wi-Fi**
3. **Laptop server samples selected frames for inference**
4. **Local models (MobileNet, YOLO) run on sampled frames**
5. **Results displayed in real-time on laptop (for development)**
6. **Gemini NOT called for live frames (too slow for real-time)**
7. **User can trigger manual capture from live stream**

**Key Characteristics:**
- Continuous video streaming
- Local model inference only (no Gemini)
- Frame sampling to manage latency
- Useful for field scouting and development
- Separate from comprehensive inspection mode

**Important Distinction:**
- **Inspection Mode:** Multi-view analysis with all three models, comprehensive assessment
- **Live Mode:** Real-time sampling with local models only, quick preview

## Complete Inspection Lifecycle

```
┌─────────────────────────────────────────────────────────────┐
│                     INSPECTION LIFECYCLE                      │
└─────────────────────────────────────────────────────────────┘

1. PREPARATION
   ├─ Insert SD card (FAT32 formatted)
   ├─ Connect ESP32 to power via USB-UART
   ├─ Open Serial Monitor (115200 baud)
   ├─ Wait for initialization complete
   └─ Verify camera and SD initialized

2. CAPTURE PHASE
   ├─ Start new inspection (generate unique ID)
   ├─ Capture view 1 → Save to SD
   ├─ Reposition leaf
   ├─ Capture view 2 → Save to SD
   ├─ Reposition leaf
   ├─ Capture view 3 → Save to SD
   ├─ Reposition leaf
   ├─ Capture view 4 → Save to SD
   ├─ Reposition leaf
   ├─ Capture view 5 → Save to SD
   └─ Finish inspection

3. UPLOAD PHASE
   ├─ Connect to Wi-Fi
   ├─ POST /inspection/start → Get inspection ID
   ├─ POST /inspection/{id}/image (for each image)
   ├─ POST /inspection/{id}/analyze → Trigger analysis
   └─ Wait for processing

4. ANALYSIS PHASE (Server-Side)
   ├─ Validate images (format, size, quality)
   ├─ Run MobileNet on each image
   ├─ Run YOLOv5 on each image
   ├─ Send image set to Gemini Vision API
   ├─ Aggregate predictions across views
   ├─ Compare model outputs
   ├─ Detect agreements/disagreements
   ├─ Handle uncertainty
   └─ Generate final assessment

5. RESULT PHASE
   ├─ Poll GET /inspection/{id}/status
   ├─ GET /inspection/{id}/result → Retrieve JSON
   ├─ Display on TFT:
   │  ├─ Crop name
   │  ├─ Likely disease
   │  ├─ Agreement status
   │  ├─ Confidence info
   │  ├─ Evidence summary
   │  └─ Recommended action
   ├─ Log to Serial Monitor:
   │  ├─ Complete result JSON
   │  ├─ Individual model outputs
   │  └─ Diagnostic information
   └─ Ready for next inspection

6. COMPLETION
   ├─ Images preserved on SD card
   ├─ Inspection ID logged
   ├─ Ready for next inspection
   └─ Option to view saved images on SD
```

## User Prompts and Feedback

### Serial Monitor Messages

**Initialization:**
```
[INFO] Initializing Plant Disease Identification System
[INFO] ESP32-S3-WROOM-1-N16R8 detected
[INFO] PSRAM: 8 MB OPI detected
[INFO] Initializing OV3660 camera...
[INFO] Camera initialized successfully
[INFO] Initializing SD card...
[INFO] SD card mounted: 32 GB FAT32
[INFO] Free space: 28.5 GB
[INFO] System ready
```

**Capture Phase:**
```
[INFO] Inspection started: insp_20241030_143052_abc123
[INFO] Mode: Manual
[INFO] Planned images: 5
[PROMPT] Capture view 1 - Position leaf front side
[INFO] View 1 captured: 001.jpg (245 KB)
[PROMPT] Turn leaf to expose back side
[PROMPT] Capture view 2
[INFO] View 2 captured: 002.jpg (251 KB)
...
[INFO] Inspection complete: 5 images captured
```

**Upload Phase:**
```
[INFO] Connecting to Wi-Fi...
[INFO] Connected: NetworkName (RSSI: -45 dBm)
[INFO] Connecting to server: 192.168.1.100:8000
[INFO] Inspection ID created: insp_20241030_143052_abc123
[INFO] Uploading image 1/5...
[INFO] Upload complete: 001.jpg
[INFO] Uploading image 2/5...
...
[INFO] All images uploaded
[INFO] Analysis triggered
```

**Analysis Phase:**
```
[INFO] Waiting for analysis...
[INFO] Status: validating (0%)
[INFO] Status: mobilenet (33%)
[INFO] Status: yolo (66%)
[INFO] Status: gemini (90%)
[INFO] Status: comparing (95%)
[INFO] Analysis complete
```

**Result Phase:**
```
[INFO] Result received
[INFO] Crop: Tomato
[INFO] Disease: Early Blight
[INFO] Status: AGREED
[INFO] Confidence: MobileNet 0.92 avg, YOLO 3 detections
[INFO] Evidence: All 5 images show consistent early blight symptoms
[INFO] Action: Apply fungicide treatment
```

### TFT Display Screens

**Screen 1: Startup**
```
Plant Disease
Identifier
Initializing...
```

**Screen 2: Ready**
```
Ready to Scan
Press button to
start inspection
```

**Screen 3: Capturing**
```
Capturing...
View 1 of 5
```

**Screen 4: Reposition Prompt**
```
Turn leaf
to expose
back side
```

**Screen 5: Uploading**
```
Uploading...
2 of 5 images
```

**Screen 6: Processing**
```
Analyzing...
MobileNet
33%
```

**Screen 7: Result**
```
Tomato
Early Blight
AGREED
Conf: 92%
Apply fungicide
```

**Screen 8: Error**
```
Error:
SD card not
detected
Check card
and retry
```

## Error Handling

### Capture Errors
- **Camera initialization failure**: Display error, retry or restart
- **SD card not detected**: Prompt user to check card, retry
- **SD card full**: Display warning, delete old images or replace card
- **Image save failure**: Display error, retry capture
- **Insufficient memory**: Display error, restart device

### Network Errors
- **Wi-Fi connection failed**: Display error, prompt to check network
- **Server unreachable**: Display error, retry or use offline mode
- **Upload timeout**: Retry with exponential backoff
- **Authentication failure**: Check device token configuration

### Analysis Errors
- **Analysis timeout**: Return partial results if available
- **Model failure**: Continue with remaining models, flag uncertainty
- **Gemini API failure**: Use local models only, flag in result
- **Insufficient images**: Request additional captures

## Data Preservation

### SD Card Structure
```
/sdcard/
└── inspections/
    └── insp_20241030_143052_abc123/
        ├── metadata.json
        └── images/
            ├── 001.jpg
            ├── 002.jpg
            ├── 003.jpg
            ├── 004.jpg
            └── 005.jpg
```

### Image Preservation Policy
- Original JPEG images never overwritten
- Each inspection gets unique ID
- Images stored with sequence numbers
- User can review images on SD card via USB
- Option to archive old inspections to computer

## Performance Targets

### Capture Phase
- Camera initialization: < 3 seconds
- Single image capture: < 1 second
- SD card write: < 0.5 seconds per image
- Total 5-image capture: < 10 seconds

### Upload Phase
- Wi-Fi connection: < 10 seconds
- Single image upload: < 2 seconds
- Total 5-image upload: < 15 seconds

### Analysis Phase
- Image validation: < 5 seconds
- MobileNet inference: < 15 seconds (5 images)
- YOLO inference: < 20 seconds (5 images)
- Gemini API: < 60 seconds
- Comparison engine: < 5 seconds
- Total analysis: < 2 minutes

### Result Phase
- Status polling: < 5 seconds
- Result retrieval: < 2 seconds
- TFT display update: < 1 second

## Configuration Options

### Capture Settings
- Default images per inspection: 5
- Minimum images: 1
- Maximum images: 10
- Image quality: JPEG quality 10 (high)
- Image resolution: SVGA (800x600) or configurable

### Sequence Mode Settings
- Default interval: 2 seconds
- Minimum interval: 1 second
- Maximum interval: 10 seconds

### Upload Settings
- Server URL: Configurable
- Device token: Configurable
- Upload timeout: 30 seconds per image
- Retry attempts: 3

## Notes

- The ESP32 cannot physically flip the leaf - user must reposition manually
- Live mode uses local models only (MobileNet, YOLO) - Gemini too slow for real-time
- Inspection mode uses all three models for comprehensive assessment
- Images preserved on SD card for audit trail
- System designed for field deployment with TFT interface
- Web interface used only for development and server monitoring
