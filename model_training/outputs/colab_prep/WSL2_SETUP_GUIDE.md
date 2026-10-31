# WSL2 Ubuntu Python 3.11 Setup Guide

## Objective

Create a clean Ubuntu/WSL2 environment with Python 3.11 to test TFLite conversion approaches for the trained MobileNetV3-Small model.

**Why WSL2/Ubuntu?**
- LiteRT Torch officially supports Linux only
- TensorFlow has better Linux support
- Avoids Windows compatibility issues

---

## Prerequisites

### Step 1: Install WSL2 (if not already installed)

**Windows 11:**
```powershell
wsl --install
```

**Windows 10:**
```powershell
wsl --install -d Ubuntu
```

Restart your computer when prompted.

### Step 2: Update Ubuntu

```bash
sudo apt update
sudo apt upgrade -y
```

### Step 3: Install Python 3.11

```bash
sudo apt install python3.11 python3.11-venv python3-pip -y
```

Verify installation:
```bash
python3.11 --version
```

---

## Create Virtual Environment

### Step 1: Navigate to Project

```bash
cd /mnt/d/Student\ Projects/Plant_Disease_Identifier\ -loacal/
```

Or from Windows:
```bash
cd "D:\Student Projects\Plant_Disease_Identifier -loacal"
wsl
```

### Step 2: Create Virtual Environment

```bash
python3.11 -m venv conversion_env
```

### Step 3: Activate Environment

```bash
source conversion_env/bin/activate
```

---

## Install Dependencies

### Step 1: Upgrade pip

```bash
pip install --upgrade pip
```

### Step 2: Install from requirements file

```bash
pip install -r requirements_conversion_test.txt
```

**Note:** This will install:
- PyTorch 2.15.0 (CPU version for Linux)
- TorchVision 0.29.2 (compatible with PyTorch >=2.14)
- TensorFlow 2.16.1 (for TFLite verification)
- LiteRT Torch 0.10.0 (for PyTorch→TFLite conversion)
- NumPy, Pillow

---

## Copy Test Files

### Step 1: Copy files from Colab prep folder

Copy these files to the project root:
- `model_training/outputs/colab_prep/mobilenet_v3_small_best.pt`
- `model_training/outputs/colab_prep/class_mapping.json`
- `model_training/outputs/colab_prep/calibration_data.zip`

### Step 2: Extract calibration data

```bash
python -m zipfile -e calibration_data.zip .
```

Verify extraction:
```bash
ls calibration_data/
```

Should show 5 class folders with 20 images each.

---

## Run Feasibility Test

```bash
python model_training/scripts/conversion_feasibility_test.py
```

---

## Expected Output

The script will test:

1. **FP32 TFLite** (no quantization)
   - Expected size: ~5-6 MB
   - Input: [1, 224, 224, 3] float32
   - Output: [1, 5] float32

2. **Dynamic INT8** (wi8_afp32)
   - Expected size: ~1.5-2 MB
   - Weights: INT8
   - Activations: FP32

3. **Static INT8** (wi8_ai8)
   - Skipped in initial test (known accuracy degradation for MobileNetV3-Small)
   - Will investigate separately if FP32/Dynamic INT8 fail

---

## Troubleshooting

### WSL2 Not Installed

**Error:** `wsl: command not found`

**Solution:** Install WSL2 from Windows PowerShell:
```powershell
wsl --install
```

### Python 3.11 Not Found

**Error:** `E: Unable to locate package python3.11`

**Solution:** Add deadsnakes PPA:
```bash
sudo add-apt-repository ppa:deadsnakes/ppa
sudo apt update
sudo apt install python3.11 python3.11-venv python3-pip -y
```

### PyTorch Installation Fails

**Error:** CUDA version mismatch

**Solution:** Install CPU-only PyTorch:
```bash
pip install torch==2.15.0 torchvision==0.29.2 --index-url https://download.pytorch.org/whl/cpu
```

### TensorFlow Installation Fails

**Error:** Version conflict

**Solution:** Try specific version:
```bash
pip install tensorflow==2.15.0
```

### LiteRT Torch Installation Fails

**Error:** Platform not supported

**Solution:** This confirms LiteRT Torch requires Linux. Continue with the test.

---

## After Test Completes

### Review Results

Check `conversion_test_results/conversion_test_results.json` for:
- Model sizes
- Input/output tensor details
- Operator counts
- Any errors or warnings

### Next Steps

1. **If FP32 succeeds:**
   - Test on ESP32-S3 TFLM runtime
   - Measure actual tensor arena size
   - Check if 8 MB PSRAM is sufficient

2. **If Dynamic INT8 succeeds:**
   - Test on ESP32-S3 TFLM runtime
   - Verify mixed precision support
   - Compare memory usage vs FP32

3. **If both fail:**
   - Investigate static INT8 with advanced quantization
   - Consider MobileNetV3-Large retraining (has working static INT8)

---

## Memory Considerations

**ESP32-S3-WROOM-1-N16R8:**
- Flash: 16 MB (model storage)
- PSRAM: 8 MB (runtime memory)

**Expected Requirements:**
- FP32 TFLite: ~5-6 MB storage, ~5-6 MB tensor arena (may exceed PSRAM)
- Dynamic INT8: ~1.5-2 MB storage, ~2-3 MB tensor arena (should fit)
- Static INT8: ~1.5 MB storage, ~2-3 MB tensor arena (should fit)

---

## Important Notes

- **Do not retrain the model** until conversion feasibility is established
- **Preserve the original checkpoint** (93.72% test accuracy)
- **Test all approaches** before deciding on retraining
- **Verify TFLM compatibility** before Arduino integration
