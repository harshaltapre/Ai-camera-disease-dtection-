@echo off
setlocal
set MSYSTEM=
set MSYS=
set MINGW_PREFIX=
call D:\Espressif\idf_cmd_init.bat esp-idf-196c8e044634f2ee4a638cc04a937dc1 >nul 2>&1
cd /d "D:\Student Projects\Plant_Disease_Identifier -loacal\firmware\esp32\espdl_inference"
echo Building camera stability fix (single frame buffer)...
idf.py build
echo Flashing to COM27...
idf.py -p COM27 flash
echo Starting monitor...
idf.py -p COM27 monitor
