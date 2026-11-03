@echo off
echo Setting up ESP-IDF environment...
set IDF_PATH=D:\Espressif\frameworks\esp-idf-v5.5.6
set IDF_TOOLS_PATH=D:\Espressif\python_env
set PATH=D:\Espressif\python_env\idf5.5_py3.11_env\Scripts;D:\Espressif\tools\idf-python\3.11.2;D:\Espressif\tools\xtensa-esp-elf\bin;D:\Espressif\tools\cmake\bin;D:\Espressif\tools\ninja;%PATH%
set PYTHON=D:\Espressif\python_env\idf5.5_py3.11_env\Scripts\python.exe

echo IDF_PATH=%IDF_PATH%
echo PYTHON=%PYTHON%
python --version

echo.
echo Checking idf.py...
cd /d D:\Espressif\frameworks\esp-idf-v5.5.6
python tools\idf.py --version

echo.
echo Checking xtensa compiler...
xtensa-esp-elf-gcc --version

echo.
echo Setting target to esp32s3...
cd /d D:\Espressif\frameworks\esp-idf-v5.5.6\examples\get-started\hello_world
python %IDF_PATH%\tools\idf.py set-target esp32s3

echo.
echo Done!
