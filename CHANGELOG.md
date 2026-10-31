# Changelog - Plant Disease Identification System (Edge AI)

All notable changes to the Plant Disease Identification System project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [Unreleased] - Edge AI Transformation

### Added
- **Edge AI Architecture** - Complete local inference architecture specification
- **COMPLETE_CODEBASE_AUDIT.md** - Comprehensive audit of existing implementation
- **EDGE_AI_ARCHITECTURE.md** - Detailed Edge AI architecture document
- **Archive structure** - `archive/` folder for preserved components
- **Cotton dataset scripts** - `download_cotton.py` and `process_cotton.py`

### Changed
- **README.md** - Completely rewritten for Edge AI architecture
- **architecture.md** - Rewritten to describe local TinyML inference instead of server-based
- **project_status.md** - Updated to reflect Edge AI development phases
- **Project focus** - Shifted from server-based to local Edge AI with optional Gemini

### Removed (Archived)
- **Server folder** - Moved to `archive/server_backup/` (preserved, not deleted)
- **cloud_deployment.md** - Moved to `archive/docs/` (server deployment no longer relevant)
- **implementation_roadmap.md** - Moved to `archive/docs/` (server roadmap replaced)
- **project_roadmap.md** - Moved to `archive/docs/` (server roadmap replaced)

### Fixed
- **SD card initialization** - Verified that `SD_MMC.setPins()` is correctly implemented in `sd_manager.cpp`
  - Note: Audit initially flagged this as missing, but verification showed it was already fixed

### Deprecated
- **Server-based inference** - Server architecture preserved in archive but no longer primary focus
- **Multi-crop classification** - Simplified to cotton-only for initial Edge AI deployment
- **YOLO detection** - Deferred to future phases (classification priority)

---

## [2.0.0] - Phase 2D - Multi-Image Upload (Previous Server-Based Version)

### Added
- Multi-image upload functionality (5 images per inspection)
- Retry logic for failed uploads (3 attempts)
- Sequential upload with progress reporting
- Upload summary with success/failure counts
- Timeout protection (60 seconds per image)
- Detailed upload attempt logging

### Changed
- `testImageUpload()` function to upload all 5 images
- Server inspection creation with `planned_image_count: 5`
- Upload delay between images (2 seconds)

### Fixed
- Server IP configuration issues
- Timeout during image 4 upload
- Upload retry mechanism

---

## [1.0.0] - Phase 1-2C - Camera, SD, and Single Image Upload

### Added
- OV3660 camera driver (800x600 JPEG)
- SD card storage (SD_MMC 1-bit mode)
- 5-image sequential capture
- Wi-Fi connectivity
- Server health checks
- Single image upload
- Image validation (format, size, duplicates)
- Serial display interface
- Display abstraction layer

### Implemented
- Camera manager module
- SD card manager module
- Wi-Fi manager module
- API client module
- Serial display module

---

## Archived Versions

### Server-Based Architecture (Pre-Edge AI)
The original server-based architecture has been preserved in `archive/server_backup/`. This includes:
- FastAPI server with all API endpoints
- MobileNet training pipeline (PyTorch)
- Dataset loading and augmentation code
- Authentication and storage utilities
- Server documentation

**Note:** This architecture is preserved for reference and may be useful for:
- Training the model (using server training code)
- Understanding the original design
- Potential future hybrid deployment

---

## Version History Summary

| Version | Date | Phase | Description |
|---------|------|-------|-------------|
| Unreleased | 2026-10-31 | Edge AI | Local TinyML architecture, project restructuring |
| 2.0.0 | 2026-10-31 | 2D | Multi-image upload with retry logic |
| 1.0.0 | 2026-10-30 | 1-2C | Camera, SD, Wi-Fi, single image upload |

---

## Migration Guide

### From Server-Based to Edge AI

If you were using the server-based version, here's what changed:

1. **Server is now optional** - Primary inference moved to ESP32
2. **Training code preserved** - Use `archive/server_backup/server/models/mobilenet/` for training
3. **Dataset requirements** - Focus on cotton dataset (5 classes) instead of multi-crop
4. **Deployment changed** - No server required for operation (Gemini optional)
5. **Documentation updated** - See new README.md and architecture.md

### Preserved Functionality

The following components continue to work and were preserved:
- ✅ Camera capture (800x600 JPEG)
- ✅ 5-image sequential capture
- ✅ SD card storage
- ✅ Wi-Fi connectivity
- ✅ Server upload (archived but functional if needed)

---

## Future Roadmap

### Phase 3: Cotton Dataset Preparation
- Download cotton dataset
- Process and organize
- Train/val/test split

### Phase 4: Machine Learning
- Train MobileNetV3-Small
- Convert to TFLite
- Quantize to int8

### Phase 5: ESP32 Local Inference
- Add TFLite Micro library
- Implement inference engine
- Test on hardware

### Phase 6-11: Integration
- Prediction aggregation
- Gemini integration
- TFT display
- Button integration
- Offline mode
- Testing and validation

---

**Last Updated:** October 31, 2026
