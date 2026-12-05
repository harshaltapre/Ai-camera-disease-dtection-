# PlantCare AI — Cotton Leaf Disease Identification System

**Offline-First Embedded Edge AI on ESP32-S3-CAM (ESP-IDF v5.5.6 + ESP-DL INT8)**

PlantCare AI is a portable embedded vision device that captures cotton leaf images inside a controlled-lighting enclosure, verifies leaf presence, and classifies five cotton foliar conditions **100% offline** on an ESP32-S3-CAM microcontroller, with local microSD logging, an interactive 320×240 touchscreen OS, and optional FastAPI cloud synchronization.

---

## Key Capabilities

- **Two-Stage Offline INT8 AI (`ESP-DL`):**
  - **Stage 1 (Leaf Gate):** `gate_binary_robust_espdl_int8.espdl` (threshold `0.430`) rejects dark, blurred, or non-leaf captures.
  - **Stage 2 (5-Class Classifier):** Per-tensor symmetric INT8 MobileNetV3-Small (`candidate_task99.espdl`, `1.64 MB`) classifying **Alternaria Leaf**, **Bacterial Blight**, **Fusarium Wilt**, **Healthy Leaf**, and **Verticillium Wilt**.
- **Automated Enclosure Illumination (`GPIO 45`):** Drives an enclosure white LED strip via a **BC547** NPN transistor (`1 kΩ` series base resistor + optional `10 kΩ` base-to-GND pull-down). Turns ON before capture (`100 ms` settle) and OFF automatically upon result, rejection, or cancellation.
- **PlantCare AI Touchscreen OS (`320×240`):**
  - 2.4-inch ST7789 SPI TFT display with a `153,600`-byte PSRAM backbuffer and dirty-rectangle DMA flush (`20 MHz` SPI).
  - HR2046 resistive touchscreen with cold-boot `PENIRQ`-arming initialization and atomic `SPI2_HOST` bus ownership.
  - Supports **Standard**, **Precision (5-frame consensus)**, **Low-Light**, and **Batch** scan modes, microSD history/statistics, multilingual offline treatment guidance (EN/HI/MR), and NVS-persisted Wi-Fi credentials.
- **Supplementary Cloud Backend (`server/`):** Optional FastAPI REST service (`/api/v1`) for online archiving and review when Wi-Fi is enabled.

---

## Verified Hardware Configuration

| Subsystem | Component / Specification | ESP32-S3 GPIO Pins |
|---|---|---|
| **MCU Board** | Keyestudio MB0184 (`ESP32-S3-WROOM-1-N16R8`, 16 MB Flash, 8 MB OPI PSRAM) | — |
| **Camera** | OV3660 (8-bit DVP, JPEG, `20 MHz` XCLK) | `SIOD=4, SIOC=5, VSYNC=6, HREF=7, XCLK=15, PCLK=13, D0..D7=11,9,8,10,12,18,17,16` |
| **microSD** | 1-bit SDMMC (`FAT32`, models + JPEG/JSON logs) | `CMD=38, CLK=39, D0=40` |
| **Shared SPI2 Bus** | Display (`20 MHz`) & Touch (`2 MHz`) | `SCK=21, MOSI=1, MISO=14` |
| **TFT Display** | 2.4" ST7789 (`320×240` RGB565, `invert_color=false`) | `CS=42, DC=2, RST=41, BCKL=47` |
| **Touchscreen** | HR2046 / XPT2046 Resistive Touch | `T_CS=48, T_IRQ=3` |
| **Enclosure LED** | BC547 NPN Switch (`1 kΩ` base resistor; `LOW` at boot) | `GPIO 45` |

See [docs/hardware_connections.md](docs/hardware_connections.md) for complete wiring specifications.

---

## Verified Benchmarks (PC vs. ESP32-S3 Hardware)

