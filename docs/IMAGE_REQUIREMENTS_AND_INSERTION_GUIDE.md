# Image Requirements and Insertion Guide

This checklist lists every diagram, embedded hardware photo, and user photo placeholder across:
- **IEEE Research Paper:** [AI_Based_Cotton_Leaf_Disease_Identification_Research_Paper.docx](./AI_Based_Cotton_Leaf_Disease_Identification_Research_Paper.docx)
- **Final Project Report:** [AI_Based_Cotton_Leaf_Disease_Identification_Final_Report.docx](./AI_Based_Cotton_Leaf_Disease_Identification_Final_Report.docx)
- **Final Presentation:** [AI_Based_Cotton_Leaf_Disease_Identification_Final_Presentation.pptx](./AI_Based_Cotton_Leaf_Disease_Identification_Final_Presentation.pptx)

## Complete Figure & Image Slot Matrix

| Report Fig. | Paper Fig. | PPT Slide | Required Image / Asset | Suggested Filename (`docs/diagrams/`) | Status |
|---|---|---|---|---|---|
| **Fig. 3.1** | **Fig. 1** | Slide 5 | Overall offline-first system architecture block diagram | `fig_3_1_system_architecture.png` | **Embedded** |
| **Fig. 3.2** | **Fig. 2** | Slide 8 | ESP32-S3 operational, two-stage AI & GPIO 45 LED flowchart | `fig_3_2_device_workflow_flowchart.png` | **Embedded** |
| **Fig. 3.3** | **Fig. 3** | Slide 7 | ML training, ESP-PPQ INT8 quantization & ESP-DL pipeline | `fig_3_3_ml_pipeline_flowchart.png` | **Embedded** |
| **Fig. 3.4** | — | Slide 6 | ESP32-S3-CAM (MB0184) & OV3660 hardware bench photo | `user_hw_board.jpg` | **Placeholder — Insert Photo** |
| **Fig. 3.5** | **Fig. 4** | Slide 9 | Implemented PlantCare AI Home UI on 2.4" ST7789 TFT | `fig_3_5_tft_ui_hardware.jpg` | **Embedded** |
| **Fig. 3.6** | — | Slide 6 | GPIO 45 + 1 kΩ resistor + BC547 enclosure LED strip circuit photo | `user_led_circuit.jpg` | **Placeholder — Insert Photo** |
| **Fig. 3.7** | **Fig. 6** | Slide 10 | PC FP32 per-class F1 & ESP32-S3 bench stage latency chart | `fig_results_benchmark.png` | **Embedded** |
| **Fig. 3.8** | — | Slide 11 | 5-class cotton leaf dataset sample collage | `user_dataset_collage.jpg` | **Placeholder — Insert Photo** |
| **Fig. 3.9** | — | Slide 11 | ESP32-S3 serial monitor boot, SHA-256 & inference screenshot | `user_serial_output.png` | **Placeholder — Insert Screenshot** |
| **Fig. 3.10** | **Fig. 5** | Slide 11 | Final assembled portable enclosure prototype photograph | `user_final_enclosure.jpg` | **Placeholder — Insert Photo** |

## How to Insert Your Images Later
1. **Word Documents (`.docx`):** Press `Ctrl+F` and search `[INSERT FIGURE` to jump directly to each dashed placeholder box. Delete the placeholder table and insert your image above the matching italic caption, then re-export via `File -> Save As -> PDF`.
2. **PowerPoint Slides (`.pptx`):** Click any `[INSERT IMAGE]` mint-green box on **Slide 6** or **Slide 11**, replace it with your photo (`Insert -> Pictures`), resize to fit the box frame, and re-export to PDF.
3. **Privacy Reminder Before Git Upload:** Do not include screenshots showing personal Wi-Fi SSIDs/passwords, private API keys, device MAC addresses, or local computer usernames.
