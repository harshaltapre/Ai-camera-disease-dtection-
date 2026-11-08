@echo off
setlocal
set MSYSTEM=
set MSYS=
set MINGW_PREFIX=
call D:\Espressif\idf_cmd_init.bat esp-idf-196c8e044634f2ee4a638cc04a937dc1 >nul 2>&1
python -m esptool --chip esp32s3 -p COM27 -b 921600 --before no_reset --after no_reset read_flash 0x10000 0x400000 "D:\Student Projects\Plant_Disease_Identifier -loacal\firmware\esp32\flash_backups\20261106_task63_preflash_app\app_0x10000_0x400000.bin"
