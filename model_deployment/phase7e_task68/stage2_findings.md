# Task #68 / Stage 2 — INT8 saturation and tie findings

Evidence produced 2026-11-06 on the PC only. Nothing here was run on the ESP32-S3 and no
flash was performed. All numbers are **PPQ/PyTorch PC evaluation, not bit-exact ESP-DL
hardware parity.**

Scripts:
- `stage2_verify_saturation_claims.py` — re-derives every number quoted in Devin's
  "PHASE 1 — INT8 Output Saturation Root Cause Report" from the artifacts Task #67 already
  produced (`phase7d_task67/phase1_eval/held_out_val_predictions.csv`, 185 leak-free
  held-out validation images; `test_calibration_contaminated_predictions.csv`, 207 images).
- `stage2_float_vs_int8_logits.py` — measures the **true, unclamped float logits** of
  `mobilenet_v3_small_best.pt` on the same 185 images with the identical
  `common.load_image` preprocessing, and judges the ties against them.
  Output: `stage2/float_vs_int8_logits.json`.

## 1. The report's numbers reproduce; its central measurement does not mean what it says

Claimed → computed from the recorded data (held-out val, n=185):

| claim | computed | verdict |
|---|---|---|
| output exponent −6, scale 0.015625 | confirmed | CORRECT |
| "98.4% of images hit both rails" | 182/185 = 98.4% (positive rail 182/185, negative rail **185/185**) | CORRECT |
| "52.3% of all output values are −128, 22.8% are 127" | 484/925 = 52.3%, 211/925 = 22.8% | CORRECT |
| "Tie rate 15.7%" | 29/185 = 15.7%, recomputed independently from `int8_output`, 0 disagreements | CORRECT |
| "85.95% validation accuracy" | 159/185 = 85.95% | CORRECT |
| "Actual Logit Range: [−2.0000, 1.9844]" → "the representable range **just barely contains** the actual logit range" | see below | **WRONG — circular** |

`phase1_evaluate_pc.py:123-126` takes `logits` from PPQ's `TorchExecutor.forward`, which
returns the **fake-quantised** tensor. I verified the column is just the int8 column in
disguise: for all 185 rows, every value in `logits` equals `int8_output × 2⁻⁶` to within
the 5-decimal print rounding (max deviation 5.0e-06). Consequently:

- "Actual Logit Range [−2.0, 1.9844]" is the **clamp**, i.e. the thing being investigated,
  not a measurement of the network. It cannot show that the window "barely contains" the
  logits — it is guaranteed to equal the window.
- It also explains why `predicted_class != predicted_class_float_argmax` in **0/185** rows:
  the "float argmax" column is argmax of the same clamped numbers. It is a tautology, not
  evidence that tie-breaking agrees with the float model.

The real float logits, measured on the same 185 images:

```
range [-15.5452, +38.4680]     percentiles 1/5/50/95/99: -11.33, -8.55, -2.50, 16.88, 24.00
Alternaria_Leaf   [ -8.526, 22.981]   Bacterial_Blight [-11.678, 12.057]
Fusarium_Wilt     [-14.072, 25.401]   Healthy_Leaf     [-13.625, 38.468]
Verticillium_Wilt [-15.545, 10.030]
```

So the deployed window (±1.98) is not "barely containing" anything: **705 of 925 float
logit values (76%) fall outside it, and 185/185 images (100%) have at least one clipped
value.** 98.4% is the count of images clipped at *both* ends; the true figure for "clipped
somewhere" is 100%.

## 2. The ties are 100% a clipping artifact, not a resolution artifact

- All 29 tied images have their maximum at the **+127 rail** (29/29). Every tie is two or
  more classes both pinned to the ceiling, not two classes genuinely quantising to the
  same bin.
- Tie-set sizes are all 2 (156 rows size 1, 29 rows size 2). Most common tied pairs:
  Bacterial_Blight×Verticillium_Wilt (16), Alternaria_Leaf×Fusarium_Wilt (4),
  Healthy_Leaf×Verticillium_Wilt (3), Bacterial_Blight×Fusarium_Wilt (3).
- On those same 29 images the **float** top1−top2 gap is min 0.13, median **7.22**, max
  13.54 — i.e. in float space there is usually a decisive winner. **0/29** have a float
  margin smaller than one −6 bin (0.0156), and 0/29 smaller than one −4 bin (0.0625).

Judged against the float winner, the lowest-index tie-break:

