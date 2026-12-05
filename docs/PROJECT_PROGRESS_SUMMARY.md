# Project Summary — AI-Based Cotton Leaf Disease Identification System (PlantCare AI)

## Subsystem Completion Matrix

| Project Area | Status | Verified Implementation Summary |
|---|---|---|
| **Machine Learning & Quantization** | **Completed (Bench Verified)** | Audited 1,373-image 5-class cotton dataset + 355 external SAR-CLD-2024 field images; fine-tuned MobileNetV3-Small (`94.69%` frozen test acc, `88.82%` field acc on PC); deployed per-tensor symmetric INT8 `candidate_task99.espdl` (`1.64 MB`) + Stage-1 binary leaf gate `gate_binary_robust_espdl_int8.espdl`. |
| **Embedded Firmware & HMI** | **Completed & Flashed** | ESP-IDF v5.5.6 firmware (`1,279,712` B, `69%` app partition free) with fast `32 KB` SHA-256 boot verification, PSRAM-backbuffered `320×240` ST7789 UI (`invert_color=false`, circular corners), cold-boot HR2046 `PENIRQ` + atomic SPI2 bus lock, NVS-persisted Wi-Fi, microSD JPEG/JSON logging, and automated **GPIO 45 BC547 enclosure LED strip** switching. |
| **Hardware Integration** | **Bench Verified** | Keyestudio MB0184 ESP32-S3-CAM, OV3660 camera, 1-bit SDMMC microSD, 2.4" ST7789 + HR2046 touchscreen, and GPIO 45 BC547 (`1 kΩ` base resistor) LED control verified (`5/5` parity, `3/3` non-leaf gate rejection, `~293 ms` inference, `>5.8 MB` PSRAM free). |
| **Enclosure & Live Field Trials** | **Final Validation** | Insert final assembled enclosure photographs via `IMAGE_REQUIREMENTS_AND_INSERTION_GUIDE.md` and complete multi-class live cotton leaf field testing inside the sealed enclosure. |

## Deliverables in `docs/`
- [IEEE Research Paper (DOCX / PDF)](./AI_Based_Cotton_Leaf_Disease_Identification_Research_Paper.pdf)
- [Final Project Report (DOCX / PDF)](./AI_Based_Cotton_Leaf_Disease_Identification_Final_Report.pdf)
- [Final Presentation (PPTX / PDF)](./AI_Based_Cotton_Leaf_Disease_Identification_Final_Presentation.pdf)
- [50% Project Progress Report (DOCX / PDF)](./AI_Based_Cotton_Leaf_Disease_Identification_System_50_Percent_Report.pdf)
- [Image Requirements & Insertion Guide](./IMAGE_REQUIREMENTS_AND_INSERTION_GUIDE.md)
