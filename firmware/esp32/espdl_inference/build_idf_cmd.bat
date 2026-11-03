@echo off
setlocal
set IDF_PATH=D:\Espressif\frameworks\esp-idf-v5.5.6
set IDF_PYTHON_ENV_PATH=D:\Espressif\python_env\idf5.5_py3.11_env
set IDF_TOOLS_PATH=D:\Espressif
set PATH=D:\Espressif\python_env\idf5.5_py3.11_env\Scripts;D:\Espressif\tools\xtensa-esp-elf\esp-14.2.0_20260121\xtensa-esp-elf\bin;D:\Espressif\tools\cmake\3.27.1;D:\Espressif\tools\ninja\1.11.1;D:\Espressif\tools\openocd-esp32\v0.12.0-esp32-20240618\openocd-esp32\bin;D:\Espressif\tools\idf-exe\1.0.3;%PATH%

cd /d "D:\Student Projects\Plant_Disease_Identifier -loacal\firmware\esp32\espdl_inference"
D:\Espressif\python_env\idf5.5_py3.11_env\Scripts\python.exe D:\Espressif\frameworks\esp-idf-v5.5.6\tools\idf.py build
