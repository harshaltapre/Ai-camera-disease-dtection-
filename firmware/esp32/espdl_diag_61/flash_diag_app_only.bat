@echo off
setlocal
set MSYSTEM=
set MSYS=
set MINGW_PREFIX=
call D:\Espressif\idf_cmd_init.bat esp-idf-196c8e044634f2ee4a638cc04a937dc1 >nul 2>&1
cd /d "D:\Student Projects\Plant_Disease_Identifier -loacal\firmware\esp32\espdl_diag_61"
echo App partition only, offset 0x10000. Bootloader, partition table, NVS and PHY are NOT written.
echo No erase-all. Production firmware is NOT touched.
python -m esptool --chip esp32s3 -p COM27 -b 460800 --before default_reset --after hard_reset ^
    write_flash --no-progress 0x10000 build\espdl_diag_61.bin
