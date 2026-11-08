# Do not overwrite -- Task #67 verified production firmware, copied before Task #73 edits

Copied by `model_deployment/phase7e_task73/task73_step1_artifact_audit.py` on
06-Nov-2026 22:34:54 from
`firmware/esp32/espdl_inference/build/`, which Step 6's `idf.py fullclean build`
destroys.

| File | Bytes | SHA-256 |
|---|---|---|
| `espdl_inference.bin` | 1,408,592 | 28bd61c6f62151d321921f41ccbed86e5f0290ef555780d6972dd69a721d0f47 |
| `espdl_inference.elf` | 22,974,756 | 966e603d0d3fdc6a8ac0b15745d5db739c2b505b088794adc13a419fc56a0d70 |
| `partition-table.bin` | 3,072 | fd8026bff850ca0dee41c41305160317fffe604dda30a9bd5a701ac82d96fa17 |
| `bootloader.bin` | 20,464 | 264bf4c71808906676e70815746cc60021a2fe44f66d7b24e494cc2d37cd8b92 |

These are the values `model_deployment/phase7d_task67/task67_final_report.md` section F
recorded for the clean rebuild, and they matched on read.

The older folder `../20261106_task67_production_build/` is a DIFFERENT artifact: the
previous build (bin 1,408,144 B, `7d447b4e...`, source without the memory checkpoints).
It stays untouched and remains the rollback point.

Restore command for a later approved flash (never run by this task):

    esptool --chip esp32s3 -p COM27 --before default_reset --after hard_reset \
        write_flash 0x10000 20261106_task73_prebuild_verified/espdl_inference.bin
