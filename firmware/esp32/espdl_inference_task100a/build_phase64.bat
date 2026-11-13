@echo off
setlocal
set MSYSTEM=
set MSYS=
set MINGW_PREFIX=
call D:\Espressif\idf_cmd_init.bat esp-idf-196c8e044634f2ee4a638cc04a937dc1 >nul 2>&1
cd /d "D:\Student Projects\Plant_Disease_Identifier -loacal\firmware\esp32\espdl_inference"
echo Building Phase 6.4 (SD card result storage)...
idf.py build
echo Flashing to COM13...
idf.py -p COM13 flash
echo Starting monitor...
idf.py -p COM13 monitor
