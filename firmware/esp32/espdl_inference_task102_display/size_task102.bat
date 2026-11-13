@echo off
set "IDF_PATH=D:\Espressif\frameworks\esp-idf-v5.5.6"
set "IDF_PYTHON_ENV_PATH=D:\Espressif\python_env\idf5.5_py3.11_env"
set "PATH=%IDF_PYTHON_ENV_PATH%\Scripts;%IDF_PATH%\tools;%PATH%"

cd /d "D:\Student Projects\Plant_Disease_Identifier -loacal\firmware\esp32\espdl_inference_task102_display"
call "%IDF_PATH%\export.bat"
idf.py size
idf.py size-components
