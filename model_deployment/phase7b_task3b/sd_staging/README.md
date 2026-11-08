# SD Card Staging — Phase 7B Hardware Test

The firmware currently built into `espdl_test_3b` loads **E01_shift_fixed** (per-tensor int8, the ESP32-S3-compatible model). The E07_shift_fixed files remain here from the earlier per-channel test but the firmware no longer references E07.

## Copy to the microSD card (root of card)

Final paths on the device:

```
/sdcard/plant_ai/model/E01_shift_fixed.espdl          (1,787,920 bytes)  <- active
/sdcard/plant_ai/test/parity_input_e01.bin            (150,528 bytes — primary parity tensor, val_00002.jpg, Alternaria_Leaf)
/sdcard/plant_ai/test/parity_input_e01_00..04.bin     (extended set: one image per class)
```

The firmware reads the parity input from `/sdcard/plant_ai/test/parity_input.bin`.
`parity_input.bin` (E07) and `parity_input_e01.bin` have **identical bytes** (same input quantization, exponent −6), so either works for class-0 parity; the raw expected outputs differ because the models differ.

## Minimal physical steps for this run

1. Copy **one file** to the card: `sd_staging/plant_ai/model/E01_shift_fixed.espdl`
   into the existing `<SD>:\plant_ai\model\` folder (1,787,920 bytes).
2. Check `<SD>:\plant_ai/test/parity_input.bin` already exists from the earlier run
   (150,528 bytes). If it does, nothing else is needed — the bytes are already correct.
   If it is missing, copy `sd_staging/plant_ai/test/parity_input_e01.bin` to the card
   and rename it to `parity_input.bin`.
3. Do **not** delete or change `cotton_disease_espdl_w8a8_optimized.espdl` or the old
   `E07_shift_fixed.espdl` — the firmware simply ignores them.

## Integrity

| File | SHA-256 |
|---|---|
| E01_shift_fixed.espdl | `45cff79b75040ce0291f110c14dcbd1ad82501b1096fbe675c0501c65c71fe21` |
| E07_shift_fixed.espdl | `8fabbb832c6d0195fe86aff5ac91f5bc201dc4d8996001219b96ab4c88a042f9` (legacy, not loaded) |
| parity_e01 input hashes | see `../parity_e01/parity_pc_reference.json` → `samples[].input_sha256` |

## Do NOT

- Do not delete or overwrite `/sdcard/plant_ai/model/cotton_disease_espdl_w8a8_optimized.espdl` (production model).
- Do not reformat the card.
- Do not copy anything into the production firmware directories.

## After the device run

Copy back from the card:

```
/sdcard/plant_ai/test/task3c_results.json
/sdcard/plant_ai/test/task3c_raw_output.bin
/sdcard/plant_ai/test/parity_raw_output.bin
```

Then compare on the PC (E01 reference, writes to parity_e01/ so E07 artifacts stay intact):

```
python model_deployment/phase7b_task3b/compare_parity.py \
  --device-dir <folder with the three files> \
  --ref  model_deployment/phase7b_task3b/parity_e01/parity_pc_reference.json \
  --out  model_deployment/phase7b_task3b/parity_e01
```
