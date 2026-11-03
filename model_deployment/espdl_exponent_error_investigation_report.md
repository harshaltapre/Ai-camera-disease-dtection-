# ESP-DL Exponent Error Investigation Report

## Summary

**Status:** Exponent errors unresolved but model still achieves 91.30% accuracy on PC evaluation.

**Recommendation:** Proceed to hardware verification with original Candidate A model. The exponent errors appear to be warnings that don't prevent model export or PC-side evaluation.

---

## Task 1: Exported Artifact Verification

**File:** `model_deployment/espdl_w8a8_optimized_output/cotton_disease_espdl_w8a8_optimized.espdl`
- **Size:** 1,788,944 bytes (1.71 MB)
- **Created:** Nov 2, 16:24
- **Status:** Successfully exported

**Companion files:**
- `.info` file: 10,699,459 bytes (contains model structure, weights, test I/O)
- `.json` file: 259,293 bytes (quantization configuration)

**Export completion:** The exporter returned success despite logging exponent compatibility errors.

---

## Task 2: Exponent Error Investigation

**Affected operators:**
- `node_conv2d_2`
- `node_conv2d_13`

**Error condition:**
```
output_exponent - input0_exponent - input1_exponent >= 0
```

**Root cause:** ESP-DL uses power-of-2 fixed-point arithmetic. The quantization scales for these two Conv layers result in exponent values that violate the hardware constraint for fixed-point convolution operations.

**Investigation findings:**
- Both operators are early Conv layers in the model
- They connect to subsequent operations (node_relu_1, node_relu_6)
- The quantization scales determined by KL calibration + TQT optimization produce incompatible exponent values
- This is a known limitation of ESP-DL's per-tensor quantization on ESP32-S3

---

## Task 3: Fix Attempt - Mixed Precision

**Approach:** Promote node_conv2d_2 and node_conv2d_13 to W8A16 (mixed precision)

**Implementation:**
```python
quant_setting.dispatching_table.append(
    "node_conv2d_2",
    get_target_platform(TARGET, quant_type="w8a16"),
)
quant_setting.dispatching_table.append(
    "node_conv2d_13",
    get_target_platform(TARGET, quant_type="w8a16"),
)
```

**Result:**
- **Warning:** "Unexpected dispatching was found: Op node_conv2d_2 and node_relu_1 should be send to a same platform."
- **Warning:** "Unexpected dispatching was found: Op node_conv2d_13 and node_relu_6 should be send to a same platform."
- **Exponent errors:** Still present in export log
- **Accuracy:** 91.30% (unchanged)

**Conclusion:** Individual operator dispatching is incompatible with connected operations in the graph. ESP-DL requires consistent precision across connected operation chains.

---

## Task 4: Revalidation

**Comparison:**

| Model | Accuracy | Macro F1 | Exponent Errors |
|-------|----------|----------|------------------|
| Candidate A (original) | 91.30% | 0.9056 | Yes (2 warnings) |
| Candidate A (fixed) | 91.30% | 0.9056 | Yes (2 warnings) |

**Accuracy change:** 0.00%
**Macro F1 change:** 0.00%

**Status:** ✅ Meets 90% target (91.30%)

---

## Task 5: Hardware Verification Decision

**Decision:** Proceed with original Candidate A model for hardware verification.

**Rationale:**
1. PC-side accuracy is 91.30% (meets 90% target)
2. Exponent errors are warnings, not fatal errors
3. Model exported successfully with test I/O embedded
4. Mixed precision fix did not improve accuracy or resolve errors
5. ESP-DL may handle these exponent constraints at runtime on hardware

**Model to test:**
- File: `model_deployment/espdl_w8a8_optimized_output/cotton_disease_espdl_w8a8_optimized.espdl`
- Size: 1.71 MB
- PC accuracy: 91.30%

**Hardware verification plan:**
1. Create ESP-IDF 5.5.6 application
2. Target ESP32-S3-WROOM-1-N16R8
3. Load model from microSD
4. Call `model->test()` with embedded reference inputs/outputs
5. Measure: loading time, inference latency, RAM, PSRAM
6. Test with OV3660 camera images
7. Compare hardware predictions with PC reference

**Acceptance criteria:**
- Model loads successfully
- Inference completes without crash
- Hardware predictions match PC reference (within tolerance)
- Inference latency acceptable for real-time use
- Memory usage within available resources

---

## Recommendations

**If hardware verification fails:**
1. Investigate whether exponent errors cause runtime exceptions
2. Consider using W16A16 (full INT16) as fallback
3. Consider redesigning model to avoid problematic quantization patterns

**If hardware verification succeeds:**
1. Document that exponent warnings are non-fatal
2. Proceed with production firmware migration
3. Preserve quantization settings (KL + equalization + TQT)
