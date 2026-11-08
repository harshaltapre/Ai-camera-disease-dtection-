@echo off
setlocal
set MSYSTEM=
set MSYS=
set MINGW_PREFIX=
call D:\Espressif\idf_cmd_init.bat esp-idf-196c8e044634f2ee4a638cc04a937dc1 >nul 2>&1
cd /d "D:\Student Projects\Plant_Disease_Identifier -loacal\firmware\esp32\espdl_test_3b"
if not exist build\CMakeCache.txt (
    echo Setting target esp32s3...
    idf.py set-target esp32s3
)
echo Building Phase 7B Task 3C isolated hardware test (no flash)...
idf.py build
