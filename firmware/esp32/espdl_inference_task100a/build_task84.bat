@echo off
setlocal
set MSYSTEM=
set MSYS=
set MINGW_PREFIX=
set IDF_PATH=D:\Espressif\frameworks\esp-idf-v5.5.6
set IDF_PYTHON_ENV_PATH=D:\Espressif\python_env\idf5.5_py3.11_env
set IDF_TOOLS_PATH=D:\Espressif
set PATH=D:\Espressif\python_env\idf5.5_py3.11_env\Scripts;D:\Espressif\tools\xtensa-esp-elf\esp-14.2.0_20260121\xtensa-esp-elf\bin;D:\Espressif\tools\cmake\3.30.2\bin;D:\Espressif\tools\ninja\1.12.1;D:\Espressif\tools\openocd-esp32\v0.12.0-esp32-20260831\openocd-esp32\bin;D:\Espressif\tools\idf-exe\1.0.3;D:\Espressif\tools\ccache\4.12.1;%PATH%

cd /d "D:\Student Projects\Plant_Disease_Identifier -loacal\firmware\esp32\espdl_inference_task84_t1"
D:\Espressif\python_env\idf5.5_py3.11_env\Scripts\python.exe D:\Espressif\frameworks\esp-idf-v5.5.6\tools\idf.py fullclean build
