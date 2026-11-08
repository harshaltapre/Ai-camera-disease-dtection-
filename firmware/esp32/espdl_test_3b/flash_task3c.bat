@echo off
setlocal
set MSYSTEM=
set MSYS=
set MINGW_PREFIX=
call D:\Espressif\idf_cmd_init.bat esp-idf-196c8e044634f2ee4a638cc04a937dc1 >nul 2>&1
cd /d "D:\Student Projects\Plant_Disease_Identifier -loacal\firmware\esp32\espdl_test_3b"
echo Flashing Task 3C isolated test firmware to COM13 (production firmware NOT touched)...
idf.py -p COM13 flash