| Benchmark / Metric | Platform | Measured Result |
|---|---|---|
| Fine-Tuned MobileNetV3-Small (Frozen Test, `n=207`) | PC (PyTorch FP32) | **94.69%** Accuracy, **94.37%** Macro F1 (`100%` Healthy recall) |
| Fine-Tuned MobileNetV3-Small (External Field, `n=152`) | PC (PyTorch FP32) | **88.82%** Accuracy (`88.00%` Bacterial recall, `10.39%` FPR) |
| Per-Tensor INT8 `E01_shift_fixed` (`n=207`) | PC (ESP-PPQ INT8) | **88.89%** Accuracy, **88.04%** Macro F1 |
| `candidate_task99.espdl` Embedded Reference Parity | ESP32-S3 Hardware | **5/5 (100%)** Top-1 match; **3/3** non-leaf gate rejections |
| On-Device Stage Timing (Capture / Preprocess / Infer) | ESP32-S3 Hardware | `35.13 ms` / `514.10 ms` / **`293.06 ± 0.17 ms`** |
| Post-Model Memory Headroom | ESP32-S3 Hardware | `~178.9 KB` internal RAM free; **`>5.8 MB` PSRAM free** |

*Note: PC FP32 evaluation metrics and physical ESP32-S3 bench metrics are reported separately. This device is an agricultural decision-support screening prototype and does not replace laboratory pathology diagnosis.*

---

## Repository Structure

```text
.
├── docs/                           # Reports, IEEE paper, presentation, diagrams & guides
│   ├── AI_Based_Cotton_Leaf_Disease_Identification_Research_Paper.{docx,pdf}
│   ├── AI_Based_Cotton_Leaf_Disease_Identification_Final_Report.{docx,pdf}
│   ├── AI_Based_Cotton_Leaf_Disease_Identification_Final_Presentation.{pptx,pdf}
│   ├── AI_Based_Cotton_Leaf_Disease_Identification_System_50_Percent_Report.{docx,pdf}
│   ├── IMAGE_REQUIREMENTS_AND_INSERTION_GUIDE.md
│   ├── PROJECT_PROGRESS_SUMMARY.md
│   ├── hardware_connections.md
│   ├── diagrams/                   # Architecture, workflow, ML pipeline & benchmark visuals
│   └── README.md                   # Documentation index
├── firmware/esp32/                 # ESP-IDF v5.5.6 embedded firmware (ESP-DL INT8 + UI)
├── model_training/                 # PyTorch training, dataset audit & evaluation scripts
├── model_deployment/               # ONNX / ESP-PPQ INT8 conversion & deployment scripts
├── server/                         # Optional FastAPI supplementary backend (/api/v1)
└── README.md
```

---

## Public Documentation Index

- **[docs/README.md](docs/README.md)** — Complete public documentation directory
- **[IEEE Research Paper (PDF)](docs/AI_Based_Cotton_Leaf_Disease_Identification_Research_Paper.pdf)** | **[Editable DOCX](docs/AI_Based_Cotton_Leaf_Disease_Identification_Research_Paper.docx)**
- **[Final Project Report (PDF)](docs/AI_Based_Cotton_Leaf_Disease_Identification_Final_Report.pdf)** | **[Editable DOCX](docs/AI_Based_Cotton_Leaf_Disease_Identification_Final_Report.docx)**
- **[Final Presentation (PDF)](docs/AI_Based_Cotton_Leaf_Disease_Identification_Final_Presentation.pdf)** | **[Editable PPTX](docs/AI_Based_Cotton_Leaf_Disease_Identification_Final_Presentation.pptx)**
- **[Image Insertion Guide](docs/IMAGE_REQUIREMENTS_AND_INSERTION_GUIDE.md)** — Checklist of placeholder image links across the paper, report, and slides
- **[Hardware Connections](docs/hardware_connections.md)** — Full GPIO pinout & BC547 LED circuit
- **[SD Card Setup](docs/SD_CARD_SETUP.md)** & **[Model Training Guide](docs/MODEL_TRAINING.md)**

---

## License & Dataset Attribution

Dataset scripts reference the Project-AgML Cotton Leaf Disease Classification dataset (`CC-BY-NC-4.0`) and external SAR-CLD-2024 field samples. Raw datasets, credentials (`.env`), and build artifacts are excluded via `.gitignore`.
