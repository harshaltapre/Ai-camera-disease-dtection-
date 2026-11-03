@echo off
set IDF_PATH=D:\Espressif\frameworks\esp-idf-v5.5.6
set IDF_TOOLS_PATH=D:\Espressif\python_env
set PATH=D:\Espressif\python_env\idf5.5_py3.11_env\Scripts;D:\Espressif\tools\idf-python\3.11.2;D:\Espressif\tools\xtensa-esp-elf\bin;%PATH%
cd /d D:\Espressif\frameworks\esp-idf-v5.5.6
python tools\idf.py --version > model_deployment\idf_version.txt 2>&1
echo IDF_PATH=%IDF_PATH% >> model_deployment\idf_version.txt
echo PYTHON=%PYTHON% >> model_deployment\idf_version.txt
python --version >> model_deployment\idf_version.txt