| outcome | count |
|---|---|
| tie-break == float winner, and correct | 18 |
| tie-break == float winner, both wrong | 1 |
| tie-break != float winner, float was correct | **9** |
| tie-break != float winner, both wrong | 1 |

So of the 29 ties, **10 differ from the float argmax and 9 of those are outright errors
caused by the ceiling clamp** — about 4.9% of the 185 predictions. The report's line "15.7%
of predictions are tie-break artifacts rather than evidence-based decisions" overstates the
loss: 19/29 tie-breaks agree with the float winner anyway. The defensible statement is
**~5% of predictions (9/185) are wrong specifically because the +127 rail collapsed two
classes and the tie-break picked the wrong one.**

## 3. How much of the accuracy gap the output exponent is actually responsible for

Same 185 images, same preprocessing, three measurements:

| measurement | accuracy |
|---|---|
| float model, unclamped logits | **95.14%** |
| float model, logits forced into the −6 window (±1.98) and tie-broken low-index | 92.97% |
| deployed W8A8 graph as it is on disk (exponent −6) | **85.95%** (matches the report) |

Decomposition: the output exponent accounts for roughly **2.2 pp**; the remaining **~7 pp**
is the W8A8 network's own intermediate quantisation error, which **no output-exponent change
fixes**. Sanity anchor: the checkpoint's recorded `val_acc` is 95.65% (epoch 23) and the
float argmax here is 95.14% on the same subset — consistent, so the float reference is not
a fluke.

Caveat to keep in front of the reader: the 2.2 pp is float-net-clipped vs float-net, while
the 85.95% comes from the quantised graph. A clean attribution needs the **quantised
graph's own pre-quant output**, which the current CSV cannot give (it is already clamped).
That is a small, PC-only experiment worth running before any re-quantisation decision.

## 4. What the exponent alternatives would do (float reference, same 185 images)

| exp | scale | window | clipped values | images clipped | ties | accuracy |
|---|---|---|---|---|---|---|
| −6 | 0.015625 | [−2.000, 1.9844] | 705/925 | 185/185 | 14 | 92.97% |
| −5 | 0.031250 | [−4.000, 3.9688] | 482/925 | 180/185 | 2 | 94.59% |
| **−4** | 0.062500 | [−8.000, 7.9375] | 187/925 | 134/185 | **0** | 95.14% |
| −3 | 0.125000 | [−16.000, 15.875] | 51/925 | 51/185 | 0 | 95.14% |
| −2 | 0.250000 | [−32.000, 31.750] | 1/925 | 1/185 | 1 | 95.14% |

Read this carefully before approving a re-quantisation:
- −4 (the report's suggestion) does **not** fix saturation — 134/185 images still clip; it
  only removes the ties, and it does so while making each bin 4× coarser. −3 removes both
  the ties and all but 51 clipped values. Neither is free.
- The gains shown are the **float** network's. The deployed W8A8 graph will not simply shift
  by 2.2 pp; its accuracy at −4/−3 has to be measured on a re-exported model, not inferred.
- Changing the output exponent is a model-level change and per the standing constraints
  needs separate approval. It also interacts with the ESP-DL export rule that parity needs
  `bias_exp == data_exp + filter_exp` (the Gate A root cause), so a −4/−3 export must be
  re-checked with the existing ESP-DL compatibility scripts before it is trusted — the
  same check that broke `E01_shift_fixed`.
- Tie rate at −6 measured on the float net is 14/185 (7.6%), not 29/185: the 29 belongs to
  the quantised graph. The two numbers must not be mixed.

## 5. Verdict on the claims, and what I would not say yet

Confirmed: scale, rail percentages, −128/127 value distribution, 15.7% tie rate, 85.95%.
Wrong or unsupported:
1. "Actual Logit Range [−2.0, 1.9844]" — measured on the clamp; true range is
   [−15.5, +38.5], so saturation is severe, not marginal.
2. "just barely contains the actual logit range" — 76% of logit values fall outside.
3. "15.7% of predictions are tie-break artifacts" — 19/29 tie-breaks match the float
   winner; the attributable error is 9/185 ≈ 4.9%.
4. Any implied link between the exponent and the 85.95% beyond ~2 pp — the other ~7 pp is
   W8A8 quantisation error and needs a different remedy.

Still open in Stage 2: class-mapping verification across training / `CLASS_NAMES` /
`kClassNames`, the disputed `t67_1_1` label, and a larger independently labelled held-out
set. The 185-image set is also too small to support accuracy claims to 2 decimal places
(85.95% ± ~5 pp at 1σ).
