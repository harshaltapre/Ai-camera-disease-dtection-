@echo off
setlocal EnableDelayedExpansion
set IDF_PATH=D:\Espressif\frameworks\esp-idf-v5.5.6
set IDF_PYTHON_ENV_PATH=D:\Espressif\python_env\idf5.5_py3.11_env
set IDF_TOOLS_PATH=D:\Espressif
set PATH=D:\Espressif\python_env\idf5.5_py3.11_env\Scripts;D:\Espressif\tools\xtensa-esp-elf\esp-14.2.0_20260121\xtensa-esp-elf\bin;D:\Espressif\tools\cmake\3.27.1;D:\Espressif\tools\ninja\1.11.1;D:\Espressif\tools\openocd-esp32\v0.12.0-esp32-20240618\openocd-esp32\bin;D:\Espressif\tools\idf-exe\1.0.3;%PATH%
echo Building ESP-IDF project...
echo IDF_PATH=%IDF_PATH%
echo Project: %CD%
echo.
D:\Espressif\python_env\idf5.5_py3.11_env\Scripts\python.exe %IDF_PATH%\tools\idf.py build
if %errorlevel% neq 0 (
    echo Build failed with error code %errorlevel%
    exit /b %errorlevel%
)
echo.
echo Build successful!
